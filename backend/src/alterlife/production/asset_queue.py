"""Fila de imagens no Flow a partir dos pacotes de imagens — MODO DIRETO (Agente desligado). Ver domain/asset_queue.

Garantias:
- Item desatualizado (“não gere por este item”), pacote substituído ou imagem de apoio que sumiu/mudou: o item fica
  bloqueado antes do envio, com o motivo. O texto enviado é o texto do item, como está.
- Vídeo (F2-24): o quadro anexado (A; em Frames, também o B) precisa estar aprovado AGORA — ao criar a fila, ao
  iniciar ou retomar, ao pegar o item e na autorização do envio. Rejeitado, substituído, de volta à revisão ou outro
  aprovado depois: recusa ``start_frame_not_approved`` (no item, ``blocked_code``); nada é enviado.
- Antes de iniciar, a extensão lê a caixa da grade SEM enviar (modo, modelo, formato, quantidade e o custo indicado pelo
  Flow); a fila só inicia depois dessa leitura e com tudo conferindo. Antes de cada item, lê de novo: diferente do
  esperado (ou Agente ligado) → a fila pausa e nada é enviado.
- Antes de ``sending`` nada foi gasto; a extensão só clica em “Iniciar geração” com o ``sending`` aceito, que exige a
  linha de base da grade. Depois disso nada é reenviado sozinho: se a extensão reinicia, ela só procura (``verify``).
- Pertencimento: só os blocos NOVOS da grade (fora da linha de base); cada um é aberto no editor e o histórico precisa
  trazer o texto COMPLETO (espaços normalizados, sem aceitar prefixo) e os anexos na quantidade e ordem pedidas.
  “Novo” é pelo RECURSO (``media_identity``): ``/video/<uuid>`` e ``/image/<uuid>`` do mesmo id são o mesmo bloco. Um
  bloco que outra tentativa (anterior, no mesmo projeto do Flow) já importou — mesmo recurso, editor ou arquivo — também
  não é resultado novo (F2-09).
- Download: o arquivo exibido no editor (o mesmo /image/<uuid> conferido), tipo e dimensões conferidos; SHA-256,
  projeto, editor e arquivo ficam registrados. Arquivo com o mesmo SHA-256 de outro resultado da fila não entra como
  resultado novo. Recusa, cota, falha ou alerta: pausa, sem reenviar.
- Importação equivocada (resultado que repete um anterior): “procurar o resultado” (``search_result``) só procura o
  envio já aceito, sem nova tentativa nem envio; o candidato antigo fica no histórico e fora da procura.
- Vez global do Flow (F2-29): uma fila ativa por vez, entre TODOS os projetos (a extensão é uma só, numa aba só).
  Iniciar com outra fila ativa (em andamento, na vez, ou com envio sem resultado confirmado) — ou sem a leitura de agora
  — põe a fila em “aguardando a vez”, na ordem de chegada, com quem pediu. Quando a ativa termina (concluída, parada,
  pausada por falha ou pela pessoa), a próxima recebe a vez: a extensão lê a caixa SEM enviar e só essa leitura, feita
  na vez, decide: confere → começa com a confirmação de gasto dada ao pedir; projeto do Flow trocado (conta ou projeto)
  → pausa com o motivo, ou, com ``allow_copy``, segue no projeto aberto (as imagens que faltam lá sobem de novo);
  caixa diferente → pausa com o motivo. Sair da espera (``leave``) não envia nada.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import uuid
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

from ..config import Settings
from ..domain.asset_queue import (
    ASSET_ATTEMPT_LABELS,
    ASSET_FINAL,
    ASSET_IN_FLIGHT,
    ASSET_PRE_SEND,
    ASSET_RUN_LABELS,
    ASSET_TURN_STATES,
    AssetAttemptView,
    AssetBridgeReference,
    AssetBridgeTask,
    AssetDelivered,
    AssetEvent,
    AssetEventAnswer,
    AssetItemAction,
    AssetMediaSeen,
    AssetNextAction,
    AssetProbe,
    AssetRecheck,
    AssetRecheckDecision,
    AssetResultsDecision,
    AssetResultsReport,
    AssetResultView,
    AssetRunAction,
    AssetRunCreate,
    AssetRunItemView,
    AssetRunView,
    AssetTurnOutcome,
    AssetTurnView,
    FlowDashboard,
    FlowDashboardEntry,
    FlowSettings,
    FlowTurnEntry,
    FlowTurnOverview,
    KnownMedia,
)
from ..domain.errors import InvalidOperation, NotFound, RevisionConflict
from ..domain.flow_capabilities import video_model
from ..domain.flow_media import FlowMediaView
from ..library.asset_prompts import import_asset_result
from ..library.images import inspect_image
from ..request_agent import current_agent
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history
from ..storage.media import MediaStore
from . import bridge
from .flow import MAX_RESULT_BYTES, import_result
from .flow_media import mark_found, media_group, record_media, record_search
from .queue import _consumer, _parse, _stale
from .queue_sources import (
    FRAME_LOCK_CODE,
    SOURCE_LABELS,
    Source,
    SourceItem,
    export_code,
    frame_lock,
    load_source,
    lock_code,
    manifest_text,
    ref_bytes,
    ref_problem,
)

ACTOR = "extensão AlterLife Flow (fila de pacotes)"
MAX_RESULTS = 8
PROBE_EVERY = timedelta(seconds=20)
PROBE_MAX_AGE = timedelta(minutes=2)  # leitura mais velha que isso não serve para iniciar
# Tentativas que terminaram sem gasto possível: o item pode tentar de novo sem contar envio.
RETRY_FREE = ("error", "abandoned", "not_accepted")
HAND = "enviado à mão"  # etapa da tentativa “não aceito” que a pessoa enviou à mão


def normalized(text: str | None) -> str:
    """Espaços normalizados: o histórico do Flow junta linhas num parágrafo corrido. Nada mais é ignorado."""
    return " ".join(str(text or "").split())


# ------------------------------------------------------------------ pacote e itens


def _expected(run: sqlite3.Row) -> FlowSettings:
    return FlowSettings(**json.loads(run["expected_settings_json"]))


def _source_of_run(db: Database, store: MediaStore, run: sqlite3.Row) -> Source:
    return load_source(
        db, store, run["project_id"], run["source"], run["export_id"], _expected(run).video_mode
    )


def _problems(conn: sqlite3.Connection, store: MediaStore, project_id: str, source: Source,
              item: SourceItem | None) -> str | None:  # fmt: skip
    """Por que o item não pode ir agora (ou None). Confere de novo logo antes de cada envio. Vídeo: primeiro, a trava
    do quadro anexado (aprovado AGORA, F2-24), com o motivo próprio."""
    if item is None:
        return "O item não existe mais no pacote."
    if source.kind == "scene_video" and (lock := frame_lock(conn, item)):
        return lock
    if item.problem:
        return item.problem
    return ref_problem(conn, store, project_id, item)


def _frame_locks(db: Database, source: Source, codes: list[str]) -> list[str]:
    """Itens de vídeo cujo quadro anexado não está aprovado agora (com o motivo)."""
    if source.kind != "scene_video":
        return []
    with db.read() as conn:
        return [f"{c}: {lock}" for c in codes if (lock := frame_lock(conn, source.items.get(c)))]


def _refuse_frames(locks: list[str]) -> None:
    if locks:
        raise InvalidOperation(
            "Quadro anexado não aprovado agora — nada foi enviado. " + " ".join(locks),
            code=FRAME_LOCK_CODE, items=locks,
        )  # fmt: skip


def settings_differences(
    expected: FlowSettings, seen: dict | None, agent_on: bool | None = None, cost: int | None = None
) -> list[str]:
    """O que difere entre o esperado e o lido na caixa da grade (lista vazia = confere). Função pura.

    Vídeo: também o formato (Frames/Elementos), a resolução (720p), a duração e o CUSTO lido no rótulo do Flow, que
    precisa ser o da tabela. Imagem: o custo só é conferido quando foi lido (é zero em todos os modelos)."""
    if agent_on:
        return ["o Agente está ligado (a fila usa o modo direto: desligue o Agente na caixa)"]
    if not seen:
        return ["não consegui ler as configurações da caixa"]
    out: list[str] = []
    if expected.count != 1:
        out.append("envios do Flow são sempre x1; recrie a fila antiga com uma imagem por vez")
    if (seen.get("mode") or "Imagem") != expected.mode:
        out.append(f"modo {seen.get('mode')} (esperado {expected.mode})")
    if seen.get("aspect") != expected.aspect:
        out.append(f"formato {seen.get('aspect') or '?'} (esperado {expected.aspect})")
    if seen.get("count") != expected.count:
        out.append(f"quantidade x{seen.get('count') or '?'} (esperado x{expected.count})")
    if _model_key(seen.get("model")) != _model_key(expected.model):
        out.append(f"modelo {seen.get('model') or '?'} (esperado {expected.model})")
    if expected.mode == "Vídeo":
        if seen.get("video_mode") != expected.video_mode:
            out.append(f"vídeo em {seen.get('video_mode') or '?'} (esperado {expected.video_mode})")
        if seen.get("resolution") != expected.resolution:
            out.append(f"resolução {seen.get('resolution') or '?'} (esperado {expected.resolution})")
        if seen.get("duration_s") != expected.duration_s:
            out.append(f"duração {seen.get('duration_s') or '?'} s (esperado {expected.duration_s} s)")
        if cost != expected.cost_credits:
            out.append(
                f"custo {'?' if cost is None else cost} crédito(s) (pela tabela: {expected.cost_credits})"
            )
    elif cost is not None and expected.cost_credits is not None and cost != expected.cost_credits:
        out.append(f"custo {cost} crédito(s) (imagem é grátis: esperado {expected.cost_credits})")
    return out


def _model_key(model: str | None) -> str:
    """Nome do modelo sem espaços nem pontuação (o menu do Flow pode escrever “Veo 3.1 - Fast”)."""
    return "".join(ch for ch in normalized(model).casefold() if ch.isalnum())


def cost_difference(shown: int | None, current: int | None) -> str | None:
    """Custo indicado agora × o mostrado quando a pessoa iniciou (None = confere). Função pura."""
    if shown is None:
        return None
    if current is None:
        return f"não consegui ler o custo agora (ao iniciar, o Flow indicava {shown} crédito(s))"
    if current != shown:
        return f"o Flow indica {current} crédito(s) por envio; ao iniciar indicava {shown}"
    return None


def _shown_cost(run: sqlite3.Row) -> int | None:
    seen = json.loads(run["flow_seen_json"]) if run["flow_seen_json"] else {}
    return seen.get("cost_credits")


# ------------------------------------------------------------------ visão


def _run_row(conn: sqlite3.Connection, run_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM asset_runs WHERE id = ?", (run_id,)).fetchone()
    if row is None:
        raise NotFound("Fila de pacote não encontrada.", run_id=run_id)
    return row


def _export_code(conn: sqlite3.Connection, run: sqlite3.Row) -> str:
    return export_code(conn, run["source"], run["export_id"])


def _manifest_item(conn: sqlite3.Connection, run: sqlite3.Row, code: str) -> dict:
    return manifest_text(conn, run["source"], run["export_id"], code)


def _item_info(conn: sqlite3.Connection, run: sqlite3.Row, code: str, last_refs: list[dict] | None) -> dict:
    """O que a visão mostra do item, pela origem: ficha da Biblioteca ou cena (quadro/vídeo)."""
    info = _manifest_item(conn, run, code)
    if run["source"] == "asset":
        return {"label": info.get("label", code), "entity_name": info.get("entity_name", ""),
                "variant_name": info.get("variant_name"), "entity_id": info.get("entity_id"),
                "variant_id": info.get("variant_id"), "references": len(info.get("support", []))}  # fmt: skip
    frame = conn.execute("SELECT frame FROM flow_exports WHERE id = ?", (run["export_id"],)).fetchone()
    frame = frame["frame"] if frame else None
    what = ("Quadro inicial da cena" if frame == "inicio" else "Quadro final da cena") if frame else (
        "Vídeo da cena" if run["source"] == "scene_video" else "Imagem da cena")  # fmt: skip
    position = info.get("block_position")
    refs = len(last_refs) if last_refs is not None else len(info.get("reference_versions", []))
    return {"label": f"{what} {position:02d} — {info.get('block_title', '')}" if position else code,
            "entity_name": info.get("block_title", ""), "variant_name": None, "entity_id": None, "variant_id": None,
            "block_id": info.get("block_id"), "block_position": position, "references": refs}  # fmt: skip


def _attempt_view(conn: sqlite3.Connection, row: sqlite3.Row) -> AssetAttemptView:
    options = conn.execute(
        "SELECT * FROM asset_attempt_options WHERE attempt_id = ? ORDER BY ordinal", (row["id"],)
    ).fetchall()
    results = [
        AssetResultView(file_name=o["file_name"], result_id=o["result_id"], edit_id=o["edit_id"], file_id=o["file_id"],
                        sha256=o["sha256"],
                        width=o["width"], height=o["height"], mime=o["mime"], history_check=o["history_check"],
                        contract=json.loads(o["contract_json"])["text"] if o["contract_json"] else None)
        for o in options
    ]  # fmt: skip
    delivered = [o["delivered_at"] for o in options if o["delivered_at"]]
    timings = {
        "clique": row["submitted_at"], "aceitacao": row["accepted_at"], "primeiro_resultado": row["first_result_at"],
        "fim": row["results_done_at"], "download": max(delivered) if delivered else None,
    }  # fmt: skip
    return AssetAttemptView(
        id=row["id"], number=row["number"], state=row["state"], state_label=ASSET_ATTEMPT_LABELS[row["state"]],
        may_have_spent=bool(row["may_have_spent"]), message=row["message"], stage=row["stage"],
        settings_seen=json.loads(row["settings_seen_json"]) if row["settings_seen_json"] else None,
        conta_flow=json.loads(row["settings_seen_json"] or "{}").get("conta_flow"),
        attached=json.loads(row["attached_json"]) if row["attached_json"] else [],
        results=results, timings=timings, updated_at=row["updated_at"],
    )  # fmt: skip


# ------------------------------------------------------------------ identidade dos resultados (F2-09)

# Endereço reconhecido de uma mídia do Flow. O MESMO recurso aparece como /image/<uuid> (miniatura, pôster do vídeo) ou
# /video/<uuid>; o id é o UUID inteiro (nunca um prefixo). Outro host, id incompleto ou outro formato: não reconhecido.
_FLOW_MEDIA = re.compile(
    r"^https://flow-content\.google/(?:image|video)/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$",
    re.IGNORECASE,
)


def media_identity(key: str | None) -> str | None:
    """Identidade estável de um bloco da grade, para comparar (nunca para abrir ou baixar: o endereço real fica como
    veio). Endereço reconhecido → ``flow-content.google:<uuid>``; o resto (outro host, id incompleto, ``sem-imagem:``,
    marca de falhas) → o próprio texto, sem query. Função pura; vale para linhas de base gravadas antes (legadas)."""
    if not key:
        return None
    text = str(key).split("?", 1)[0].split("#", 1)[0]
    match = _FLOW_MEDIA.match(text)
    return f"flow-content.google:{match[1].lower()}" if match else text


@dataclass
class KnownResults:
    """Resultados já importados por tentativas ANTERIORES no mesmo projeto do Flow (e, na procura sem reenvio, os
    candidatos antigos desta tentativa), por recurso, editor, arquivo e SHA-256 → de onde vieram (para o diagnóstico)."""

    identities: dict[str, str] = field(default_factory=dict)
    edit_ids: dict[str, str] = field(default_factory=dict)
    file_ids: dict[str, str] = field(default_factory=dict)
    shas: dict[str, str] = field(default_factory=dict)

    def add(self, option: sqlite3.Row | dict, origin: str) -> None:
        for table, value in ((self.identities, media_identity(option["option_key"])), (self.edit_ids, option["edit_id"]),
                             (self.file_ids, option["file_id"]), (self.shas, option["sha256"])):  # fmt: skip
            if value:
                table.setdefault(value, origin)

    def why(self, key: str, edit_id: str | None, file_id: str | None) -> str | None:
        """Por que este bloco não é resultado novo (ou None). O SHA-256 não entra aqui (só no arquivo baixado)."""
        if (found := self.identities.get(media_identity(key) or "")) is not None:
            return f"mesmo recurso {found}"
        if edit_id and (found := self.edit_ids.get(edit_id)) is not None:
            return f"mesmo editor {found}"
        if file_id and (found := self.file_ids.get(file_id)) is not None:
            return f"mesmo arquivo {found}"
        return None


def _result_search(item: sqlite3.Row, attempt_id: str) -> dict | None:
    """A procura sem reenvio desta tentativa (``recovery_json.result_search``), se houver."""
    search = json.loads(item["recovery_json"] or "{}").get("result_search")
    return search if search and search.get("attempt_id") == attempt_id else None


def _excluded_keys(item: sqlite3.Row, attempt_id: str) -> set[str]:
    search = _result_search(item, attempt_id)
    return {e["option_key"] for e in search["excluded"]} if search else set()


def _known_results(conn: sqlite3.Connection, attempt: sqlite3.Row) -> KnownResults:
    """O que já foi importado ANTES desta tentativa no mesmo projeto do Flow, mais os candidatos antigos que a procura
    sem reenvio desta tentativa descartou. Outro projeto do Flow não conta (o mesmo arquivo pode valer lá)."""
    known = KnownResults()
    if attempt["flow_project"]:
        for row in conn.execute(
            "SELECT o.*, a.number FROM asset_attempt_options o JOIN asset_attempts a ON a.id = o.attempt_id "
            "WHERE a.flow_project = ? AND a.id <> ? AND a.created_at < ? ORDER BY a.created_at",
            (attempt["flow_project"], attempt["id"], attempt["created_at"]),
        ):
            known.add(
                row,
                f"já importado pela tentativa {row['attempt_id'][:8]} (resultado {str(row['result_id'])[:8]})",
            )
    item = conn.execute("SELECT * FROM asset_run_items WHERE id = ?", (attempt["run_item_id"],)).fetchone()
    search = _result_search(item, attempt["id"])
    for old in search["excluded"] if search else []:
        known.add(old, f"já importado por engano nesta tentativa (resultado {str(old['result_id'])[:8]})")
    return known


def _wrong_import(conn: sqlite3.Connection, attempt: sqlite3.Row | None) -> list[dict]:
    """Importação equivocada: a tentativa concluiu (pode ter gastado) e TODOS os resultados que ela importou repetem um
    resultado anterior do mesmo projeto do Flow (recurso, editor ou arquivo) ou um bloco da própria linha de base. Só
    então a procura sem reenvio vale; uma tentativa com resultado novo nunca é reaberta. Devolve os candidatos antigos."""
    if attempt is None or attempt["state"] != "done" or not attempt["may_have_spent"]:
        return []
    item = conn.execute("SELECT * FROM asset_run_items WHERE id = ?", (attempt["run_item_id"],)).fetchone()
    excluded = _excluded_keys(item, attempt["id"])
    options = [o for o in conn.execute("SELECT * FROM asset_attempt_options WHERE attempt_id = ? ORDER BY ordinal",
                                       (attempt["id"],)) if o["option_key"] not in excluded and not _diagnosed(o)]  # fmt: skip
    if not options:
        return []
    known = _known_results(conn, attempt)
    base = {media_identity(k) for k in json.loads(attempt["baseline_json"] or "[]")}
    found = []
    for o in options:
        reason = ("mesmo recurso de um bloco da linha de base" if media_identity(o["option_key"]) in base
                  else known.why(o["option_key"], o["edit_id"], o["file_id"]))  # fmt: skip
        if reason is None:
            return []
        found.append({"option_key": o["option_key"], "edit_id": o["edit_id"], "file_id": o["file_id"],
                      "sha256": o["sha256"], "result_id": o["result_id"], "reason": reason})  # fmt: skip
    return found


def _set_search(conn: sqlite3.Connection, item: sqlite3.Row, attempt_id: str, **changes) -> None:
    recovery = json.loads(item["recovery_json"] or "{}")
    search = recovery.get("result_search")
    if search and search.get("attempt_id") == attempt_id:
        search.update(changes)
        conn.execute(
            "UPDATE asset_run_items SET recovery_json = ? WHERE id = ?", (dumps(recovery), item["id"])
        )


# FQ1: candidato NOVO (recurso, editor e arquivo diferentes; histórico confere) cujo download trouxe os bytes de um
# resultado anterior. O que se descarta é aquele DOWNLOAD (os bytes repetidos), não o candidato: ele ganha UM download a
# mais (o primeiro pode ter apontado para o arquivo errado) e só se nenhum outro candidato novo conferir. Na segunda
# repetição fica fora desta tentativa (diagnóstico e histórico preservados, gasto possível mantido) e a procura segue
# sem reenviar. Falha comum de download ou de importação NÃO é diagnóstico: o candidato continua pendente, como antes.
REPEATED_DOWNLOAD_MAX = 2
REPEATED_MARK = "arquivo repetido"


def _repeated(item: sqlite3.Row, attempt_id: str) -> dict[str, dict]:
    """Downloads repetidos desta tentativa: chave da opção → {count, sha256, repeats, at}."""
    return (json.loads(item["recovery_json"] or "{}").get("repeated_downloads") or {}).get(attempt_id) or {}


def _diagnosed(option: sqlite3.Row) -> bool:
    """A opção está com o último download recusado por repetir bytes (fora das pendentes até um novo download)."""
    return str(option["history_check"] or "").startswith(REPEATED_MARK)


def _exhausted_keys(item: sqlite3.Row, attempt_id: str) -> set[str]:
    """Candidatos que já repetiram bytes antigos no limite: ficam fora desta tentativa (e da linha de base enviada)."""
    return {k for k, v in _repeated(item, attempt_id).items() if v.get("count", 0) >= REPEATED_DOWNLOAD_MAX}


def _actions(item: sqlite3.Row, last: AssetAttemptView | None, used: int, max_attempts: int,
             wrong_import: bool = False) -> list[str]:  # fmt: skip
    recovery = json.loads(item["recovery_json"] or "{}")
    if item["state"] == "blocked" and recovery.get("not_located"):
        # Não localizada nesta busca: procurar de novo, autorizar uma cópia, escolher à mão ou pular (cancelar).
        return ["search_again", "allow_copy", "manual_pick", "skip"]
    if item["state"] in ("skipped", "blocked"):
        return []
    actions: list[str] = []
    if last is not None and (last.state == "uncertain" or last.state in ASSET_IN_FLIGHT
                             or last.state == "error" and last.may_have_spent):  # fmt: skip
        actions.append("verify")
    if item["state"] == "finished" and last is not None and last.state in ("failed", "uncertain", "error", "done",
                                                                          "not_accepted") \
            and used < max_attempts:  # fmt: skip
        actions.append("retry")
    # A pessoa confirma que nada foi enviado (a caixa não esvaziou, nenhum bloco novo) — nunca para o que foi enviado
    # à mão.
    if (
        last is not None
        and last.state in ("sending", "generating", "uncertain")
        and not last.timings.get("aceitacao")
        and not last.timings.get("primeiro_resultado")
        and not last.results
        and last.stage != HAND
    ):
        actions.append("not_sent")
    # A pessoa enviou à mão depois do “não aceito”: procurar o resultado, sem novo envio.
    if last is not None and last.state == "not_accepted":
        actions.append("sent_by_hand")
    # Importação equivocada (tudo o que veio repete um resultado anterior): procurar o resultado deste envio, sem
    # reenviar. Só nesse caso; uma tentativa concluída com resultado novo não é reaberta.
    if wrong_import and item["state"] == "finished" and last is not None and last.state == "done":
        actions.append("search_result")
    if last is None or last.state not in ASSET_IN_FLIGHT:
        actions.append("skip")
    return actions


def _run_view(conn: sqlite3.Connection, run: sqlite3.Row) -> AssetRunView:
    code = _export_code(conn, run)
    items: list[AssetRunItemView] = []
    for item in conn.execute(
        "SELECT * FROM asset_run_items WHERE run_id = ? ORDER BY position", (run["id"],)
    ):
        rows = conn.execute(
            "SELECT * FROM asset_attempts WHERE run_item_id = ? ORDER BY number", (item["id"],)
        ).fetchall()
        attempts = [_attempt_view(conn, a) for a in rows]
        last = attempts[-1] if attempts else None
        used = sum(1 for a in attempts if a.may_have_spent)  # só conta o envio que pode ter gastado
        last_refs = json.loads(rows[-1]["references_json"]) if rows else None
        info = _item_info(conn, run, item["item_code"], last_refs)
        recovery = json.loads(item["recovery_json"]) if item["recovery_json"] else None
        status = {"skipped": "pulado", "blocked": "bloqueado", "retry": "nova tentativa pedida"}.get(
            item["state"]
        )
        if item["state"] == "blocked" and recovery and recovery.get("not_located"):
            status = "não localizada nesta busca (nada enviado)"
        if status is None:
            status = (
                "na fila (nada enviado)" if last is None or last.state == "abandoned" else last.state_label
            )
        items.append(AssetRunItemView(
            id=item["id"], item_code=item["item_code"], file_prefix=f"AL-{code}-{item['item_code']}",
            conta_flow=(recovery or {}).get("conta_flow"),
            label=info["label"], entity_name=info["entity_name"], variant_name=info["variant_name"],
            entity_id=info["entity_id"], variant_id=info["variant_id"], block_id=info.get("block_id"),
            block_position=info.get("block_position"), references=info["references"], state=item["state"],
            status_label=status, blocked_reason=item["blocked_reason"], blocked_code=lock_code(item["blocked_reason"]),
            attempts=attempts,
            actions=_actions(item, last, used, run["max_attempts"], bool(rows) and bool(_wrong_import(conn, rows[-1]))),
            recovery=recovery,
        ))  # fmt: skip
    return AssetRunView(
        id=run["id"], project_id=run["project_id"], export_id=run["export_id"], export_code=code,
        source=run["source"], source_label=SOURCE_LABELS[run["source"]], status=run["status"], status_label=_human_wait(run) or ASSET_RUN_LABELS[run["status"]], pause_reason=_human_wait(run) or run["pause_reason"],
        max_attempts=run["max_attempts"], expected=FlowSettings(**json.loads(run["expected_settings_json"])),
        flow_seen=json.loads(run["flow_seen_json"]) if run["flow_seen_json"] else None,
        flow_seen_at=run["flow_seen_at"], flow_project=run["flow_project"], revision=run["revision"], items=items,
        conta_flow=_turn(run).get("conta_flow"), human_wait=_human_wait(run),
        created_at=run["created_at"], updated_at=run["updated_at"], turn=_turn_view(conn, run),
    )  # fmt: skip


def get_run(db: Database, run_id: str) -> AssetRunView:
    with db.read() as conn:
        return _run_view(conn, _run_row(conn, run_id))


def current_run(db: Database, project_id: str) -> AssetRunView | None:
    with db.read() as conn:
        row = conn.execute(
            "SELECT * FROM asset_runs WHERE project_id = ? ORDER BY created_at DESC, rowid DESC LIMIT 1",
            (project_id,),
        ).fetchone()
        return _run_view(conn, row) if row else None


def list_runs(db: Database, project_id: str, limit: int = 20) -> list[AssetRunView]:
    """As filas de pacote do projeto, da mais nova para a mais antiga (para o histórico da página da fila)."""
    with db.read() as conn:
        rows = conn.execute(
            "SELECT * FROM asset_runs WHERE project_id = ? ORDER BY created_at DESC, rowid DESC LIMIT ?",
            (project_id, limit),
        ).fetchall()
        return [_run_view(conn, row) for row in rows]


# ------------------------------------------------------------------ vez global do Flow (F2-29)


def _turn(run: sqlite3.Row) -> dict:
    return json.loads(run["turn_json"]) if run["turn_json"] else {}


def _human_wait(run: sqlite3.Row) -> str | None:
    return _turn(run).get("human_wait") if run["status"] in ("running", "turn") else None


def _waiting_runs(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """As filas aguardando a vez, na ordem de chegada (de todos os projetos)."""
    return conn.execute(
        "SELECT * FROM asset_runs WHERE status = 'queued' ORDER BY turn_requested_at, rowid"
    ).fetchall()


def _in_flight_run(conn: sqlite3.Connection) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT r.* FROM asset_attempts a JOIN asset_run_items i ON i.id = a.run_item_id JOIN asset_runs r "
        "ON r.id = i.run_id WHERE a.state IN ('sending', 'sent', 'generating', 'retrieving', 'importing') "
        "ORDER BY a.created_at LIMIT 1"
    ).fetchone()


def _holder(conn: sqlite3.Connection) -> sqlite3.Row | None:
    """A fila que tem a vez agora: na vez ou em andamento; senão, a de um envio ainda sem resultado confirmado (a
    extensão procura esse resultado antes de qualquer outra coisa, então a vez não passa)."""
    row = conn.execute(
        "SELECT * FROM asset_runs WHERE status IN ('turn', 'running') ORDER BY updated_at LIMIT 1"
    ).fetchone()
    return row if row is not None else _in_flight_run(conn)


def _turn_view(conn: sqlite3.Connection, run: sqlite3.Row) -> AssetTurnView | None:
    turn = _turn(run)
    if not turn.get("requested_at"):
        return None
    position = total = None
    if run["status"] == "queued":
        queue = [r["id"] for r in _waiting_runs(conn)]
        position, total = queue.index(run["id"]) + 1, len(queue)
    outcome = turn.get("outcome")
    return AssetTurnView(
        waiting=run["status"] == "queued", position=position, waiting_total=total,
        requested_at=turn["requested_at"], requested_by=turn["requested_by"], requested_kind=turn["requested_kind"],
        allow_copy=bool(turn.get("allow_copy")), flow_project=turn.get("flow_project"),
        granted_at=turn.get("granted_at"), outcome=AssetTurnOutcome(**outcome) if outcome else None,
    )  # fmt: skip


def _turn_request(actor: str, actor_kind: str, flow_project: str, allow_copy: bool, now: str) -> dict:
    """Quem pede a vez: o agente do pedido (cabeçalho X-Alterlife-Agente, ou a instância de agente) ou a pessoa."""
    agent = current_agent()
    kind = "agent" if actor_kind == "agent" or agent else "human"
    return {
        "requested_at": now, "requested_by": agent or actor, "requested_kind": kind, "actor": actor, "agent": agent,
        "confirm_spend_at": now, "flow_project": flow_project, "allow_copy": allow_copy,
    }  # fmt: skip


def _who(turn: dict) -> str:
    return f"{turn['requested_by']} ({'agente' if turn['requested_kind'] == 'agent' else 'pessoa'})"


def _end_turn(conn: sqlite3.Connection, run: sqlite3.Row, status: str, reason: str, code: str, now: str) -> None:
    """A fila sai da espera ou da vez sem começar (nada enviado); o desfecho fica no pedido."""
    turn = _turn(run)
    turn["outcome"] = {"code": code, "message": reason, "at": now}
    conn.execute(
        "UPDATE asset_runs SET status = ?, pause_reason = ?, turn_json = ?, revision = revision + 1, updated_at = ? "
        "WHERE id = ?",
        (status, reason, dumps(turn), now, run["id"]),
    )


def _grant_turn(conn: sqlite3.Connection, now: str) -> None:
    """Ninguém com a vez e alguém esperando: a primeira da fila recebe a vez (ainda nada é enviado)."""
    if _holder(conn) is not None:
        return
    waiting = _waiting_runs(conn)
    if not waiting:
        return
    run = waiting[0]
    turn = _turn(run)
    turn["granted_at"] = now
    conn.execute(
        "UPDATE asset_runs SET status = 'turn', pause_reason = NULL, turn_json = ?, revision = revision + 1, "
        "updated_at = ? WHERE id = ?",
        (dumps(turn), now, run["id"]),
    )
    record_history(
        conn, run["project_id"], "asset_run_turn",
        f"Chegou a vez da fila do pacote {_export_code(conn, run)} (pedida por {_who(turn)} em "
        f"{turn['requested_at']}). A extensão lê a caixa do Flow agora, sem enviar; só essa leitura decide o início.",
        ACTOR, subject_type="asset_run", subject_id=run["id"], now=now,
    )  # fmt: skip


def _begin(conn: sqlite3.Connection, run: sqlite3.Row, flow_project: str, seen: dict, now: str) -> str:
    """A fila começa (pode gastar) no projeto do Flow dado. Item que parou sem gasto possível (erro antes do envio,
    descartado, não aceito pelo Flow) volta à fila: iniciar de novo é tentar de novo, sem precisar de outra fila."""
    turn = _turn(_run_row(conn, run["id"]))
    turn["conta_flow"] = seen.get("conta_flow")
    conn.execute("UPDATE asset_runs SET flow_project = ?, turn_json = ? WHERE id = ?",
                 (flow_project, dumps(turn), run["id"]))
    requeued = []
    for it in conn.execute(
        "SELECT * FROM asset_run_items WHERE run_id = ? AND state = 'finished' ORDER BY position", (run["id"],)
    ).fetchall():
        last = conn.execute(
            "SELECT state, may_have_spent FROM asset_attempts WHERE run_item_id = ? ORDER BY number DESC LIMIT 1",
            (it["id"],),
        ).fetchone()
        if last is not None and not last["may_have_spent"] and last["state"] in RETRY_FREE:
            conn.execute("UPDATE asset_run_items SET state = 'retry' WHERE id = ?", (it["id"],))
            requeued.append(it["item_code"])
    _set_run(conn, run, "running", None, now)
    cost = seen.get("cost_text") or "custo não indicado pelo Flow"
    text = (f"Fila do pacote iniciada: a extensão pode enviar ao projeto do Flow {flow_project} "
            f"(gasta créditos; o Flow indicava: {cost}).")  # fmt: skip
    if requeued:
        text += f" De volta à fila (pararam antes do envio, nada gasto): {', '.join(requeued)}."
    return text


def _decide_turn(conn: sqlite3.Connection, run_id: str, now: str) -> None:
    """A leitura sem envio feita NA VEZ decide: começa, segue no projeto aberto (``allow_copy``) ou pausa com o
    motivo. Leitura sem configurações ou sem projeto do Flow aberto não decide (a extensão lê de novo)."""
    run = _run_row(conn, run_id)
    if _human_wait(run):
        return
    seen = json.loads(run["flow_seen_json"]) if run["flow_seen_json"] else {}
    open_project = seen.get("flow_project")
    if not seen.get("settings") or not open_project:
        return
    turn = _turn(run)
    chosen = run["flow_project"] or turn.get("flow_project")
    code = _export_code(conn, run)
    chosen_account = turn.get("conta_flow")
    open_account = seen.get("conta_flow")
    account_changed = bool(chosen_account and open_account and chosen_account["indice"] != open_account["indice"])
    followed = open_project != chosen or account_changed
    if followed and not turn.get("allow_copy"):
        reason = (f"Na vez, a extensão estava no projeto do Flow {open_project}, conta "
                  f"{(open_account or {}).get('indice', '?')}, não no escolhido ao iniciar ({chosen}, conta "
                  f"{(chosen_account or {}).get('indice', '?')}): a conta ou o projeto do Flow mudou. Nada foi enviado. "
                  f"Abra o projeto {chosen} na conta escolhida e inicie de novo, ou inicie com “seguir no projeto aberto” "
                  "(as imagens que faltarem lá sobem de novo).")
        _end_turn(conn, run, "paused", reason, "flow_project_changed", now)
        record_history(conn, run["project_id"], "asset_run_turn_refused", f"Fila do pacote {code}: {reason}", ACTOR,
                       subject_type="asset_run", subject_id=run_id, now=now)  # fmt: skip
        return
    differences = settings_differences(_expected(run), seen.get("settings"), seen.get("agent_on"),
                                       seen.get("cost_credits"))  # fmt: skip
    if differences:
        reason = ("Na vez, a caixa do Flow não conferiu com a fila: " + "; ".join(differences)
                  + ". Nada foi enviado. Ajuste no Flow e inicie de novo.")  # fmt: skip
        _end_turn(conn, run, "paused", reason, "flow_settings_differ", now)
        record_history(conn, run["project_id"], "asset_run_turn_refused", f"Fila do pacote {code}: {reason}", ACTOR,
                       subject_type="asset_run", subject_id=run_id, now=now)  # fmt: skip
        return
    text = _begin(conn, run, open_project, seen, now)
    if followed:
        outcome = ("followed_open_project", f"Começou na vez no projeto do Flow aberto {open_project} (escolhido: "
                   f"{chosen}), com “seguir no projeto aberto”: as imagens que faltarem lá sobem de novo.")  # fmt: skip
    else:
        outcome = ("started", "Começou na vez, com a leitura feita na vez.")
    turn["outcome"] = {"code": outcome[0], "message": outcome[1], "at": now}
    turn["conta_flow"] = seen.get("conta_flow")
    conn.execute("UPDATE asset_runs SET turn_json = ? WHERE id = ?", (dumps(turn), run_id))
    record_history(
        conn, run["project_id"], "asset_run_start",
        f"{outcome[1]} {text} Confirmação de gasto dada por {_who(turn)} ao pedir a vez ({turn['requested_at']}).",
        turn.get("actor") or ACTOR, subject_type="asset_run", subject_id=run_id, now=now,
    )  # fmt: skip


def _turn_entry(conn: sqlite3.Connection, run: sqlite3.Row, position: int | None) -> FlowTurnEntry:
    turn = _turn(run)
    name = conn.execute("SELECT name FROM projects WHERE id = ?", (run["project_id"],)).fetchone()
    in_flight = conn.execute(
        "SELECT 1 FROM asset_attempts a JOIN asset_run_items i ON i.id = a.run_item_id WHERE i.run_id = ? AND "
        "a.state IN ('sending', 'sent', 'generating', 'retrieving', 'importing') LIMIT 1",
        (run["id"],),
    ).fetchone()
    return FlowTurnEntry(
        run_id=run["id"], project_id=run["project_id"], project_name=name["name"] if name else run["project_id"],
        export_code=_export_code(conn, run), source=run["source"], source_label=SOURCE_LABELS[run["source"]],
        status=run["status"], status_label=_human_wait(run) or ASSET_RUN_LABELS[run["status"]], revision=run["revision"],
        position=position, requested_at=turn.get("requested_at"), requested_by=turn.get("requested_by"),
        requested_kind=turn.get("requested_kind"), granted_at=turn.get("granted_at"),
        flow_project=run["flow_project"] or turn.get("flow_project"), allow_copy=bool(turn.get("allow_copy")),
        in_flight=in_flight is not None,
    )  # fmt: skip


def turn_overview(db: Database) -> FlowTurnOverview:
    """A vez global do Flow: a fila ativa agora e as que aguardam, com a posição, o projeto e quem pediu."""
    with db.read() as conn:
        holder = _holder(conn)
        note = None
        if holder is not None and holder["status"] == "turn":
            note = "Na vez: a extensão lê a caixa do Flow (sem enviar) para decidir o início."
        elif holder is not None and holder["status"] != "running":
            note = "Envio sem resultado confirmado: a extensão procura esse resultado antes de passar a vez."
        return FlowTurnOverview(
            active=_turn_entry(conn, holder, None) if holder is not None else None, active_note=note,
            waiting=[_turn_entry(conn, r, n) for n, r in enumerate(_waiting_runs(conn), start=1)],
        )  # fmt: skip


def flow_dashboard(db: Database) -> FlowDashboard:
    """Painel global somente leitura: inclui prontas/pausadas, fora da vez global."""
    with db.read() as conn:
        positions = {run["id"]: n for n, run in enumerate(_waiting_runs(conn), start=1)}
        runs = conn.execute(
            "SELECT * FROM asset_runs WHERE status IN ('ready', 'queued', 'turn', 'running', 'paused') "
            "ORDER BY CASE status WHEN 'running' THEN 0 WHEN 'turn' THEN 1 WHEN 'queued' THEN 2 "
            "WHEN 'paused' THEN 3 ELSE 4 END, turn_requested_at, created_at, id"
        ).fetchall()
        queues = [
            FlowDashboardEntry(**_turn_entry(conn, run, positions.get(run["id"])).model_dump(),
                               pause_reason=_human_wait(run) or run["pause_reason"])
            for run in runs
        ]
        accounts = conn.execute(
            "WITH observations(account) AS ("
            "SELECT json_extract(status_json, '$.conta_flow') FROM bridge_links UNION ALL "
            "SELECT json_extract(turn_json, '$.conta_flow') FROM asset_runs UNION ALL "
            "SELECT json_extract(settings_seen_json, '$.conta_flow') FROM asset_attempts UNION ALL "
            "SELECT json_extract(recovery_json, '$.conta_flow') FROM asset_run_items"
            ") SELECT DISTINCT json_extract(account, '$.indice') AS indice, "
            "json_extract(account, '$.email_mascarado') AS email_mascarado FROM observations "
            "WHERE json_extract(account, '$.indice') IS NOT NULL ORDER BY indice, email_mascarado"
        ).fetchall()
        return FlowDashboard(queues=queues, accounts=[dict(row) for row in accounts])


# ------------------------------------------------------------------ ações da pessoa


def create_run(
    db: Database, store: MediaStore, project_id: str, data: AssetRunCreate, actor: str
) -> AssetRunView:
    """Confere cada item e cria a fila — pronta, sem enviar nada. Outros projetos podem ter fila aberta (a vez global
    serializa o envio); no mesmo projeto, uma fila aberta por vez."""
    with db.read() as conn:
        busy = conn.execute(
            "SELECT 1 FROM asset_runs WHERE project_id = ? AND status IN ('ready', 'queued', 'turn', 'running', "
            "'paused') UNION ALL SELECT 1 FROM flow_runs WHERE status IN ('ready', 'running', 'paused') LIMIT 1",
            (project_id,),
        ).fetchone()
    if busy:
        raise InvalidOperation(
            "Este projeto já tem uma fila aberta (ou há uma fila de cenas antiga aberta). Termine ou pare a fila atual "
            "antes de criar outra. Filas de outros projetos não impedem: elas esperam a vez.",
            code="run_active",
        )
    expected = data.expected
    if data.source == "scene_video":
        # O modo é DO PACOTE (o texto de Elementos tem abertura própria): a fila não troca o modo.
        with db.read() as conn:
            row = conn.execute(
                "SELECT video_mode FROM flow_exports WHERE id = ? AND project_id = ?",
                (data.export_id, project_id),
            ).fetchone()
        package_mode = row["video_mode"] if row else None
        if package_mode and expected.video_mode and expected.video_mode != package_mode:
            raise InvalidOperation(
                f"O pacote é de vídeo em {package_mode}; a fila não troca o modo. Monte um pacote novo em "
                f"{expected.video_mode} se quiser.",
                code="video_mode_mismatch",
            )
        if row is not None and not package_mode and not expected.video_mode:
            raise InvalidOperation(
                "Pacote sem modo registrado (anterior a 04/10/2026): monte um pacote novo.",
                code="video_mode_unknown",
            )
        expected = expected.model_copy(update={"video_mode": package_mode or expected.video_mode})
    export = load_source(db, store, project_id, data.source, data.export_id, expected.video_mode)
    by_code = export.items
    codes = list(dict.fromkeys(c.upper() for c in data.item_codes))
    _refuse_frames(_frame_locks(db, export, codes))  # F2-24: código próprio, antes dos outros motivos
    blocked: list[str] = []
    with db.read() as conn:
        for code in codes:
            problem = _problems(conn, store, project_id, export, by_code.get(code))
            if problem:
                blocked.append(f"{code}: {problem}")
    if blocked:
        raise InvalidOperation(
            "Há itens que não podem ir para o Flow: " + " ".join(blocked), code="items_blocked"
        )
    if data.source == "scene_video" and expected.video_mode == "Elementos":
        # D8: o total (quadro inicial + escolhidas) pelo modelo EFETIVO da fila; nada é retirado sozinho.
        cap = video_model(expected.model)
        over = [
            f"{c}: {len(by_code[c].refs)} imagens (quadro inicial + {len(by_code[c].refs) - 1})"
            for c in codes
            if cap and by_code.get(c) and len(by_code[c].refs) > cap.confirmed_references
        ]
        if over:
            raise InvalidOperation(
                f"Imagens demais para {cap.flow_label} ({cap.confirmed_references} confirmadas): "
                + "; ".join(over)
                + ". Escolha quais conservar na tela da cena. Nada foi retirado.",
                code="reference_choice_required",
            )
    run_id = str(uuid.uuid4())
    now = utc_now()
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO asset_runs (id, project_id, export_id, status, max_attempts, expected_settings_json, actor, "
            "created_at, updated_at, source) VALUES (?, ?, ?, 'ready', ?, ?, ?, ?, ?, ?)",
            (
                run_id,
                project_id,
                export.export_id,
                data.max_attempts,
                dumps(expected.model_dump()),
                actor,
                now,
                now,
                data.source,
            ),
        )
        for position, code in enumerate(sorted(codes), start=1):
            conn.execute(
                "INSERT INTO asset_run_items (id, run_id, item_code, position, state) VALUES (?, ?, ?, ?, 'waiting')",
                (str(uuid.uuid4()), run_id, code, position),
            )
        e = expected
        video = (f", {e.video_mode}, {e.resolution}, {e.duration_s} s, custo pela tabela {e.cost_credits} crédito(s) "
                 "por envio") if e.mode == "Vídeo" else ""  # fmt: skip
        record_history(
            conn, project_id, "asset_run_created",
            f"Fila do pacote {export.code} ({SOURCE_LABELS[data.source]}) criada ({len(codes)} item(ns); esperado na "
            f"caixa do Flow: {e.mode}, {e.model}, {e.aspect}, x{e.count}{video}). Nada foi enviado; a extensão lê a "
            "caixa (modelo e custo) e a fila só anda quando você iniciar.",
            actor, subject_type="asset_run", subject_id=run_id, now=now,
        )  # fmt: skip
        return _run_view(conn, _run_row(conn, run_id))


def _set_run(conn: sqlite3.Connection, run: sqlite3.Row, status: str, reason: str | None, now: str) -> None:
    conn.execute(
        "UPDATE asset_runs SET status = ?, pause_reason = ?, revision = revision + 1, updated_at = ? WHERE id = ?",
        (status, reason, now, run["id"]),
    )


def _pause(conn: sqlite3.Connection, run_id: str, reason: str, now: str) -> None:
    run = _run_row(conn, run_id)
    if run["status"] == "running":
        _set_run(conn, run, "paused", reason, now)


def _abandon_pre_send(conn: sqlite3.Connection, run_id: str, message: str, now: str) -> None:
    conn.execute(
        "UPDATE asset_attempts SET state = 'abandoned', message = ?, updated_at = ? WHERE state IN "
        "('claimed', 'checking', 'attaching', 'ready_to_send') AND run_item_id IN "
        "(SELECT id FROM asset_run_items WHERE run_id = ?)",
        (message, now, run_id),
    )


def _sendable(conn: sqlite3.Connection, run_id: str) -> list[str]:
    """Itens que ainda podem ir ao Flow ao iniciar: esperando, nova tentativa pedida e os que voltam à fila (pararam
    antes do envio, nada gasto)."""
    codes = []
    for it in conn.execute("SELECT * FROM asset_run_items WHERE run_id = ? ORDER BY position", (run_id,)).fetchall():
        if it["state"] in ("waiting", "retry"):
            codes.append(it["item_code"])
        elif it["state"] == "finished":
            last = conn.execute(
                "SELECT state, may_have_spent FROM asset_attempts WHERE run_item_id = ? ORDER BY number DESC LIMIT 1",
                (it["id"],),
            ).fetchone()
            if last is not None and not last["may_have_spent"] and last["state"] in RETRY_FREE:
                codes.append(it["item_code"])
    return codes


def run_action(
    db: Database, store: MediaStore, run_id: str, data: AssetRunAction, actor: str, actor_kind: str = "human"
) -> AssetRunView:
    if data.action == "start":
        # F2-24: iniciar (ou retomar a fila pausada) não segue com quadro anexado que deixou de estar aprovado.
        with db.read() as conn:
            run = _run_row(conn, run_id)
            codes = _sendable(conn, run_id) if run["source"] == "scene_video" else []
        if codes:
            _refuse_frames(_frame_locks(db, _source_of_run(db, store, run), codes))
    now = utc_now()
    with db.transaction() as conn:
        run = _run_row(conn, run_id)
        if run["revision"] != data.expected_revision:
            raise RevisionConflict(
                "A fila mudou desde que você a viu. Confira de novo.", current_revision=run["revision"]
            )
        status = run["status"]
        if data.action == "start":
            if status not in ("ready", "paused"):
                raise InvalidOperation(
                    f"A fila está {ASSET_RUN_LABELS[status]}; não dá para iniciar.", code="run_state"
                )
            if not data.confirm_spend:
                raise InvalidOperation(
                    "Confirme que a fila pode gastar créditos do Flow antes de iniciar.", code="confirm_spend"
                )
            if not (data.flow_project or "").strip():
                raise InvalidOperation(
                    "Escolha o projeto do Flow antes de iniciar.", code="flow_project_required"
                )
            chosen = data.flow_project.strip()
            request = _turn_request(actor, actor_kind, chosen, data.allow_copy, now)
            chosen_account = _turn(run).get("conta_flow")
            if chosen_account is None:
                link = conn.execute("SELECT status_json FROM bridge_links WHERE revoked_at IS NULL "
                                    "ORDER BY last_seen_at DESC LIMIT 1").fetchone()
                chosen_account = json.loads(link["status_json"] or "{}").get("conta_flow") if link else None
            request["conta_flow"] = chosen_account
            holder = _holder(conn)
            other = holder if holder is not None and holder["id"] != run_id else None
            ahead = _waiting_runs(conn)
            seen = json.loads(run["flow_seen_json"]) if run["flow_seen_json"] else None
            seen_at = _parse(run["flow_seen_at"])
            fresh = bool(seen) and seen_at is not None and _parse(now) - seen_at <= PROBE_MAX_AGE
            if other is not None or ahead or not fresh:
                # Vez global: espera na ordem de chegada; a leitura que vale é a feita na vez (a de agora não serve).
                conn.execute(
                    "UPDATE asset_runs SET status = 'queued', pause_reason = NULL, flow_project = ?, "
                    "turn_requested_at = ?, turn_json = ?, revision = revision + 1, updated_at = ? WHERE id = ?",
                    (chosen, now, dumps(request), now, run_id),
                )
                if other is not None:
                    why = (f"a fila do pacote {_export_code(conn, other)} (projeto "
                           f"{_turn_entry(conn, other, None).project_name}) está ativa")  # fmt: skip
                elif ahead:
                    why = f"{len(ahead)} fila(s) chegaram antes"
                else:
                    why = "a extensão ainda não leu a caixa do Flow para esta fila agora há pouco"
                text = (f"Fila do pacote aguardando a vez (posição {len(ahead) + 1}; pedida por {_who(request)}): "
                        f"{why}. Nada foi enviado. Na vez, a extensão lê a caixa sem enviar e só essa leitura decide "
                        "o início, com a confirmação de gasto dada agora.")  # fmt: skip
                record_history(conn, run["project_id"], "asset_run_queued", text, actor, subject_type="asset_run",
                               subject_id=run_id, now=now)  # fmt: skip
                return _run_view(conn, _run_row(conn, run_id))
            open_project = seen.get("flow_project")
            followed = bool(open_project) and open_project != chosen
            if followed and not data.allow_copy:
                raise InvalidOperation(
                    f"A leitura veio do projeto do Flow {open_project}, não do escolhido. Abra o projeto "
                    "escolhido e espere a nova leitura (ou inicie com “seguir no projeto aberto”).",
                    code="flow_project_differs",
                )
            differences = settings_differences(
                FlowSettings(**json.loads(run["expected_settings_json"])),
                seen.get("settings"),
                seen.get("agent_on"),
                seen.get("cost_credits"),
            )
            if differences:
                raise InvalidOperation(
                    "A caixa do Flow não confere com a fila: "
                    + "; ".join(differences)
                    + ". Ajuste no Flow e espere a "
                    "nova leitura.",
                    code="flow_settings_differ",
                )
            target = open_project if followed else chosen
            request["granted_at"] = now
            request["outcome"] = (
                {"code": "followed_open_project", "at": now,
                 "message": f"Começou na hora no projeto do Flow aberto {target} (escolhido: {chosen}), com “seguir no "
                            "projeto aberto”: as imagens que faltarem lá sobem de novo."}
                if followed else
                {"code": "started", "at": now,
                 "message": "Começou na hora: nenhuma outra fila ativa e a leitura de agora conferiu."}
            )  # fmt: skip
            conn.execute(
                "UPDATE asset_runs SET turn_requested_at = ?, turn_json = ? WHERE id = ?",
                (now, dumps(request), run_id),
            )
            text = _begin(conn, run, target, seen, now)
        elif data.action == "pause":
            if status != "running":
                raise InvalidOperation(f"A fila está {ASSET_RUN_LABELS[status]}.", code="run_state")
            _set_run(conn, run, "paused", "Pausada por você. O que já foi enviado ainda é recuperado.", now)
            text = "Fila do pacote pausada."
        elif data.action == "leave":
            if status not in ASSET_TURN_STATES:
                raise InvalidOperation(
                    f"A fila está {ASSET_RUN_LABELS[status]}; só sai da espera quem aguarda a vez.", code="run_state"
                )
            tried = conn.execute(
                "SELECT 1 FROM asset_attempts a JOIN asset_run_items i ON i.id = a.run_item_id WHERE i.run_id = ? "
                "LIMIT 1",
                (run_id,),
            ).fetchone()
            reason = (f"Saiu da espera da vez ({actor}). Nada foi enviado; inicie de novo quando quiser (entra no fim "
                      "da fila).")  # fmt: skip
            _end_turn(conn, run, "paused" if tried else "ready", reason, "left", now)
            text = f"Fila do pacote: {reason}"
        else:
            if status in ("stopped", "done"):
                raise InvalidOperation(f"A fila já está {ASSET_RUN_LABELS[status]}.", code="run_state")
            if status in ASSET_TURN_STATES:
                _end_turn(conn, run, "stopped", "Parada por você.", "stopped", now)
            else:
                _set_run(conn, run, "stopped", "Parada por você.", now)
            _abandon_pre_send(conn, run_id, "Fila parada antes do envio: nada foi gasto.", now)
            text = "Fila do pacote parada. O que já tinha sido enviado ainda pode ser recuperado."
        record_history(conn, run["project_id"], f"asset_run_{data.action}", text, actor, subject_type="asset_run",
                       subject_id=run_id, now=now)  # fmt: skip
        return _run_view(conn, _run_row(conn, run_id))


def item_action(db: Database, run_id: str, item_id: str, data: AssetItemAction, actor: str) -> AssetRunView:
    now = utc_now()
    with db.transaction() as conn:
        run = _run_row(conn, run_id)
        if run["revision"] != data.expected_revision:
            raise RevisionConflict(
                "A fila mudou desde que você a viu. Confira de novo.", current_revision=run["revision"]
            )
        item = conn.execute(
            "SELECT * FROM asset_run_items WHERE id = ? AND run_id = ?", (item_id, run_id)
        ).fetchone()
        if item is None:
            raise NotFound("Item não encontrado nesta fila.", item_id=item_id)
        view = next(i for i in _run_view(conn, run).items if i.id == item_id)
        last = view.attempts[-1] if view.attempts else None
        if data.action == "note":
            # Só anota (na última tentativa e no histórico); não muda estado nem envia.
            note = (data.note or "").strip()
            if not note:
                raise InvalidOperation("Escreva a nota.", code="note_required")
            if last is not None:
                conn.execute(
                    "UPDATE asset_attempts SET message = ?, updated_at = ? WHERE id = ?",
                    (f"{last.message or ''} Nota ({actor}): {note}".strip(), now, last.id),
                )
            conn.execute(
                "UPDATE asset_runs SET revision = revision + 1, updated_at = ? WHERE id = ?", (now, run_id)
            )
            record_history(conn, run["project_id"], "asset_run_item_note", f"Item {item['item_code']}: nota — {note}",
                           actor, subject_type="asset_run", subject_id=run_id, now=now)  # fmt: skip
            return _run_view(conn, _run_row(conn, run_id))
        if data.action not in view.actions:
            raise InvalidOperation(
                "Esta ação não vale para o item agora.", code="item_action", actions=view.actions
            )
        bump = "UPDATE asset_runs SET revision = revision + 1, updated_at = ? WHERE id = ?"
        if data.action == "retry":
            conn.execute("UPDATE asset_run_items SET state = 'retry' WHERE id = ?", (item_id,))
            if run["status"] == "done":
                _set_run(conn, run, "paused", "Nova tentativa pedida. Inicie a fila para enviar.", now)
            else:
                conn.execute(bump, (now, run_id))
            text = (
                f"Item {item['item_code']}: tentar de novo (a tentativa anterior parou antes do envio; nada foi gasto)."
                if last is not None and not last.may_have_spent
                else f"Item {item['item_code']}: nova tentativa pedida (gasta créditos quando a fila andar)."
            )
        elif data.action == "sent_by_hand":
            assert last is not None
            _sent_by_hand(conn, last.id, f"Enviado à mão pelo usuário depois do “não aceito” (registro corrigido por "
                          f"{actor}). A fila procura o resultado pelos critérios de pertencimento, sem novo envio.", now)  # fmt: skip
            conn.execute(bump, (now, run_id))
            text = (f"Item {item['item_code']}: o envio foi feito à mão depois do “não aceito”; a fila procura o "
                    "resultado (sem novo envio).")  # fmt: skip
        elif data.action == "not_sent":
            assert last is not None
            row = conn.execute("SELECT * FROM asset_attempts WHERE id = ?", (last.id,)).fetchone()
            _not_accepted(conn, row, f"confirmado por {actor} (a caixa do Flow não esvaziou e nenhum bloco novo "
                                     "apareceu)", now)  # fmt: skip
            conn.execute(bump, (now, run_id))
            text = f"Item {item['item_code']}: confirmado que o Flow não aceitou o envio (nada enviado, nada gasto)."
        elif data.action in ("search_again", "allow_copy", "manual_pick"):
            recovery = json.loads(item["recovery_json"] or "{}")
            miss = recovery.get("not_located") or {}
            index = data.index if data.index is not None else miss.get("index", 0)
            refs = json.loads(
                conn.execute(
                    "SELECT references_json FROM asset_attempts WHERE run_item_id = ? ORDER BY number DESC LIMIT 1",
                    (item_id,),
                ).fetchone()["references_json"]
            )
            ref = next((r for r in refs if r["index"] == index), None)
            if ref is None:
                raise InvalidOperation(
                    "Imagem inexistente neste item.", code="item_reference_unknown", index=index
                )
            key = str(index)
            name = ref["entity_name"]
            if data.action == "search_again":
                term = (data.term or "").strip()
                if term:
                    recovery.setdefault("terms", {}).setdefault(key, []).append(term)
                text = (f"Item {item['item_code']}: procurar de novo “{name}”"
                        + (f" pelo termo “{term}”" if term else "") + " (nada enviado ainda).")  # fmt: skip
            elif data.action == "allow_copy":
                # Escopo: esta imagem (índice e conteúdo) neste item; vale UMA subida (consumida ao registrar).
                recovery.setdefault("copy_allowed", {})[key] = {
                    "by": actor,
                    "at": now,
                    "sha256": ref["sha256"],
                }
                text = (f"Item {item['item_code']}: cópia nova autorizada por {actor} para “{name}” (vale uma "
                        "subida; a cópia fica ligada à original no estúdio).")  # fmt: skip
            else:
                recovery.setdefault("manual_pick", {})[key] = {"by": actor, "at": now}
                text = (f"Item {item['item_code']}: {actor} vai incluir “{name}” à mão na caixa do Flow; o id do anexo "
                        "é conferido (até 5 min de espera).")  # fmt: skip
            recovery["not_located"] = None
            conn.execute(
                "UPDATE asset_run_items SET state = 'waiting', blocked_reason = NULL, recovery_json = ? WHERE id = ?",
                (dumps(recovery), item_id),
            )
            if run["status"] == "done":
                _set_run(conn, run, "paused", "Imagem a procurar de novo. Inicie a fila para continuar.", now)
            else:
                conn.execute(bump, (now, run_id))
        elif data.action == "verify":
            assert last is not None
            conn.execute(
                "UPDATE asset_attempts SET state = 'sent', link_id = NULL, message = ?, updated_at = ? WHERE id = ?",
                ("Procurando de novo os resultados no Flow (não envia de novo).", now, last.id),
            )
            conn.execute("UPDATE asset_run_items SET state = 'waiting' WHERE id = ?", (item_id,))
            _set_search(conn, item, last.id, status="procurando", at=now, by=actor)
            conn.execute(bump, (now, run_id))
            text = f"Item {item['item_code']}: procurar os resultados de novo no Flow (sem novo envio)."
        elif data.action == "search_result":
            # Importação equivocada: a MESMA tentativa (aceita, com o gasto possível) volta a procurar, como “verify”;
            # os candidatos antigos ficam no histórico e fora da procura. Nada é enviado, nenhuma tentativa é criada.
            assert last is not None
            row = conn.execute("SELECT * FROM asset_attempts WHERE id = ?", (last.id,)).fetchone()
            old = _wrong_import(conn, row)
            recovery = json.loads(item["recovery_json"] or "{}")
            recovery["result_search"] = {"attempt_id": last.id, "status": "procurando", "by": actor, "at": now,
                                         "excluded": old, "found": []}  # fmt: skip
            conn.execute("UPDATE asset_run_items SET state = 'waiting', recovery_json = ? WHERE id = ?",
                         (dumps(recovery), item_id))  # fmt: skip
            listed = "; ".join(f"{str(o['result_id'])[:8]} ({o['reason']})" for o in old)
            conn.execute(
                "UPDATE asset_attempts SET state = 'sent', link_id = NULL, message = ?, updated_at = ? WHERE id = ?",
                (f"Procurando o resultado deste envio no Flow, sem reenviar (nenhuma tentativa nova, nenhum gasto "
                 f"novo). Fora da procura, por repetir um resultado anterior: {listed}.", now, last.id),
            )  # fmt: skip
            conn.execute(bump, (now, run_id))
            text = (f"Item {item['item_code']}: procurar o resultado do envio já aceito, sem reenviar. Candidatos "
                    f"antigos fora da procura (continuam no histórico): {listed}.")  # fmt: skip
        else:
            conn.execute("UPDATE asset_run_items SET state = 'skipped' WHERE id = ?", (item_id,))
            if last is not None and last.state in ASSET_PRE_SEND:
                conn.execute(
                    "UPDATE asset_attempts SET state = 'abandoned', message = ?, updated_at = ? WHERE id = ?",
                    ("Item pulado antes do envio: nada foi gasto.", now, last.id),
                )
            conn.execute(bump, (now, run_id))
            text = f"Item {item['item_code']}: pulado."
        record_history(conn, run["project_id"], f"asset_run_item_{data.action}", text, actor,
                       subject_type="asset_run", subject_id=run_id, now=now)  # fmt: skip
        return _run_view(conn, _run_row(conn, run_id))


# ------------------------------------------------------------------ protocolo da extensão


def _task(conn: sqlite3.Connection, attempt: sqlite3.Row) -> AssetBridgeTask:
    item = conn.execute("SELECT * FROM asset_run_items WHERE id = ?", (attempt["run_item_id"],)).fetchone()
    run = _run_row(conn, item["run_id"])
    code = _export_code(conn, run)
    manifest = _manifest_item(conn, run, item["item_code"])
    refs = json.loads(attempt["references_json"])
    info = _item_info(conn, run, item["item_code"], refs)
    recovery = json.loads(item["recovery_json"] or "{}")
    flow_project = run["flow_project"]

    def known(sha: str) -> list[KnownMedia]:
        if not flow_project:
            return []
        return [
            KnownMedia(file_id=m.file_id, title=m.flow_title, origin=m.origin, preferred=m.preferred)
            for m in media_group(conn, flow_project, sha, _turn(run).get("conta_flow"))
        ]

    def copy_allowed(r: dict) -> bool:
        grant = (recovery.get("copy_allowed") or {}).get(str(r["index"]))
        return bool(grant) and grant.get("sha256") == r["sha256"] and not grant.get("consumed_at")

    return AssetBridgeTask(
        queue_source=run["source"], media="video" if run["source"] == "scene_video" else "image",
        attempt_id=attempt["id"], run_id=run["id"], project_id=run["project_id"], export_code=code,
        item_code=item["item_code"], file_prefix=f"AL-{code}-{item['item_code']}", label=info["label"],
        attempt_number=attempt["number"], text=manifest["text"],
        references=[AssetBridgeReference(
            index=r["index"], entity_name=r["entity_name"], variant_name=r["variant_name"], role_label=r["role_label"],
            sha256=r["sha256"], upload_name=r["upload_name"], slot=r.get("slot"),
            url=f"/api/ponte/pacotes/tentativas/{attempt['id']}/referencias/{r['index']}",
            known_media=known(r["sha256"]), search_terms=(recovery.get("terms") or {}).get(str(r["index"]), []),
            copy_allowed=copy_allowed(r), manual_pick=str(r["index"]) in (recovery.get("manual_pick") or {}),
        ) for r in refs],
        expected=FlowSettings(**json.loads(run["expected_settings_json"])),
        required_flow_project=run["flow_project"], flow_project=attempt["flow_project"],
        conta_flow=json.loads(attempt["settings_seen_json"] or "{}").get("conta_flow") or _turn(run).get("conta_flow"),
        # Procura sem reenvio: os candidatos antigos entram na linha de base enviada à extensão (também a anterior, que
        # compara o texto do endereço); a gravada na tentativa não muda.
        # Também os candidatos cujo download repetiu bytes antigos no limite (FQ1): a extensão não os espera de novo.
        baseline=(json.loads(attempt["baseline_json"]) + sorted(_excluded_keys(item, attempt["id"])
                                                                | _exhausted_keys(item, attempt["id"]))
                  if attempt["baseline_json"] else None),  # fmt: skip
        submitted_at=attempt["submitted_at"],
        accepted=bool(attempt["accepted_at"]) or attempt["state"] == "sent" or attempt["stage"] == HAND,
        uncertain_after_enter=attempt["stage"] == ENTER_UNCERTAIN,
        previous_unsent=_previous_unsent(conn, attempt),
    )  # fmt: skip


def attachment_problems(refs: list[dict], attached: list[dict], accepted: dict[int, set[str]]) -> list[str]:
    """Conferência COMPLETA dos anexos antes do envio (C1): cada imagem do pacote exatamente uma vez, posições únicas
    0..n-1 na ordem do pacote, e cada anexo com o conteúdo, a função (Início/Fim/elemento) e um id do grupo daquela
    imagem no projeto do Flow. Não basta contar nem ver se está em ordem crescente."""
    out: list[str] = []
    want = [r["index"] for r in sorted(refs, key=lambda r: r["index"])]
    got = [a.get("index") for a in attached]
    if not all(isinstance(i, int) and not isinstance(i, bool) for i in got):
        out.append("anexo com índice inválido")
    counts = Counter(i for i in got if isinstance(i, int) and not isinstance(i, bool))
    if repeated := sorted(i for i, n in counts.items() if n > 1):
        out.append("imagem repetida na caixa: " + ", ".join(str(i + 1) for i in repeated))
    if missing := [i for i in want if i not in counts]:
        out.append("imagem ausente da caixa: " + ", ".join(str(i + 1) for i in missing))
    if extra := sorted(i for i in counts if i not in want):
        out.append("anexo que não é deste pedido: " + ", ".join(str(i + 1) for i in extra))
    if len(attached) != len(want):
        out.append(f"quantidade: esperadas {len(want)}, na caixa {len(attached)}")
    positions = [a.get("position") for a in attached]
    valid = all(isinstance(p, int) and not isinstance(p, bool) for p in positions)
    if not valid or sorted(positions) != list(range(len(attached))):
        out.append("posições dos anexos inválidas ou repetidas (esperadas 0 a n-1, uma vez cada)")
    elif [a.get("index") for a in sorted(attached, key=lambda a: a["position"])] != want:
        out.append("ordem dos anexos diferente da do pacote")
    by_index = {r["index"]: r for r in refs}
    for a in attached:
        ref = by_index.get(a.get("index"))
        if ref is None:
            continue
        n = ref["index"] + 1
        if a.get("sha256") != ref["sha256"]:
            out.append(f"anexo {n}: conteúdo diferente do pacote")
        if (a.get("slot") or None) != (ref.get("slot") or None):
            out.append(
                f"anexo {n}: função {a.get('slot') or 'elemento'} (esperada {ref.get('slot') or 'elemento'})"
            )
        file_id = a.get("file_id")
        if not file_id or file_id not in accepted.get(ref["index"], set()):
            out.append(f"anexo {n}: id {file_id or '(vazio)'} não é desta imagem no projeto do Flow")
    return out


def record_flow_media(db: Database, link_id: str, attempt_id: str, seen: AssetMediaSeen) -> FlowMediaView:
    """A extensão confirmou um anexo na caixa (C2). Reuso e escolha manual só CONFIRMAM um id que já é do grupo;
    mídia nova só entra por subida desta tentativa com o grupo vazio (primeira vez) ou por cópia AUTORIZADA para esta
    imagem e ainda não usada (consumida aqui). Nome ou conteúdo declarado não comprovam equivalência."""
    now = utc_now()
    with db.transaction() as conn:
        attempt = _attempt(conn, attempt_id, link_id)
        if attempt["state"] not in ASSET_PRE_SEND:
            raise InvalidOperation("Mídias só são registradas durante o preparo.", code="attempt_state")
        ref = next((r for r in json.loads(attempt["references_json"]) if r["index"] == seen.index), None)
        if ref is None or ref["sha256"] != seen.sha256:
            raise InvalidOperation("Este anexo não é uma imagem desta tentativa.", code="reference_unknown")
        item, run = _item_run(conn, attempt)
        flow_project = run["flow_project"]
        group = media_group(conn, flow_project, seen.sha256, _turn(run).get("conta_flow"))
        if seen.file_id in {
            m.file_id for m in group
        }:  # já conhecida: só confirma (inclui repetir o registro)
            return record_media(conn, project_id=run["project_id"], flow_project=flow_project, file_id=seen.file_id,
                                sha256=seen.sha256, origin="enviada", source="anexo", now=now)  # fmt: skip
        if seen.how in ("reusada", "escolha_manual"):
            raise InvalidOperation(
                f"O id {seen.file_id} não é desta imagem no projeto do Flow: um id desconhecido não vira equivalente "
                "pelo nome nem pelo conteúdo declarado. Nada foi registrado.",
                code="flow_media_unknown_id",
            )
        source = "anexo"
        if group:  # já existe mídia deste conteúdo: outra cópia só com autorização para ESTA imagem
            recovery = json.loads(item["recovery_json"] or "{}")
            grant = (recovery.get("copy_allowed") or {}).get(str(seen.index))
            if not grant or grant.get("sha256") != seen.sha256 or grant.get("consumed_at"):
                raise InvalidOperation(
                    "Esta imagem já está no projeto do Flow e não há autorização (válida e não usada) para subir "
                    "outra cópia. Nada foi registrado.",
                    code="flow_copy_not_authorized",
                )
            grant.update({"consumed_at": now, "attempt_id": attempt_id, "file_id": seen.file_id})
            conn.execute(
                "UPDATE asset_run_items SET recovery_json = ? WHERE id = ?", (dumps(recovery), item["id"])
            )
            source = "copia_autorizada"
        return record_media(conn, project_id=run["project_id"], flow_project=flow_project, file_id=seen.file_id,
                            sha256=seen.sha256, origin="enviada", source=source, now=now, attempt_id=attempt_id,
                            flow_title=seen.title)  # fmt: skip


def _previous_unsent(conn: sqlite3.Connection, attempt: sqlite3.Row) -> dict | None:
    """A tentativa anterior do item, se ficou “não aceito” e ainda não foi conferida na grade."""
    prev = conn.execute(
        "SELECT * FROM asset_attempts WHERE run_item_id = ? AND number < ? ORDER BY number DESC LIMIT 1",
        (attempt["run_item_id"], attempt["number"]),
    ).fetchone()
    if prev is None or prev["state"] != "not_accepted" or prev["recheck_json"] or not prev["baseline_json"]:
        return None
    return {"attempt_id": prev["id"], "number": prev["number"], "baseline": json.loads(prev["baseline_json"])}


def _sent_by_hand(conn: sqlite3.Connection, attempt_id: str, message: str, now: str) -> None:
    """Uma tentativa “não aceito” que foi enviada à mão: volta a “enviado” (pode ter gastado) e a fila só procura."""
    row = conn.execute("SELECT * FROM asset_attempts WHERE id = ?", (attempt_id,)).fetchone()
    conn.execute(
        "UPDATE asset_attempts SET state = 'sent', may_have_spent = 1, stage = ?, link_id = NULL, message = ?, "
        "updated_at = ? WHERE id = ?",
        (HAND, message, now, attempt_id),
    )
    item, run = _item_run(conn, row)
    conn.execute("UPDATE asset_run_items SET state = 'waiting' WHERE id = ?", (item["id"],))
    conn.execute(
        "UPDATE asset_runs SET pause_reason = ?, updated_at = ? WHERE id = ? AND status = 'paused'",
        (f"Procurando o resultado do envio feito à mão (item {item['item_code']}); nada será reenviado.", now,
         run["id"]),
    )  # fmt: skip


def recheck_previous(db: Database, link_id: str, attempt_id: str, data: AssetRecheck) -> AssetRecheckDecision:
    """Antes de enviar de novo: o pedido anterior (“não aceito”) aparece na grade? Então foi enviado à mão."""
    now = utc_now()
    with db.transaction() as conn:
        attempt = _attempt(conn, attempt_id, link_id)
        if attempt["state"] != "claimed":
            raise InvalidOperation("A conferência do pedido anterior vem antes de preparar o envio.",
                                   code="attempt_state")  # fmt: skip
        prev = _previous_unsent(conn, attempt)
        if prev is None:
            return AssetRecheckDecision(decision="send", message="Nada a conferir do pedido anterior.")
        if data.pending:
            return AssetRecheckDecision(
                decision="wait",
                message=f"{data.pending} bloco(s) gerando na grade desde o pedido anterior: espero antes de enviar de novo.",
            )
        item, run = _item_run(conn, attempt)
        text = _manifest_item(conn, run, item["item_code"])["text"]
        prev_row = conn.execute("SELECT * FROM asset_attempts WHERE id = ?", (prev["attempt_id"],)).fetchone()
        refs = len(json.loads(prev_row["references_json"]))
        attached = json.loads(prev_row["attached_json"] or "[]")
        ids = [a.get("file_id") for a in sorted(attached, key=lambda a: a.get("index", 0))]
        ids = ids if ids and all(ids) else None
        found = [r for r in data.results if _check_result(r, text, refs, ids) == "confere"]
        if found:
            _sent_by_hand(conn, prev["attempt_id"], "Enviado à mão depois do “não aceito”: achado na grade antes de "
                          "enviar de novo (texto completo e anexos conferem). A fila procura o resultado, sem novo "
                          "envio.", now)  # fmt: skip
            conn.execute("DELETE FROM asset_attempts WHERE id = ?", (attempt_id,))
            record_history(conn, run["project_id"], "asset_run_sent_by_hand",
                           f"Item {item['item_code']}: o pedido anterior (“não aceito”) apareceu na grade — foi "
                           "enviado à mão. Nada foi reenviado; a fila importa o resultado.", ACTOR,
                           subject_type="asset_run", subject_id=run["id"], now=now)  # fmt: skip
            return AssetRecheckDecision(
                decision="found",
                message="O pedido anterior apareceu na grade (enviado à mão): nada será reenviado; procurando o resultado.",
            )
        conn.execute(
            "UPDATE asset_attempts SET recheck_json = ? WHERE id = ?",
            (
                dumps({"at": now, "new_tiles": data.new_tiles, "checked": len(data.results)}),
                prev["attempt_id"],
            ),
        )
        return AssetRecheckDecision(
            decision="send",
            message=f"Pedido anterior conferido na grade ({data.new_tiles} bloco(s) novo(s), nenhum dele): pode enviar.",
        )


def _block(
    conn: sqlite3.Connection, item: sqlite3.Row, attempt_id: str | None, reason: str, now: str
) -> None:
    conn.execute(
        "UPDATE asset_run_items SET state = 'blocked', blocked_reason = ? WHERE id = ?", (reason, item["id"])
    )
    if attempt_id:
        conn.execute(
            "UPDATE asset_attempts SET state = 'abandoned', message = ?, updated_at = ? WHERE id = ?",
            (f"Não enviado: {reason}", now, attempt_id),
        )
    run = _run_row(conn, item["run_id"])
    record_history(conn, run["project_id"], "asset_run_item_blocked",
                   f"Item {item['item_code']} bloqueado antes do envio: {reason}", ACTOR,
                   subject_type="asset_run", subject_id=run["id"], details={"code": lock_code(reason)}, now=now)  # fmt: skip


def _probe_due(run: sqlite3.Row, now: str) -> bool:
    seen = _parse(run["flow_seen_at"])
    current = _parse(now)
    return seen is None or current is None or current - seen > PROBE_EVERY


def next_action(db: Database, store: MediaStore, link_id: str) -> AssetNextAction:
    """A próxima coisa que a extensão deve fazer nesta fila. Nunca devolve um reenvio do que pode ter sido enviado.

    Ordem: envio sem resultado confirmado (procurar) → a fila que tem a vez global (na vez: só ler a caixa; em
    andamento: enviar) → sem ninguém na vez nem esperando, a leitura sem envio da fila pronta/pausada mais antiga."""
    now = utc_now()
    with db.transaction() as conn:
        refusal = bridge.role_refusal(conn, link_id, "flow")
        if refusal is not None:
            return AssetNextAction(action="wait", reason=refusal)
        if conn.execute(
            "SELECT 1 FROM influencer_swaps WHERE engine='flow_omni' AND state='sent' AND flow_link_id IS NOT NULL"
        ).fetchone():
            return AssetNextAction(action="wait", reason="Trocar a pessoa tem a vez do Flow; sem envio concorrente.")
        _grant_turn(conn, now)
    with db.read() as conn:
        run_row = conn.execute(
            "SELECT * FROM asset_runs WHERE status IN ('turn', 'running') ORDER BY updated_at LIMIT 1"
        ).fetchone()
        if run_row is None and conn.execute("SELECT 1 FROM asset_runs WHERE status = 'queued'").fetchone() is None:
            run_row = conn.execute(
                "SELECT * FROM asset_runs WHERE status IN ('ready', 'paused') ORDER BY created_at LIMIT 1"
            ).fetchone()
        flying_any = conn.execute(
            "SELECT 1 FROM asset_attempts WHERE state IN ('sending', 'sent', 'generating', 'retrieving', 'importing') "
            "LIMIT 1"
        ).fetchone()
    if run_row is None and flying_any is None:
        return AssetNextAction(action="wait", reason="Nenhuma fila de pacote aberta no estúdio.")
    export = _source_of_run(db, store, run_row) if run_row is not None else None
    with db.transaction() as conn:
        kind, seen_project = _consumer(conn, link_id)
        if kind != "extension":
            return AssetNextAction(action="wait", reason="A fila de pacotes só anda pela extensão.")
        flying = conn.execute(
            "SELECT * FROM asset_attempts WHERE state IN ('sending', 'sent', 'generating', 'retrieving', 'importing') "
            "ORDER BY created_at LIMIT 1"
        ).fetchone()
        if flying is not None:
            if flying["link_id"] not in (None, link_id):
                return AssetNextAction(action="wait", reason="Há um envio em andamento com outra extensão.")
            if flying["flow_project"] and flying["flow_project"] != seen_project:
                return AssetNextAction(
                    action="wait",
                    reason=f"Abra o projeto do Flow {flying['flow_project']} para procurar o envio.",
                )
            conn.execute("UPDATE asset_attempts SET link_id = ? WHERE id = ?", (link_id, flying["id"]))
            row = conn.execute("SELECT * FROM asset_attempts WHERE id = ?", (flying["id"],)).fetchone()
            return AssetNextAction(
                action="verify", reason="Há um envio sem resultado confirmado: procure antes de outro envio.",
                task=_task(conn, row),
            )  # fmt: skip
        if run_row is None:
            return AssetNextAction(action="wait", reason="Nenhuma fila de pacote aberta no estúdio.")
        run = _run_row(conn, run_row["id"])
        if _human_wait(run):
            return AssetNextAction(action="wait", reason=_human_wait(run))
        expected = FlowSettings(**json.loads(run["expected_settings_json"]))
        pending = conn.execute(
            "SELECT a.* FROM asset_attempts a JOIN asset_run_items i ON i.id = a.run_item_id WHERE i.run_id = ? AND "
            "a.state IN ('claimed', 'checking', 'attaching', 'ready_to_send')",
            (run["id"],),
        ).fetchone()
        if run["status"] != "running":
            if pending is not None:
                _abandon_pre_send(conn, run["id"], "A fila não está em andamento; nada foi enviado.", now)
            if run["status"] == "turn":
                # Na vez: só a leitura feita AGORA decide (a de antes da espera não vale).
                granted, seen_at = _parse(_turn(run).get("granted_at")), _parse(run["flow_seen_at"])
                if not seen_project:
                    return AssetNextAction(
                        action="wait",
                        reason=f"Na vez: abra o projeto do Flow {run['flow_project']} para a leitura (sem enviar).",
                    )
                if seen_at is None or (granted is not None and seen_at < granted) or _probe_due(run, now):
                    return AssetNextAction(action="probe", probe_run_id=run["id"], expected=expected,
                                           reason="Na vez: ler a caixa do Flow (sem enviar); a leitura decide o "
                                           "início.")  # fmt: skip
                return AssetNextAction(action="wait", reason="Na vez: esperando a leitura da caixa do Flow.")
            if seen_project and _probe_due(run, now):
                # Só ler a caixa (configurações e custo), sem enviar: a pessoa vê antes de iniciar.
                return AssetNextAction(action="probe", probe_run_id=run["id"], expected=expected,
                                       reason="Ler a caixa do Flow (sem enviar).")  # fmt: skip
            return AssetNextAction(action="wait", reason=f"Fila do pacote {ASSET_RUN_LABELS[run['status']]}.")
        if seen_project != run["flow_project"]:
            return AssetNextAction(
                action="wait",
                reason=f"Abra o projeto do Flow {run['flow_project']} (escolhido ao iniciar a fila). Nada foi enviado.",
            )
        by_code = export.items
        blocked_now: list[str] = []
        if pending is not None:
            if pending["link_id"] != link_id and not _stale(pending["updated_at"], now):
                return AssetNextAction(action="wait", reason="Outra extensão está preparando um envio.")
            item = conn.execute(
                "SELECT * FROM asset_run_items WHERE id = ?", (pending["run_item_id"],)
            ).fetchone()
            reason = _problems(conn, store, run["project_id"], export, by_code.get(item["item_code"]))
            if reason:
                _block(conn, item, pending["id"], reason, now)
                return AssetNextAction(action="wait", reason=f"Item {item['item_code']} bloqueado: {reason}")
            conn.execute(
                "UPDATE asset_attempts SET state = 'claimed', link_id = ?, attached_json = NULL, settings_seen_json = "
                "NULL, updated_at = ? WHERE id = ?",
                (link_id, now, pending["id"]),
            )
            row = conn.execute("SELECT * FROM asset_attempts WHERE id = ?", (pending["id"],)).fetchone()
            return AssetNextAction(action="send", task=_task(conn, row))
        for item in conn.execute(
            "SELECT * FROM asset_run_items WHERE run_id = ? AND state IN ('waiting', 'retry') ORDER BY position",
            (run["id"],),
        ).fetchall():
            used = conn.execute(
                "SELECT COUNT(*) FROM asset_attempts WHERE run_item_id = ? AND may_have_spent = 1",
                (item["id"],),
            ).fetchone()[0]
            if used >= run["max_attempts"]:
                conn.execute("UPDATE asset_run_items SET state = 'finished' WHERE id = ?", (item["id"],))
                continue
            export_item = by_code.get(item["item_code"])
            reason = _problems(conn, store, run["project_id"], export, export_item)
            if reason:
                _block(conn, item, None, reason, now)
                blocked_now.append(f"Item {item['item_code']} bloqueado: {reason}")
                continue
            number = conn.execute(
                "SELECT COALESCE(MAX(number), 0) + 1 FROM asset_attempts WHERE run_item_id = ?", (item["id"],)
            ).fetchone()[0]
            attempt_id = str(uuid.uuid4())
            conn.execute(
                "INSERT INTO asset_attempts (id, run_item_id, number, state, link_id, text_sha256, references_json, "
                "created_at, updated_at) VALUES (?, ?, ?, 'claimed', ?, ?, ?, ?, ?)",
                (attempt_id, item["id"], number, link_id, hashlib.sha256(export_item.text.encode("utf-8")).hexdigest(),
                 dumps([r.as_dict() for r in export_item.refs]), now, now),
            )  # fmt: skip
            conn.execute("UPDATE asset_run_items SET state = 'waiting' WHERE id = ?", (item["id"],))
            row = conn.execute("SELECT * FROM asset_attempts WHERE id = ?", (attempt_id,)).fetchone()
            return AssetNextAction(action="send", task=_task(conn, row))
        left = conn.execute(
            "SELECT COUNT(*) FROM asset_run_items WHERE run_id = ? AND state IN ('waiting', 'retry')",
            (run["id"],),
        ).fetchone()[0]
        if not left:
            _set_run(conn, run, "done", None, now)
            record_history(conn, run["project_id"], "asset_run_done",
                           "Fila do pacote concluída. Revise as tentativas na tela da cena.", ACTOR,
                           subject_type="asset_run", subject_id=run["id"], now=now)  # fmt: skip
        return AssetNextAction(action="wait", reason=" ".join(blocked_now) or "Nada mais para enviar.")


def record_probe(db: Database, link_id: str, run_id: str, probe: AssetProbe) -> AssetRunView:
    """A extensão leu a caixa da grade, sem enviar: configurações e custo indicado ficam visíveis antes de iniciar. Na
    vez global (``turn``), esta leitura decide o início (``_decide_turn``)."""
    now = utc_now()
    with db.transaction() as conn:
        run = _run_row(conn, run_id)
        _, seen_project = _consumer(conn, link_id)
        seen = {
            "settings": probe.settings_seen, "agent_on": probe.agent_on, "cost_credits": probe.cost_credits,
            "cost_text": probe.cost_text, "flow_project": seen_project, "message": probe.message,
            "conta_flow": probe.conta_flow.model_dump() if probe.conta_flow else None,
        }  # fmt: skip
        conn.execute(
            "UPDATE asset_runs SET flow_seen_json = ?, flow_seen_at = ?, updated_at = ? WHERE id = ?",
            (dumps(seen), now, now, run_id),
        )
        if run["status"] in ("ready", "paused") and probe.conta_flow:
            turn = _turn(run)
            turn["conta_flow"] = probe.conta_flow.model_dump()
            conn.execute("UPDATE asset_runs SET turn_json = ? WHERE id = ?", (dumps(turn), run_id))
        if run["status"] == "turn":
            _decide_turn(conn, run_id, now)
        return _run_view(conn, _run_row(conn, run["id"]))


def _attempt(conn: sqlite3.Connection, attempt_id: str, link_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM asset_attempts WHERE id = ?", (attempt_id,)).fetchone()
    if row is None:
        raise NotFound("Tentativa não encontrada.", attempt_id=attempt_id)
    if row["link_id"] != link_id:
        raise InvalidOperation("Esta tentativa está com outra extensão vinculada.", code="attempt_other_link")
    return row


def _item_run(conn: sqlite3.Connection, attempt: sqlite3.Row) -> tuple[sqlite3.Row, sqlite3.Row]:
    item = conn.execute("SELECT * FROM asset_run_items WHERE id = ?", (attempt["run_item_id"],)).fetchone()
    return item, _run_row(conn, item["run_id"])


def reference_file(
    db: Database, store: MediaStore, link_id: str, attempt_id: str, index: int
) -> tuple[bytes, str]:
    """Bytes de uma imagem de apoio DESTA tentativa (só antes do envio), conferindo o hash do pacote."""
    with db.read() as conn:
        attempt = _attempt(conn, attempt_id, link_id)
        if attempt["state"] not in ASSET_PRE_SEND:
            raise InvalidOperation(
                "As imagens de apoio só são entregues antes do envio.", code="attempt_state"
            )
        ref = next((r for r in json.loads(attempt["references_json"]) if r["index"] == index), None)
        if ref is None:
            raise NotFound("Imagem de apoio não encontrada nesta tentativa.", index=index)
        _, run = _item_run(conn, attempt)
        data = ref_bytes(conn, store, run["project_id"], ref)
    if data is None or hashlib.sha256(data).hexdigest() != ref["sha256"]:
        raise InvalidOperation(
            f"A imagem de apoio de “{ref['entity_name']}” sumiu ou mudou.", code="reference_changed"
        )
    return data, inspect_image(data).mime_type


# Etapa da tentativa: o Enter foi tentado e os anexos mudaram sem sinal de aceite (o clique de fallback não foi feito).
ENTER_UNCERTAIN = "enter_incerto"

ALLOWED_FROM: dict[str, set[str]] = {
    "checking": {"claimed", "checking"},
    "attaching": {"checking", "attaching"},
    "ready_to_send": {"attaching"},
    "sending": {"ready_to_send"},
    "sent": {"sending"},
    "generating": {"sending", "sent"},
    "failed": {"sending", "sent", "generating"},
    "uncertain": {"sending", "sent", "generating", "retrieving"},
    "error": set(ASSET_PRE_SEND) | set(ASSET_IN_FLIGHT),
    # Só antes de o Flow aceitar (a caixa não esvaziou) e sem bloco novo: ver record_event.
    "not_accepted": {"sending", "sent", "generating"},
    # Uma imagem conhecida não foi localizada no seletor: antes do envio, nada gasto.
    "not_located": {"attaching"},
    # O Enter foi tentado e os anexos mudaram sem sinal de aceite (o clique não foi feito): continua “enviando”, com o
    # efeito incerto registrado — a procura segue sem reenviar e ninguém conclui “nada enviado” pela caixa.
    "enter_uncertain": {"sending"},
}


def _finish(conn: sqlite3.Connection, attempt: sqlite3.Row, state: str, message: str | None, now: str, *,
            stage: str | None = None, pause: str | None = None) -> None:  # fmt: skip
    conn.execute(
        "UPDATE asset_attempts SET state = ?, message = ?, stage = COALESCE(?, stage), updated_at = ? WHERE id = ?",
        (state, message, stage, now, attempt["id"]),
    )
    item, run = _item_run(conn, attempt)
    conn.execute(
        "UPDATE asset_run_items SET state = 'finished' WHERE id = ? AND state <> 'skipped'", (item["id"],)
    )
    if pause:
        _pause(conn, run["id"], pause, now)


def record_event(
    db: Database, store: MediaStore, link_id: str, attempt_id: str, event: AssetEvent
) -> AssetEventAnswer:
    now = utc_now()
    export: Source | None = None
    # A conferência lê os pacotes (fora da transação de escrita): no preparo e de novo na autorização final do envio
    # (R2: o quadro fixado pode ter deixado de ser o aprovado, ou o roteiro mudado, enquanto a grade era esperada).
    if event.state in ("ready_to_send", "sending"):
        with db.read() as conn:
            _, run = _item_run(conn, _attempt(conn, attempt_id, link_id))
        export = _source_of_run(db, store, run)
    with db.transaction() as conn:
        attempt = _attempt(conn, attempt_id, link_id)
        state = attempt["state"]
        item, run = _item_run(conn, attempt)
        _record_account(conn, attempt, item, event.conta_flow)
        label = ASSET_ATTEMPT_LABELS.get(event.state, event.state)
        if event.state == "sending" and (_human_wait(run) or run["status"] != "running"):
            return AssetEventAnswer(ok=False, state=state, abort=True,
                                    message=_human_wait(run) or "A fila não está em andamento. Não envie.")
        if state == event.state:
            return AssetEventAnswer(ok=True, state=state)
        if state in ASSET_FINAL or state not in ALLOWED_FROM[event.state]:
            return AssetEventAnswer(
                ok=False, state=state, abort=True,
                message=f"A tentativa está “{ASSET_ATTEMPT_LABELS[state]}”; “{label}” não vale agora. Não envie.",
            )  # fmt: skip
        set_state = "UPDATE asset_attempts SET state = ?, message = ?, updated_at = ? WHERE id = ?"
        if event.state == "checking":
            if _previous_unsent(conn, attempt) is not None:
                return AssetEventAnswer(
                    ok=False, state=state, abort=True,
                    message="Antes de enviar de novo, confira na grade o pedido anterior (“não aceito”). Não envie.",
                )  # fmt: skip
            conn.execute(set_state, ("checking", None, now, attempt_id))
            return AssetEventAnswer(ok=True, state="checking")
        if event.state == "attaching":
            expected = FlowSettings(**json.loads(run["expected_settings_json"]))
            differences = settings_differences(
                expected, event.settings_seen, event.agent_on, event.cost_credits
            )
            cost = None if differences else cost_difference(_shown_cost(run), event.cost_credits)
            differences += [cost] if cost else []
            conn.execute(
                "UPDATE asset_attempts SET settings_seen_json = ? WHERE id = ?",
                (dumps({**(event.settings_seen or {}), "agent_on": event.agent_on,
                        "cost_credits": event.cost_credits,
                        "conta_flow": event.conta_flow.model_dump() if event.conta_flow else
                        json.loads(attempt["settings_seen_json"] or "{}").get("conta_flow")}), attempt_id),
            )  # fmt: skip
            if differences:
                message = ("A caixa do Flow não confere: " + "; ".join(differences) + ". Ajuste no Flow (Gatilho de "
                           "configurações) e inicie a fila de novo. Nada foi enviado.")  # fmt: skip
                row = conn.execute("SELECT * FROM asset_attempts WHERE id = ?", (attempt_id,)).fetchone()
                _finish(conn, row, "abandoned", message, now, stage="configuracoes",
                        pause="Configurações da caixa do Flow diferentes do esperado. Nada foi enviado.")  # fmt: skip
                conn.execute("UPDATE asset_run_items SET state = 'waiting' WHERE id = ?", (item["id"],))
                return AssetEventAnswer(ok=False, state="abandoned", abort=True, message=message)
            conn.execute(set_state, ("attaching", None, now, attempt_id))
            return AssetEventAnswer(ok=True, state="attaching")
        if event.state == "ready_to_send":
            refs = json.loads(attempt["references_json"])
            accepted = {
                r["index"]: {m.file_id for m in media_group(conn, run["flow_project"], r["sha256"], _turn(run).get("conta_flow"))}
                for r in refs
            }
            problems = attachment_problems(refs, event.attached or [], accepted)
            if problems:
                message = ("Os anexos na caixa não conferem com o pacote: " + "; ".join(problems)
                           + ". Nada foi enviado; a caixa é esvaziada antes do próximo item.")  # fmt: skip
                _finish(conn, attempt, "error", message, now, stage="anexos",
                        pause="Anexos não conferidos no Flow. Nada foi enviado.")  # fmt: skip
                return AssetEventAnswer(ok=False, state="error", abort=True, message=message)
            for a in event.attached or []:
                mark_found(conn, run["flow_project"], a["file_id"], now)
            reason = _problems(conn, store, run["project_id"], export, export.items.get(item["item_code"]))
            if reason:
                _block(conn, item, attempt_id, reason, now)
                return AssetEventAnswer(ok=False, state="abandoned", abort=True, message=reason,
                                        code=lock_code(reason))  # fmt: skip
            conn.execute(
                "UPDATE asset_attempts SET state = 'ready_to_send', attached_json = ?, updated_at = ? WHERE id = ?",
                (dumps(event.attached), now, attempt_id),
            )
            return AssetEventAnswer(ok=True, state="ready_to_send")
        if event.state == "sending":
            chosen_account = _turn(run).get("conta_flow")
            if chosen_account and event.conta_flow and chosen_account["indice"] != event.conta_flow.indice:
                message = "Conta do Flow diferente da escolhida. Nada foi enviado."
                _finish(conn, attempt, "abandoned", message, now, pause=message)
                return AssetEventAnswer(ok=False, state="abandoned", abort=True, message=message)
            if not event.flow_project or event.baseline is None:
                return AssetEventAnswer(
                    ok=False, state=state, abort=True,
                    message="Falta o projeto do Flow ou a linha de base da grade (blocos antes do clique). Não envie.",
                )  # fmt: skip
            if event.flow_project != run["flow_project"]:
                message = (f"O envio seria no projeto do Flow {event.flow_project}, mas a fila é do projeto "
                           f"{run['flow_project']}. Nada foi enviado.")  # fmt: skip
                _finish(conn, attempt, "abandoned", message, now,
                        pause="Projeto do Flow diferente do escolhido. Nada foi enviado.")  # fmt: skip
                conn.execute("UPDATE asset_run_items SET state = 'waiting' WHERE id = ?", (item["id"],))
                return AssetEventAnswer(ok=False, state="abandoned", abort=True, message=message)
            # R1: a leitura FINAL dos anexos da caixa (feita logo antes deste aviso, depois da espera pela grade) passa
            # de novo pela conferência completa — não a lista do preparo. Troca de imagem ou de ordem não segue.
            refs = json.loads(attempt["references_json"])
            accepted = {
                r["index"]: {m.file_id for m in media_group(conn, run["flow_project"], r["sha256"], _turn(run).get("conta_flow"))}
                for r in refs
            }
            problems = (
                attachment_problems(refs, event.attached, accepted)
                if event.attached is not None
                else ["faltou a leitura final dos anexos da caixa"]
            )
            if problems:
                message = ("Na hora do envio, os anexos da caixa não conferem com o pacote: " + "; ".join(problems)
                           + ". Nada foi enviado; a caixa é esvaziada antes da próxima tentativa.")  # fmt: skip
                _finish(conn, attempt, "error", message, now, stage="anexos",
                        pause="Anexos diferentes na hora do envio. Nada foi enviado.")  # fmt: skip
                return AssetEventAnswer(ok=False, state="error", abort=True, message=message)
            # R2: o pacote, o roteiro e os quadros fixados valem AGORA? (aprovação revogada, outro quadro aprovado,
            # prompt ou dependência alterados, arquivo mudado). Senão, nada entra no Flow; o pacote fica como histórico.
            reason = _problems(conn, store, run["project_id"], export, export.items.get(item["item_code"]))
            if reason:
                _block(conn, item, attempt_id, reason, now)
                return AssetEventAnswer(
                    ok=False, state="abandoned", abort=True, code=lock_code(reason),
                    message=f"Na autorização do envio: {reason}" + ("" if lock_code(reason) else " Nada foi enviado."),
                )  # fmt: skip
            # A leitura logo antes do clique (com os anexos na caixa): as configurações inteiras (o botão do vídeo não
            # mostra o modelo) e o custo — o mostrado ao iniciar e, no vídeo, o da tabela.
            if event.settings_seen is not None:
                expected = FlowSettings(**json.loads(run["expected_settings_json"]))
                differences = settings_differences(
                    expected, event.settings_seen, event.agent_on, event.cost_credits
                )
                if differences:
                    message = ("A caixa do Flow mudou antes do envio: " + "; ".join(differences) + ". Nada foi "
                               "enviado; ajuste no Flow e inicie a fila de novo.")  # fmt: skip
                    _finish(conn, attempt, "abandoned", message, now, stage="configuracoes",
                            pause="Configurações ou custo do Flow diferentes do esperado antes do envio. Nada foi enviado.")  # fmt: skip
                    conn.execute("UPDATE asset_run_items SET state = 'waiting' WHERE id = ?", (item["id"],))
                    return AssetEventAnswer(ok=False, state="abandoned", abort=True, message=message)
            cost = cost_difference(_shown_cost(run), event.cost_credits)
            if cost:
                message = (f"Custo diferente com os anexos na caixa: {cost}. Nada foi enviado; confira no Flow e "
                           "inicie a fila de novo se estiver de acordo.")  # fmt: skip
                _finish(conn, attempt, "abandoned", message, now, stage="custo",
                        pause="O custo indicado pelo Flow mudou antes do envio. Nada foi enviado.")  # fmt: skip
                conn.execute("UPDATE asset_run_items SET state = 'waiting' WHERE id = ?", (item["id"],))
                return AssetEventAnswer(ok=False, state="abandoned", abort=True, message=message)
            if run["status"] != "running":
                _finish(conn, attempt, "abandoned", "A fila foi pausada antes do envio: nada foi gasto.", now)
                conn.execute("UPDATE asset_run_items SET state = 'waiting' WHERE id = ?", (item["id"],))
                return AssetEventAnswer(
                    ok=False, state="abandoned", abort=True, message="A fila não está em andamento."
                )
            conn.execute(
                "UPDATE asset_attempts SET state = 'sending', may_have_spent = 1, flow_project = ?, baseline_json = ?, "
                "submitted_at = ?, updated_at = ? WHERE id = ?",
                (event.flow_project, dumps(sorted(set(event.baseline))), now, now, attempt_id),
            )
            return AssetEventAnswer(ok=True, state="sending")
        if event.state == "sent":
            conn.execute(
                "UPDATE asset_attempts SET state = 'sent', accepted_at = ?, message = ?, updated_at = ? WHERE id = ?",
                (now, event.message, now, attempt_id),
            )
            return AssetEventAnswer(ok=True, state="sent")
        if event.state == "generating":
            conn.execute(
                "UPDATE asset_attempts SET state = 'generating', first_result_at = COALESCE(first_result_at, ?), "
                "message = ?, updated_at = ? WHERE id = ?",
                (now, event.message, now, attempt_id),
            )
            return AssetEventAnswer(ok=True, state="generating")
        if event.state == "failed":
            message = (
                f"O Flow recusou ou falhou: {event.message or 'sem motivo informado'}. Nada foi reenviado."
            )
            _finish(
                conn,
                attempt,
                "failed",
                message,
                now,
                pause="O Flow recusou ou falhou um pedido. Veja o item.",
            )
            return AssetEventAnswer(ok=True, state="failed", message=message)
        if event.state == "not_located":
            miss = event.not_located
            refs = {r["index"]: r for r in json.loads(attempt["references_json"])}
            ref = refs.get(miss.index) if miss else None
            if ref is None:
                return AssetEventAnswer(
                    ok=False,
                    state=state,
                    abort=True,
                    message="Falta qual imagem não foi localizada. Não envie.",
                )
            labels = {
                "limite": "5 candidatas conferidas, nenhuma com o id desta imagem",
                "sem_titulo": "sem título conhecido para buscar",
                "sem_candidata": "a busca não trouxe nenhuma imagem",
                "falha_de_leitura": "o seletor ou o anexo não deu para ler, ou a caixa não pôde ser refeita",
                "escolha_manual_errada": "a imagem incluída à mão não é desta versão",
                "escolha_manual_sem_inclusao": "ninguém incluiu a imagem à mão no tempo de espera (5 min)",
                "nenhuma_confere": "as candidatas da busca não tinham o id desta imagem",
            }
            message = (
                f"Não localizei “{ref['entity_name']}” nesta busca ({labels[miss.reason]}; termos: "
                f"{', '.join(miss.terms) or '—'}). Nada foi enviado; a imagem NÃO foi dada como perdida."
            )
            # _finish marca o item como “finished”: primeiro encerra a tentativa, depois o item fica “blocked”.
            _finish(conn, attempt, "not_located", message, now, stage="anexos")
            recovery = json.loads(item["recovery_json"] or "{}")
            recovery["not_located"] = {**miss.model_dump(), "entity_name": ref["entity_name"], "sha256": ref["sha256"],
                                       "at": now}  # fmt: skip
            conn.execute(
                "UPDATE asset_run_items SET state = 'blocked', blocked_reason = ?, recovery_json = ? WHERE id = ?",
                (message, dumps(recovery), item["id"]),
            )
            if run["flow_project"]:
                record_search(conn, run["flow_project"], ref["sha256"], miss.model_dump(), now)
            record_history(conn, run["project_id"], "asset_run_item_not_located", f"Item {item['item_code']}: {message}",
                           ACTOR, subject_type="asset_run", subject_id=run["id"], now=now)  # fmt: skip
            return AssetEventAnswer(ok=True, state="not_located", message=message)
        if event.state == "enter_uncertain":
            message = (f"{event.message or 'Os anexos mudaram depois do Enter.'} O Enter já foi tentado: o efeito é "
                       "incerto (pode ter gerado e gasto). Procurando o resultado, sem reenviar.")  # fmt: skip
            conn.execute(
                "UPDATE asset_attempts SET stage = ?, message = ?, updated_at = ? WHERE id = ?",
                (ENTER_UNCERTAIN, message, now, attempt_id),
            )
            record_history(conn, run["project_id"], "asset_run_enter_uncertain", f"Item {item['item_code']}: {message}",
                           ACTOR, subject_type="asset_run", subject_id=run["id"], now=now)  # fmt: skip
            return AssetEventAnswer(ok=True, state=state, message=message)
        if event.state == "not_accepted":
            if attempt["stage"] == ENTER_UNCERTAIN:
                return AssetEventAnswer(
                    ok=False, state=state, abort=True,
                    message="O Enter já foi tentado e os anexos mudaram depois dele: não dá para afirmar que nada foi "
                    "enviado pela caixa. Procure o resultado (sem reenviar); se nada aparecer, fica incerto.",
                )  # fmt: skip
            if attempt["accepted_at"] or attempt["first_result_at"]:
                return AssetEventAnswer(
                    ok=False, state=state, abort=True,
                    message="O Flow já aceitou este envio ou já apareceu bloco novo: não dá para dizer que nada foi enviado.",
                )  # fmt: skip
            _not_accepted(conn, attempt, event.message or "o Flow não aceitou o envio; nada foi enviado", now)
            return AssetEventAnswer(
                ok=True, state="not_accepted", message=ASSET_ATTEMPT_LABELS["not_accepted"]
            )
        if event.state == "uncertain":
            message = (f"{event.message or 'Sem confirmação do resultado.'} Pode ter gerado (e gasto crédito). Nada foi "
                       "reenviado: procure de novo ou peça outra tentativa.")  # fmt: skip
            _finish(
                conn, attempt, "uncertain", message, now, pause="Um envio ficou sem resultado confirmado."
            )
            return AssetEventAnswer(ok=True, state="uncertain", message=message)
        spent = state not in ASSET_PRE_SEND
        message = (event.message or "Erro na extensão.") + ("" if spent else " Nada foi enviado ao Flow.")
        # Erro antes do envio (nada gasto): o item volta à fila sozinho UMA vez — a extensão esvazia a caixa antes de
        # cada item. Pedido do usuário (03/10/2026): um erro não deve travar a fila. No segundo erro seguido, pausa.
        earlier_free_errors = conn.execute(
            "SELECT COUNT(*) FROM asset_attempts WHERE run_item_id = ? AND id <> ? AND state = 'error' "
            "AND may_have_spent = 0",
            (item["id"], attempt["id"]),
        ).fetchone()[0]
        if not spent and earlier_free_errors == 0:
            message += (
                " Voltou à fila sozinho para uma nova tentativa (sem gasto; a caixa é esvaziada antes)."
            )
            _finish(conn, attempt, "error", message, now, stage=state)
            conn.execute("UPDATE asset_run_items SET state = 'retry' WHERE id = ?", (item["id"],))
            return AssetEventAnswer(ok=True, state="error", message=message)
        _finish(conn, attempt, "error", message, now, stage=state,
                pause=f"Erro na extensão no item {item['item_code']}: {message}")  # fmt: skip
        return AssetEventAnswer(ok=True, state="error", message=message)


def _not_accepted(conn: sqlite3.Connection, attempt: sqlite3.Row, reason: str, now: str) -> None:
    """O Flow não aceitou o clique: nada foi enviado, nada pode ter sido gasto; o item pode tentar de novo."""
    pause = (
        "O Flow não aceitou o envio; nada foi enviado. A extensão limpa o que colocou na caixa (confira); use “Tentar "
        "de novo” ou Iniciar — antes de enviar de novo, a fila confere a grade."
    )
    conn.execute("UPDATE asset_attempts SET may_have_spent = 0 WHERE id = ?", (attempt["id"],))
    _finish(conn, attempt, "not_accepted", f"Não aceito pelo Flow (nada enviado): {reason}", now, stage="envio",
            pause=pause)  # fmt: skip
    # Já pausada (ex.: estava “incerto”): o motivo da pausa passa a ser este.
    _, run = _item_run(conn, attempt)
    conn.execute(
        "UPDATE asset_runs SET pause_reason = ?, updated_at = ? WHERE id = ? AND status = 'paused'",
        (pause, now, run["id"]),
    )


def _check_result(result, text: str, refs: int, attached_ids: list[str] | None) -> str:
    """'confere' ou o motivo de não conferir (texto COMPLETO; anexos em quantidade e ordem). Função pura."""
    if result.history_text is None:
        return "histórico sem texto lido"
    if normalized(result.history_text) != normalized(text):
        return "o texto do histórico não é o texto completo do pacote"
    count = result.history_ref_count if result.history_ref_count is not None else (
        len(result.history_ref_ids) if result.history_ref_ids is not None else None)  # fmt: skip
    if count is None:
        return "anexos do histórico não lidos"
    if count != refs:
        return f"{count} anexo(s) no histórico (esperado(s) {refs})"
    if attached_ids and result.history_ref_ids and list(result.history_ref_ids) != list(attached_ids):
        return "os anexos do histórico estão em outra ordem (ou não são os anexados)"
    return "confere"


def _record_account(conn, attempt, item, account) -> None:
    if account is not None:
        settings = json.loads(attempt["settings_seen_json"] or "{}")
        settings["conta_flow"] = account.model_dump()
        recovery = json.loads(item["recovery_json"] or "{}")
        recovery["conta_flow"] = account.model_dump()
        conn.execute("UPDATE asset_attempts SET settings_seen_json = ? WHERE id = ?", (dumps(settings), attempt["id"]))
        conn.execute("UPDATE asset_run_items SET recovery_json = ? WHERE id = ?", (dumps(recovery), item["id"]))


def report_results(
    db: Database, link_id: str, attempt_id: str, report: AssetResultsReport
) -> AssetResultsDecision:
    """Blocos NOVOS da grade (fora da linha de base, pelo RECURSO), conferidos no histórico do editor. Bloco da linha de
    base, ou já importado por uma tentativa anterior no mesmo projeto do Flow, não vira resultado mesmo se a extensão o
    declarar novo e o histórico conferir (o texto pode ser idêntico numa refação)."""
    now = utc_now()
    with db.transaction() as conn:
        attempt = _attempt(conn, attempt_id, link_id)
        state = attempt["state"]
        item, run = _item_run(conn, attempt)
        _record_account(conn, attempt, item, report.conta_flow)
        search = _result_search(item, attempt_id)  # procura sem reenvio (candidatos antigos fora)
        excluded = _excluded_keys(item, attempt_id)
        options = [r for r in conn.execute(
            "SELECT * FROM asset_attempt_options WHERE attempt_id = ? ORDER BY ordinal", (attempt_id,)
        ) if r["option_key"] not in excluded]  # fmt: skip
        # FQ1: opção com o último download recusado por repetir bytes não é pendente (senão a procura pediria sempre o
        # mesmo arquivo); ela entra abaixo como candidata, com o limite de downloads.
        diagnosed = {media_identity(o["option_key"]): o for o in options if _diagnosed(o)}
        repeats = _repeated(item, attempt_id)
        assigned = [o for o in options if not _diagnosed(o)]
        if assigned:
            pending = [r["option_key"] for r in assigned if r["result_id"] is None]
            if pending and state in ASSET_IN_FLIGHT and state not in ("retrieving", "importing"):
                conn.execute(
                    "UPDATE asset_attempts SET state = 'retrieving', updated_at = ? WHERE id = ?",
                    (now, attempt_id),
                )
                state = "retrieving"
            return AssetResultsDecision(decision="download", keys=pending, state=state,
                                        message="Resultados já conferidos." + ("" if pending else " Todos já chegaram."))  # fmt: skip
        if state not in ("sending", "sent", "generating"):
            raise InvalidOperation(f"A tentativa está “{ASSET_ATTEMPT_LABELS[state]}”: não aceita resultados agora.",
                                   code="attempt_state")  # fmt: skip
        if report.failure:
            message = (
                f"O Flow mostrou: “{report.failure[:300]}”. Nada foi reenviado (sem “Tentar novamente”)."
            )
            _finish(
                conn,
                attempt,
                "failed",
                message,
                now,
                pause="O Flow recusou ou falhou um pedido. Veja o item.",
            )
            return AssetResultsDecision(decision="failed", state="failed", message=message)
        # Defesa: fora tudo o que já existia (linha de base pelo recurso; resultado de tentativa anterior ou candidato
        # antigo desta procura, por recurso, editor ou arquivo). O mesmo recurso informado duas vezes conta uma.
        base = {media_identity(k) for k in json.loads(attempt["baseline_json"] or "[]")}
        known = _known_results(conn, attempt)
        fresh: dict[str, object] = {}
        # Candidatos diagnosticados (download repetido), ainda com um download a mais.
        again: dict[str, tuple[object, sqlite3.Row]] = {}
        old: dict[str, str] = {}
        for r in report.results:
            identity = media_identity(r.key) or r.key
            option = diagnosed.get(identity)
            if option is not None:
                count = repeats.get(option["option_key"], {}).get("count", 0)
                if count >= REPEATED_DOWNLOAD_MAX:
                    old.setdefault(
                        r.key, f"o download deste candidato repetiu {count}× um resultado anterior"
                    )
                else:
                    again.setdefault(identity, (r, option))
                continue
            reason = ("bloco da linha de base (o mesmo recurso de antes do envio)" if identity in base
                      else known.why(r.key, r.edit_id, r.file_id))  # fmt: skip
            if reason:
                old.setdefault(r.key, reason)
            else:
                fresh.setdefault(identity, r)
        results = list(fresh.values())
        old_note = (f"{len(old)} bloco(s) já conhecido(s) ficaram de fora ({'; '.join(sorted(set(old.values())))})"
                    if old else None)  # fmt: skip
        if (results or again) and not attempt["first_result_at"]:
            conn.execute("UPDATE asset_attempts SET first_result_at = ? WHERE id = ?", (now, attempt_id))
        if not report.done:
            if report.final:
                message = (f"{len(results)} bloco(s) novo(s) na grade, sem conclusão confirmada no tempo de "
                           "observação" + (f"; {old_note}" if old_note else "") + ".")  # fmt: skip
                _finish(conn, attempt, "uncertain", message + " Pode ter gerado; nada foi reenviado.", now,
                        pause="Um envio ficou sem resultado confirmado.")  # fmt: skip
                _set_search(conn, item, attempt_id, status="pendente", message=message, at=now)
                return AssetResultsDecision(decision="uncertain", state="uncertain", message=message)
            conn.execute(
                "UPDATE asset_attempts SET state = 'generating', updated_at = ? WHERE id = ?",
                (now, attempt_id),
            )
            return AssetResultsDecision(decision="wait", state="generating",
                                        message=f"{len(results)} bloco(s) novo(s) até agora; esperando concluir.")  # fmt: skip
        text = _manifest_item(conn, run, item["item_code"])["text"]
        refs = len(json.loads(attempt["references_json"]))
        attached = json.loads(attempt["attached_json"] or "[]")
        attached_ids = [a.get("file_id") for a in sorted(attached, key=lambda a: a.get("index", 0))]
        attached_ids = attached_ids if attached_ids and all(attached_ids) else None
        expected = FlowSettings(**json.loads(run["expected_settings_json"]))
        seen_keys: dict[str, object] = {r.key: r for r in results}
        checks = {k: _check_result(r, text, refs, attached_ids) for k, r in seen_keys.items()}
        keys = [k for k, c in checks.items() if c == "confere"][:MAX_RESULTS]
        wrong = {k: c for k, c in checks.items() if c != "confere"}
        conn.execute("UPDATE asset_attempts SET results_done_at = ? WHERE id = ?", (now, attempt_id))
        notes = [old_note] if old_note else []
        if len(seen_keys) != expected.count:
            notes.append(f"{len(seen_keys)} bloco(s) novo(s), esperado(s) {expected.count}")
        if wrong:
            notes.append(
                f"{len(wrong)} sem conferir ({'; '.join(sorted(set(wrong.values())))}) ficaram de fora"
            )
        if search and len(keys) > expected.count:
            # Na procura sem reenvio, mais candidatos conferindo do que o pedido: ambíguo. Nada é escolhido (nem pelo
            # mais recente, nem pelo tempo de geração).
            message = (f"Procura ambígua: {len(keys)} blocos novos conferem com o pedido (esperado(s) "
                       f"{expected.count}); nenhum foi escolhido nem importado" + (f"; {'; '.join(notes)}" if notes else "")
                       + ".")  # fmt: skip
            _finish(conn, attempt, "uncertain", message + " Nada foi reenviado.", now,
                    pause="A procura do resultado ficou ambígua. Veja o item.")  # fmt: skip
            _set_search(conn, item, attempt_id, status="pendente", message=message, at=now)
            return AssetResultsDecision(decision="uncertain", state="uncertain", message=message)
        if len(keys) < expected.count and again:
            # Faltando candidato novo, um diagnosticado ganha UM download a mais (o anterior pode ter trazido o arquivo
            # errado). Precisa conferir no histórico como qualquer outro; a linha da opção é a mesma (sem duplicar).
            for r, option in again.values():
                if len(keys) >= expected.count:
                    break
                check = _check_result(r, text, refs, attached_ids)
                if check != "confere":
                    wrong[option["option_key"]] = check
                    continue
                conn.execute(
                    "UPDATE asset_attempt_options SET history_check = 'confere', sha256 = NULL, delivered_at = NULL, "
                    "edit_id = ?, file_id = ? WHERE attempt_id = ? AND option_key = ?",
                    (r.edit_id, r.file_id, attempt_id, option["option_key"]),
                )  # fmt: skip
                keys.append(option["option_key"])
                notes.append(f"candidato {option['option_key'][-12:]} baixado mais uma vez (o download anterior repetiu "
                             "um resultado anterior)")  # fmt: skip
            retried = [k for k in keys if k not in seen_keys]
        else:
            retried = []
            if again:
                notes.append(
                    f"{len(again)} candidato(s) com download repetido ficaram de fora (há candidato novo)"
                )
        if not keys:
            message = (
                "Nenhum bloco novo conferiu com o pedido" + (": " + "; ".join(notes) if notes else "") + "."
            )
            _finish(conn, attempt, "uncertain", message + " Nada foi importado nem reenviado; o envio pode ter "
                    "gerado: procure de novo, sem reenviar.", now,
                    pause="Os resultados não conferem com o pedido. Veja o item.")  # fmt: skip
            _set_search(conn, item, attempt_id, status="pendente", message=message, at=now)
            return AssetResultsDecision(decision="uncertain", state="uncertain", message=message)
        first = conn.execute("SELECT COALESCE(MAX(ordinal), 0) FROM asset_attempt_options WHERE attempt_id = ?",
                             (attempt_id,)).fetchone()[0]  # fmt: skip
        for ordinal, key in enumerate([k for k in keys if k not in retried], start=first + 1):
            r = seen_keys[key]
            conn.execute(
                "INSERT INTO asset_attempt_options (attempt_id, option_key, ordinal, edit_id, file_id, history_check, "
                "created_at, flow_title) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (attempt_id, key, ordinal, r.edit_id, r.file_id, "confere", now, r.title),
            )
        message = (f"{len(keys)} resultado(s) novo(s) conferido(s) no histórico (texto completo e anexos)"
                   + (f"; {'; '.join(notes)}" if notes else "") + ".")  # fmt: skip
        conn.execute("UPDATE asset_attempts SET state = 'retrieving', message = ?, updated_at = ? WHERE id = ?",
                     (message, now, attempt_id))  # fmt: skip
        return AssetResultsDecision(decision="download", keys=keys, state="retrieving", message=message)


VIDEO_SIZES = {"9:16": (720, 1280), "16:9": (1280, 720)}  # 720p
DURATION_TOLERANCE_S = 0.3


def video_contract(expected: FlowSettings, width: int | None, height: int | None, duration_us: int | None,
                   has_audio: bool | None, media_check: str, media_problem: str | None) -> tuple[bool, str]:  # fmt: skip
    """O MP4 confere com o pedido? 720p no formato escolhido, a duração escolhida (± 0,3 s) e o áudio registrado
    (com ou sem). Devolve (confere, texto). Função pura."""
    problems: list[str] = []
    if media_check == "invalid":
        problems.append(media_problem or "arquivo de vídeo inválido")
    elif media_check == "unchecked":
        problems.append("não conferido: o FFmpeg (ffprobe) faltou")
    want = VIDEO_SIZES.get(expected.aspect)
    if want and (width, height) != want:
        problems.append(f"{width or '?'}×{height or '?'} (esperado {want[0]}×{want[1]}, 720p)")
    seconds = duration_us / 1_000_000 if duration_us is not None else None
    if expected.duration_s is not None and (
        seconds is None or abs(seconds - expected.duration_s) > DURATION_TOLERANCE_S
    ):
        problems.append(
            f"duração {'?' if seconds is None else f'{seconds:.2f} s'} (esperado {expected.duration_s} s)"
        )
    audio = "com áudio" if has_audio else ("sem áudio" if has_audio is False else "áudio não conferido")
    summary = f"{width or '?'}×{height or '?'} · {'?' if seconds is None else f'{seconds:.2f}'} s · {audio}"
    if problems:
        return False, f"fora do contrato: {'; '.join(problems)} ({summary})"
    return True, f"confere: {summary}"


BROWSER_DOWNLOAD_TYPES = (".mp4", ".webm", ".mov")
BROWSER_DOWNLOAD_MAX_AGE = timedelta(minutes=30)


def read_browser_download(path: str, *, home: Path | None = None, now: datetime | None = None) -> bytes:
    """Lê o vídeo que o navegador acabou de baixar pelo menu do Flow. Travas: caminho absoluto dentro da pasta do
    usuário, arquivo de vídeo, recente (até 30 min) e dentro do limite de tamanho — nada fora disso é lido."""
    raw_path = Path(path)
    if not raw_path.is_absolute():
        raise InvalidOperation("O caminho do download precisa ser absoluto.", code="download_path")
    target = raw_path.resolve()
    root = (home or Path.home()).resolve()
    if not target.is_relative_to(root):
        raise InvalidOperation("Só leio downloads dentro da pasta do usuário.", code="download_path")
    if target.suffix.lower() not in BROWSER_DOWNLOAD_TYPES:
        raise InvalidOperation("O download não é um vídeo (.mp4, .webm ou .mov).", code="download_type")
    if not target.is_file():
        raise InvalidOperation("O arquivo baixado não está no disco.", code="download_missing")
    info = target.stat()
    if info.st_size > MAX_RESULT_BYTES:
        raise InvalidOperation("O arquivo baixado é grande demais.", code="file_too_large")
    moment = now or datetime.now(UTC)
    if moment - datetime.fromtimestamp(info.st_mtime, UTC) > BROWSER_DOWNLOAD_MAX_AGE:
        raise InvalidOperation(
            "O arquivo baixado é antigo (mais de 30 min): não é deste envio.", code="download_old"
        )
    return target.read_bytes()


def deliver_option(db: Database, store: MediaStore, link_id: str, attempt_id: str, option_key: str, raw: bytes,
                   file_id: str | None = None, settings: Settings | None = None) -> AssetDelivered:  # fmt: skip
    """Recebe o arquivo exibido no editor (o mesmo id conferido) e importa: tentativa do item da Biblioteca, ou
    resultado da cena (quadro em imagem; vídeo com o contrato do MP4 conferido pelo ffprobe)."""
    now = utc_now()
    with db.transaction() as conn:
        attempt = _attempt(conn, attempt_id, link_id)
        option = conn.execute(
            "SELECT * FROM asset_attempt_options WHERE attempt_id = ? AND option_key = ?",
            (attempt_id, option_key),
        ).fetchone()
        if option is None:
            raise InvalidOperation(
                "Este resultado não foi atribuído a esta tentativa.", code="option_not_assigned"
            )
        remaining = conn.execute(
            "SELECT COUNT(*) FROM asset_attempt_options WHERE attempt_id = ? AND result_id IS NULL",
            (attempt_id,),
        ).fetchone()[0]
        if option["result_id"] is not None:
            return AssetDelivered(file_name=option["file_name"], result_id=option["result_id"], created=False,
                                  remaining=remaining, sha256=option["sha256"], width=option["width"] or 0,
                                  height=option["height"] or 0)  # fmt: skip
        if attempt["state"] not in ("retrieving", "importing"):
            raise InvalidOperation(f"A tentativa está “{ASSET_ATTEMPT_LABELS[attempt['state']]}”: não recebe arquivos.",
                                   code="attempt_state")  # fmt: skip
        if option["file_id"] and file_id != option["file_id"]:
            raise InvalidOperation(
                "O arquivo baixado não é o exibido no editor conferido (id do arquivo diferente).",
                code="file_id_mismatch",
            )
        item, run = _item_run(conn, attempt)
        # Os mesmos bytes de um resultado anterior da fila (mesmo projeto do Flow): não entra como resultado novo. O
        # SHA-256 é um sinal auxiliar: não prova que a geração se repetiu, só que ESTE arquivo já existe. O gasto
        # possível fica; a procura pode continuar sem reenviar.
        digest = hashlib.sha256(raw).hexdigest()
        repeated = _known_results(conn, attempt).shas.get(digest)
        if repeated:
            # FQ1: o que se descarta é ESTE download (estes bytes). A opção fica no histórico com o diagnóstico e sai das
            # pendentes; o candidato pode ter um download a mais (ver REPEATED_DOWNLOAD_MAX) e a procura avalia outros.
            recovery = json.loads(item["recovery_json"] or "{}")
            seen = recovery.setdefault("repeated_downloads", {}).setdefault(attempt_id, {})
            count = seen.get(option_key, {}).get("count", 0) + 1
            seen[option_key] = {"count": count, "sha256": digest, "repeats": repeated, "at": now,
                                "edit_id": option["edit_id"], "file_id": option["file_id"]}  # fmt: skip
            conn.execute(
                "UPDATE asset_run_items SET recovery_json = ? WHERE id = ?", (dumps(recovery), item["id"])
            )
            conn.execute(
                "UPDATE asset_attempt_options SET history_check = ?, sha256 = ?, delivered_at = ? "
                "WHERE attempt_id = ? AND option_key = ?",
                (f"{REPEATED_MARK} ({count}×): mesmo SHA-256 de um resultado anterior ({repeated})", digest, now,
                 attempt_id, option_key),
            )  # fmt: skip
            last = count >= REPEATED_DOWNLOAD_MAX
            message = (f"O arquivo baixado tem o mesmo SHA-256 de um resultado anterior ({repeated}): não foi importado "
                       "como resultado novo. O envio pode ter gerado; nada foi reenviado — procure de novo"
                       + (f" (este candidato repetiu {count}× e fica fora desta procura)." if last
                          else " (este candidato pode ser baixado mais uma vez, se não houver outro).")
                       )  # fmt: skip
            _finish(conn, attempt, "uncertain", message, now, stage="importing",
                    pause="Um arquivo baixado repete um resultado anterior. Veja o item.")  # fmt: skip
            item = conn.execute("SELECT * FROM asset_run_items WHERE id = ?", (item["id"],)).fetchone()
            _set_search(conn, item, attempt_id, status="pendente", message=message, at=now)
        else:
            code = _export_code(conn, run)
            export_id = run["export_id"]
            source = run["source"]
            expected = _expected(run)
            settings_seen = json.loads(attempt["settings_seen_json"] or "{}")
            conn.execute(
                "UPDATE asset_attempts SET state = 'importing', updated_at = ? WHERE id = ?",
                (now, attempt_id),
            )
    if repeated:  # fora da transação: o registro acima fica gravado
        raise InvalidOperation(message, code="repeated_file")
    contract: tuple[bool, str] | None = None
    try:
        if source == "scene_video":
            if settings is None:
                raise InvalidOperation("Sem a configuração do estúdio para conferir o vídeo (ffprobe).",
                                       code="settings_missing")  # fmt: skip
            with db.read() as conn:
                number = conn.execute(
                    "SELECT COUNT(*) + 1 FROM generation_results WHERE export_id = ? AND item_code = ?",
                    (export_id, item["item_code"]),
                ).fetchone()[0]
            name = f"AL-{code}-{item['item_code']}_tentativa{number}.mp4"
            imported = import_result(
                db, store, settings, run["project_id"], raw, name, ACTOR, expected_kind="video"
            )
            r = imported.result
            if imported.created:
                with db.transaction() as conn:  # a montagem preserva o áudio ORIGINAL (decisão do usuário)
                    conn.execute("UPDATE generation_results SET audio_default = 'mute' WHERE id = ?", (r.id,))
            contract = video_contract(expected, r.width, r.height, r.duration_us, r.has_audio, r.media_check,
                                      r.media_problem)  # fmt: skip
            result_id, width, height, mime, created = (
                r.id,
                r.width or 0,
                r.height or 0,
                r.mime_type,
                imported.created,
            )
        else:
            info = inspect_image(raw)
            if max(info.width, info.height) <= 512:
                raise InvalidOperation(
                    f"Chegou uma prévia ({info.width}×{info.height}), não o arquivo original.",
                    code="preview_not_full",
                )
            if source == "scene_image":
                with db.read() as conn:
                    number = conn.execute(
                        "SELECT COUNT(*) + 1 FROM generation_results WHERE export_id = ? AND item_code = ?",
                        (export_id, item["item_code"]),
                    ).fetchone()[0]
                name = f"AL-{code}-{item['item_code']}_tentativa{number}{info.extension}"
                imported = import_result(
                    db, store, settings, run["project_id"], raw, name, ACTOR, expected_kind="image"
                )
                result_id, created = imported.result.id, imported.created
            else:
                with db.read() as conn:
                    number = conn.execute(
                        "SELECT COALESCE(MAX(attempt), 0) + 1 FROM asset_results WHERE export_id = ? AND item_code = ?",
                        (export_id, item["item_code"]),
                    ).fetchone()[0]
                name = f"AL-{code}-{item['item_code']}_tentativa{number}{info.extension}"
                imported = import_asset_result(
                    db, store, run["project_id"], raw, name, ACTOR, model=settings_seen.get("model")
                )
                result_id, created = imported.result_id, imported.created
                with db.read() as conn:
                    row = conn.execute(
                        "SELECT original_name FROM asset_results WHERE id = ?", (result_id,)
                    ).fetchone()
                name = row["original_name"] if row and row["original_name"] else name
            width, height, mime = info.width, info.height, info.mime_type
    except (
        Exception
    ) as exc:  # qualquer falha fecha a tentativa com o motivo (nunca fica presa em “importando”)
        detail = exc.message if isinstance(exc, InvalidOperation) else f"{type(exc).__name__}: {exc}"
        with db.transaction() as conn:
            row = conn.execute("SELECT * FROM asset_attempts WHERE id = ?", (attempt_id,)).fetchone()
            _finish(conn, row, "error", f"A importação recusou o arquivo do Flow: {detail}", utc_now(),
                    stage="importing", pause="A importação de um resultado falhou. Veja o item.")  # fmt: skip
        raise
    sha = hashlib.sha256(raw).hexdigest()
    with db.transaction() as conn:
        conn.execute(
            "UPDATE asset_attempt_options SET result_id = ?, file_name = ?, sha256 = ?, width = ?, height = ?, mime = ?, "
            "delivered_at = ?, contract_json = ? WHERE attempt_id = ? AND option_key = ?",
            (result_id, name, sha, width, height, mime, utc_now(),
             dumps({"ok": contract[0], "text": contract[1]}) if contract else None, attempt_id, option_key),
        )  # fmt: skip
        # Imagem gerada no Flow: passa a ser mídia conhecida daquele conteúdo no projeto do Flow (a original, que a
        # fila reusa pelo id em vez de subir uma cópia).
        option_row = conn.execute(
            "SELECT * FROM asset_attempt_options WHERE attempt_id = ? AND option_key = ?",
            (attempt_id, option_key),
        ).fetchone()
        attempt_row = conn.execute("SELECT * FROM asset_attempts WHERE id = ?", (attempt_id,)).fetchone()
        _, run_row = _item_run(conn, attempt_row)
        flow_project = attempt_row["flow_project"] or run_row["flow_project"]
        if (mime or "").startswith("image/") and option_row["file_id"] and flow_project:
            try:
                record_media(conn, project_id=run_row["project_id"], flow_project=flow_project,
                             file_id=option_row["file_id"], sha256=sha, origin="gerada", source="resultado",
                             now=utc_now(), attempt_id=attempt_id, result_id=result_id, edit_id=option_row["edit_id"],
                             flow_title=option_row["flow_title"])  # fmt: skip
            except (
                InvalidOperation
            ) as conflict:  # o resultado está importado; só o vínculo fica de fora, com o motivo
                record_history(conn, run_row["project_id"], "flow_media_conflict", conflict.message, ACTOR,
                               subject_type="asset_run", subject_id=run_row["id"])  # fmt: skip
        conn.execute(
            "UPDATE asset_attempts SET state = 'retrieving', updated_at = ? WHERE id = ?",
            (utc_now(), attempt_id),
        )
        remaining = conn.execute(
            "SELECT COUNT(*) FROM asset_attempt_options WHERE attempt_id = ? AND result_id IS NULL",
            (attempt_id,),
        ).fetchone()[0]
    return AssetDelivered(file_name=name, result_id=result_id, created=created, remaining=remaining,
                          sha256=sha, width=width, height=height)  # fmt: skip


def finish_attempt(db: Database, link_id: str, attempt_id: str) -> AssetEventAnswer:
    """A extensão terminou: só vira concluído se TODOS os resultados conferidos chegaram e foram importados."""
    now = utc_now()
    with db.transaction() as conn:
        attempt = _attempt(conn, attempt_id, link_id)
        if attempt["state"] in ASSET_FINAL:
            return AssetEventAnswer(ok=attempt["state"] == "done", state=attempt["state"])
        item, run = _item_run(conn, attempt)
        excluded = _excluded_keys(item, attempt_id)  # candidatos antigos da procura sem reenvio: só histórico
        # E as opções com o download recusado por repetir bytes (FQ1): ficam no histórico, não são resultado.
        rows = [r for r in conn.execute(
            "SELECT * FROM asset_attempt_options WHERE attempt_id = ?", (attempt_id,)
        ) if r["option_key"] not in excluded and not _diagnosed(r)]  # fmt: skip
        missing = [r for r in rows if r["result_id"] is None]
        if not rows or missing:
            message = (f"Recuperação incompleta: {len(missing)} de {len(rows)} resultado(s) não chegaram ao estúdio."
                       if rows else "Nenhum resultado foi atribuído a esta tentativa.")  # fmt: skip
            _finish(conn, attempt, "error", message, now, stage="retrieving",
                    pause="A recuperação de resultados ficou incompleta. Veja o item.")  # fmt: skip
            return AssetEventAnswer(ok=False, state="error", message=message)
        found = " (procura sem reenvio: o resultado deste envio)" if excluded else ""
        _finish(
            conn,
            attempt,
            "done",
            f"{len(rows)} resultado(s) importado(s) como tentativas{found}: revise na tela da cena.",
            now,
        )
        _set_search(conn, item, attempt_id, status="encontrado", found=[r["result_id"] for r in rows], at=now)
        record_history(
            conn, run["project_id"], "asset_run_attempt_done",
            f"{len(rows)} resultado(s) do Flow importados{found}: "
            + "; ".join(f"{r['file_name']} (editor {r['edit_id']}, arquivo {r['file_id']}, sha256 {str(r['sha256'])[:12]}…)"
                        for r in rows) + f". Projeto do Flow {attempt['flow_project']}.",
            ACTOR, subject_type="asset_run", subject_id=run["id"], now=now,
        )  # fmt: skip
        return AssetEventAnswer(ok=True, state="done")
