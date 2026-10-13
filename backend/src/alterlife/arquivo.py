"""T67 — Arquivar pela tela, para todo tipo que a pessoa cria (Coletex, 12/10: "não tem nenhuma opção de remover nada").

Arquivar só tira o item das listas: nada é apagado e "Restaurar" devolve. Só a pessoa arquiva ou restaura
(o agente nunca exclui). Itens em andamento (vídeo enviado ao Flow, ficha gerando, voz em uso) não podem ser
arquivados: a mensagem diz o que fazer antes.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict

from .domain.errors import InvalidOperation, NotFound
from .request_agent import current_agent
from .storage.database import Database, utc_now
from .storage.history import record_history

Kind = Literal[
    "projeto", "influencer", "movimento", "pedido_video", "post", "publicacao", "ficha_gemini", "voz"
]

KIND_LABEL: dict[str, str] = {
    "projeto": "Projeto/episódio",
    "influencer": "Influencer",
    "movimento": "Vídeo de referência",
    "pedido_video": "Pedido de vídeo",
    "post": "Post",
    "publicacao": "Rascunho de publicação",
    "ficha_gemini": "Pedido de ficha (Gemini)",
    "voz": "Voz",
}


@dataclass(frozen=True)
class _Item:
    label: str
    project_id: str | None


def archived_ids(conn: sqlite3.Connection, kind: str) -> set[str]:
    return {
        r[0]
        for r in conn.execute(
            "SELECT item_id FROM archived_items WHERE kind = ? AND state = 'archived'", (kind,)
        )
    }


def is_archived(conn: sqlite3.Connection, kind: str, item_id: str) -> bool:
    return (
        conn.execute(
            "SELECT 1 FROM archived_items WHERE kind = ? AND item_id = ? AND state = 'archived'",
            (kind, item_id),
        ).fetchone()
        is not None
    )


def _block(message: str) -> InvalidOperation:
    return InvalidOperation(message, code="archive_blocked")


def _swaps_sent(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute("SELECT * FROM influencer_swaps WHERE state = 'sent'").fetchall()


def _people(row: sqlite3.Row) -> set[str]:
    return {p["entity_id"] for p in json.loads(row["intent_json"]).get("people", [])}


def _item(conn: sqlite3.Connection, kind: str, item_id: str) -> _Item:
    """Confere que existe e que pode sair das listas agora; devolve o nome para a tela e o histórico."""
    if kind == "projeto":
        row = conn.execute("SELECT id, name FROM projects WHERE id = ?", (item_id,)).fetchone()
        if row is None:
            raise NotFound("Projeto não encontrado.", project_id=item_id)
        if any(s["project_id"] == item_id for s in _swaps_sent(conn)):
            raise _block("Este projeto tem um vídeo enviado ao Flow. Espere voltar antes de arquivar.")
        if conn.execute(
            "SELECT 1 FROM asset_runs WHERE project_id = ? AND status IN ('queued', 'turn', 'running')",
            (item_id,),
        ).fetchone():
            raise _block(
                "A fila do Flow deste projeto está andando. Pause ou espere terminar antes de arquivar."
            )
        return _Item(row["name"], item_id)
    if kind == "influencer":
        row = conn.execute(
            "SELECT e.id, e.name, e.project_id FROM library_entities e WHERE e.id = ? AND EXISTS "
            "(SELECT 1 FROM influencer_profiles p WHERE p.entity_id = e.id)",
            (item_id,),
        ).fetchone()
        if row is None:
            raise NotFound("Influencer não encontrado.", entity_id=item_id)
        if any(item_id in _people(s) for s in _swaps_sent(conn)):
            raise _block(f"{row['name']} tem um vídeo enviado ao Flow. Espere voltar antes de arquivar.")
        return _Item(row["name"], row["project_id"])
    if kind == "movimento":
        row = conn.execute(
            "SELECT id, title, project_id FROM influencer_motions WHERE id = ?", (item_id,)
        ).fetchone()
        if row is None:
            raise NotFound("Vídeo de referência não encontrado.", motion_id=item_id)
        if any(json.loads(s["intent_json"]).get("motion_id") == item_id for s in _swaps_sent(conn)):
            raise _block("Este vídeo está num pedido enviado ao Flow. Espere voltar antes de arquivar.")
        return _Item(row["title"], row["project_id"])
    if kind == "pedido_video":
        row = conn.execute("SELECT * FROM influencer_swaps WHERE id = ?", (item_id,)).fetchone()
        if row is None:
            raise NotFound("Pedido de vídeo não encontrado.", request_id=item_id)
        if row["state"] == "sent":
            raise _block(
                "Este pedido já foi enviado ao Flow. Espere voltar (pronto ou falhou) antes de arquivar."
            )
        intent = json.loads(row["intent_json"])
        motion = conn.execute(
            "SELECT title FROM influencer_motions WHERE id = ?", (intent.get("motion_id"),)
        ).fetchone()
        return _Item(f"Pedido de vídeo · {motion['title'] if motion else row['id'][:8]}", row["project_id"])
    if kind == "post":
        row = conn.execute(
            "SELECT id, title, project_id FROM influencer_posts WHERE id = ?", (item_id,)
        ).fetchone()
        if row is None:
            raise NotFound("Post não encontrado.", post_id=item_id)
        if conn.execute(
            "SELECT 1 FROM influencer_swaps WHERE post_id = ? AND state = 'sent'", (item_id,)
        ).fetchone():
            raise _block("Este post tem um vídeo enviado ao Flow. Espere voltar antes de arquivar.")
        return _Item(row["title"] or "Post sem título", row["project_id"])
    if kind == "publicacao":
        row = conn.execute(
            "SELECT p.project_id, p.status, p.series, p.episode, j.name FROM publications p "
            "JOIN projects j ON j.id = p.project_id WHERE p.project_id = ?",
            (item_id,),
        ).fetchone()
        if row is None:
            raise NotFound("Rascunho de publicação não encontrado.", project_id=item_id)
        if row["status"] == "postado":
            raise _block("Já está registrado como postado; o registro da postagem fica.")
        return _Item(f"Publicação · {row['series'] or row['name']} ep. {row['episode']}", row["project_id"])
    if kind == "ficha_gemini":
        row = conn.execute(
            "SELECT id, name, state FROM gemini_web_sheets WHERE id = ?", (item_id,)
        ).fetchone()
        if row is None:
            raise NotFound("Pedido de ficha não encontrado.", sheet_id=item_id)
        if row["state"] == "queued":
            raise _block("Esta ficha ainda está na fila ou gerando. Cancele primeiro, depois arquive.")
        return _Item(row["name"], None)
    if kind == "voz":
        row = conn.execute("SELECT id, name FROM voices WHERE id = ?", (item_id,)).fetchone()
        if row is None:
            raise NotFound("Voz não encontrada.", voice_id=item_id)
        used = conn.execute(
            "SELECT e.name FROM character_voices c JOIN library_entities e ON e.id = c.entity_id "
            "WHERE c.voice_id = ? AND e.deleted = 0",
            (item_id,),
        ).fetchall()
        if used:
            raise _block(
                f"A voz {row['name']} está escolhida para {', '.join(r['name'] for r in used)}. Troque a voz antes."
            )
        return _Item(row["name"], None)
    raise InvalidOperation("Tipo que não se arquiva.", code="archive_kind")


def archive(db: Database, kind: str, item_id: str, actor: str) -> dict:
    with db.transaction() as conn:
        if is_archived(conn, kind, item_id):
            raise InvalidOperation("Já está arquivado.", code="archive_already")
        item = _item(conn, kind, item_id)
        now = utc_now()
        key = str(uuid4())
        conn.execute(
            "INSERT INTO archived_items (id, kind, item_id, project_id, label, state, archived_by, archived_at) "
            "VALUES (?, ?, ?, ?, ?, 'archived', ?, ?)",
            (key, kind, item_id, item.project_id, item.label, actor, now),
        )
        if item.project_id:
            record_history(conn, item.project_id, "item_archived", f"{KIND_LABEL[kind]} arquivado: {item.label} (nada apagado).",
                           actor, subject_type=kind, subject_id=item_id, now=now)  # fmt: skip
        return _view(conn.execute("SELECT * FROM archived_items WHERE id = ?", (key,)).fetchone())


def restore(db: Database, kind: str, item_id: str, actor: str) -> dict:
    with db.transaction() as conn:
        row = conn.execute(
            "SELECT * FROM archived_items WHERE kind = ? AND item_id = ? AND state = 'archived'",
            (kind, item_id),
        ).fetchone()
        if row is None:
            raise NotFound("Não está arquivado.", item_id=item_id)
        now = utc_now()
        conn.execute("UPDATE archived_items SET state = 'restored', restored_by = ?, restored_at = ? WHERE id = ?",
                     (actor, now, row["id"]))  # fmt: skip
        if (
            row["project_id"]
            and conn.execute("SELECT 1 FROM projects WHERE id = ?", (row["project_id"],)).fetchone()
        ):
            record_history(conn, row["project_id"], "item_restored", f"{KIND_LABEL[kind]} restaurado: {row['label']}.",
                           actor, subject_type=kind, subject_id=item_id, now=now)  # fmt: skip
        return _view(conn.execute("SELECT * FROM archived_items WHERE id = ?", (row["id"],)).fetchone())


def _view(row: sqlite3.Row) -> dict:
    return {
        "kind": row["kind"], "kind_label": KIND_LABEL.get(row["kind"], row["kind"]), "item_id": row["item_id"],
        "project_id": row["project_id"], "label": row["label"], "state": row["state"],
        "archived_by": row["archived_by"], "archived_at": row["archived_at"],
    }  # fmt: skip


def listing(db: Database) -> list[dict]:
    with db.read() as conn:
        return [_view(r) for r in conn.execute(
            "SELECT * FROM archived_items WHERE state = 'archived' ORDER BY archived_at DESC, id"
        )]  # fmt: skip


class ArchiveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Kind
    item_id: str


def register_routes(app, settings, db):
    def human() -> str:
        if settings.reviewer_kind != "human" or current_agent():
            raise InvalidOperation("Só a pessoa arquiva ou restaura.", code="archive_human_required")
        return settings.reviewer_name

    @app.get("/api/arquivados", tags=["arquivo"], operation_id="list_archived")
    def archived_list() -> list[dict]:
        return listing(db)

    @app.post("/api/arquivados", tags=["arquivo"], operation_id="archive_item")
    def archive_item(body: ArchiveRequest) -> dict:
        return archive(db, body.kind, body.item_id, human())

    @app.post("/api/arquivados/restaurar", tags=["arquivo"], operation_id="restore_item")
    def restore_item(body: ArchiveRequest) -> dict:
        return restore(db, body.kind, body.item_id, human())
