"""Casos de uso de projeto: criar, listar, alterar metadados e montar o workspace de revisão."""

from __future__ import annotations

import json
import sqlite3
import uuid
from pathlib import Path

from ..arquivo import archived_ids
from ..authored.origin import project_origin, timeline_duration_us
from ..domain.errors import DomainError, InvalidOperation, RevisionConflict
from ..domain.models import (
    Availability,
    Diagnostic,
    FrameInfo,
    HistoryEntry,
    ImportInfo,
    MediaInfo,
    ProjectCreate,
    ProjectPatch,
    ProjectSummary,
    ReviewState,
    Workspace,
)
from ..storage.database import Database, utc_now
from ..storage.history import record_history
from ..storage.media import MediaStore, UnsafePath
from ..storyboard.queries import build_state, project_row


def _summary(conn: sqlite3.Connection, row: sqlite3.Row) -> ProjectSummary:
    state = build_state(conn, row)
    media = conn.execute(
        "SELECT duration_us FROM source_media WHERE project_id = ? AND role = 'original' ORDER BY created_at LIMIT 1",
        (row["id"],),
    ).fetchone()
    frame_count = conn.execute(
        "SELECT COUNT(*) FROM assets WHERE project_id = ? AND kind = 'observed_frame'", (row["id"],)
    ).fetchone()[0]
    cover = None
    if state.blocks and state.blocks[0].frame_asset_ids:
        candidate = state.blocks[0].frame_asset_ids[0]
        available = conn.execute(
            "SELECT 1 FROM assets WHERE id = ? AND availability = 'available'", (candidate,)
        ).fetchone()
        cover = candidate if available else None
    keys = (
        row.keys()
    )  # colunas da 0022: um banco ainda não migrado (ex.: o da etapa 1, antes de migrar) não as tem
    derived_json = json.loads(row["derived_json"]) if "derived_json" in keys and row["derived_json"] else {}
    return ProjectSummary(
        id=row["id"],
        name=row["name"],
        language=row["language"],
        aspect_ratio=row["aspect_ratio"],
        speech_rate=row["speech_rate"] if "speech_rate" in keys else 2.5,
        revision=row["revision"],
        storyboard_revision=row["storyboard_revision"],
        transcript_revision=row["transcript_revision"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        block_count=len(state.blocks),
        segment_count=len(state.segments),
        frame_count=frame_count,
        blocks_approved=sum(b.review.state == ReviewState.APPROVED for b in state.blocks),
        segments_approved=sum(s.review.state == ReviewState.APPROVED for s in state.segments),
        duration_us=media["duration_us"] if media else _planned_duration(conn, row["id"]),
        has_media=media is not None,
        storyboard_counts=state.storyboard_review.counts,
        transcript_counts=state.transcript_review.counts,
        storyboard_state=state.storyboard_review.state if state.blocks else None,
        transcript_state=state.transcript_review.state if state.segments else None,
        cover_frame_id=cover,
        derived_from_project_id=row["derived_from_project_id"] if "derived_from_project_id" in keys else None,
        derived_from_name=derived_json.get("source_name"),
        origin_kind=project_origin(conn, row["id"]),
    )


def _planned_duration(conn: sqlite3.Connection, project_id: str) -> int | None:
    """Obra autoral: duração planejada (soma das cenas); projeto vazio: nenhuma."""
    try:
        return timeline_duration_us(conn, project_id)
    except (DomainError, sqlite3.OperationalError):
        return None


def create_project(db: Database, data: ProjectCreate, actor: str = "revisor local") -> ProjectSummary:
    project_id = str(uuid.uuid4())
    now = utc_now()
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO projects (id, name, language, aspect_ratio, revision, storyboard_revision, "
            "transcript_revision, created_at, updated_at, speech_rate) VALUES (?, ?, ?, ?, 1, 0, 0, ?, ?, ?)",
            (project_id, data.name, data.language, data.aspect_ratio, now, now, data.speech_rate),
        )
        record_history(conn, project_id, "project_created", f"Projeto “{data.name}” criado.", actor, now=now)
        return _summary(conn, project_row(conn, project_id))


def update_project(
    db: Database, project_id: str, expected_revision: int, patch: ProjectPatch, actor: str = "revisor local"
) -> ProjectSummary:
    changes = {k: v for k, v in patch.model_dump(exclude_unset=True).items() if v is not None}
    if not changes:
        raise InvalidOperation("Nenhuma alteração informada.")
    with db.transaction() as conn:
        row = project_row(conn, project_id)
        if row["revision"] != expected_revision:
            raise RevisionConflict(
                f"O projeto está na revisão {row['revision']}, não na {expected_revision}. Nada foi gravado.",
                current_revision=row["revision"],
            )
        changed = {k: v for k, v in changes.items() if row[k] != v}
        if not changed:
            return _summary(conn, row)
        now = utc_now()
        assignments = ", ".join(f"{column} = ?" for column in changed)
        conn.execute(
            f"UPDATE projects SET {assignments}, revision = revision + 1, updated_at = ? WHERE id = ?",  # noqa: S608
            (*changed.values(), now, project_id),
        )
        labels = {"name": "nome", "language": "idioma", "aspect_ratio": "proporção", "speech_rate": "ritmo de fala"}
        record_history(
            conn,
            project_id,
            "project_updated",
            "Projeto alterado: " + ", ".join(labels[k] for k in changed) + ".",
            actor,
            subject_type="project",
            subject_id=project_id,
            subject_revision=row["revision"] + 1,
            details={"before": {k: row[k] for k in changed}, "after": changed},
            now=now,
        )
        return _summary(conn, project_row(conn, project_id))


def list_projects(db: Database, *, include_archived: bool = False) -> list[ProjectSummary]:
    """Projetos arquivados pela tela (T67) saem da lista; abrir pelo endereço continua funcionando."""
    with db.read() as conn:
        rows = conn.execute("SELECT * FROM projects ORDER BY updated_at DESC, created_at DESC").fetchall()
        hidden = set() if include_archived else archived_ids(conn, "projeto")
        return [_summary(conn, row) for row in rows if row["id"] not in hidden]


def _linked_roots(conn: sqlite3.Connection, project_id: str) -> dict[str, str]:
    rows = conn.execute("SELECT id, package_root FROM imports WHERE project_id = ?", (project_id,))
    return {row["id"]: row["package_root"] for row in rows}


def resolve_file(store: MediaStore, row: sqlite3.Row, linked_roots: dict[str, str]) -> Path:
    """Caminho real de uma mídia/frame do banco, sempre conferido contra a raiz autorizada."""
    return store.resolve(
        project_id=row["project_id"],
        storage=row["storage"],
        relative_path=row["relative_path"],
        linked_root=linked_roots.get(row["import_id"]) if row["import_id"] else None,
    )


def live_availability(store: MediaStore, row: sqlite3.Row, linked_roots: dict[str, str]) -> Availability:
    if row["availability"] != Availability.AVAILABLE.value:
        return Availability.MISSING
    try:
        path = resolve_file(store, row, linked_roots)
    except UnsafePath:
        return Availability.MISSING
    return Availability.AVAILABLE if path.is_file() else Availability.MISSING


def _media(
    conn: sqlite3.Connection, store: MediaStore, project_id: str, roots: dict[str, str]
) -> list[MediaInfo]:
    rows = conn.execute(
        "SELECT * FROM source_media WHERE project_id = ? ORDER BY CASE role WHEN 'original' THEN 0 ELSE 1 END, created_at",
        (project_id,),
    )
    return [
        MediaInfo(
            id=row["id"],
            role=row["role"],
            derived_from_id=row["derived_from_id"],
            source_url=row["source_url"],
            storage=row["storage"],
            file_name=Path(row["relative_path"]).name,
            sha256=row["sha256"],
            declared_sha256=row["declared_sha256"],
            size_bytes=row["size_bytes"],
            duration_us=row["duration_us"],
            measured_duration_us=row["measured_duration_us"],
            width=row["width"],
            height=row["height"],
            fps=row["fps"],
            container=row["container"],
            mime_type=row["mime_type"],
            video_codec=row["video_codec"],
            audio_codec=row["audio_codec"],
            codecs=row["codecs"],
            availability=live_availability(store, row, roots),
            provenance=json.loads(row["provenance_json"]),
            created_at=row["created_at"],
        )
        for row in rows
    ]


def _frames(
    conn: sqlite3.Connection, store: MediaStore, project_id: str, roots: dict[str, str]
) -> list[FrameInfo]:
    rows = conn.execute(
        "SELECT * FROM assets WHERE project_id = ? AND kind = 'observed_frame' ORDER BY source_time_us, relative_path",
        (project_id,),
    )
    return [
        FrameInfo(
            id=row["id"],
            time_us=row["source_time_us"],
            file_name=Path(row["relative_path"]).name,
            sha256=row["sha256"],
            size_bytes=row["size_bytes"],
            width=row["width"],
            height=row["height"],
            availability=live_availability(store, row, roots),
            provenance=json.loads(row["provenance_json"]),
        )
        for row in rows
    ]


def _imports(conn: sqlite3.Connection, project_id: str) -> list[ImportInfo]:
    rows = conn.execute("SELECT * FROM imports WHERE project_id = ? ORDER BY created_at", (project_id,))
    return [
        ImportInfo(
            id=row["id"],
            package_kind=row["package_kind"],
            package_root=row["package_root"],
            mode=row["mode"],
            source_url=row["source_url"],
            method=row["method"],
            flags=json.loads(row["flags_json"]),
            notes=json.loads(row["notes_json"]),
            diagnostics=[Diagnostic(**d) for d in json.loads(row["diagnostics_json"])],
            created_at=row["created_at"],
        )
        for row in rows
    ]


def get_workspace(db: Database, store: MediaStore, project_id: str) -> Workspace:
    """get_project do plano: revisão do projeto, mídia, frames, blocos, falas e estados."""
    with db.read() as conn:
        row = project_row(conn, project_id)
        roots = _linked_roots(conn, project_id)
        state = build_state(conn, row)
        return Workspace(
            project=_summary(conn, row),
            media=_media(conn, store, project_id, roots),
            frames=_frames(conn, store, project_id, roots),
            blocks=state.blocks,
            segments=state.segments,
            storyboard_review=state.storyboard_review,
            transcript_review=state.transcript_review,
            imports=_imports(conn, project_id),
        )


def project_history(db: Database, project_id: str, limit: int = 200) -> list[HistoryEntry]:
    with db.read() as conn:
        project_row(conn, project_id)
        rows = conn.execute(
            "SELECT * FROM history WHERE project_id = ? ORDER BY id DESC LIMIT ?", (project_id, limit)
        ).fetchall()
    return [
        HistoryEntry(
            id=row["id"],
            event_kind=row["event_kind"],
            subject_type=row["subject_type"],
            subject_id=row["subject_id"],
            subject_revision=row["subject_revision"],
            summary=row["summary"],
            details=json.loads(row["details_json"]),
            actor=row["actor"],
            created_at=row["created_at"],
        )
        for row in rows
    ]
