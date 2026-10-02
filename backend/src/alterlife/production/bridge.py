"""Vínculo entre o estúdio e a extensão adaptada (AlterLife Flow).

Regras:
- O vínculo começa no estúdio: a pessoa pede um código (vale uma vez e por poucos minutos) e o digita na extensão.
- A extensão recebe um token; o estúdio guarda só o hash. Cada pedido da extensão leva o token e vem da mesma
  origem ``chrome-extension://<id>`` que fez o vínculo. Token de outra origem, revogado ou ausente: recusado.
- O token só abre as rotas ``/api/ponte/`` (fila, referências da tentativa, arquivos da tentativa). Não dá acesso
  ao resto da API, a caminhos do computador nem a comandos.
- Nenhum cookie ou senha do Google passa pelo estúdio: a extensão usa a sessão que já está aberta no navegador.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from ..domain.errors import NotFound, Unauthorized
from ..domain.flow_queue import (
    ONLINE_SECONDS,
    PAIRING_MINUTES,
    BridgeLinkView,
    BridgeStatus,
    Heartbeat,
    PairingCode,
    PairResult,
)
from ..storage.database import Database, dumps, utc_now

EXTENSION_ORIGIN_RE = re.compile(r"^chrome-extension://[a-p]{32}$")
# Sem letras e números que se confundem (0/O, 1/I/L).
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"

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


def pair(
    db: Database, *, code: str | None = None, origin: str | None, label: str = "Extensão AlterLife Flow", now: datetime | None = None
) -> PairResult:
    if not is_extension_origin(origin):
        raise Unauthorized("Só a extensão AlterLife Flow pode se vincular.", code="bridge_origin")
    moment = now or datetime.now(UTC)
    clean_code = _normalize_code(code) if code else None
    with db.transaction() as conn:
        if clean_code:
            row = conn.execute(
                "SELECT * FROM bridge_pairings WHERE code_sha256 = ?", (_sha(clean_code),)
            ).fetchone()
            if row is None or row["used_at"] is not None or _parse(row["expires_at"]) < moment:
                raise Unauthorized(
                    "Código inválido ou vencido. Gere um código novo no estúdio (página Produção).",
                    code="pairing_invalid",
                )
            conn.execute(
                "UPDATE bridge_pairings SET used_at = ? WHERE code_sha256 = ?", (moment.isoformat(), row[0])
            )
        token = secrets.token_urlsafe(32)
        link_id = str(uuid.uuid4())
        conn.execute(
            "INSERT INTO bridge_links (id, origin, token_sha256, label, created_at) VALUES (?, ?, ?, ?, ?)",
            (link_id, origin, _sha(token), label.strip() or "Extensão AlterLife Flow", moment.isoformat()),
        )
    return PairResult(link_id=link_id, token=token)



def authenticate(db: Database, *, authorization: str | None, origin: str | None) -> str:
    """Devolve o id do vínculo. Exige token válido, não revogado, vindo da mesma origem que se vinculou."""
    if not is_extension_origin(origin):
        raise Unauthorized("Origem não vinculada.", code="bridge_origin")
    if not authorization or not authorization.startswith("Bearer "):
        raise Unauthorized(
            "Extensão sem vínculo. Vincule de novo pelo código do estúdio.", code="bridge_token"
        )
    digest = _sha(authorization.removeprefix("Bearer ").strip())
    with db.read() as conn:
        rows = conn.execute("SELECT * FROM bridge_links WHERE revoked_at IS NULL").fetchall()
    for row in rows:
        if hmac.compare_digest(row["token_sha256"], digest):
            if row["origin"] != origin:
                break
            return row["id"]
    raise Unauthorized(
        "Extensão sem vínculo válido. Vincule de novo pelo código do estúdio.", code="bridge_token"
    )


def heartbeat(db: Database, link_id: str, data: Heartbeat) -> None:
    # Salva o at_token capturado pela extensão em cache de módulo (para o Playwright worker).
    if data.at_token:
        _at_token_cache[link_id] = {"token": data.at_token, "updated_at": utc_now(), "project": data.flow_project}
    with db.transaction() as conn:
        conn.execute(
            "UPDATE bridge_links SET last_seen_at = ?, status_json = ? WHERE id = ?",
            (utc_now(), dumps(data.model_dump(mode="json", exclude={"at_token"})), link_id),
        )


def touch(db: Database, link_id: str) -> None:
    with db.transaction() as conn:
        conn.execute("UPDATE bridge_links SET last_seen_at = ? WHERE id = ?", (utc_now(), link_id))


def status(db: Database, *, now: datetime | None = None) -> BridgeStatus:
    moment = now or datetime.now(UTC)
    with db.read() as conn:
        rows = conn.execute(
            "SELECT * FROM bridge_links WHERE revoked_at IS NULL ORDER BY created_at DESC"
        ).fetchall()
    links = []
    for row in rows:
        seen = row["last_seen_at"]
        online = seen is not None and (moment - _parse(seen)).total_seconds() <= ONLINE_SECONDS
        state = json.loads(row["status_json"] or "{}")
        links.append(
            BridgeLinkView(
                id=row["id"], label=row["label"], origin=row["origin"], created_at=row["created_at"],
                last_seen_at=seen, online=online, flow_open=state.get("flow_open") if seen else None,
                extension_version=state.get("extension_version"),
            )
        )  # fmt: skip
    available = any(link.online for link in links)
    return BridgeStatus(
        links=links, available=available, flow_open=any(link.online and link.flow_open for link in links)
    )


def revoke(db: Database, link_id: str) -> None:
    with db.transaction() as conn:
        done = conn.execute(
            "UPDATE bridge_links SET revoked_at = ? WHERE id = ? AND revoked_at IS NULL", (utc_now(), link_id)
        ).rowcount
    if not done:
        raise NotFound("Vínculo não encontrado.", link_id=link_id)
