"""Gravação de decisões humanas (registros imutáveis) e o evento correspondente no histórico."""

from __future__ import annotations

import sqlite3
import uuid

from ..domain.models import Decision
from .history import record_history


def decision_summary(what: str, subject_revision: int, decision: Decision, actor: str, feminine: bool) -> str:
    if decision == Decision.REVOKED:
        return f"{what} (rev {subject_revision}): aprovação retirada por {actor}."
    word = {Decision.APPROVED: "aprovad", Decision.REJECTED: "rejeitad"}[decision]
    return f"{what} (rev {subject_revision}) {word}{'a' if feminine else 'o'} por {actor}."


def insert_decision(
    conn: sqlite3.Connection,
    *,
    project_id: str,
    subject_type: str,
    subject_id: str,
    subject_revision: int,
    decision: Decision,
    actor: str,
    note: str | None,
    summary: str,
    now: str,
) -> str:
    decision_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO approvals (id, project_id, subject_type, subject_id, subject_revision, decision, "
        "actor_kind, actor_name, note, created_at) VALUES (?, ?, ?, ?, ?, ?, 'human', ?, ?, ?)",
        (
            decision_id,
            project_id,
            subject_type,
            subject_id,
            subject_revision,
            decision.value,
            actor,
            note,
            now,
        ),
    )
    record_history(
        conn,
        project_id,
        "decision_recorded",
        summary,
        actor,
        subject_type=subject_type,
        subject_id=subject_id,
        subject_revision=subject_revision,
        details={"decision": decision.value, "note": note},
        now=now,
    )
    return decision_id
