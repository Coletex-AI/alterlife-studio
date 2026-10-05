"""Origem de um projeto: vídeo (mídia física), obra autoral (origem planejada) ou vazio (nenhuma das duas ainda).

Toda a obra autoral passa por aqui para saber a duração da linha do tempo e se uma edição direta é permitida, em vez
de cada consumidor adivinhar pela ausência de mídia."""

from __future__ import annotations

import sqlite3

from ..domain.authored import OriginKind
from ..domain.errors import InvalidOperation, NotFound


def project_origin(conn: sqlite3.Connection, project_id: str) -> OriginKind:
    if conn.execute("SELECT 1 FROM source_media WHERE project_id = ? LIMIT 1", (project_id,)).fetchone():
        return "video"
    try:
        if conn.execute("SELECT 1 FROM planned_sources WHERE project_id = ?", (project_id,)).fetchone():
            return "autoral"
    except sqlite3.OperationalError:  # banco ainda não migrado para a 0033 (leitura de teste de migração)
        return "vazio"
    return "vazio"


def planned_source(conn: sqlite3.Connection, project_id: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM planned_sources WHERE project_id = ?", (project_id,)).fetchone()


def timeline_duration_us(conn: sqlite3.Connection, project_id: str) -> int:
    """Duração da obra: a da mídia original (vídeo) ou a soma planejada (obra autoral)."""
    media = conn.execute(
        "SELECT duration_us FROM source_media WHERE project_id = ? AND role = 'original' ORDER BY created_at LIMIT 1",
        (project_id,),
    ).fetchone()
    if media is not None:
        return media["duration_us"]
    planned = planned_source(conn, project_id)
    if planned is not None:
        return planned["duration_us"]
    raise NotFound("Este projeto ainda não tem vídeo nem roteiro autoral aprovado.", code="no_media")


def ensure_not_authored(conn: sqlite3.Connection, project_id: str, what: str) -> None:
    """Guarda única das edições diretas (D-P3): na obra autoral, a história vem do roteiro autoral aprovado."""
    if project_origin(conn, project_id) == "autoral":
        raise InvalidOperation(
            f"{what}: nesta obra autoral as cenas, as falas e os itens de cada cena vêm do Roteiro autoral aprovado. "
            "Proponha a mudança no Roteiro autoral (nada foi gravado).",
            code="authored_owned",
        )


def ensure_not_authored_block(conn: sqlite3.Connection, block_id: str, what: str) -> None:
    row = conn.execute("SELECT project_id FROM storyboard_blocks WHERE id = ?", (block_id,)).fetchone()
    if row is not None:
        ensure_not_authored(conn, row["project_id"], what)


def ensure_not_authored_segment(conn: sqlite3.Connection, segment_id: str, what: str) -> None:
    row = conn.execute("SELECT project_id FROM transcript_segments WHERE id = ?", (segment_id,)).fetchone()
    if row is not None:
        ensure_not_authored(conn, row["project_id"], what)
