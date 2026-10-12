"""Vínculo entre o estúdio e a extensão adaptada (AlterLife Flow).

Regras:
- O vínculo sempre passa por uma decisão da pessoa no estúdio. Dois caminhos:
  * código: a pessoa gera um código no estúdio (vale uma vez e por poucos minutos) e o digita na extensão;
  * pedido: a extensão pede o vínculo e recebe um segredo e um código de conferência; o pedido aparece no estúdio
    com o ID exato da extensão e a pessoa clica em "Autorizar" (ou "Recusar"). Só então a extensão que tem o
    segredo, da mesma origem, busca o token, uma única vez. Outra extensão pode pedir, mas não vincula sem esse
    clique, e o pedido mostra o ID dela.
- A extensão recebe um token; o estúdio guarda só o hash. Cada pedido da extensão leva o token e vem da mesma
  origem ``chrome-extension://<id>`` que fez o vínculo. Token de outra origem, revogado ou ausente: recusado.
- O token só abre as rotas ``/api/ponte/`` (fila, referências da tentativa, arquivos da tentativa). Não dá acesso
  ao resto da API, a caminhos do computador nem a comandos. Autorizar e recusar pedidos são rotas da interface
  (``/api/flow-ponte/``), que a extensão não alcança.
- Nenhum cookie ou senha do Google passa pelo estúdio: a extensão usa a sessão que já está aberta no navegador.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
import sqlite3
import uuid
from datetime import UTC, datetime, timedelta

from ..domain.errors import NotFound, Unauthorized
from ..domain.flow_queue import (
    LINK_ROLE_LABELS,
    ONLINE_SECONDS,
    PAIRING_MINUTES,
    BridgeLinkView,
    BridgeRequestView,
    BridgeStatus,
    Heartbeat,
    LinkRoleUpdate,
    PairCollected,
    PairingCode,
    PairPending,
    PairResult,
)
from ..storage.database import Database, dumps, utc_now

EXTENSION_ORIGIN_RE = re.compile(r"^chrome-extension://[a-p]{32}$")
# Sem letras e números que se confundem (0/O, 1/I/L).
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
# Pedidos de vínculo em aberto ao mesmo tempo: o excedente mais antigo é descartado (não enche a lista).
MAX_OPEN_REQUESTS = 5

# Cache em memória do at_token capturado pela extensão (para o Playwright worker reutilizar).
# Chave: link_id da extensão; valor: {"token": str, "updated_at": str, "project": str | None}.
_at_token_cache: dict[str, dict] = {}


def get_cached_at_token() -> dict | None:
    """Devolve o at_token mais recente capturado por qualquer extensão vinculada.

    O Playwright worker chama isto para operar sem extensão: se o token ainda está
    fresco (capturado há menos de 5 minutos), usa-o para executar batchexecute.
    """
    if not _at_token_cache:
        return None
    # Retorna o mais recente
    best = max(_at_token_cache.values(), key=lambda v: v.get("updated_at", ""))
    return best


def _sha(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _parse(moment: str) -> datetime:
    return datetime.fromisoformat(moment.replace("Z", "+00:00"))


def _normalize_code(code: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", code.upper())


def is_extension_origin(origin: str | None) -> bool:
    return bool(origin and EXTENSION_ORIGIN_RE.match(origin))


def create_pairing_code(db: Database, *, now: datetime | None = None) -> PairingCode:
    """Código curto para digitar na extensão. Um código novo invalida os anteriores ainda não usados."""
    moment = now or datetime.now(UTC)
    raw = "".join(secrets.choice(CODE_ALPHABET) for _ in range(8))
    expires = moment + timedelta(minutes=PAIRING_MINUTES)
    with db.transaction() as conn:
        conn.execute("DELETE FROM bridge_pairings WHERE used_at IS NULL")
        conn.execute(
            "INSERT INTO bridge_pairings (code_sha256, created_at, expires_at) VALUES (?, ?, ?)",
            (_sha(raw), moment.isoformat(), expires.isoformat()),
        )
    return PairingCode(code=f"{raw[:4]}-{raw[4:]}", expires_at=expires.isoformat())


def _create_link(conn: sqlite3.Connection, *, origin: str, label: str, moment: datetime) -> PairResult:
    token = secrets.token_urlsafe(32)
    link_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO bridge_links (id, origin, token_sha256, label, created_at) VALUES (?, ?, ?, ?, ?)",
        (link_id, origin, _sha(token), label.strip() or "Extensão AlterLife Flow", moment.isoformat()),
    )
    return PairResult(link_id=link_id, token=token)


def pair(
    db: Database,
    *,
    code: str,
    origin: str | None,
    label: str = "Extensão AlterLife Flow",
    now: datetime | None = None,
) -> PairResult:
    """Vínculo pelo código gerado no estúdio (a pessoa o digitou na extensão)."""
    if not origin or not is_extension_origin(origin):
        raise Unauthorized("Só a extensão AlterLife Flow pode se vincular.", code="bridge_origin")
    moment = now or datetime.now(UTC)
    with db.transaction() as conn:
        row = conn.execute(
            "SELECT * FROM bridge_pairings WHERE code_sha256 = ?", (_sha(_normalize_code(code)),)
        ).fetchone()
        if row is None or row["used_at"] is not None or _parse(row["expires_at"]) < moment:
            raise Unauthorized(
                "Código inválido ou vencido. Gere um código novo no estúdio (página Produção).",
                code="pairing_invalid",
            )
        conn.execute(
            "UPDATE bridge_pairings SET used_at = ? WHERE code_sha256 = ?", (moment.isoformat(), row[0])
        )
        return _create_link(conn, origin=origin, label=label, moment=moment)


def request_pairing(
    db: Database, *, origin: str | None, label: str = "Extensão AlterLife Flow", now: datetime | None = None
) -> PairPending:
    """A extensão pede o vínculo. Nada é vinculado: o pedido espera a pessoa decidir no estúdio."""
    if not origin or not is_extension_origin(origin):
        raise Unauthorized("Só a extensão AlterLife Flow pode pedir vínculo.", code="bridge_origin")
    moment = now or datetime.now(UTC)
    secret = secrets.token_urlsafe(32)
    request_id = str(uuid.uuid4())
    check = "".join(secrets.choice(CODE_ALPHABET) for _ in range(4))
    expires = moment + timedelta(minutes=PAIRING_MINUTES)
    with db.transaction() as conn:
        conn.execute(
            "DELETE FROM bridge_requests WHERE collected_at IS NULL AND approved_at IS NULL "
            "AND (expires_at < ? OR denied_at IS NOT NULL)",
            (moment.isoformat(),),
        )
        # Um pedido em aberto por origem: pedir de novo substitui o anterior ainda não decidido.
        conn.execute(
            "DELETE FROM bridge_requests WHERE origin = ? AND approved_at IS NULL AND denied_at IS NULL",
            (origin,),
        )
        conn.execute(
            "INSERT INTO bridge_requests (id, origin, secret_sha256, check_code, label, created_at, expires_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (request_id, origin, _sha(secret), check, label.strip() or "Extensão AlterLife Flow",
             moment.isoformat(), expires.isoformat()),
        )  # fmt: skip
        excess = conn.execute(
            "SELECT id FROM bridge_requests WHERE approved_at IS NULL AND denied_at IS NULL "
            "ORDER BY created_at DESC LIMIT -1 OFFSET ?",
            (MAX_OPEN_REQUESTS,),
        ).fetchall()
        for row in excess:
            conn.execute("DELETE FROM bridge_requests WHERE id = ?", (row["id"],))
    return PairPending(request_id=request_id, secret=secret, check_code=check, expires_at=expires.isoformat())


def _open_request(conn: sqlite3.Connection, request_id: str, moment: datetime) -> sqlite3.Row | None:
    """Pedido ainda utilizável: nem recusado, nem entregue, nem vencido (autorizado vale até o prazo também)."""
    row = conn.execute("SELECT * FROM bridge_requests WHERE id = ?", (request_id,)).fetchone()
    if row is None or row["denied_at"] is not None or row["collected_at"] is not None:
        return None
    if _parse(row["expires_at"]) < moment:
        return None
    return row


def approve_request(db: Database, request_id: str, *, now: datetime | None = None) -> BridgeRequestView:
    """A pessoa autorizou, na interface do estúdio, a extensão exata deste pedido."""
    moment = now or datetime.now(UTC)
    with db.transaction() as conn:
        row = _open_request(conn, request_id, moment)
        if row is None:
            raise NotFound("Pedido de vínculo não encontrado ou vencido.", request_id=request_id)
        if row["approved_at"] is None:
            conn.execute(
                "UPDATE bridge_requests SET approved_at = ? WHERE id = ?", (moment.isoformat(), request_id)
            )
    return _request_view(row)


def deny_request(db: Database, request_id: str, *, now: datetime | None = None) -> None:
    moment = now or datetime.now(UTC)
    with db.transaction() as conn:
        done = conn.execute(
            "UPDATE bridge_requests SET denied_at = ? WHERE id = ? AND collected_at IS NULL AND denied_at IS NULL",
            (moment.isoformat(), request_id),
        ).rowcount
    if not done:
        raise NotFound("Pedido de vínculo não encontrado.", request_id=request_id)


def collect_pairing(
    db: Database, request_id: str, *, secret: str, origin: str | None, now: datetime | None = None
) -> PairCollected:
    """A extensão que pediu busca o token: só depois da autorização, uma vez, da mesma origem e com o segredo."""
    if not origin or not is_extension_origin(origin):
        raise Unauthorized("Só a extensão AlterLife Flow pode se vincular.", code="bridge_origin")
    moment = now or datetime.now(UTC)
    with db.transaction() as conn:
        row = _open_request(conn, request_id, moment)
        if (
            row is None
            or row["origin"] != origin
            or not hmac.compare_digest(row["secret_sha256"], _sha(secret))
        ):
            raise Unauthorized(
                "Pedido de vínculo recusado, vencido ou já usado. Peça de novo pelo painel da extensão.",
                code="pairing_invalid",
            )
        if row["approved_at"] is None:
            return PairCollected(state="pending")
        result = _create_link(conn, origin=row["origin"], label=row["label"], moment=moment)
        conn.execute(
            "UPDATE bridge_requests SET collected_at = ?, link_id = ? WHERE id = ?",
            (moment.isoformat(), result.link_id, request_id),
        )
    return PairCollected(state="approved", link_id=result.link_id, token=result.token)


def _request_view(row: sqlite3.Row) -> BridgeRequestView:
    return BridgeRequestView(
        id=row["id"], origin=row["origin"], extension_id=row["origin"].removeprefix("chrome-extension://"),
        check_code=row["check_code"], label=row["label"], created_at=row["created_at"], expires_at=row["expires_at"],
    )  # fmt: skip


def authenticate(db: Database, *, authorization: str | None, origin: str | None) -> str:
    """Devolve o id do vínculo. Exige token válido, não revogado, vindo da mesma origem que se vinculou."""
    if not is_extension_origin(origin):
        raise Unauthorized("Origem não vinculada.", code="bridge_origin")
    if not authorization or not authorization.startswith("Bearer "):
        raise Unauthorized("Extensão sem vínculo. Vincule de novo pelo estúdio.", code="bridge_token")
    digest = _sha(authorization.removeprefix("Bearer ").strip())
    with db.read() as conn:
        rows = conn.execute("SELECT * FROM bridge_links WHERE revoked_at IS NULL").fetchall()
    for row in rows:
        if hmac.compare_digest(row["token_sha256"], digest):
            if row["origin"] != origin:
                break
            return row["id"]
    raise Unauthorized("Extensão sem vínculo válido. Vincule de novo pelo estúdio.", code="bridge_token")


def heartbeat(db: Database, link_id: str, data: Heartbeat) -> None:
    # Salva o at_token capturado pela extensão em cache de módulo (para o Playwright worker).
    if data.at_token:
        _at_token_cache[link_id] = {
            "token": data.at_token,
            "updated_at": utc_now(),
            "project": data.flow_project,
        }
    with db.transaction() as conn:
        conn.execute(
            "UPDATE bridge_links SET last_seen_at = ?, status_json = ? WHERE id = ?",
            (utc_now(), dumps(data.model_dump(mode="json", exclude={"at_token"})), link_id),
        )
        if role_refusal(conn, link_id, "flow") is not None:
            return  # batimento do navegador Gemini não altera a espera humana do Flow
        # Espera ortogonal ao status: preserva a vez/tentativa e nunca desfaz pausa da pessoa.
        runs = conn.execute(
            "SELECT r.* FROM asset_runs r WHERE r.status IN ('turn', 'running') AND "
            "NOT EXISTS (SELECT 1 FROM asset_attempts a JOIN asset_run_items i ON i.id = a.run_item_id "
            "WHERE i.run_id = r.id AND a.state IN ('claimed', 'checking', 'attaching', 'ready_to_send', "
            "'sending', 'sent', 'generating', 'retrieving', 'importing') "
            "AND a.link_id IS NOT NULL AND a.link_id <> ?)", (link_id,),
        ).fetchall()
        for run in runs:
            account = data.conta_flow.indice if data.conta_flow else "?"
            reason = f"espera humano: aceite de direitos de imagem na conta {account}" if data.direitos_imagem else None
            turn = json.loads(run["turn_json"] or "{}")
            if turn.get("human_wait") != reason:
                turn["human_wait"] = reason
                conn.execute("UPDATE asset_runs SET turn_json = ?, revision = revision + 1, updated_at = ? WHERE id = ?",
                             (dumps(turn), utc_now(), run["id"]))


def touch(db: Database, link_id: str) -> None:
    with db.transaction() as conn:
        conn.execute("UPDATE bridge_links SET last_seen_at = ? WHERE id = ?", (utc_now(), link_id))


def role_refusal(conn: sqlite3.Connection, link_id: str, queue: str) -> str | None:
    """Papel do vínculo (página Flow): só a fila do papel entrega trabalho. None = pode receber desta fila."""
    row = conn.execute("SELECT role FROM bridge_links WHERE id = ?", (link_id,)).fetchone()
    if row is None or row["role"] in (queue, "both"):
        return None
    return f"esperando: este navegador não está marcado para {LINK_ROLE_LABELS[queue]}"


def set_role(db: Database, link_id: str, data: LinkRoleUpdate) -> None:
    with db.transaction() as conn:
        done = conn.execute(
            "UPDATE bridge_links SET role = ?, label = COALESCE(?, label) WHERE id = ? AND revoked_at IS NULL",
            (data.role, data.label, link_id),
        ).rowcount
    if not done:
        raise NotFound("Vínculo não encontrado.", link_id=link_id)


_FLOW_STEP = {
    "claimed": "preparando o envio", "checking": "preparando o envio", "attaching": "anexando as referências",
    "ready_to_send": "pronto para enviar", "sending": "enviando", "sent": "esperando o Flow gerar",
    "generating": "esperando o Flow gerar", "retrieving": "baixando o resultado", "importing": "baixando o resultado",
}  # fmt: skip
_FLOW_QUERIES = (
    "SELECT state FROM asset_attempts WHERE link_id = ? AND state IN (?, ?, ?, ?, ?, ?, ?, ?, ?) "
    "ORDER BY updated_at DESC LIMIT 1",
    "SELECT state FROM flow_attempts WHERE link_id = ? AND state IN (?, ?, ?, ?, ?, ?, ?, ?, ?) "
    "ORDER BY updated_at DESC LIMIT 1",
)


def _activity(conn: sqlite3.Connection, link_id: str) -> str | None:
    """O que este vínculo faz agora, lido das filas (Flow: pacotes, cenas, Trocar a pessoa; Gemini: imagens)."""
    doing = []
    for query in _FLOW_QUERIES:
        row = conn.execute(query, (link_id, *_FLOW_STEP)).fetchone()
        if row is not None:
            doing.append(f"Flow: {_FLOW_STEP[row['state']]}")
    if conn.execute(
        "SELECT 1 FROM influencer_swaps WHERE engine = 'flow_omni' AND state = 'sent' AND flow_link_id = ?", (link_id,)
    ).fetchone():
        doing.append("Flow: Trocar a pessoa")
    image = conn.execute(
        "SELECT r.view, r.account, s.name FROM gemini_web_requests r JOIN gemini_web_sheets s ON s.id = r.sheet_id "
        "WHERE r.state = 'sending' AND r.link_id = ?", (link_id,),
    ).fetchone()  # fmt: skip
    if image is not None:
        doing.append(f"Gemini: gerando {image['view']} de {image['name']}")
    return " · ".join(doing) or None


def _gemini_account(conn: sqlite3.Connection, link_id: str) -> int | None:
    row = conn.execute(
        "SELECT account FROM gemini_web_requests WHERE link_id = ? AND account IS NOT NULL "
        "ORDER BY COALESCE(started_at, finished_at) DESC LIMIT 1", (link_id,),
    ).fetchone()
    return row["account"] if row else None


def status(db: Database, *, now: datetime | None = None) -> BridgeStatus:
    moment = now or datetime.now(UTC)
    with db.read() as conn:
        rows = conn.execute(
            "SELECT * FROM bridge_links WHERE revoked_at IS NULL ORDER BY created_at DESC"
        ).fetchall()
        pending = conn.execute(
            "SELECT * FROM bridge_requests WHERE approved_at IS NULL AND denied_at IS NULL ORDER BY created_at DESC"
        ).fetchall()
        links = []
        for row in rows:
            if not is_extension_origin(row["origin"]):
                continue  # o worker CDP interno não é uma extensão: tem o seu próprio status
            seen = row["last_seen_at"]
            online = seen is not None and (moment - _parse(seen)).total_seconds() <= ONLINE_SECONDS
            state = json.loads(row["status_json"] or "{}")
            links.append(
                BridgeLinkView(
                    id=row["id"], label=row["label"], origin=row["origin"], created_at=row["created_at"],
                    last_seen_at=seen, online=online, flow_open=state.get("flow_open") if seen else None,
                    flow_project=state.get("flow_project") if seen and state.get("flow_open") else None,
                    conta_flow=state.get("conta_flow"),
                    extension_version=state.get("extension_version"),
                    role=row["role"], browser=state.get("navegador"), activity=_activity(conn, row["id"]),
                    conta_gemini=_gemini_account(conn, row["id"]),
                )
            )  # fmt: skip
    requests = [_request_view(r) for r in pending if _parse(r["expires_at"]) >= moment]
    available = any(link.online for link in links)
    return BridgeStatus(
        links=links, requests=requests, available=available,
        flow_open=any(link.online and link.flow_open and link.role in ("flow", "both") for link in links),
    )  # fmt: skip


def revoke(db: Database, link_id: str) -> None:
    with db.transaction() as conn:
        done = conn.execute(
            "UPDATE bridge_links SET revoked_at = ? WHERE id = ? AND revoked_at IS NULL", (utc_now(), link_id)
        ).rowcount
    if not done:
        raise NotFound("Vínculo não encontrado.", link_id=link_id)
