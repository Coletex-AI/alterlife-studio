"""Leitura do storyboard e da transcrição com estados de revisão derivados.

Os vínculos bloco→fala não são gravados: são as falas cujo intervalo se sobrepõe ao do bloco
(como no piloto). Assim uma fala que atravessa um limite continua sendo um único registro.
"""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from dataclasses import dataclass

from ..domain.errors import NotFound
from ..domain.models import (
    AggregateReview,
    BlockView,
    BoundaryKind,
    DecisionInfo,
    ReviewState,
    SegmentView,
    SubjectType,
)
from ..domain.partition import coverage_problems
from ..domain.revisions import derive_aggregate_review, derive_item_review


def project_row(conn: sqlite3.Connection, project_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    if row is None:
        raise NotFound("Projeto não encontrado.", project_id=project_id)
    return row


_DECISIONS = {
    # (filtro, tem a tabela lateral do tipo de ator?) → consulta fixa
    (
        "project",
        True,
    ): "SELECT a.*, k.actor_kind AS real_kind FROM approvals a LEFT JOIN decision_actor_kinds k "
    "ON k.decision_id = a.id WHERE a.project_id = ? ORDER BY a.seq",
    (
        "project",
        False,
    ): "SELECT a.*, NULL AS real_kind FROM approvals a WHERE a.project_id = ? ORDER BY a.seq",
    (
        "subject",
        True,
    ): "SELECT a.*, k.actor_kind AS real_kind FROM approvals a LEFT JOIN decision_actor_kinds k "
    "ON k.decision_id = a.id WHERE a.subject_type = ? AND a.subject_id = ? ORDER BY a.seq",
    ("subject", False): "SELECT a.*, NULL AS real_kind FROM approvals a "
    "WHERE a.subject_type = ? AND a.subject_id = ? ORDER BY a.seq",
}


def approval_source(conn: sqlite3.Connection) -> str:
    """Aprovações efetivas; histórico físico continua imutável. Bancos anteriores à 0050 não têm desfazer."""
    return "active_approvals" if conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'view' AND name = 'active_approvals'"
    ).fetchone() else "approvals"


def _decisions_sql(conn: sqlite3.Connection, by: str) -> str:
    """Decisões com o tipo real do ator (agente/usuário). Sem registro (decisão antiga ou banco antes da 0016): "not_recorded"."""
    has_kinds = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'decision_actor_kinds'"
    ).fetchone()
    return _DECISIONS[(by, has_kinds is not None)].replace("FROM approvals ", f"FROM {approval_source(conn)} ")


def decisions_by_subject(
    conn: sqlite3.Connection, project_id: str
) -> dict[tuple[str, str], list[DecisionInfo]]:
    grouped: dict[tuple[str, str], list[DecisionInfo]] = defaultdict(list)
    rows = conn.execute(_decisions_sql(conn, "project"), (project_id,))
    for row in rows:
        grouped[(row["subject_type"], row["subject_id"])].append(
            DecisionInfo(
                id=row["id"],
                decision=row["decision"],
                subject_revision=row["subject_revision"],
                actor_name=row["actor_name"],
                actor_kind=row["real_kind"] or "not_recorded",
                note=row["note"],
                created_at=row["created_at"],
            )
        )
    return grouped


def subject_decisions(conn: sqlite3.Connection, subject_type: str, subject_id: str) -> list[DecisionInfo]:
    rows = conn.execute(
        _decisions_sql(conn, "subject"),
        (subject_type, subject_id),
    )
    return [
        DecisionInfo(
            id=row["id"],
            decision=row["decision"],
            subject_revision=row["subject_revision"],
            actor_name=row["actor_name"],
            actor_kind=row["real_kind"] or "not_recorded",
            note=row["note"],
            created_at=row["created_at"],
        )
        for row in rows
    ]


def active_blocks(conn: sqlite3.Connection, project_id: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM storyboard_blocks WHERE project_id = ? AND deleted = 0 ORDER BY source_start_us, source_end_us",
        (project_id,),
    ).fetchall()


def active_segments(conn: sqlite3.Connection, project_id: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM transcript_segments WHERE project_id = ? AND deleted = 0 ORDER BY start_us, end_us, source_index",
        (project_id,),
    ).fetchall()


