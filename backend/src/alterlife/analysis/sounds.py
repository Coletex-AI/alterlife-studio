"""Anotações de sons: marcação manual, sugestões da análise com origem e incerteza, revisão e histórico.

Nada aqui toca a transcrição: as anotações ficam na própria tabela e nunca viram fala.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from typing import Any

from ..domain.errors import InvalidOperation, NotFound, RevisionConflict
from ..domain.sounds import (
    SOUND_KIND_LABELS,
    SOUND_STATUS_LABELS,
    SoundAnnotationCreate,
    SoundAnnotationPatch,
    SoundAnnotationView,
    SoundSuggestionsResult,
)
from ..domain.timecode import format_seconds_ptbr
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history
from .compare import LAUGH_RE

FIELDS = ("start_us", "end_us", "kind", "note", "status")
FIELD_LABELS = {"start_us": "início", "end_us": "fim", "kind": "tipo", "note": "nota", "status": "situação"}

SOUND_POINT_METHOD = (
    "Análise local do áudio (FFmpeg): volume acima do fundo do próprio vídeo num trecho sem fala transcrita."
)
SOUND_POINT_UNCERTAINTY = (
    "O tipo do som não é identificado: pode ser riso, música, aplauso, ruído ou fala que a transcrição não "
    "reconheceu. Ouça antes de confirmar e escolha o tipo."
)
LAUGH_TEXT_UNCERTAINTY = (
    "Só o texto da transcrição sugere riso; o som não foi medido nem classificado. Ouça antes de confirmar."
)


def _view(row: sqlite3.Row) -> SoundAnnotationView:
    return SoundAnnotationView(
        id=row["id"],
        project_id=row["project_id"],
        source_media_id=row["source_media_id"],
        start_us=row["start_us"],
        end_us=row["end_us"],
        kind=row["kind"],
        kind_label=SOUND_KIND_LABELS[row["kind"]],
        note=row["note"],
        origin=row["origin"],
        status=row["status"],
        status_label=SOUND_STATUS_LABELS[row["status"]],
        analysis_run_id=row["analysis_run_id"],
        method=row["method"],
        uncertainty=row["uncertainty"],
        revision=row["revision"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _snapshot(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    return {k: row[k] for k in (*FIELDS, "deleted")} | {"deleted": bool(row["deleted"])}


def _write_revision(
    conn: sqlite3.Connection,
    annotation_id: str,
    revision: int,
    change_kind: str,
    changed: list[str],
    snapshot: dict[str, Any],
    actor: str,
    note: str | None,
    now: str,
) -> None:
    conn.execute(
        "INSERT INTO sound_annotation_revisions (annotation_id, revision, change_kind, changed_fields_json, "
        "snapshot_json, actor, note, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (annotation_id, revision, change_kind, dumps(changed), dumps(snapshot), actor, note, now),
    )


def _original_media(conn: sqlite3.Connection, project_id: str) -> sqlite3.Row:
    if conn.execute("SELECT 1 FROM projects WHERE id = ?", (project_id,)).fetchone() is None:
        raise NotFound("Projeto não encontrado.", project_id=project_id)
    media = conn.execute(
        "SELECT id, duration_us FROM source_media WHERE project_id = ? AND role = 'original' ORDER BY created_at",
        (project_id,),
    ).fetchone()
    if media is None:
        raise InvalidOperation("Este projeto ainda não tem mídia de origem.", code="no_media")
    return media


def _duration(conn: sqlite3.Connection, media_id: str) -> int:
    row = conn.execute("SELECT duration_us FROM source_media WHERE id = ?", (media_id,)).fetchone()
    if row is None:
        raise NotFound("Mídia de origem não encontrada.")
    return row["duration_us"]


def _validate_times(start: int, end: int, duration: int) -> None:
    if not 0 <= start < end <= duration:
        raise InvalidOperation(
            f"Intervalo inválido: o som deve começar antes de terminar e caber em 0–{format_seconds_ptbr(duration)} s.",
            code="invalid_interval",
        )


def _decimal(value: float) -> str:
    return f"{value:.1f}".replace(".", ",")


def _range_text(start: int, end: int) -> str:
    return f"{format_seconds_ptbr(start)}–{format_seconds_ptbr(end)} s"


def list_annotations(
    db: Database, project_id: str, *, include_deleted: bool = False
) -> list[SoundAnnotationView]:
    with db.read() as conn:
        if conn.execute("SELECT 1 FROM projects WHERE id = ?", (project_id,)).fetchone() is None:
            raise NotFound("Projeto não encontrado.", project_id=project_id)
        return annotations_in(conn, project_id, include_deleted=include_deleted)


def annotations_in(
    conn: sqlite3.Connection, project_id: str, *, include_deleted: bool = False
) -> list[SoundAnnotationView]:
    rows = conn.execute(
        "SELECT * FROM sound_annotations WHERE project_id = ? AND (deleted = 0 OR ?) "
        "ORDER BY start_us, end_us, created_at",
        (project_id, int(include_deleted)),
    ).fetchall()
    return [_view(r) for r in rows]


def create_annotation(
    db: Database, project_id: str, data: SoundAnnotationCreate, actor: str
) -> SoundAnnotationView:
    with db.transaction() as conn:
        media = _original_media(conn, project_id)
        _validate_times(data.start_us, data.end_us, media["duration_us"])
        annotation_id = str(uuid.uuid4())
        now = utc_now()
        conn.execute(
            "INSERT INTO sound_annotations (id, project_id, source_media_id, start_us, end_us, kind, note, origin, "
            "status, revision, deleted, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, 'human', 'confirmed', 1, 0, ?, ?)",
            (
                annotation_id,
                project_id,
                media["id"],
                data.start_us,
                data.end_us,
                data.kind,
                data.note,
                now,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM sound_annotations WHERE id = ?", (annotation_id,)).fetchone()
        _write_revision(
            conn, annotation_id, 1, "created", sorted(FIELDS), _snapshot(row), actor, "marcado à mão", now
        )
        record_history(
            conn,
            project_id,
            "sound_annotation_created",
            f"Som marcado à mão: {SOUND_KIND_LABELS[data.kind]} em {_range_text(data.start_us, data.end_us)} "
            "(fora das falas).",
            actor,
            subject_type="sound_annotation",
            subject_id=annotation_id,
            subject_revision=1,
            now=now,
        )
        return _view(row)


def _active(conn: sqlite3.Connection, annotation_id: str) -> sqlite3.Row:
    row = conn.execute(
        "SELECT * FROM sound_annotations WHERE id = ? AND deleted = 0", (annotation_id,)
    ).fetchone()
    if row is None:
        raise NotFound("Anotação de som não encontrada.", annotation_id=annotation_id)
    return row


def _check_revision(row: sqlite3.Row, expected: int) -> None:
    if row["revision"] != expected:
        raise RevisionConflict(
            f"A anotação de som foi alterada (revisão atual {row['revision']}, esperada {expected}). "
            "Nada foi gravado; recarregue para ver a versão atual.",
            current_revision=row["revision"],
        )


def update_annotation(
    db: Database, annotation_id: str, expected_revision: int, patch: SoundAnnotationPatch, actor: str
) -> SoundAnnotationView:
    changes = patch.changed_fields()
    if not changes:
        raise InvalidOperation("Nenhuma alteração informada.")
    with db.transaction() as conn:
        row = _active(conn, annotation_id)
        _check_revision(row, expected_revision)
        current = {k: row[k] for k in FIELDS}
        new = dict(current) | changes
        if row["origin"] == "human" and new["status"] == "suggested":
            raise InvalidOperation(
                "Uma marcação feita à mão já é conferida; não volta a ser sugestão.", code="invalid_status"
            )
        if new["status"] == "confirmed" and new["kind"] == "unknown":
            raise InvalidOperation(
                "Escolha o tipo do som antes de confirmar (riso, música, aplauso, ruído ou outro).",
                code="kind_required",
            )
        _validate_times(new["start_us"], new["end_us"], _duration(conn, row["source_media_id"]))
        changed = [f for f in FIELDS if new[f] != current[f]]
        if not changed:
            return _view(row)
        now = utc_now()
        revision = row["revision"] + 1
        conn.execute(
            "UPDATE sound_annotations SET start_us = ?, end_us = ?, kind = ?, note = ?, status = ?, revision = ?, "
            "updated_at = ? WHERE id = ?",
            (
                new["start_us"],
                new["end_us"],
                new["kind"],
                new["note"],
                new["status"],
                revision,
                now,
                annotation_id,
            ),
        )
        updated = conn.execute("SELECT * FROM sound_annotations WHERE id = ?", (annotation_id,)).fetchone()
        if changed == ["status"]:
            change_kind = {"confirmed": "confirmed", "dismissed": "dismissed"}.get(new["status"], "reopened")
        else:
            change_kind = "edited"
        _write_revision(
            conn, annotation_id, revision, change_kind, changed, _snapshot(updated), actor, None, now
        )
        verb = {
            "confirmed": "confirmada",
            "dismissed": "descartada",
            "reopened": "devolvida para conferir",
        }.get(change_kind, "editada")
        record_history(
            conn,
            row["project_id"],
            f"sound_annotation_{change_kind}",
            f"Anotação de som {verb}: {SOUND_KIND_LABELS[new['kind']]} em "
            f"{_range_text(new['start_us'], new['end_us'])}"
            + (f" ({', '.join(FIELD_LABELS[f] for f in changed)})." if change_kind == "edited" else "."),
            actor,
            subject_type="sound_annotation",
            subject_id=annotation_id,
            subject_revision=revision,
            details={"changed": changed, "origin": row["origin"]},
            now=now,
        )
        return _view(updated)


def delete_annotation(db: Database, annotation_id: str, expected_revision: int, actor: str) -> None:
    """Remove da lista uma marcação feita à mão. Sugestões não se apagam: descartam-se (ficam no relatório)."""
    with db.transaction() as conn:
        row = _active(conn, annotation_id)
        _check_revision(row, expected_revision)
        if row["origin"] != "human":
            raise InvalidOperation(
                "Sugestões da análise não são apagadas: descarte-a para que continue no histórico.",
                code="dismiss_instead",
            )
        now = utc_now()
        revision = row["revision"] + 1
        conn.execute(
            "UPDATE sound_annotations SET deleted = 1, revision = ?, updated_at = ? WHERE id = ?",
            (revision, now, annotation_id),
        )
        updated = conn.execute("SELECT * FROM sound_annotations WHERE id = ?", (annotation_id,)).fetchone()
        _write_revision(
            conn, annotation_id, revision, "deleted", ["deleted"], _snapshot(updated), actor, None, now
        )
        record_history(
            conn,
            row["project_id"],
            "sound_annotation_deleted",
            f"Anotação de som removida: {SOUND_KIND_LABELS[row['kind']]} em "
            f"{_range_text(row['start_us'], row['end_us'])}.",
            actor,
            subject_type="sound_annotation",
            subject_id=annotation_id,
            subject_revision=revision,
            now=now,
        )


def suggestion_candidates(conn: sqlite3.Connection, run: sqlite3.Row) -> list[dict[str, Any]]:
    """Pistas de som de uma análise. Cada uma diz como foi achada e o que não se sabe; nada é classificado."""
    found: list[dict[str, Any]] = []
    for point in conn.execute(
        "SELECT * FROM analysis_points WHERE run_id = ? AND kind = 'sound_without_speech' ORDER BY position",
        (run["id"],),
    ):
        details = json.loads(point["details_json"])
        level = details.get("mean_db")
        found.append(
            {
                "key": f"point:{point['position']}",
                "start_us": point["start_us"],
                "end_us": point["end_us"],
                "kind": "unknown",
                "method": SOUND_POINT_METHOD
                + (f" Volume médio no trecho: {_decimal(level)} dB." if level is not None else ""),
                "uncertainty": SOUND_POINT_UNCERTAINTY,
            }
        )
    speech = json.loads(run["speech_json"])
    origin_text = (
        "as falas do projeto mantidas nesta análise"
        if speech.get("profile") == "keep"
        else "a transcrição desta análise"
    )
    for seg in conn.execute(
        "SELECT * FROM analysis_segments WHERE run_id = ? ORDER BY position", (run["id"],)
    ):
        if seg["end_us"] > seg["start_us"] and LAUGH_RE.search(seg["text"]):
            found.append(
                {
                    "key": f"segment:{seg['position']}",
                    "start_us": seg["start_us"],
                    "end_us": seg["end_us"],
                    "kind": "laugh",
                    "method": f"Texto parecido com riso em {origin_text}: “{seg['text'][:120]}”.",
                    "uncertainty": LAUGH_TEXT_UNCERTAINTY,
                }
            )
    return sorted(found, key=lambda c: (c["start_us"], c["key"]))


def suggest_from_run(db: Database, run_id: str, actor: str) -> SoundSuggestionsResult:
    """Traz as pistas de som de uma análise como sugestões a conferir. Repetir não duplica."""
    with db.transaction() as conn:
        run = conn.execute("SELECT * FROM analysis_runs WHERE id = ?", (run_id,)).fetchone()
        if run is None:
            raise NotFound("Análise não encontrada.", run_id=run_id)
        duration = _duration(conn, run["source_media_id"])
        created = existing = 0
        now = utc_now()
        for c in suggestion_candidates(conn, run):
            start, end = max(0, c["start_us"]), min(duration, c["end_us"])
            if end <= start:
                continue
            if conn.execute(
                "SELECT 1 FROM sound_annotations WHERE analysis_run_id = ? AND suggestion_key = ?",
                (run_id, c["key"]),
            ).fetchone():
                existing += 1
                continue
            annotation_id = str(uuid.uuid4())
            conn.execute(
                "INSERT INTO sound_annotations (id, project_id, source_media_id, start_us, end_us, kind, note, "
                "origin, status, analysis_run_id, suggestion_key, method, uncertainty, revision, deleted, "
                "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, '', 'analysis', 'suggested', ?, ?, ?, ?, 1, 0, ?, ?)",
                (
                    annotation_id,
                    run["project_id"],
                    run["source_media_id"],
                    start,
                    end,
                    c["kind"],
                    run_id,
                    c["key"],
                    c["method"],
                    c["uncertainty"],
                    now,
                    now,
                ),
            )
            row = conn.execute("SELECT * FROM sound_annotations WHERE id = ?", (annotation_id,)).fetchone()
            _write_revision(
                conn, annotation_id, 1, "suggested", sorted(FIELDS), _snapshot(row), actor, c["method"], now
            )
            created += 1
        if created:
            record_history(
                conn,
                run["project_id"],
                "sound_annotations_suggested",
                f"{created} sugestão(ões) de som trazida(s) da análise para conferir; nada foi confirmado nem "
                "entrou nas falas.",
                actor,
                subject_type="analysis",
                subject_id=run_id,
                details={"created": created},
                now=now,
            )
        annotations = annotations_in(conn, run["project_id"])
    return SoundSuggestionsResult(
        run_id=run_id, created=created, already_present=existing, annotations=annotations
    )


def annotation_revisions(db: Database, annotation_id: str) -> list[dict[str, Any]]:
    with db.read() as conn:
        if conn.execute("SELECT 1 FROM sound_annotations WHERE id = ?", (annotation_id,)).fetchone() is None:
            raise NotFound("Anotação de som não encontrada.", annotation_id=annotation_id)
        rows = conn.execute(
            "SELECT * FROM sound_annotation_revisions WHERE annotation_id = ? ORDER BY revision",
            (annotation_id,),
        ).fetchall()
    return [
        {
            "revision": r["revision"],
            "change_kind": r["change_kind"],
            "changed_fields": json.loads(r["changed_fields_json"]),
            "snapshot": json.loads(r["snapshot_json"]),
            "actor": r["actor"],
            "note": r["note"],
            "created_at": r["created_at"],
        }
        for r in rows
    ]
