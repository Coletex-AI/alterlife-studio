"""Mídias do Flow por (projeto do Flow, conteúdo): a original gerada e as cópias enviadas, com uma preferida.

Na busca, todas as do grupo valem (mesmo conteúdo); a preferida só define a ordem. Versão nova (sha256 novo) começa sem
mídias; outro projeto do Flow não reaproveita. Nada aqui fala com o Flow.
"""

from __future__ import annotations

import json
import sqlite3
import uuid

from ..domain.errors import InvalidOperation, NotFound
from ..domain.flow_media import FlowMediaView
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history

RULE_GENERATED = "regra: original gerada pelo Flow"
RULE_FIRST_SENT = "regra: primeira enviada (sem original gerada)"
_ORDER = "ORDER BY preferred DESC, CASE origin WHEN 'gerada' THEN 0 ELSE 1 END, created_at, file_id"


def _view(row: sqlite3.Row) -> FlowMediaView:
    data = dict(row)
    data["preferred"] = bool(data["preferred"])
    raw = data.pop("last_search_json")
    data["last_search"] = json.loads(raw) if raw else None
    return FlowMediaView(**data)


def _row(conn: sqlite3.Connection, media_id: str) -> sqlite3.Row:
    return conn.execute("SELECT * FROM flow_media WHERE id = ?", (media_id,)).fetchone()


def media_group(conn: sqlite3.Connection, flow_project: str, sha256: str, account: dict | None = None) -> list[FlowMediaView]:
    """Mídias deste conteúdo/projeto; com conta conhecida, só as confirmadas nessa conta."""
    scope = ""
    params: tuple = (flow_project, sha256)
    if account is not None:
        scope = (" AND attempt_id IN (SELECT id FROM asset_attempts WHERE "
                 "json_extract(settings_seen_json, '$.conta_flow.indice') = ?)")
        params += (account["indice"],)
    rows = conn.execute(
        f"SELECT * FROM flow_media WHERE flow_project = ? AND sha256 = ?{scope} {_ORDER}",  # noqa: S608
        params,
    ).fetchall()
    return [_view(r) for r in rows]


def _make_preferred(conn: sqlite3.Connection, media_id: str, reason: str, actor: str | None) -> None:
    row = _row(conn, media_id)
    # Um índice único garante uma só preferida por grupo: primeiro desmarca, depois marca.
    conn.execute(
        "UPDATE flow_media SET preferred = 0 WHERE flow_project = ? AND sha256 = ?",
        (row["flow_project"], row["sha256"]),
    )
    conn.execute(
        "UPDATE flow_media SET preferred = 1, preference_reason = ?, preference_actor = ? WHERE id = ?",
        (reason, actor, media_id),
    )


def record_media(
    conn: sqlite3.Connection,
    *,
    project_id: str,
    flow_project: str,
    file_id: str,
    sha256: str,
    origin: str,
    source: str,
    now: str,
    attempt_id: str | None = None,
    result_id: str | None = None,
    edit_id: str | None = None,
    flow_title: str | None = None,
) -> FlowMediaView:
    """Registra (ou confirma) uma mídia. O mesmo id com outro conteúdo é recusado: o id do Flow identifica a mídia."""
    found = conn.execute(
        "SELECT * FROM flow_media WHERE flow_project = ? AND file_id = ?", (flow_project, file_id)
    ).fetchone()
    if found is not None:
        if found["sha256"] != sha256:
            raise InvalidOperation(
                f"O id {file_id} do Flow já está ligado a outra imagem (conteúdo {found['sha256'][:10]}…). Nada foi "
                "registrado; confira o anexo.",
                code="flow_media_conflict",
                file_id=file_id,
            )
        conn.execute(
            "UPDATE flow_media SET last_found_at = ?, flow_title = COALESCE(?, flow_title), "
            "edit_id = COALESCE(edit_id, ?), result_id = COALESCE(result_id, ?) WHERE id = ?",
            (now, flow_title, edit_id, result_id, found["id"]),
        )
        return _view(_row(conn, found["id"]))
    others = media_group(conn, flow_project, sha256)
    generated = next((m for m in others if m.origin == "gerada"), None)
    copy_of = None if origin == "gerada" else (generated or (others[0] if others else None))
    media_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO flow_media (id, project_id, flow_project, file_id, sha256, origin, copy_of, edit_id, flow_title, "
        "attempt_id, result_id, last_found_at, source, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            media_id,
            project_id,
            flow_project,
            file_id,
            sha256,
            origin,
            copy_of.file_id if copy_of else None,
            edit_id,
            flow_title,
            attempt_id,
            result_id,
            now,
            source,
            now,
        ),
    )
    if not others:
        _make_preferred(conn, media_id, RULE_GENERATED if origin == "gerada" else RULE_FIRST_SENT, None)
    elif origin == "gerada" and generated is None and not any(m.preference_actor for m in others):
        # A original apareceu depois das cópias e ninguém escolheu: pela regra, ela passa a preferida.
        _make_preferred(conn, media_id, RULE_GENERATED, None)
    return _view(_row(conn, media_id))


def mark_found(conn: sqlite3.Connection, flow_project: str, file_id: str, now: str) -> None:
    conn.execute(
        "UPDATE flow_media SET last_found_at = ? WHERE flow_project = ? AND file_id = ?",
        (now, flow_project, file_id),
    )


def record_search(conn: sqlite3.Connection, flow_project: str, sha256: str, search: dict, now: str) -> None:
    """Guarda a última busca do grupo (motivo, termos, candidatas). Não marca nada como perdido."""
    conn.execute(
        "UPDATE flow_media SET last_search_json = ? WHERE flow_project = ? AND sha256 = ?",
        (dumps({**search, "at": now}), flow_project, sha256),
    )


def set_preferred(db: Database, media_id: str, actor: str, note: str | None = None) -> FlowMediaView:
    now = utc_now()
    with db.transaction() as conn:
        row = _row(conn, media_id)
        if row is None:
            raise NotFound("Mídia do Flow não encontrada.", media_id=media_id)
        reason = f"escolha de {actor}" + (f": {note.strip()}" if note and note.strip() else "")
        _make_preferred(conn, media_id, reason, actor)
        record_history(
            conn,
            row["project_id"],
            "flow_media_preferred",
            f"Mídia preferida no Flow para a imagem {row['sha256'][:10]}…: {row['flow_title'] or row['file_id']} "
            f"({row['origin']}). {reason}.",
            actor,
            subject_type="flow_media",
            subject_id=media_id,
            now=now,
        )
        return _view(_row(conn, media_id))


def list_media(db: Database, project_id: str, sha256: str | None = None) -> list[FlowMediaView]:
    with db.read() as conn:
        if sha256 is None:
            rows = conn.execute(
                f"SELECT * FROM flow_media WHERE project_id = ? {_ORDER}",  # noqa: S608
                (project_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                f"SELECT * FROM flow_media WHERE project_id = ? AND sha256 = ? {_ORDER}",  # noqa: S608
                (project_id, sha256),
            ).fetchall()
        return [_view(r) for r in rows]
