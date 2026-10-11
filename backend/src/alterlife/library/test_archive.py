"""Ensaios sem uso: descobrir → propor → pessoa decide → restaurar sem perda de conteúdo."""
from __future__ import annotations

import re
import sqlite3
import unicodedata
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from ..domain.errors import InvalidOperation, NotFound
from ..request_agent import current_agent
from ..storage.database import Database, utc_now
from ..storage.history import record_history

TEST_NAME = re.compile(r"\b(teste(?:s)?|test|ensaio(?:s)?|smoke|e2e|juca)\b")


def _test_name(text: str) -> bool:
    normalized = "".join(c for c in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(c))
    return bool(TEST_NAME.search(normalized))


def candidates(conn: sqlite3.Connection, project_id: str | None = None) -> list[dict]:
    # Conservador: qualquer elenco (inclusive histórico), adaptação, cópia ou roteiro impede arquivar.
    rows = conn.execute(
        "SELECT e.id AS entity_id, e.project_id, e.name, e.revision, p.name AS project_name "
        "FROM library_entities e JOIN projects p ON p.id = e.project_id "
        "WHERE e.deleted = 0 AND (? IS NULL OR e.project_id = ?) "
        "AND NOT EXISTS (SELECT 1 FROM block_library_links l WHERE l.entity_id = e.id) "
        "AND NOT EXISTS (SELECT 1 FROM adaptation_roles r WHERE r.entity_id = e.id) "
        "AND NOT EXISTS (SELECT 1 FROM narrative_library_map m WHERE m.entity_id = e.id) "
        "AND NOT EXISTS (SELECT 1 FROM library_entity_origins o WHERE o.source_entity_id = e.id) "
        "AND NOT EXISTS (SELECT 1 FROM publications u WHERE u.project_id = e.project_id) "
        "AND NOT EXISTS (SELECT 1 FROM authored_scripts s WHERE s.project_id = e.project_id) "
        "AND NOT EXISTS (SELECT 1 FROM influencer_profiles i WHERE i.entity_id = e.id) "
        "AND NOT EXISTS (SELECT 1 FROM agent_requests a WHERE a.target_id = e.id AND a.state IN ('aberto', 'em_andamento')) "
        "ORDER BY p.name, e.name, e.id", (project_id, project_id),
    )
    result = []
    for row in rows:
        if _test_name(row["name"]) or _test_name(row["project_name"]):
            item = dict(row)
            item["reason"] = ("Nome de ensaio/teste" if _test_name(row["name"]) else "Projeto de ensaio/teste") + "; sem uso encontrado em episódio, elenco, adaptação ou cópia."
            result.append(item)
    return result


class SelectedItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    entity_id: str
    revision: int = Field(ge=1)


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[SelectedItem] = Field(min_length=1, max_length=500)


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_revision: int = Field(ge=1)
    decision: Literal["approved", "rejected"]


def propose(db: Database, selection: Selection, actor: str) -> list[dict]:
    with db.transaction() as conn:
        available = {r["entity_id"]: r for r in candidates(conn)}
        result = []
        for chosen in selection.items:
            item = available.get(chosen.entity_id)
            if item is None or item["revision"] != chosen.revision:
                raise InvalidOperation("Os candidatos mudaram; liste de novo antes de propor.", code="archive_stale")
            existing = conn.execute("SELECT * FROM library_test_archives WHERE entity_id = ? AND state = 'pending'", (chosen.entity_id,)).fetchone()
            if existing is not None:
                if existing["expected_revision"] != chosen.revision:
                    # A proposta antiga continua visível para recusar; não substituir silenciosamente.
                    raise InvalidOperation("Recuse a proposta antiga em Para aprovar antes de propor de novo.", code="archive_stale")
                result.append(dict(existing))
                continue
            key, now = str(uuid4()), utc_now()
            conn.execute("INSERT INTO library_test_archives (id, entity_id, expected_revision, reason, state, requested_by, created_at) VALUES (?, ?, ?, ?, 'pending', ?, ?)",
                         (key, chosen.entity_id, chosen.revision, item["reason"], actor, now))
            record_history(conn, item["project_id"], "library_archive_proposed", f"Arquivamento de {item['name']} proposto; aguarda a pessoa em Para aprovar.", actor, subject_type="library_entity", subject_id=chosen.entity_id, subject_revision=chosen.revision, now=now)
            result.append(dict(conn.execute("SELECT * FROM library_test_archives WHERE id = ?", (key,)).fetchone()))
        return result


