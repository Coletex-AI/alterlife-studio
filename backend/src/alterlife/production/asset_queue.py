"""Fila de imagens no Flow a partir dos pacotes de imagens (tela de conversa do Flow, agente) — ver domain/asset_queue.

Garantias:
- Item desatualizado (“não gere por este item”), pacote substituído ou imagem de apoio que sumiu/mudou: o item fica
  bloqueado antes do envio, com o motivo. O texto enviado é o texto do item, como está.
- As configurações do agente (formato, quantidade, modelo) só são LIDAS e conferidas antes de cada item; diferentes do
  esperado → a fila pausa e nada é enviado.
- Antes de ``sending`` nada foi gasto; a extensão só clica em enviar (e, depois, em confirmar a geração) com o
  ``sending`` aceito. Depois disso nada é reenviado sozinho: se a extensão reinicia, ela só procura (``verify``).
- Pertencimento: as opções da bolha de resposta logo depois da nossa mensagem (a extensão sabe quantas mensagens da
  pessoa havia antes do envio). Não depende de o texto da mídia ser igual ao nosso: o agente dá títulos próprios.
- Cada opção é baixada em arquivo inteiro e importada como tentativa do item; nada é aprovado sozinho.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from pathlib import PurePosixPath

from ..domain.asset_prompts import AssetExportItem, AssetExportView
from ..domain.asset_queue import (
    ASSET_ATTEMPT_LABELS,
    ASSET_FINAL,
    ASSET_IN_FLIGHT,
    ASSET_PRE_SEND,
    ASSET_RUN_LABELS,
    AgentSettings,
    AssetAttemptView,
    AssetBridgeReference,
    AssetBridgeTask,
    AssetDelivered,
    AssetEvent,
    AssetEventAnswer,
    AssetItemAction,
    AssetNextAction,
    AssetOptionsDecision,
    AssetOptionsReport,
    AssetRunAction,
    AssetRunCreate,
    AssetRunItemView,
    AssetRunView,
)
from ..domain.errors import InvalidOperation, NotFound, RevisionConflict
from ..exports.storyboard import slugify
from ..library.asset_prompts import import_asset_result, list_asset_exports
from ..library.images import inspect_image
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history
from ..storage.media import MediaStore
from .queue import _asset_bytes, _assets, _consumer, _stale

ACTOR = "extensão AlterLife Flow (fila de pacotes)"
MAX_OPTIONS = 8


# ------------------------------------------------------------------ pacote e itens


def _export_view(db: Database, store: MediaStore, project_id: str, export_id: str) -> AssetExportView:
    export = next((x for x in list_asset_exports(db, store, project_id) if x.id == export_id), None)
    if export is None:
        raise NotFound("Pacote de imagens não encontrado neste projeto.", export_id=export_id)
    return export


def _upload_name(item: AssetExportItem, index: int) -> str:
    support = item.support[index]
    suffix = PurePosixPath(support.file or "x.jpg").suffix or ".jpg"
    who = slugify(f"{support.entity_name} {support.variant_name or 'principal'}") or "apoio"
    return f"alterlife-{who}-{support.sha256[:10]}{suffix.lower()}"


def _problems(conn: sqlite3.Connection, store: MediaStore, project_id: str, export: AssetExportView,
              item: AssetExportItem | None) -> str | None:  # fmt: skip
    """Por que o item não pode ir agora (ou None). Confere de novo logo antes de cada envio."""
    if item is None:
        return "O item não existe mais no pacote."
    if export.superseded_by and item.replaced_by:
        return f"O pacote foi substituído pelo {export.superseded_by_code}: gere por ele."
    if item.stale_reason:
        return f"{item.stale_reason[:1].upper()}{item.stale_reason[1:]}. Monte um pacote novo."
    assets, roots = _assets(conn, project_id)
    for support in item.support:
        data = _asset_bytes(store, assets, roots, support.asset_id)
        if data is None:
            return f"A imagem de apoio de “{support.entity_name}” sumiu da pasta do projeto."
        if hashlib.sha256(data).hexdigest() != support.sha256:
            return (
                f"A imagem de apoio de “{support.entity_name}” mudou depois do pacote. Monte um pacote novo."
            )
    return None


# ------------------------------------------------------------------ visão


def _run_row(conn: sqlite3.Connection, run_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM asset_runs WHERE id = ?", (run_id,)).fetchone()
    if row is None:
        raise NotFound("Fila de pacote não encontrada.", run_id=run_id)
    return row


def _export_code(conn: sqlite3.Connection, export_id: str) -> str:
    return conn.execute("SELECT code FROM asset_exports WHERE id = ?", (export_id,)).fetchone()[0]


def _manifest_items(conn: sqlite3.Connection, export_id: str) -> dict[str, dict]:
    row = conn.execute("SELECT manifest_json FROM asset_exports WHERE id = ?", (export_id,)).fetchone()
    return {i["code"]: i for i in json.loads(row["manifest_json"]).get("items", [])}


def _attempt_view(conn: sqlite3.Connection, row: sqlite3.Row) -> AssetAttemptView:
    files = [
        r["file_name"]
        for r in conn.execute(
            "SELECT file_name FROM asset_attempt_options WHERE attempt_id = ? AND result_id IS NOT NULL ORDER BY ordinal",
            (row["id"],),
        )
    ]
    return AssetAttemptView(
        id=row["id"], number=row["number"], state=row["state"], state_label=ASSET_ATTEMPT_LABELS[row["state"]],
        may_have_spent=bool(row["may_have_spent"]), message=row["message"], stage=row["stage"],
        settings_seen=json.loads(row["settings_seen_json"]) if row["settings_seen_json"] else None, files=files,
        updated_at=row["updated_at"],
    )  # fmt: skip


def _actions(item: sqlite3.Row, last: AssetAttemptView | None, used: int, max_attempts: int) -> list[str]:
    if item["state"] in ("skipped", "blocked"):
        return []
    actions: list[str] = []
    if last is not None and (last.state == "uncertain" or last.state in ASSET_IN_FLIGHT
                             or last.state == "error" and last.may_have_spent):  # fmt: skip
        actions.append("verify")
    if item["state"] == "finished" and last is not None and last.state in ("failed", "uncertain", "error", "done") \
            and used < max_attempts:  # fmt: skip
        actions.append("retry")
    if last is None or last.state not in ASSET_IN_FLIGHT:
        actions.append("skip")
    return actions


def _run_view(conn: sqlite3.Connection, run: sqlite3.Row) -> AssetRunView:
    code = _export_code(conn, run["export_id"])
    manifest = _manifest_items(conn, run["export_id"])
    items: list[AssetRunItemView] = []
    for item in conn.execute(
        "SELECT * FROM asset_run_items WHERE run_id = ? ORDER BY position", (run["id"],)
    ):
        rows = conn.execute(
            "SELECT * FROM asset_attempts WHERE run_item_id = ? ORDER BY number", (item["id"],)
        ).fetchall()
        attempts = [_attempt_view(conn, a) for a in rows]
        last = attempts[-1] if attempts else None
        used = sum(1 for a in attempts if a.state != "abandoned")
        info = manifest.get(item["item_code"], {})
        status = {"skipped": "pulado", "blocked": "bloqueado", "retry": "nova tentativa pedida"}.get(
            item["state"]
        )
        if status is None:
            status = (
                "na fila (nada enviado)" if last is None or last.state == "abandoned" else last.state_label
            )
        items.append(AssetRunItemView(
            id=item["id"], item_code=item["item_code"], file_prefix=f"AL-{code}-{item['item_code']}",
            label=info.get("label", item["item_code"]), entity_name=info.get("entity_name", ""),
            variant_name=info.get("variant_name"), state=item["state"], status_label=status,
            blocked_reason=item["blocked_reason"], attempts=attempts,
            actions=_actions(item, last, used, run["max_attempts"]),
        ))  # fmt: skip
    return AssetRunView(
        id=run["id"], project_id=run["project_id"], export_id=run["export_id"], export_code=code,
        status=run["status"], status_label=ASSET_RUN_LABELS[run["status"]], pause_reason=run["pause_reason"],
        max_attempts=run["max_attempts"], expected=AgentSettings(**json.loads(run["expected_settings_json"])),
        flow_project=run["flow_project"], revision=run["revision"], items=items, created_at=run["created_at"],
        updated_at=run["updated_at"],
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


# ------------------------------------------------------------------ ações da pessoa


def create_run(
    db: Database, store: MediaStore, project_id: str, data: AssetRunCreate, actor: str
) -> AssetRunView:
    """Confere cada item e cria a fila — pronta, sem enviar nada."""
    with db.read() as conn:
        busy = conn.execute(
            "SELECT 1 FROM asset_runs WHERE status IN ('ready', 'running', 'paused') UNION ALL "
            "SELECT 1 FROM flow_runs WHERE status IN ('ready', 'running', 'paused') LIMIT 1"
        ).fetchone()
    if busy:
        raise InvalidOperation(
            "Já existe uma fila aberta (de pacote ou de cenas). Termine ou pare a fila atual antes de criar outra.",
            code="run_active",
        )
    export = _export_view(db, store, project_id, data.export_id)
    by_code = {i.code: i for i in export.items}
    codes = list(dict.fromkeys(c.upper() for c in data.item_codes))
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
    run_id = str(uuid.uuid4())
    now = utc_now()
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO asset_runs (id, project_id, export_id, status, max_attempts, expected_settings_json, actor, "
            "created_at, updated_at) VALUES (?, ?, ?, 'ready', ?, ?, ?, ?, ?)",
            (
                run_id,
                project_id,
                export.id,
                data.max_attempts,
                dumps(data.expected.model_dump()),
                actor,
                now,
                now,
            ),
        )
        for position, code in enumerate(sorted(codes), start=1):
            conn.execute(
                "INSERT INTO asset_run_items (id, run_id, item_code, position, state) VALUES (?, ?, ?, ?, 'waiting')",
                (str(uuid.uuid4()), run_id, code, position),
            )
        record_history(
            conn, project_id, "asset_run_created",
            f"Fila do pacote de imagens {export.code} criada ({len(codes)} item(ns); esperado no Flow: "
            f"{data.expected.aspect}, x{data.expected.count}, {data.expected.model}). Nada foi enviado; a fila só anda "
            "quando você iniciar.",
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


def run_action(db: Database, run_id: str, data: AssetRunAction, actor: str) -> AssetRunView:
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
            conn.execute(
                "UPDATE asset_runs SET flow_project = ? WHERE id = ?", (data.flow_project.strip(), run_id)
            )
            _set_run(conn, run, "running", None, now)
            text = f"Fila do pacote iniciada: a extensão pode enviar ao projeto do Flow {data.flow_project.strip()} (gasta créditos)."
        elif data.action == "pause":
            if status != "running":
                raise InvalidOperation(f"A fila está {ASSET_RUN_LABELS[status]}.", code="run_state")
            _set_run(conn, run, "paused", "Pausada por você. O que já foi enviado ainda é recuperado.", now)
            text = "Fila do pacote pausada."
        else:
            if status in ("stopped", "done"):
                raise InvalidOperation(f"A fila já está {ASSET_RUN_LABELS[status]}.", code="run_state")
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
        if data.action not in view.actions:
            raise InvalidOperation(
                "Esta ação não vale para o item agora.", code="item_action", actions=view.actions
            )
        last = view.attempts[-1] if view.attempts else None
        bump = "UPDATE asset_runs SET revision = revision + 1, updated_at = ? WHERE id = ?"
        if data.action == "retry":
            conn.execute("UPDATE asset_run_items SET state = 'retry' WHERE id = ?", (item_id,))
            if run["status"] == "done":
                _set_run(conn, run, "paused", "Nova tentativa pedida. Inicie a fila para enviar.", now)
            else:
                conn.execute(bump, (now, run_id))
            text = f"Item {item['item_code']}: nova tentativa pedida (gasta créditos quando a fila andar)."
        elif data.action == "verify":
            assert last is not None
            conn.execute(
                "UPDATE asset_attempts SET state = 'sent', link_id = NULL, message = ?, updated_at = ? WHERE id = ?",
                ("Procurando de novo as opções no Flow (não envia de novo).", now, last.id),
            )
            conn.execute("UPDATE asset_run_items SET state = 'waiting' WHERE id = ?", (item_id,))
            conn.execute(bump, (now, run_id))
            text = f"Item {item['item_code']}: procurar as opções de novo no Flow (sem novo envio)."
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


def _task(db: Database, store: MediaStore, conn: sqlite3.Connection, attempt: sqlite3.Row) -> AssetBridgeTask:
    item = conn.execute("SELECT * FROM asset_run_items WHERE id = ?", (attempt["run_item_id"],)).fetchone()
    run = _run_row(conn, item["run_id"])
    code = _export_code(conn, run["export_id"])
    manifest = _manifest_items(conn, run["export_id"])[item["item_code"]]
    refs = json.loads(attempt["references_json"])
    return AssetBridgeTask(
        attempt_id=attempt["id"], run_id=run["id"], project_id=run["project_id"], export_code=code,
        item_code=item["item_code"], file_prefix=f"AL-{code}-{item['item_code']}", label=manifest["label"],
        attempt_number=attempt["number"], text=manifest["text"],
        references=[AssetBridgeReference(
            index=r["index"], entity_name=r["entity_name"], variant_name=r["variant_name"], role_label=r["role_label"],
            sha256=r["sha256"], upload_name=r["upload_name"],
            url=f"/api/ponte/pacotes/tentativas/{attempt['id']}/referencias/{r['index']}",
        ) for r in refs],
        expected=AgentSettings(**json.loads(run["expected_settings_json"])),
        required_flow_project=run["flow_project"], flow_project=attempt["flow_project"],
        user_messages_before=attempt["user_messages_before"], submitted_at=attempt["submitted_at"],
    )  # fmt: skip


def _references_for(item: AssetExportItem) -> list[dict]:
    return [
        {"index": n, "entity_name": s.entity_name, "variant_name": s.variant_name, "role_label": s.role_label,
         "asset_id": s.asset_id, "sha256": s.sha256, "upload_name": _upload_name(item, n)}
        for n, s in enumerate(item.support)
    ]  # fmt: skip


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
                   subject_type="asset_run", subject_id=run["id"], now=now)  # fmt: skip


def next_action(db: Database, store: MediaStore, link_id: str) -> AssetNextAction:
    """A próxima coisa que a extensão deve fazer nesta fila. Nunca devolve um reenvio do que pode ter sido enviado."""
    now = utc_now()
    with db.read() as conn:
        run_row = conn.execute(
            "SELECT * FROM asset_runs WHERE status IN ('ready', 'running', 'paused') ORDER BY created_at LIMIT 1"
        ).fetchone()
        flying_any = conn.execute(
            "SELECT 1 FROM asset_attempts WHERE state IN ('sending', 'sent', 'confirmed', 'generating', 'retrieving', "
            "'importing') LIMIT 1"
        ).fetchone()
    if run_row is None and flying_any is None:
        return AssetNextAction(action="wait", reason="Nenhuma fila de pacote aberta no estúdio.")
    export = (
        _export_view(db, store, run_row["project_id"], run_row["export_id"]) if run_row is not None else None
    )
    with db.transaction() as conn:
        kind, seen_project = _consumer(conn, link_id)
        if kind != "extension":
            return AssetNextAction(action="wait", reason="A fila de pacotes só anda pela extensão.")
        flying = conn.execute(
            "SELECT * FROM asset_attempts WHERE state IN ('sending', 'sent', 'confirmed', 'generating', 'retrieving', "
            "'importing') ORDER BY created_at LIMIT 1"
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
                task=_task(db, store, conn, row),
            )  # fmt: skip
        if run_row is None:
            return AssetNextAction(action="wait", reason="Nenhuma fila de pacote aberta no estúdio.")
        run = _run_row(conn, run_row["id"])
        pending = conn.execute(
            "SELECT a.* FROM asset_attempts a JOIN asset_run_items i ON i.id = a.run_item_id WHERE i.run_id = ? AND "
            "a.state IN ('claimed', 'checking', 'attaching', 'ready_to_send')",
            (run["id"],),
        ).fetchone()
        if run["status"] != "running":
            if pending is not None:
                _abandon_pre_send(conn, run["id"], "A fila não está em andamento; nada foi enviado.", now)
            return AssetNextAction(action="wait", reason=f"Fila do pacote {ASSET_RUN_LABELS[run['status']]}.")
        if seen_project != run["flow_project"]:
            return AssetNextAction(
                action="wait",
                reason=f"Abra o projeto do Flow {run['flow_project']} (escolhido ao iniciar a fila). Nada foi enviado.",
            )
        by_code = {i.code: i for i in export.items}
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
            return AssetNextAction(action="send", task=_task(db, store, conn, row))
        for item in conn.execute(
            "SELECT * FROM asset_run_items WHERE run_id = ? AND state IN ('waiting', 'retry') ORDER BY position",
            (run["id"],),
        ).fetchall():
            used = conn.execute(
                "SELECT COUNT(*) FROM asset_attempts WHERE run_item_id = ? AND state <> 'abandoned'",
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
                 dumps(_references_for(export_item)), now, now),
            )  # fmt: skip
            conn.execute("UPDATE asset_run_items SET state = 'waiting' WHERE id = ?", (item["id"],))
            row = conn.execute("SELECT * FROM asset_attempts WHERE id = ?", (attempt_id,)).fetchone()
            return AssetNextAction(action="send", task=_task(db, store, conn, row))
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
        assets, roots = _assets(conn, run["project_id"])
        data = _asset_bytes(store, assets, roots, ref["asset_id"])
    if data is None or hashlib.sha256(data).hexdigest() != ref["sha256"]:
        raise InvalidOperation(
            f"A imagem de apoio de “{ref['entity_name']}” sumiu ou mudou.", code="reference_changed"
        )
    return data, inspect_image(data).mime_type


ALLOWED_FROM: dict[str, set[str]] = {
    "checking": {"claimed", "checking"},
    "attaching": {"checking", "attaching"},
    "ready_to_send": {"attaching"},
    "sending": {"ready_to_send"},
    "sent": {"sending"},
    "confirmed": {"sending", "sent"},
    "generating": {"sending", "sent", "confirmed"},
    "failed": {"sending", "sent", "confirmed", "generating"},
    "uncertain": {"sending", "sent", "confirmed", "generating", "retrieving"},
    "error": set(ASSET_PRE_SEND) | set(ASSET_IN_FLIGHT),
}


def _norm_model(text: str | None) -> str:
    return " ".join(str(text or "").split()).casefold()


def settings_differences(expected: AgentSettings, seen: dict | None) -> list[str]:
    """O que difere entre o esperado e o lido no Flow (lista vazia = confere). Função pura."""
    if not seen:
        return ["não consegui ler as configurações do agente"]
    out: list[str] = []
    if seen.get("aspect") != expected.aspect:
        out.append(f"formato {seen.get('aspect') or '?'} (esperado {expected.aspect})")
    if seen.get("count") != expected.count:
        out.append(f"quantidade x{seen.get('count') or '?'} (esperado x{expected.count})")
    if _norm_model(seen.get("model")) != _norm_model(expected.model):
        out.append(f"modelo {seen.get('model') or '?'} (esperado {expected.model})")
    return out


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
    export_cache: dict[str, AssetExportView] = {}

    def export_of(run: sqlite3.Row) -> AssetExportView:
        if run["id"] not in export_cache:
            export_cache[run["id"]] = _export_view(db, store, run["project_id"], run["export_id"])
        return export_cache[run["id"]]

    if event.state == "ready_to_send":  # a conferência lê os pacotes (fora da transação de escrita)
        with db.read() as conn:
            _, run = _item_run(conn, _attempt(conn, attempt_id, link_id))
        export_of(run)
    with db.transaction() as conn:
        attempt = _attempt(conn, attempt_id, link_id)
        state = attempt["state"]
        item, run = _item_run(conn, attempt)
        label = ASSET_ATTEMPT_LABELS.get(event.state, event.state)
        if state == event.state:
            return AssetEventAnswer(ok=True, state=state)
        if state in ASSET_FINAL or state not in ALLOWED_FROM[event.state]:
            return AssetEventAnswer(
                ok=False, state=state, abort=True,
                message=f"A tentativa está “{ASSET_ATTEMPT_LABELS[state]}”; “{label}” não vale agora. Não envie.",
            )  # fmt: skip
        set_state = "UPDATE asset_attempts SET state = ?, message = ?, updated_at = ? WHERE id = ?"
        if event.state == "checking":
            conn.execute(set_state, ("checking", None, now, attempt_id))
            return AssetEventAnswer(ok=True, state="checking")
        if event.state == "attaching":
            expected = AgentSettings(**json.loads(run["expected_settings_json"]))
            differences = settings_differences(expected, event.settings_seen)
            conn.execute(
                "UPDATE asset_attempts SET settings_seen_json = ? WHERE id = ?",
                (dumps(event.settings_seen) if event.settings_seen else None, attempt_id),
            )
            if differences:
                message = ("As configurações do agente no Flow não conferem: " + "; ".join(differences) + ". Ajuste no "
                           "Flow (Configurações do agente → Salvar) e inicie a fila de novo. Nada foi enviado.")  # fmt: skip
                _finish(conn, conn.execute("SELECT * FROM asset_attempts WHERE id = ?", (attempt_id,)).fetchone(),
                        "abandoned", message, now, stage="configuracoes",
                        pause="Configurações do agente diferentes do esperado. Nada foi enviado.")  # fmt: skip
                conn.execute("UPDATE asset_run_items SET state = 'waiting' WHERE id = ?", (item["id"],))
                return AssetEventAnswer(ok=False, state="abandoned", abort=True, message=message)
            conn.execute(set_state, ("attaching", None, now, attempt_id))
            return AssetEventAnswer(ok=True, state="attaching")
        if event.state == "ready_to_send":
            refs = json.loads(attempt["references_json"])
            seen = sorted(
                (int(a.get("index", -1)), str(a.get("sha256") or "")) for a in (event.attached or [])
            )
            wanted = sorted((r["index"], r["sha256"]) for r in refs)
            if seen != wanted:
                message = (f"As imagens de apoio no Flow não conferem: esperadas {len(wanted)}, confirmadas {len(seen)}. "
                           "Nada foi enviado; confira a caixa do comando e tente de novo.")  # fmt: skip
                _finish(conn, attempt, "error", message, now, stage="anexos",
                        pause="Imagens de apoio não confirmadas no Flow. Nada foi enviado.")  # fmt: skip
                return AssetEventAnswer(ok=False, state="error", abort=True, message=message)
            export = export_of(run)
            reason = _problems(conn, store, run["project_id"], export,
                               next((i for i in export.items if i.code == item["item_code"]), None))  # fmt: skip
            if reason:
                _block(conn, item, attempt_id, reason, now)
                return AssetEventAnswer(ok=False, state="abandoned", abort=True, message=reason)
            conn.execute(
                "UPDATE asset_attempts SET state = 'ready_to_send', attached_json = ?, updated_at = ? WHERE id = ?",
                (dumps(event.attached), now, attempt_id),
            )
            return AssetEventAnswer(ok=True, state="ready_to_send")
        if event.state == "sending":
            if not event.flow_project or event.user_messages_before is None:
                return AssetEventAnswer(
                    ok=False, state=state, abort=True,
                    message="Falta o projeto do Flow ou a contagem de mensagens de antes do envio. Não envie.",
                )  # fmt: skip
            if event.flow_project != run["flow_project"]:
                message = (f"O envio seria no projeto do Flow {event.flow_project}, mas a fila é do projeto "
                           f"{run['flow_project']}. Nada foi enviado.")  # fmt: skip
                _finish(conn, attempt, "abandoned", message, now,
                        pause="Projeto do Flow diferente do escolhido. Nada foi enviado.")  # fmt: skip
                conn.execute("UPDATE asset_run_items SET state = 'waiting' WHERE id = ?", (item["id"],))
                return AssetEventAnswer(ok=False, state="abandoned", abort=True, message=message)
            if run["status"] != "running":
                _finish(conn, attempt, "abandoned", "A fila foi pausada antes do envio: nada foi gasto.", now)
                conn.execute("UPDATE asset_run_items SET state = 'waiting' WHERE id = ?", (item["id"],))
                return AssetEventAnswer(
                    ok=False, state="abandoned", abort=True, message="A fila não está em andamento."
                )
            conn.execute(
                "UPDATE asset_attempts SET state = 'sending', may_have_spent = 1, flow_project = ?, "
                "user_messages_before = ?, submitted_at = ?, updated_at = ? WHERE id = ?",
                (event.flow_project, event.user_messages_before, now, now, attempt_id),
            )
            return AssetEventAnswer(ok=True, state="sending")
        if event.state == "confirmed":
            conn.execute(
                "UPDATE asset_attempts SET state = 'confirmed', confirmed_at = ?, message = ?, updated_at = ? WHERE id = ?",
                (now, event.message, now, attempt_id),
            )
            return AssetEventAnswer(ok=True, state="confirmed")
        if event.state in ("sent", "generating"):
            conn.execute(set_state, (event.state, event.message, now, attempt_id))
            return AssetEventAnswer(ok=True, state=event.state)
        if event.state == "failed":
            message = f"O Flow recusou ou falhou: {event.message or 'sem motivo informado'}."
            _finish(conn, attempt, "failed", message, now, pause="O Flow recusou um pedido. Veja o item.")
            return AssetEventAnswer(ok=True, state="failed", message=message)
        if event.state == "uncertain":
            message = (f"{event.message or 'Sem confirmação do resultado.'} Pode ter gerado (e gasto crédito). Nada foi "
                       "reenviado: procure de novo ou peça outra tentativa.")  # fmt: skip
            _finish(
                conn, attempt, "uncertain", message, now, pause="Um envio ficou sem resultado confirmado."
            )
            return AssetEventAnswer(ok=True, state="uncertain", message=message)
        spent = state not in ASSET_PRE_SEND
        message = (event.message or "Erro na extensão.") + ("" if spent else " Nada foi enviado ao Flow.")
        _finish(conn, attempt, "error", message, now, stage=state, pause="Erro na extensão. Veja o item.")
        return AssetEventAnswer(ok=True, state="error", message=message)


def report_options(
    db: Database, link_id: str, attempt_id: str, report: AssetOptionsReport
) -> AssetOptionsDecision:
    """Opções da bolha de resposta logo depois da nossa mensagem: TODAS pertencem a esta tentativa."""
    now = utc_now()
    with db.transaction() as conn:
        attempt = _attempt(conn, attempt_id, link_id)
        state = attempt["state"]
        assigned = conn.execute(
            "SELECT * FROM asset_attempt_options WHERE attempt_id = ? ORDER BY ordinal", (attempt_id,)
        ).fetchall()
        if assigned:
            pending = [r["option_key"] for r in assigned if r["result_id"] is None]
            if pending and state in ASSET_IN_FLIGHT and state not in ("retrieving", "importing"):
                conn.execute(
                    "UPDATE asset_attempts SET state = 'retrieving', updated_at = ? WHERE id = ?",
                    (now, attempt_id),
                )
                state = "retrieving"
            return AssetOptionsDecision(decision="download", keys=pending, state=state,
                                        message="Opções já decididas." + ("" if pending else " Todas já chegaram."))  # fmt: skip
        if state not in ("sending", "sent", "confirmed", "generating"):
            raise InvalidOperation(f"A tentativa está “{ASSET_ATTEMPT_LABELS[state]}”: não aceita opções agora.",
                                   code="attempt_state")  # fmt: skip
        seen_options = {o.key: o for o in report.options}
        differ = [k for k, o in seen_options.items() if o.history == "difere"]
        keys = [k for k in seen_options if k not in differ][:MAX_OPTIONS]
        if report.agent_done and seen_options and not keys:
            message = (f"As {len(differ)} opção(ões) da resposta têm, no histórico da página da mídia, um texto diferente "
                       "do nosso: não foram importadas.")  # fmt: skip
            _finish(conn, attempt, "uncertain", message + " Nada foi reenviado.", now,
                    pause="As opções não conferem com o texto enviado.")  # fmt: skip
            return AssetOptionsDecision(decision="uncertain", state="uncertain", message=message)
        if not keys or not report.agent_done:
            if report.final:
                message = ("O agente não devolveu opções de imagem logo depois da nossa mensagem"
                           + (f" (resposta: “{report.agent_text[:200]}”)" if report.agent_text else "")
                           + " e o tempo de espera acabou.")  # fmt: skip
                _finish(conn, attempt, "uncertain", message + " Pode ter gerado; nada foi reenviado.", now,
                        pause="Um envio ficou sem opções confirmadas.")  # fmt: skip
                return AssetOptionsDecision(decision="uncertain", state="uncertain", message=message)
            conn.execute(
                "UPDATE asset_attempts SET state = 'generating', updated_at = ? WHERE id = ?",
                (now, attempt_id),
            )
            return AssetOptionsDecision(decision="wait", state="generating",
                                        message=f"{len(keys)} opção(ões) até agora; esperando o agente terminar.")  # fmt: skip
        for ordinal, key in enumerate(keys, start=1):
            conn.execute(
                "INSERT INTO asset_attempt_options (attempt_id, option_key, ordinal, created_at) VALUES (?, ?, ?, ?)",
                (attempt_id, key, ordinal, now),
            )
        proofs = {k: seen_options[k].history for k in keys}
        confirmed = sum(1 for v in proofs.values() if v == "confere")
        message = (f"{len(keys)} opção(ões) na resposta do agente a este envio; segunda prova (histórico da mídia): "
                   f"{confirmed} confere(m), {len(keys) - confirmed} indisponível(is)"
                   + (f"; {len(differ)} com texto diferente ficaram de fora" if differ else "") + ".")  # fmt: skip
        conn.execute("UPDATE asset_attempts SET state = 'retrieving', message = ?, updated_at = ? WHERE id = ?",
                     (message, now, attempt_id))  # fmt: skip
        return AssetOptionsDecision(decision="download", keys=keys, state="retrieving", message=message)


def deliver_option(db: Database, store: MediaStore, link_id: str, attempt_id: str, option_key: str,
                   raw: bytes) -> AssetDelivered:  # fmt: skip
    """Recebe o ARQUIVO INTEIRO de uma opção e importa como tentativa do item. Repetir não duplica."""
    now = utc_now()
    with db.transaction() as conn:
        attempt = _attempt(conn, attempt_id, link_id)
        option = conn.execute(
            "SELECT * FROM asset_attempt_options WHERE attempt_id = ? AND option_key = ?",
            (attempt_id, option_key),
        ).fetchone()
        if option is None:
            raise InvalidOperation(
                "Esta opção não foi atribuída a esta tentativa.", code="option_not_assigned"
            )
        remaining = conn.execute(
            "SELECT COUNT(*) FROM asset_attempt_options WHERE attempt_id = ? AND result_id IS NULL",
            (attempt_id,),
        ).fetchone()[0]
        if option["result_id"] is not None:
            return AssetDelivered(file_name=option["file_name"], result_id=option["result_id"], created=False,
                                  remaining=remaining)  # fmt: skip
        if attempt["state"] not in ("retrieving", "importing"):
            raise InvalidOperation(f"A tentativa está “{ASSET_ATTEMPT_LABELS[attempt['state']]}”: não recebe arquivos.",
                                   code="attempt_state")  # fmt: skip
        item, run = _item_run(conn, attempt)
        code = _export_code(conn, run["export_id"])
        export_id = run["export_id"]
        settings_seen = json.loads(attempt["settings_seen_json"] or "{}")
        conn.execute(
            "UPDATE asset_attempts SET state = 'importing', updated_at = ? WHERE id = ?", (now, attempt_id)
        )
    try:
        info = inspect_image(raw)
        if max(info.width, info.height) <= 512:
            raise InvalidOperation(
                f"Chegou a prévia ({info.width}×{info.height}), não o arquivo inteiro.",
                code="preview_not_full",
            )
        with db.read() as conn:
            number = conn.execute(
                "SELECT COALESCE(MAX(attempt), 0) + 1 FROM asset_results WHERE export_id = ? AND item_code = ?",
                (export_id, item["item_code"]),
            ).fetchone()[0]
        name = f"AL-{code}-{item['item_code']}_tentativa{number}{info.extension}"
        imported = import_asset_result(
            db, store, run["project_id"], raw, name, ACTOR, model=settings_seen.get("model")
        )
    except (
        Exception
    ) as exc:  # qualquer falha fecha a tentativa com o motivo (nunca fica presa em “importando”)
        detail = exc.message if isinstance(exc, InvalidOperation) else f"{type(exc).__name__}: {exc}"
        with db.transaction() as conn:
            row = conn.execute("SELECT * FROM asset_attempts WHERE id = ?", (attempt_id,)).fetchone()
            _finish(conn, row, "error", f"A importação recusou o arquivo do Flow: {detail}", utc_now(),
                    stage="importing", pause="A importação de uma opção falhou. Veja o item.")  # fmt: skip
        raise
    with db.transaction() as conn:
        result_id = imported.result_id
        row = conn.execute("SELECT original_name FROM asset_results WHERE id = ?", (result_id,)).fetchone()
        name = row["original_name"] if row and row["original_name"] else name
        conn.execute(
            "UPDATE asset_attempt_options SET result_id = ?, file_name = ?, sha256 = ? WHERE attempt_id = ? AND "
            "option_key = ?",
            (result_id, name, hashlib.sha256(raw).hexdigest(), attempt_id, option_key),
        )
        conn.execute(
            "UPDATE asset_attempts SET state = 'retrieving', updated_at = ? WHERE id = ?",
            (utc_now(), attempt_id),
        )
        remaining = conn.execute(
            "SELECT COUNT(*) FROM asset_attempt_options WHERE attempt_id = ? AND result_id IS NULL",
            (attempt_id,),
        ).fetchone()[0]
    return AssetDelivered(file_name=name, result_id=result_id, created=imported.created, remaining=remaining)


def finish_attempt(db: Database, link_id: str, attempt_id: str) -> AssetEventAnswer:
    """A extensão terminou: só vira concluído se TODAS as opções atribuídas chegaram e foram importadas."""
    now = utc_now()
    with db.transaction() as conn:
        attempt = _attempt(conn, attempt_id, link_id)
        if attempt["state"] in ASSET_FINAL:
            return AssetEventAnswer(ok=attempt["state"] == "done", state=attempt["state"])
        rows = conn.execute(
            "SELECT * FROM asset_attempt_options WHERE attempt_id = ?", (attempt_id,)
        ).fetchall()
        missing = [r for r in rows if r["result_id"] is None]
        if not rows or missing:
            message = (f"Recuperação incompleta: {len(missing)} de {len(rows)} opção(ões) não chegaram ao estúdio."
                       if rows else "Nenhuma opção foi atribuída a esta tentativa.")  # fmt: skip
            _finish(conn, attempt, "error", message, now, stage="retrieving",
                    pause="A recuperação de opções ficou incompleta. Veja o item.")  # fmt: skip
            return AssetEventAnswer(ok=False, state="error", message=message)
        _, run = _item_run(conn, attempt)
        _finish(conn, attempt, "done",
                f"{len(rows)} opção(ões) importada(s) como tentativas: revise na tela da cena.", now)  # fmt: skip
        record_history(conn, run["project_id"], "asset_run_attempt_done",
                       f"{len(rows)} opção(ões) do Flow importadas: " + ", ".join(r["file_name"] for r in rows) + ".",
                       ACTOR, subject_type="asset_run", subject_id=run["id"], now=now)  # fmt: skip
        return AssetEventAnswer(ok=True, state="done")
