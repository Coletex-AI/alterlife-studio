"""Decisões imutáveis; autoria humana ou de agente delegado é registrada na inserção."""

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
    delegation_id: str | None = None,
) -> str:
    decision_id = str(uuid.uuid4())
    sql = (
        "INSERT INTO approvals (id, project_id, subject_type, subject_id, subject_revision, decision, "
        "actor_kind, actor_name, note, created_at, approved_by_kind, delegation_id) "
        "VALUES (?, ?, ?, ?, ?, ?, 'human', ?, ?, ?, 'agent', ?)"
        if delegation_id else
        "INSERT INTO approvals (id, project_id, subject_type, subject_id, subject_revision, decision, "
        "actor_kind, actor_name, note, created_at) VALUES (?, ?, ?, ?, ?, ?, 'human', ?, ?, ?)"
    )
    conn.execute(sql, (
        decision_id, project_id, subject_type, subject_id, subject_revision, decision.value, actor, note, now,
    ) + ((delegation_id,) if delegation_id else ()))
    if delegation_id:
        conn.execute("INSERT INTO decision_actor_kinds (decision_id, actor_kind) VALUES (?, 'agent')", (decision_id,))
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