def decide(db: Database, proposal_id: str, data: Decision, actor: str) -> dict:
    with db.transaction() as conn:
        row = conn.execute("SELECT a.*, e.project_id, e.name, e.revision, e.deleted FROM library_test_archives a JOIN library_entities e ON e.id = a.entity_id WHERE a.id = ?", (proposal_id,)).fetchone()
        if row is None:
            raise NotFound("Proposta de arquivamento não encontrada.")
        if row["state"] != "pending" or row["expected_revision"] != data.expected_revision:
            raise InvalidOperation("A proposta já foi decidida ou mudou.", code="archive_stale")
        approved = data.decision == "approved"
        if approved and (row["revision"] != data.expected_revision or row["entity_id"] not in {i["entity_id"] for i in candidates(conn)}):
            raise InvalidOperation("O item mudou ou passou a ter uso; nada foi arquivado. Recuse e liste de novo.", code="archive_stale")
        now = utc_now()
        if approved:
            # Não usar delete_entity: ele remove vínculos e muda a revisão. Aqui só se oculta o item sem uso.
            conn.execute("UPDATE library_entities SET deleted = 1 WHERE id = ?", (row["entity_id"],))
        state = "archived" if approved else "rejected"
        conn.execute("UPDATE library_test_archives SET state = ?, decided_by = ?, decided_at = ? WHERE id = ?", (state, actor, now, proposal_id))
        record_history(conn, row["project_id"], "library_test_archived" if approved else "library_archive_rejected", f"{row['name']}: {'arquivado (reversível, nada apagado)' if approved else 'arquivamento recusado'}.", actor, subject_type="library_entity", subject_id=row["entity_id"], subject_revision=row["revision"], now=now)
        return {"id": proposal_id, "state": state}


def restore(db: Database, proposal_id: str, actor: str) -> dict:
    with db.transaction() as conn:
        row = conn.execute("SELECT a.*, e.project_id, e.name, e.revision FROM library_test_archives a JOIN library_entities e ON e.id = a.entity_id WHERE a.id = ?", (proposal_id,)).fetchone()
        if row is None:
            raise NotFound("Arquivamento não encontrado.")
        if row["state"] != "archived":
            raise InvalidOperation("Este item não está arquivado.", code="archive_state")
        conn.execute("UPDATE library_entities SET deleted = 0 WHERE id = ?", (row["entity_id"],))
        conn.execute("UPDATE library_test_archives SET state = 'restored', decided_by = ?, decided_at = ? WHERE id = ?", (actor, utc_now(), proposal_id))
        record_history(conn, row["project_id"], "library_test_restored", f"{row['name']}: restaurado na Biblioteca, com as mesmas revisões, imagens e decisões.", actor, subject_type="library_entity", subject_id=row["entity_id"], subject_revision=row["revision"])
        return {"id": proposal_id, "state": "restored"}


def register_routes(app, settings, db):
    def human():
        if settings.reviewer_kind != "human" or current_agent():
            raise InvalidOperation("Só a pessoa pode confirmar ou restaurar arquivamentos.", code="archive_human_required")

    @app.get("/api/library/test-archive", tags=["biblioteca"], operation_id="list_test_archive")
    def listing(project_id: str | None = None) -> dict:
        with db.read() as conn:
            archived = [dict(r) for r in conn.execute("SELECT a.id, e.name, e.project_id, p.name AS project_name, a.decided_at FROM library_test_archives a JOIN library_entities e ON e.id = a.entity_id JOIN projects p ON p.id = e.project_id WHERE a.state = 'archived' AND (? IS NULL OR e.project_id = ?) ORDER BY p.name, e.name", (project_id, project_id))]
            return {"candidates": candidates(conn, project_id), "archived": archived}

    @app.post("/api/library/test-archive", tags=["biblioteca"], operation_id="propose_test_archive")
    def proposal(body: Selection) -> list[dict]:
        return propose(db, body, current_agent() or settings.reviewer_name)

    @app.post("/api/library/test-archive/{proposal_id}/decision", tags=["biblioteca"], operation_id="decide_test_archive")
    def decision(proposal_id: str, body: Decision) -> dict:
        human()
        return decide(db, proposal_id, body, settings.reviewer_name)

    @app.post("/api/library/test-archive/{proposal_id}/restore", tags=["biblioteca"], operation_id="restore_test_archive")
    def restoration(proposal_id: str) -> dict:
        human()
        return restore(db, proposal_id, settings.reviewer_name)