def storyboard_coverage(conn: sqlite3.Connection, block_rows: list[sqlite3.Row]) -> list[str]:
    """Trechos do vídeo fora dos blocos ativos (a partição precisa ir de 0 à duração da mídia)."""
    if not block_rows:
        return []
    media = conn.execute(
        "SELECT duration_us FROM source_media WHERE id = ?", (block_rows[0]["source_media_id"],)
    ).fetchone()
    # sqlite3.Row: “in row” procura entre os VALORES; as colunas estão em .keys() (banco antes da 0033 não as tem).
    if media is None and "planned_source_id" in block_rows[0].keys() and block_rows[0]["planned_source_id"]:  # noqa: SIM118
        # Obra autoral: a partição vai de 0 à duração planejada (soma das cenas).
        media = conn.execute(
            "SELECT duration_us FROM planned_sources WHERE id = ?", (block_rows[0]["planned_source_id"],)
        ).fetchone()
    if media is None:
        return []
    intervals = [(row["source_start_us"], row["source_end_us"]) for row in block_rows]
    return coverage_problems(intervals, media["duration_us"])


@dataclass
class StoryboardState:
    blocks: list[BlockView]
    segments: list[SegmentView]
    storyboard_review: AggregateReview
    transcript_review: AggregateReview


def build_state(conn: sqlite3.Connection, project: sqlite3.Row) -> StoryboardState:
    project_id = project["id"]
    decisions = decisions_by_subject(conn, project_id)
    block_rows = active_blocks(conn, project_id)
    segment_rows = active_segments(conn, project_id)

    links: dict[str, list[str]] = {}
    segment_blocks: dict[str, list[str]] = defaultdict(list)
    for block in block_rows:
        ids = [
            seg["id"]
            for seg in segment_rows
            if seg["start_us"] < block["source_end_us"] and seg["end_us"] > block["source_start_us"]
        ]
        links[block["id"]] = ids
        for segment_id in ids:
            segment_blocks[segment_id].append(block["id"])

    blocks = []
    for position, row in enumerate(block_rows, start=1):
        review = derive_item_review(
            row["revision"],
            ReviewState(row["base_state"]),
            decisions.get((SubjectType.STORYBOARD_BLOCK.value, row["id"]), []),
        )
        blocks.append(
            BlockView(
                id=row["id"],
                position=position,
                original_label=row["original_label"],
                revision=row["revision"],
                title=row["title"],
                source_start_us=row["source_start_us"],
                source_end_us=row["source_end_us"],
                observed_visual=row["observed_visual"],
                narrative_inference=row["narrative_inference"],
                uncertainty_notes=row["uncertainty_notes"],
                boundary_kind=BoundaryKind(row["boundary_kind"]),
                frame_asset_ids=json.loads(row["frame_asset_ids_json"]),
                transcript_segment_ids=links[row["id"]],
                review=review,
                updated_at=row["updated_at"],
                scene_key=row["scene_key"] if "scene_key" in row.keys() else None,  # noqa: SIM118 - sqlite3.Row
            )
        )

    segments = []
    for position, row in enumerate(segment_rows, start=1):
        review = derive_item_review(
            row["revision"],
            ReviewState(row["base_state"]),
            decisions.get((SubjectType.TRANSCRIPT_SEGMENT.value, row["id"]), []),
        )
        owners = segment_blocks.get(row["id"], [])
        segments.append(
            SegmentView(
                id=row["id"],
                position=position,
                source_index=row["source_index"],
                revision=row["revision"],
                start_us=row["start_us"],
                end_us=row["end_us"],
                text=row["text"],
                speaker_label=row["speaker_label"],
                source_method=row["source_method"],
                review=review,
                block_ids=owners,
                crosses_boundary=len(owners) > 1,
                updated_at=row["updated_at"],
                line_key=row["line_key"] if "line_key" in row.keys() else None,  # noqa: SIM118 - sqlite3.Row
            )
        )

    storyboard_review = derive_aggregate_review(
        SubjectType.STORYBOARD,
        project_id,
        project["storyboard_revision"],
        [b.review.state for b in blocks],
        decisions.get((SubjectType.STORYBOARD.value, project_id), []),
        problems=storyboard_coverage(conn, block_rows),
    )
    transcript_review = derive_aggregate_review(
        SubjectType.TRANSCRIPT,
        project_id,
        project["transcript_revision"],
        [s.review.state for s in segments],
        decisions.get((SubjectType.TRANSCRIPT.value, project_id), []),
    )
    return StoryboardState(blocks, segments, storyboard_review, transcript_review)
