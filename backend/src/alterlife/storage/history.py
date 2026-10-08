"""Histórico do projeto: eventos imutáveis com resumo legível, autor e detalhes.

O agente do pedido (cabeçalho ``X-Alterlife-Agente``, F2-24) entra nos detalhes como ``agent`` quando informado.
"""

from __future__ import annotations

import sqlite3

from ..request_agent import current_agent
from .database import dumps, utc_now


def record_history(
    conn: sqlite3.Connection,
    project_id: str,
    event_kind: str,
    summary: str,
    actor: str,
    *,
    subject_type: str | None = None,
    subject_id: str | None = None,
    subject_revision: int | None = None,
    details: dict | None = None,
    now: str | None = None,
) -> None:
    agent = current_agent()
    if agent and "agent" not in (details or {}):
        details = {**(details or {}), "agent": agent}
    conn.execute(
        "INSERT INTO history (project_id, event_kind, subject_type, subject_id, subject_revision, summary, "
        "details_json, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            project_id,
            event_kind,
            subject_type,
            subject_id,
            subject_revision,
            summary,
            dumps(details or {}),
            actor,
            now or utc_now(),
        ),
    )
