"""Edição do storyboard e da transcrição, com histórico e aprovações humanas.

Regras:
- toda escrita confere a revisão esperada (conflito → nada é gravado);
- cada alteração cria uma nova revisão com instantâneo completo (histórico imutável);
- os blocos formam uma partição contínua do vídeo inteiro: o primeiro começa em 0, o último termina
  na duração, e mover o fim de um bloco move o início do seguinte (o vizinho também ganha nova
  revisão e sua aprovação fica desatualizada);
- o arquivo original do pacote nunca é reescrito: as edições vivem no banco.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from dataclasses import dataclass

from ..domain.errors import InvalidOperation, NotFound, RevisionConflict
from ..domain.models import (
    MIN_BLOCK_US,
    MIN_SEGMENT_US,
    AggregateReview,
    BlockPatch,
    BlockView,
    BoundaryKind,
    Decision,
    DecisionInfo,
    ReviewInfo,
    ReviewState,
    RevisionEntry,
    SegmentPatch,
    SegmentView,
    SubjectType,
)
from ..domain.revisions import (
    check_aggregate_decision,
    check_item_decision,
    check_revision,
    derive_item_review,
    is_repeated_decision,
)
from ..authored.origin import ensure_not_authored
from ..domain.timecode import format_seconds_ptbr
from ..library.service import copy_block_links, move_block_links
from ..projects.service import record_history
from ..storage.database import Database, dumps, utc_now
from .queries import active_blocks, active_segments, build_state, project_row, subject_decisions

BLOCK_FIELDS = (
    "title",
    "source_start_us",
    "source_end_us",
    "observed_visual",
    "narrative_inference",
    "uncertainty_notes",
    "boundary_kind",
    "frame_asset_ids",
)
SEGMENT_FIELDS = ("start_us", "end_us", "text", "speaker_label")
FIELD_LABELS = {
    "title": "título",
    "source_start_us": "início",
    "source_end_us": "fim",
    "observed_visual": "visual observado",
    "narrative_inference": "leitura narrativa",
    "uncertainty_notes": "incertezas",
    "boundary_kind": "tipo de limite",
    "frame_asset_ids": "frames candidatos",
    "start_us": "início",
    "end_us": "fim",
    "text": "texto",
    "speaker_label": "quem fala",
    "deleted": "exclusão",
}


# ------------------------------------------------------------------ utilitários


def _seconds(us: int) -> str:
    return f"{format_seconds_ptbr(us)} s"


def _labels(fields) -> str:
    return ", ".join(FIELD_LABELS.get(f, f) for f in fields)


def _block_state(row: sqlite3.Row) -> dict:
    return {
        "title": row["title"],
        "source_start_us": row["source_start_us"],
        "source_end_us": row["source_end_us"],
        "observed_visual": row["observed_visual"],
        "narrative_inference": row["narrative_inference"],
        "uncertainty_notes": row["uncertainty_notes"],
        "boundary_kind": row["boundary_kind"],
        "frame_asset_ids": json.loads(row["frame_asset_ids_json"]),
        "deleted": bool(row["deleted"]),
    }


def _segment_state(row: sqlite3.Row) -> dict:
    return {
        "start_us": row["start_us"],
        "end_us": row["end_us"],
        "text": row["text"],
        "speaker_label": row["speaker_label"],
        "deleted": bool(row["deleted"]),
    }


def _active_block(conn: sqlite3.Connection, block_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM storyboard_blocks WHERE id = ?", (block_id,)).fetchone()
    if row is None or row["deleted"]:
        raise NotFound("Bloco não encontrado (pode ter sido unido a outro).", block_id=block_id)
    return row


def _active_segment(conn: sqlite3.Connection, segment_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM transcript_segments WHERE id = ?", (segment_id,)).fetchone()
    if row is None or row["deleted"]:
        raise NotFound("Fala não encontrada (pode ter sido excluída).", segment_id=segment_id)
    return row


def _media_duration(conn: sqlite3.Connection, media_id: str) -> int:
    row = conn.execute("SELECT duration_us FROM source_media WHERE id = ?", (media_id,)).fetchone()
    if row is None:
        raise NotFound("Mídia de origem não encontrada.")
    return row["duration_us"]


def _check_item_revision(row: sqlite3.Row, expected: int, what: str) -> None:
    if row["revision"] != expected:
        raise RevisionConflict(
            f"{what} foi alterado (revisão atual {row['revision']}, esperada {expected}). "
            "Nada foi gravado; recarregue para ver a versão atual.",
            current_revision=row["revision"],
        )


def _block_label(position: int, title: str) -> str:
    return f"Bloco {position:02d} “{title}”"


def _write_block(
    conn: sqlite3.Connection,
    row: sqlite3.Row,
    state: dict,
    *,
    change_kind: str,
    changed: list[str],
    actor: str,
    note: str | None,
    now: str,
) -> int:
    revision = row["revision"] + 1
    conn.execute(
        "UPDATE storyboard_blocks SET title = ?, source_start_us = ?, source_end_us = ?, observed_visual = ?, "
        "narrative_inference = ?, uncertainty_notes = ?, boundary_kind = ?, frame_asset_ids_json = ?, "
        "base_state = ?, revision = ?, deleted = ?, updated_at = ? WHERE id = ? AND revision = ?",
        (
            state["title"],
            state["source_start_us"],
            state["source_end_us"],
            state["observed_visual"],
            state["narrative_inference"],
            state["uncertainty_notes"],
            state["boundary_kind"],
            dumps(state["frame_asset_ids"]),
            ReviewState.DRAFT.value,
            revision,
            1 if state["deleted"] else 0,
            now,
            row["id"],
            row["revision"],
        ),
    )
    conn.execute(
        "INSERT INTO storyboard_block_revisions (block_id, revision, change_kind, changed_fields_json, "
        "snapshot_json, actor, note, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (row["id"], revision, change_kind, dumps(changed), dumps(state), actor, note, now),
    )
    return revision


def _insert_block(
    conn: sqlite3.Connection, template: sqlite3.Row, state: dict, *, actor: str, note: str, now: str
) -> str:
    block_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO storyboard_blocks (id, project_id, source_media_id, original_label, title, source_start_us, "
        "source_end_us, observed_visual, narrative_inference, uncertainty_notes, boundary_kind, "
        "frame_asset_ids_json, base_state, revision, deleted, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 0, ?, ?)",
        (
            block_id,
            template["project_id"],
            template["source_media_id"],
            template["original_label"],
            state["title"],
            state["source_start_us"],
            state["source_end_us"],
            state["observed_visual"],
            state["narrative_inference"],
            state["uncertainty_notes"],
            state["boundary_kind"],
            dumps(state["frame_asset_ids"]),
            ReviewState.DRAFT.value,
            now,
            now,
        ),
    )
    conn.execute(
        "INSERT INTO storyboard_block_revisions (block_id, revision, change_kind, changed_fields_json, "
        "snapshot_json, actor, note, created_at) VALUES (?, 1, 'created_by_split', ?, ?, ?, ?, ?)",
        (block_id, dumps(sorted(BLOCK_FIELDS)), dumps(state), actor, note, now),
    )
    return block_id


def _bump_storyboard(conn: sqlite3.Connection, project_id: str, now: str) -> None:
    conn.execute(
        "UPDATE projects SET storyboard_revision = storyboard_revision + 1, updated_at = ? WHERE id = ?",
        (now, project_id),
    )


def _bump_transcript(conn: sqlite3.Connection, project_id: str, now: str) -> None:
    conn.execute(
        "UPDATE projects SET transcript_revision = transcript_revision + 1, updated_at = ? WHERE id = ?",
        (now, project_id),
    )


def _frames_in_project(conn: sqlite3.Connection, project_id: str) -> dict[str, int]:
    rows = conn.execute(
        "SELECT id, source_time_us FROM assets WHERE project_id = ? AND kind = 'observed_frame'",
        (project_id,),
    )
    return {row["id"]: row["source_time_us"] for row in rows}


def _candidates_within(frame_ids: list[str], times: dict[str, int], start: int, end: int) -> list[str]:
    kept = [fid for fid in frame_ids if fid in times and start <= times[fid] < end]
    if kept:
        return kept
    inside = sorted((t, fid) for fid, t in times.items() if start <= t < end)
    return [inside[0][1]] if inside else []


def _view(conn: sqlite3.Connection, project_id: str, block_id: str) -> BlockView:
    state = build_state(conn, project_row(conn, project_id))
    return next(b for b in state.blocks if b.id == block_id)


def _segment_view(conn: sqlite3.Connection, project_id: str, segment_id: str) -> SegmentView:
    state = build_state(conn, project_row(conn, project_id))
    return next(s for s in state.segments if s.id == segment_id)


# ------------------------------------------------------------------ blocos


def update_block(
    db: Database,
    block_id: str,
    expected_revision: int,
    patch: BlockPatch,
    actor: str = "revisor local",
    *,
    note: str | None = None,
    provenance: dict | None = None,
) -> BlockView:
    """Edita campos de um bloco e produz nova revisão. Mover limites ajusta o bloco vizinho.

    `note` vai para a revisão e `provenance` para o histórico (ex.: proposta de agente pelo MCP).
    """
    changes = patch.changed_fields()
    if not changes:
        raise InvalidOperation("Nenhuma alteração informada.")
    with db.transaction() as conn:
        row = _active_block(conn, block_id)
        project_id = row["project_id"]
        ensure_not_authored(conn, project_id, "Editar a cena")
        blocks = active_blocks(conn, project_id)
        index = next(i for i, b in enumerate(blocks) if b["id"] == block_id)
        label = _block_label(index + 1, row["title"])
        _check_item_revision(row, expected_revision, label)
        previous = blocks[index - 1] if index > 0 else None
        following = blocks[index + 1] if index + 1 < len(blocks) else None
        duration = _media_duration(conn, row["source_media_id"])

        current = _block_state(row)
        new = dict(current)
        new.update({k: v for k, v in changes.items() if k in BLOCK_FIELDS})
        start, end = new["source_start_us"], new["source_end_us"]
        if not 0 <= start < end <= duration:
            raise InvalidOperation(
                f"Intervalo inválido: o bloco deve começar antes de terminar e caber em 0–{_seconds(duration)}.",
                code="invalid_interval",
            )
        if end - start < MIN_BLOCK_US:
            raise InvalidOperation("O bloco precisa ter pelo menos 0,1 s.", code="invalid_interval")
        # Os extremos não têm vizinho para absorver a mudança: mover o início do primeiro ou o fim do
        # último deixaria um trecho do vídeo fora dos blocos. Voltar ao extremo (reparo) é permitido.
        if previous is None and start not in (0, current["source_start_us"]):
            raise InvalidOperation(
                "O primeiro bloco começa sempre em 0,00 s, no início do vídeo: o storyboard cobre o vídeo "
                "inteiro. Para separar o começo, divida o bloco.",
                code="partition_edge",
            )
        if following is None and end not in (duration, current["source_end_us"]):
            raise InvalidOperation(
                f"O último bloco termina sempre em {_seconds(duration)}, no fim do vídeo: o storyboard cobre "
                "o vídeo inteiro. Para separar o final, divida o bloco.",
                code="partition_edge",
            )
        moves_start = previous is not None and start != current["source_start_us"]
        if moves_start and start - previous["source_start_us"] < MIN_BLOCK_US:
            raise InvalidOperation(
                f"O início do bloco precisa deixar pelo menos 0,1 s para o bloco {index:02d}.",
                code="invalid_interval",
            )
        moves_end = following is not None and end != current["source_end_us"]
        if moves_end and following["source_end_us"] - end < MIN_BLOCK_US:
            raise InvalidOperation(
                f"O fim do bloco precisa deixar pelo menos 0,1 s para o bloco {index + 2:02d}.",
                code="invalid_interval",
            )
        if "frame_asset_ids" in changes:
            known = _frames_in_project(conn, project_id)
            unknown = [fid for fid in new["frame_asset_ids"] if fid not in known]
            if unknown:
                raise InvalidOperation(
                    "Frame inexistente neste projeto.", code="unknown_frame", frames=unknown
                )

        times_changed = start != current["source_start_us"] or end != current["source_end_us"]
        if times_changed:
            new["boundary_kind"] = BoundaryKind.HUMAN_ADJUSTED.value
        changed = [field for field in BLOCK_FIELDS if new[field] != current[field]]
        if not changed:
            return _view(conn, project_id, block_id)

        now = utc_now()
        revision = _write_block(
            conn, row, new, change_kind="edited", changed=changed, actor=actor, note=note, now=now
        )
        record_history(
            conn,
            project_id,
            "block_updated",
            f"{label} editado: {_labels(changed)}.",
            actor,
            subject_type=SubjectType.STORYBOARD_BLOCK.value,
            subject_id=block_id,
            subject_revision=revision,
            details={"changed": changed, **({"provenance": provenance} if provenance else {})},
            now=now,
        )
        for neighbor, position, field_name, value in (
            (previous, index, "source_end_us", start),
            (following, index + 2, "source_start_us", end),
        ):
            if neighbor is None or neighbor[field_name] == value:
                continue
            neighbor_state = _block_state(neighbor)
            neighbor_state[field_name] = value
            neighbor_state["boundary_kind"] = BoundaryKind.HUMAN_ADJUSTED.value
            neighbor_changed = [field_name] + (
                ["boundary_kind"] if neighbor["boundary_kind"] != BoundaryKind.HUMAN_ADJUSTED.value else []
            )
            note = f"limite ajustado pela edição do bloco {index + 1:02d}"
            neighbor_revision = _write_block(
                conn,
                neighbor,
                neighbor_state,
                change_kind="boundary_moved",
                changed=neighbor_changed,
                actor=actor,
                note=note,
                now=now,
            )
            what = "fim" if field_name == "source_end_us" else "início"
            record_history(
                conn,
                project_id,
                "block_boundary_moved",
                f"{_block_label(position, neighbor['title'])}: {what} ajustado para {_seconds(value)} "
                f"pela edição do bloco {index + 1:02d}.",
                actor,
                subject_type=SubjectType.STORYBOARD_BLOCK.value,
                subject_id=neighbor["id"],
                subject_revision=neighbor_revision,
                details={"field": field_name, "value": value},
                now=now,
            )
        _bump_storyboard(conn, project_id, now)
        return _view(conn, project_id, block_id)


def split_block(
    db: Database, block_id: str, expected_revision: int, at_us: int, actor: str = "revisor local"
) -> tuple[BlockView, BlockView]:
    """Divide um bloco em dois no instante `at_us`. A segunda parte nasce como rascunho."""
    with db.transaction() as conn:
        row = _active_block(conn, block_id)
        project_id = row["project_id"]
        ensure_not_authored(conn, project_id, "Dividir a cena")
        blocks = active_blocks(conn, project_id)
        index = next(i for i, b in enumerate(blocks) if b["id"] == block_id)
        label = _block_label(index + 1, row["title"])
        _check_item_revision(row, expected_revision, label)
        start, end = row["source_start_us"], row["source_end_us"]
        if not (start + MIN_BLOCK_US <= at_us <= end - MIN_BLOCK_US):
            raise InvalidOperation(
                f"Escolha um ponto entre {_seconds(start + MIN_BLOCK_US)} e {_seconds(end - MIN_BLOCK_US)}: "
                "cada parte precisa de pelo menos 0,1 s.",
                code="invalid_split",
            )
        times = _frames_in_project(conn, project_id)
        current = _block_state(row)
        first = dict(current)
        first["source_end_us"] = at_us
        first["boundary_kind"] = BoundaryKind.HUMAN_ADJUSTED.value
        first["frame_asset_ids"] = _candidates_within(current["frame_asset_ids"], times, start, at_us)
        second = dict(current)
        second["source_start_us"] = at_us
        second["title"] = f"{current['title']} (parte 2)"
        second["boundary_kind"] = BoundaryKind.HUMAN_ADJUSTED.value
        second["frame_asset_ids"] = _candidates_within(current["frame_asset_ids"], times, at_us, end)

        now = utc_now()
        changed = [f for f in BLOCK_FIELDS if first[f] != current[f]]
        note = f"dividido em {_seconds(at_us)}"
        revision = _write_block(
            conn, row, first, change_kind="split", changed=changed, actor=actor, note=note, now=now
        )
        second_id = _insert_block(
            conn,
            row,
            second,
            actor=actor,
            note=f"criado pela divisão do bloco {index + 1:02d} em {_seconds(at_us)}",
            now=now,
        )
        # Camada da adaptação: a parte nova nasce com o mesmo elenco (personagens, cenários, objetos).
        copy_block_links(conn, block_id, second_id, now)
        record_history(
            conn,
            project_id,
            "block_split",
            f"{label} dividido em {_seconds(at_us)}.",
            actor,
            subject_type=SubjectType.STORYBOARD_BLOCK.value,
            subject_id=block_id,
            subject_revision=revision,
            details={"at_us": at_us, "new_block_id": second_id},
            now=now,
        )
        _bump_storyboard(conn, project_id, now)
        return _view(conn, project_id, block_id), _view(conn, project_id, second_id)


def _join_text(first: str, second: str) -> str:
    if not second or second == first:
        return first
    if not first:
        return second
    return f"{first}\n\n{second}"


def merge_with_next(
    db: Database,
    block_id: str,
    expected_revision: int,
    next_block_id: str,
    next_expected_revision: int,
    actor: str = "revisor local",
) -> BlockView:
    """Une um bloco ao seguinte. O seguinte deixa de existir no storyboard, mas fica no histórico."""
    with db.transaction() as conn:
        row = _active_block(conn, block_id)
        project_id = row["project_id"]
        ensure_not_authored(conn, project_id, "Unir as cenas")
        blocks = active_blocks(conn, project_id)
        index = next(i for i, b in enumerate(blocks) if b["id"] == block_id)
        label = _block_label(index + 1, row["title"])
        _check_item_revision(row, expected_revision, label)
        if index + 1 >= len(blocks) or blocks[index + 1]["id"] != next_block_id:
            raise InvalidOperation(
                "Só é possível unir um bloco ao bloco imediatamente seguinte.", code="not_adjacent"
            )
        following = blocks[index + 1]
        _check_item_revision(following, next_expected_revision, _block_label(index + 2, following["title"]))

        current = _block_state(row)
        other = _block_state(following)
        merged = dict(current)
        merged["source_end_us"] = other["source_end_us"]
        merged["observed_visual"] = _join_text(current["observed_visual"], other["observed_visual"])
        merged["narrative_inference"] = _join_text(
            current["narrative_inference"], other["narrative_inference"]
        )
        merged["uncertainty_notes"] = _join_text(current["uncertainty_notes"], other["uncertainty_notes"])
        merged["boundary_kind"] = BoundaryKind.HUMAN_ADJUSTED.value
        merged["frame_asset_ids"] = current["frame_asset_ids"] + [
            fid for fid in other["frame_asset_ids"] if fid not in current["frame_asset_ids"]
        ]
        now = utc_now()
        changed = [f for f in BLOCK_FIELDS if merged[f] != current[f]]
        revision = _write_block(
            conn,
            row,
            merged,
            change_kind="merged",
            changed=changed,
            actor=actor,
            note=f"unido ao bloco {index + 2:02d}",
            now=now,
        )
        removed = dict(other)
        removed["deleted"] = True
        _write_block(
            conn,
            following,
            removed,
            change_kind="merged_into",
            changed=["deleted"],
            actor=actor,
            note=f"unido ao bloco {index + 1:02d} ({block_id})",
            now=now,
        )
        # Camada da adaptação: o elenco do bloco que sai passa para o que fica.
        move_block_links(conn, next_block_id, block_id, now)
        record_history(
            conn,
            project_id,
            "blocks_merged",
            f"Blocos {index + 1:02d} e {index + 2:02d} unidos em “{merged['title']}”.",
            actor,
            subject_type=SubjectType.STORYBOARD_BLOCK.value,
            subject_id=block_id,
            subject_revision=revision,
            details={"removed_block_id": next_block_id},
            now=now,
        )
        _bump_storyboard(conn, project_id, now)
        return _view(conn, project_id, block_id)


def _revision_entries(rows) -> list[RevisionEntry]:
    return [
        RevisionEntry(
            revision=row["revision"],
            change_kind=row["change_kind"],
            changed_fields=json.loads(row["changed_fields_json"]),
            snapshot=json.loads(row["snapshot_json"]),
            actor=row["actor"],
            note=row["note"],
            created_at=row["created_at"],
        )
        for row in rows
    ]


def block_revisions(db: Database, block_id: str) -> list[RevisionEntry]:
    with db.read() as conn:
        if conn.execute("SELECT 1 FROM storyboard_blocks WHERE id = ?", (block_id,)).fetchone() is None:
            raise NotFound("Bloco não encontrado.", block_id=block_id)
        rows = conn.execute(
            "SELECT * FROM storyboard_block_revisions WHERE block_id = ? ORDER BY revision DESC", (block_id,)
        ).fetchall()
    return _revision_entries(rows)


# ------------------------------------------------------------------ falas


def _validate_segment_times(start: int, end: int, duration: int) -> None:
    if not 0 <= start < end <= duration:
        raise InvalidOperation(
            f"Intervalo inválido: a fala deve começar antes de terminar e caber em 0–{_seconds(duration)}.",
            code="invalid_interval",
        )
    if end - start < MIN_SEGMENT_US:
        raise InvalidOperation("A fala precisa ter pelo menos 0,01 s.", code="invalid_interval")


def _write_segment(
    conn: sqlite3.Connection,
    row: sqlite3.Row,
    state: dict,
    *,
    change_kind: str,
    changed: list[str],
    actor: str,
    note: str | None,
    now: str,
) -> int:
    revision = row["revision"] + 1
    conn.execute(
        "UPDATE transcript_segments SET start_us = ?, end_us = ?, text = ?, speaker_label = ?, base_state = ?, "
        "revision = ?, deleted = ?, updated_at = ? WHERE id = ? AND revision = ?",
        (
            state["start_us"],
            state["end_us"],
            state["text"],
            state["speaker_label"],
            ReviewState.DRAFT.value,
            revision,
            1 if state["deleted"] else 0,
            now,
            row["id"],
            row["revision"],
        ),
    )
    conn.execute(
        "INSERT INTO transcript_segment_revisions (segment_id, revision, change_kind, changed_fields_json, "
        "snapshot_json, actor, note, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (row["id"], revision, change_kind, dumps(changed), dumps(state), actor, note, now),
    )
    return revision


def _segment_position(conn: sqlite3.Connection, project_id: str, segment_id: str) -> int:
    return next(i for i, s in enumerate(active_segments(conn, project_id), start=1) if s["id"] == segment_id)


def update_segment(
    db: Database, segment_id: str, expected_revision: int, patch: SegmentPatch, actor: str = "revisor local"
) -> SegmentView:
    changes = patch.changed_fields()
    if not changes:
        raise InvalidOperation("Nenhuma alteração informada.")
    with db.transaction() as conn:
        row = _active_segment(conn, segment_id)
        project_id = row["project_id"]
        ensure_not_authored(conn, project_id, "Editar a fala")
        position = _segment_position(conn, project_id, segment_id)
        _check_item_revision(row, expected_revision, f"A fala {position:02d}")
        current = _segment_state(row)
        new = dict(current)
        new.update({k: v for k, v in changes.items() if k in SEGMENT_FIELDS})
        _validate_segment_times(new["start_us"], new["end_us"], _media_duration(conn, row["source_media_id"]))
        changed = [f for f in SEGMENT_FIELDS if new[f] != current[f]]
        if not changed:
            return _segment_view(conn, project_id, segment_id)
        now = utc_now()
        revision = _write_segment(
            conn, row, new, change_kind="edited", changed=changed, actor=actor, note=None, now=now
        )
        record_history(
            conn,
            project_id,
            "segment_updated",
            f"Fala {position:02d} editada: {_labels(changed)}.",
            actor,
            subject_type=SubjectType.TRANSCRIPT_SEGMENT.value,
            subject_id=segment_id,
            subject_revision=revision,
            details={"changed": changed},
            now=now,
        )
        _bump_transcript(conn, project_id, now)
        return _segment_view(conn, project_id, segment_id)


def create_segment(
    db: Database,
    project_id: str,
    expected_transcript_revision: int,
    start_us: int,
    end_us: int,
    text: str,
    speaker_label: str | None = None,
    actor: str = "revisor local",
) -> SegmentView:
    """Acrescenta uma fala digitada pelo revisor (ex.: risos que o ASR não transcreveu)."""
    text = (text or "").strip()
    if not text:
        raise InvalidOperation("O texto da fala não pode ficar vazio.")
    with db.transaction() as conn:
        project = project_row(conn, project_id)
        ensure_not_authored(conn, project_id, "Acrescentar uma fala")
        check_revision(expected_transcript_revision, project["transcript_revision"], "A transcrição")
        media = conn.execute(
            "SELECT id, duration_us FROM source_media WHERE project_id = ? AND role = 'original' ORDER BY created_at",
            (project_id,),
        ).fetchone()
        if media is None:
            raise InvalidOperation("Este projeto ainda não tem mídia de origem.", code="no_media")
        _validate_segment_times(start_us, end_us, media["duration_us"])
        segment_id = str(uuid.uuid4())
        now = utc_now()
        speaker = (speaker_label or "").strip() or None
        conn.execute(
            "INSERT INTO transcript_segments (id, project_id, source_media_id, source_index, start_us, end_us, text, "
            "speaker_label, source_method, base_state, revision, deleted, created_at, updated_at) "
            "VALUES (?, ?, ?, NULL, ?, ?, ?, ?, 'manual', ?, 1, 0, ?, ?)",
            (
                segment_id,
                project_id,
                media["id"],
                start_us,
                end_us,
                text,
                speaker,
                ReviewState.DRAFT.value,
                now,
                now,
            ),
        )
        state = {
            "start_us": start_us,
            "end_us": end_us,
            "text": text,
            "speaker_label": speaker,
            "deleted": False,
        }
        conn.execute(
            "INSERT INTO transcript_segment_revisions (segment_id, revision, change_kind, changed_fields_json, "
            "snapshot_json, actor, note, created_at) VALUES (?, 1, 'created', ?, ?, ?, 'digitada pelo revisor', ?)",
            (segment_id, dumps(list(SEGMENT_FIELDS)), dumps(state), actor, now),
        )
        record_history(
            conn,
            project_id,
            "segment_created",
            f"Fala acrescentada em {_seconds(start_us)}: “{text[:60]}”.",
            actor,
            subject_type=SubjectType.TRANSCRIPT_SEGMENT.value,
            subject_id=segment_id,
            subject_revision=1,
            now=now,
        )
        _bump_transcript(conn, project_id, now)
        return _segment_view(conn, project_id, segment_id)


def delete_segment(
    db: Database, segment_id: str, expected_revision: int, actor: str = "revisor local"
) -> None:
    """Exclusão lógica: a fala sai da transcrição e das exportações, mas fica no histórico."""
    with db.transaction() as conn:
        row = _active_segment(conn, segment_id)
        project_id = row["project_id"]
        ensure_not_authored(conn, project_id, "Excluir a fala")
        position = _segment_position(conn, project_id, segment_id)
        _check_item_revision(row, expected_revision, f"A fala {position:02d}")
        state = _segment_state(row)
        state["deleted"] = True
        now = utc_now()
        revision = _write_segment(
            conn, row, state, change_kind="deleted", changed=["deleted"], actor=actor, note=None, now=now
        )
        record_history(
            conn,
            project_id,
            "segment_deleted",
            f"Fala {position:02d} excluída: “{row['text'][:60]}”.",
            actor,
            subject_type=SubjectType.TRANSCRIPT_SEGMENT.value,
            subject_id=segment_id,
            subject_revision=revision,
            now=now,
        )
        _bump_transcript(conn, project_id, now)


def segment_revisions(db: Database, segment_id: str) -> list[RevisionEntry]:
    with db.read() as conn:
        if conn.execute("SELECT 1 FROM transcript_segments WHERE id = ?", (segment_id,)).fetchone() is None:
            raise NotFound("Fala não encontrada.", segment_id=segment_id)
        rows = conn.execute(
            "SELECT * FROM transcript_segment_revisions WHERE segment_id = ? ORDER BY revision DESC",
            (segment_id,),
        ).fetchall()
    return _revision_entries(rows)


# ------------------------------------------------------------------ decisões humanas


@dataclass
class DecisionOutcome:
    subject_type: SubjectType
    subject_id: str
    project_id: str
    recorded: bool  # False quando a mesma decisão já era a última (clique repetido)
    decision: DecisionInfo
    review: ReviewInfo | None = None
    aggregate: AggregateReview | None = None


def record_decision(
    db: Database,
    subject_type: SubjectType,
    subject_id: str,
    subject_revision: int,
    decision: Decision,
    human_actor: str,
    note: str | None = None,
) -> DecisionOutcome:
    """Registra uma decisão humana sobre a revisão exata de um bloco, fala, storyboard ou transcrição."""
    if not human_actor or not human_actor.strip():
        raise InvalidOperation("Decisões precisam identificar o revisor humano.")
    note = (note or "").strip() or None
    with db.transaction() as conn:
        if subject_type == SubjectType.STORYBOARD_BLOCK:
            row = _active_block(conn, subject_id)
            project_id = row["project_id"]
            position = next(
                i for i, b in enumerate(active_blocks(conn, project_id), 1) if b["id"] == subject_id
            )
            what = _block_label(position, row["title"])
        elif subject_type == SubjectType.TRANSCRIPT_SEGMENT:
            row = _active_segment(conn, subject_id)
            project_id = row["project_id"]
            what = f"Fala {_segment_position(conn, project_id, subject_id):02d}"
        else:
            row = None
            project = project_row(conn, subject_id)
            project_id = project["id"]
            what = "Storyboard" if subject_type == SubjectType.STORYBOARD else "Transcrição"

        decisions = subject_decisions(conn, subject_type.value, subject_id)
        latest = decisions[-1] if decisions else None
        if row is not None:
            check_revision(subject_revision, row["revision"], what)
            review = derive_item_review(row["revision"], ReviewState(row["base_state"]), decisions)
            check_item_decision(decision, review.state)
        else:
            state = build_state(conn, project)
            aggregate = (
                state.storyboard_review if subject_type == SubjectType.STORYBOARD else state.transcript_review
            )
            check_revision(subject_revision, aggregate.revision, what)
            check_aggregate_decision(
                decision, aggregate, "blocos" if subject_type == SubjectType.STORYBOARD else "falas"
            )

        recorded = not is_repeated_decision(decision, subject_revision, latest)
        if recorded:
            decision_id = str(uuid.uuid4())
            now = utc_now()
            conn.execute(
                "INSERT INTO approvals (id, project_id, subject_type, subject_id, subject_revision, decision, "
                "actor_kind, actor_name, note, created_at) VALUES (?, ?, ?, ?, ?, ?, 'human', ?, ?, ?)",
                (
                    decision_id,
                    project_id,
                    subject_type.value,
                    subject_id,
                    subject_revision,
                    decision.value,
                    human_actor.strip(),
                    note,
                    now,
                ),
            )
            feminine = subject_type in (SubjectType.TRANSCRIPT_SEGMENT, SubjectType.TRANSCRIPT)
            if decision == Decision.REVOKED:
                summary = f"{what} (rev {subject_revision}): aprovação retirada por {human_actor.strip()}."
            else:
                word = {Decision.APPROVED: "aprovad", Decision.REJECTED: "rejeitad"}[decision]
                summary = f"{what} (rev {subject_revision}) {word}{'a' if feminine else 'o'} por {human_actor.strip()}."
            record_history(
                conn,
                project_id,
                "decision_recorded",
                summary,
                human_actor.strip(),
                subject_type=subject_type.value,
                subject_id=subject_id,
                subject_revision=subject_revision,
                details={"decision": decision.value, "note": note},
                now=now,
            )
            decisions = subject_decisions(conn, subject_type.value, subject_id)

        outcome = DecisionOutcome(
            subject_type=subject_type,
            subject_id=subject_id,
            project_id=project_id,
            recorded=recorded,
            decision=decisions[-1],
        )
        state = build_state(conn, project_row(conn, project_id))
        if subject_type == SubjectType.STORYBOARD_BLOCK:
            outcome.review = next(b.review for b in state.blocks if b.id == subject_id)
        elif subject_type == SubjectType.TRANSCRIPT_SEGMENT:
            outcome.review = next(s.review for s in state.segments if s.id == subject_id)
        elif subject_type == SubjectType.STORYBOARD:
            outcome.aggregate = state.storyboard_review
        else:
            outcome.aggregate = state.transcript_review
        return outcome


def approve_subject(
    db: Database,
    subject_type: SubjectType,
    subject_id: str,
    subject_revision: int,
    human_actor: str,
    note: str | None = None,
) -> DecisionOutcome:
    """Interface do plano: aprova a revisão exata de um item ou conjunto."""
    return record_decision(
        db, subject_type, subject_id, subject_revision, Decision.APPROVED, human_actor, note
    )
