"""Notas de direção: gravar (voz) ou digitar, conferir o texto, confirmar ou descartar. Nada é executado.

- Voz: o áudio é guardado no projeto e uma tarefa transcreve localmente pelo TVideo. O resultado só preenche o
  rascunho (se a pessoa ainda não escreveu nada) e fica guardado à parte como "texto da máquina".
- Só a pessoa confirma. Confirmar não gera nem dispara nada: a instrução fica disponível para leitura (interface e
  MCP). Editar uma instrução confirmada a devolve para rascunho.
- Descartar não apaga: a nota e o áudio continuam no histórico.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from typing import Any

from ..domain.direction import (
    NOTE_STATUS_LABELS,
    DirectionNoteCreate,
    DirectionNoteDecision,
    DirectionNotePatch,
    DirectionNoteView,
    TranscriptionInfo,
)
from ..domain.errors import InvalidOperation, NotFound, RevisionConflict
from ..domain.jobs import JobStatus
from ..jobs import service as jobs
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history
from ..storage.media import MediaStore

KIND_TRANSCRIBE_VOICE = "transcribe_voice"
MAX_VOICE_BYTES = 25 * 1024 * 1024
MAX_VOICE_US = 180 * 1_000_000
MACHINE_ACTOR = "transcrição local (TVideo)"
AUDIO_TYPES = {
    "audio/webm": ".webm",
    "audio/ogg": ".ogg",
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
    "audio/wave": ".wav",
    "audio/mp4": ".m4a",
    "audio/mpeg": ".mp3",
}
FIELDS = ("text", "block_id", "status")
FIELD_LABELS = {"text": "texto", "block_id": "bloco", "status": "situação"}


def audio_extension(mime: str | None) -> str:
    base = (mime or "").split(";")[0].strip().lower()
    if base not in AUDIO_TYPES:
        raise InvalidOperation(
            "Formato de áudio não aceito. Use WebM, Ogg, WAV, M4A ou MP3.",
            code="unsupported_audio",
            mime=base,
        )
    return AUDIO_TYPES[base]


def _project(conn: sqlite3.Connection, project_id: str) -> None:
    if conn.execute("SELECT 1 FROM projects WHERE id = ?", (project_id,)).fetchone() is None:
        raise NotFound("Projeto não encontrado.", project_id=project_id)


def _check_block(conn: sqlite3.Connection, project_id: str, block_id: str | None) -> None:
    if block_id is None:
        return
    row = conn.execute(
        "SELECT 1 FROM storyboard_blocks WHERE id = ? AND project_id = ? AND deleted = 0",
        (block_id, project_id),
    ).fetchone()
    if row is None:
        raise InvalidOperation("Bloco inexistente neste projeto.", code="unknown_block", block_id=block_id)


def _row(conn: sqlite3.Connection, note_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM direction_notes WHERE id = ?", (note_id,)).fetchone()
    if row is None:
        raise NotFound("Nota de direção não encontrada.", note_id=note_id)
    return row


def _positions(conn: sqlite3.Connection, project_id: str) -> dict[str, int]:
    rows = conn.execute(
        "SELECT id FROM storyboard_blocks WHERE project_id = ? AND deleted = 0 ORDER BY source_start_us",
        (project_id,),
    )
    return {row["id"]: index + 1 for index, row in enumerate(rows)}


def _transcription(conn: sqlite3.Connection, row: sqlite3.Row) -> TranscriptionInfo | None:
    if row["origin"] != "voice":
        return None
    stored = json.loads(row["transcription_json"]) if row["transcription_json"] else None
    if stored is not None:
        return TranscriptionInfo(**stored)
    job = (
        conn.execute("SELECT * FROM jobs WHERE id = ?", (row["job_id"],)).fetchone()
        if row["job_id"]
        else None
    )
    if job is None:
        return TranscriptionInfo(state="failed", message="Tarefa de transcrição não encontrada.")
    status = job["status"]
    if status in (JobStatus.QUEUED, JobStatus.RUNNING):
        return TranscriptionInfo(state="pending", message=job["message"])
    if status == JobStatus.INTERRUPTED:
        return TranscriptionInfo(
            state="interrupted",
            message="O estúdio fechou durante a transcrição. Retome a tarefa ou digite o texto.",
        )
    if status == JobStatus.CANCELLED:
        return TranscriptionInfo(
            state="cancelled", message="Transcrição cancelada. Digite o texto, se quiser."
        )
    if status == JobStatus.FAILED:
        return TranscriptionInfo(state="failed", message=job["error_detail"] or job["error_code"])
    return TranscriptionInfo(state="done")


def _view(
    conn: sqlite3.Connection, row: sqlite3.Row, positions: dict[str, int] | None = None
) -> DirectionNoteView:
    positions = positions if positions is not None else _positions(conn, row["project_id"])
    machine = row["machine_text"]
    return DirectionNoteView(
        id=row["id"],
        project_id=row["project_id"],
        block_id=row["block_id"],
        block_position=positions.get(row["block_id"]) if row["block_id"] else None,
        origin=row["origin"],
        text=row["text"],
        status=row["status"],
        status_label=NOTE_STATUS_LABELS[row["status"]],
        has_audio=row["audio_relative_path"] is not None,
        audio_bytes=row["audio_bytes"],
        job_id=row["job_id"],
        machine_text=machine,
        edited_from_machine=machine is not None and machine != row["text"],
        transcription=_transcription(conn, row),
        revision=row["revision"],
        confirmed_by=row["confirmed_by"],
        confirmed_at=row["confirmed_at"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _snapshot(state: dict[str, Any]) -> dict[str, Any]:
    return {k: state[k] for k in FIELDS}


def _write_revision(
    conn: sqlite3.Connection, note_id: str, revision: int, change_kind: str, changed: list[str], snapshot: dict,
    actor: str, now: str,
) -> None:  # fmt: skip
    conn.execute(
        "INSERT INTO direction_note_revisions (note_id, revision, change_kind, changed_fields_json, snapshot_json, "
        "actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (note_id, revision, change_kind, dumps(changed), dumps(snapshot), actor, now),
    )


def _short(text: str, limit: int = 60) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[: limit - 1] + "…"


# ------------------------------------------------------------------ leitura


def list_notes(db: Database, project_id: str, status: str | None = None) -> list[DirectionNoteView]:
    with db.read() as conn:
        _project(conn, project_id)
        positions = _positions(conn, project_id)
        query = "SELECT * FROM direction_notes WHERE project_id = ?"
        params: tuple = (project_id,)
        if status:
            query += " AND status = ?"
            params += (status,)
        rows = conn.execute(query + " ORDER BY created_at DESC, rowid DESC", params).fetchall()
        return [_view(conn, row, positions) for row in rows]


def get_note(db: Database, note_id: str) -> DirectionNoteView:
    with db.read() as conn:
        return _view(conn, _row(conn, note_id))


def note_revisions(db: Database, note_id: str) -> list[dict[str, Any]]:
    with db.read() as conn:
        _row(conn, note_id)
        rows = conn.execute(
            "SELECT * FROM direction_note_revisions WHERE note_id = ? ORDER BY revision", (note_id,)
        ).fetchall()
        return [
            {
                "revision": r["revision"],
                "change_kind": r["change_kind"],
                "changed_fields": json.loads(r["changed_fields_json"]),
                "snapshot": json.loads(r["snapshot_json"]),
                "actor": r["actor"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]


def audio_file(db: Database, store: MediaStore, note_id: str):
    with db.read() as conn:
        row = _row(conn, note_id)
    if row["audio_relative_path"] is None:
        raise NotFound("Esta nota não tem gravação.", code="no_audio")
    path = store.resolve(
        project_id=row["project_id"],
        storage="project",
        relative_path=row["audio_relative_path"],
        linked_root=None,
    )
    if not path.is_file():
        raise NotFound("Arquivo da gravação ausente.", code="file_missing")
    return path, row["audio_mime"]


# ------------------------------------------------------------------ criar


def create_typed_note(
    db: Database, project_id: str, data: DirectionNoteCreate, actor: str
) -> DirectionNoteView:
    now = utc_now()
    note_id = str(uuid.uuid4())
    with db.transaction() as conn:
        _project(conn, project_id)
        _check_block(conn, project_id, data.block_id)
        conn.execute(
            "INSERT INTO direction_notes (id, project_id, block_id, origin, text, status, created_at, updated_at) "
            "VALUES (?, ?, ?, 'typed', ?, 'draft', ?, ?)",
            (note_id, project_id, data.block_id, data.text, now, now),
        )
        state = {"text": data.text, "block_id": data.block_id, "status": "draft"}
        _write_revision(conn, note_id, 1, "created", list(FIELDS), state, actor, now)
        record_history(
            conn, project_id, "direction_note_created", f"Nota de direção digitada: “{_short(data.text)}”.", actor,
            subject_type="direction_note", subject_id=note_id, subject_revision=1, now=now,
        )  # fmt: skip
        return _view(conn, _row(conn, note_id))


def create_voice_note(
    db: Database,
    store: MediaStore,
    project_id: str,
    audio: bytes,
    mime: str | None,
    actor: str,
    block_id: str | None = None,
) -> tuple[DirectionNoteView, str]:
    """Guarda a gravação e põe a transcrição local na fila. Devolve a nota (rascunho vazio) e o id da tarefa."""
    if not audio:
        raise InvalidOperation("Gravação vazia.", code="empty_audio")
    if len(audio) > MAX_VOICE_BYTES:
        raise InvalidOperation(
            f"Gravação grande demais (máximo {MAX_VOICE_BYTES // (1024 * 1024)} MB). Grave um trecho curto.",
            code="audio_too_large",
        )
    extension = audio_extension(mime)
    note_id = str(uuid.uuid4())
    relative = f"voz/{note_id}{extension}"
    with db.read() as conn:
        _project(conn, project_id)
        _check_block(conn, project_id, block_id)
    target = store.resolve(project_id=project_id, storage="project", relative_path=relative, linked_root=None)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(audio)
    digest = hashlib.sha256(audio).hexdigest()
    now = utc_now()
    try:
        # Nota e tarefa na MESMA transação: o worker só enxerga a tarefa quando a nota que ela lê já existe.
        with db.transaction() as conn:
            job, _ = jobs.enqueue_job_in(
                conn,
                kind=KIND_TRANSCRIBE_VOICE,
                project_id=project_id,
                input_revision=None,
                idempotency_key=f"voz:{note_id}",
                params={"note_id": note_id, "project_id": project_id},
            )
            conn.execute(
                "INSERT INTO direction_notes (id, project_id, block_id, origin, text, status, audio_relative_path, "
                "audio_mime, audio_sha256, audio_bytes, job_id, created_at, updated_at) "
                "VALUES (?, ?, ?, 'voice', '', 'draft', ?, ?, ?, ?, ?, ?, ?)",
                (note_id, project_id, block_id, relative, (mime or "").split(";")[0].strip().lower(), digest,
                 len(audio), job.id, now, now),
            )  # fmt: skip
            state = {"text": "", "block_id": block_id, "status": "draft"}
            _write_revision(conn, note_id, 1, "recorded", list(FIELDS), state, actor, now)
            record_history(
                conn, project_id, "direction_note_recorded",
                f"Nota de direção gravada ({len(audio) // 1024} KB); transcrição local na fila.", actor,
                subject_type="direction_note", subject_id=note_id, subject_revision=1,
                details={"job_id": job.id, "audio_sha256": digest}, now=now,
            )  # fmt: skip
            return _view(conn, _row(conn, note_id)), job.id
    except BaseException:
        target.unlink(missing_ok=True)
        raise


# ------------------------------------------------------------------ editar e decidir


def _check_revision(row: sqlite3.Row, expected: int) -> None:
    if row["revision"] != expected:
        raise RevisionConflict(
            f"A nota mudou (revisão {row['revision']}, você viu a {expected}). Recarregue antes de alterar.",
            current_revision=row["revision"],
        )


def _apply(
    conn: sqlite3.Connection, row: sqlite3.Row, new: dict[str, Any], *, change_kind: str, actor: str, now: str,
    extra_sql: str = "", extra_args: tuple = (),
) -> tuple[int, list[str]]:  # fmt: skip
    current = {"text": row["text"], "block_id": row["block_id"], "status": row["status"]}
    changed = [k for k in FIELDS if new[k] != current[k]]
    revision = row["revision"] + 1
    conn.execute(
        f"UPDATE direction_notes SET text = ?, block_id = ?, status = ?, revision = ?, updated_at = ?{extra_sql} "  # noqa: S608 - trechos fixos
        "WHERE id = ? AND revision = ?",
        (new["text"], new["block_id"], new["status"], revision, now, *extra_args, row["id"], row["revision"]),
    )
    _write_revision(conn, row["id"], revision, change_kind, changed, _snapshot(new), actor, now)
    return revision, changed


def update_note(db: Database, note_id: str, patch: DirectionNotePatch, actor: str) -> DirectionNoteView:
    with db.transaction() as conn:
        row = _row(conn, note_id)
        _check_revision(row, patch.expected_revision)
        if row["status"] == "discarded":
            raise InvalidOperation("Nota descartada: reabra-a antes de editar.", code="discarded")
        new = {"text": row["text"], "block_id": row["block_id"], "status": row["status"]}
        if patch.text is not None:
            new["text"] = patch.text
        if patch.clear_block:
            new["block_id"] = None
        elif patch.block_id is not None:
            _check_block(conn, row["project_id"], patch.block_id)
            new["block_id"] = patch.block_id
        if new["text"] == row["text"] and new["block_id"] == row["block_id"]:
            return _view(conn, row)
        reopened = row["status"] == "confirmed"
        new["status"] = "draft"
        now = utc_now()
        revision, changed = _apply(
            conn, row, new, change_kind="edited", actor=actor, now=now,
            extra_sql=", confirmed_by = NULL, confirmed_at = NULL",
        )  # fmt: skip
        summary = "Nota de direção editada" + (
            " (era instrução confirmada: voltou para rascunho)." if reopened else "."
        )
        record_history(
            conn, row["project_id"], "direction_note_edited", summary, actor, subject_type="direction_note",
            subject_id=note_id, subject_revision=revision, details={"changed": changed}, now=now,
        )  # fmt: skip
        return _view(conn, _row(conn, note_id))


def confirm_note(
    db: Database, note_id: str, decision: DirectionNoteDecision, actor: str
) -> DirectionNoteView:
    """Decisão humana: o texto conferido passa a valer como instrução. Nada é gerado nem executado."""
    if not actor or not actor.strip():
        raise InvalidOperation("A confirmação precisa identificar a pessoa.")
    with db.transaction() as conn:
        row = _row(conn, note_id)
        _check_revision(row, decision.expected_revision)
        if row["status"] == "confirmed":
            return _view(conn, row)
        if row["status"] == "discarded":
            raise InvalidOperation("Nota descartada: reabra-a antes de confirmar.", code="discarded")
        if not row["text"].strip():
            raise InvalidOperation("Escreva ou confira o texto antes de confirmar.", code="empty_text")
        info = _transcription(conn, row)
        if info is not None and info.state == "pending":
            raise InvalidOperation(
                "A transcrição ainda está em andamento: espere terminar para conferir o texto.",
                code="transcription_pending",
            )
        now = utc_now()
        new = {"text": row["text"], "block_id": row["block_id"], "status": "confirmed"}
        revision, _ = _apply(
            conn, row, new, change_kind="confirmed", actor=actor, now=now,
            extra_sql=", confirmed_by = ?, confirmed_at = ?", extra_args=(actor, now),
        )  # fmt: skip
        record_history(
            conn, row["project_id"], "direction_note_confirmed",
            f"Instrução confirmada: “{_short(row['text'])}”. Nada foi gerado.", actor,
            subject_type="direction_note", subject_id=note_id, subject_revision=revision, now=now,
        )  # fmt: skip
        return _view(conn, _row(conn, note_id))


def set_discarded(
    db: Database, note_id: str, decision: DirectionNoteDecision, actor: str, discarded: bool = True
) -> DirectionNoteView:
    with db.transaction() as conn:
        row = _row(conn, note_id)
        _check_revision(row, decision.expected_revision)
        target = "discarded" if discarded else "draft"
        if row["status"] == target:
            return _view(conn, row)
        if not discarded and row["status"] != "discarded":
            return _view(conn, row)
        now = utc_now()
        new = {"text": row["text"], "block_id": row["block_id"], "status": target}
        revision, _ = _apply(
            conn, row, new, change_kind="discarded" if discarded else "reopened", actor=actor, now=now,
            extra_sql=", confirmed_by = NULL, confirmed_at = NULL",
        )  # fmt: skip
        record_history(
            conn, row["project_id"], "direction_note_discarded" if discarded else "direction_note_reopened",
            "Nota de direção descartada (continua no histórico)." if discarded else "Nota de direção reaberta.",
            actor, subject_type="direction_note", subject_id=note_id, subject_revision=revision, now=now,
        )  # fmt: skip
        return _view(conn, _row(conn, note_id))


# ------------------------------------------------------------------ resultado da transcrição


def record_transcription(
    db: Database, note_id: str, *, text: str | None, info: TranscriptionInfo
) -> DirectionNoteView:
    """Guarda o resultado da tarefa. O texto da máquina só preenche o rascunho se a pessoa ainda não escreveu."""
    with db.transaction() as conn:
        row = _row(conn, note_id)
        now = utc_now()
        conn.execute(
            "UPDATE direction_notes SET machine_text = ?, transcription_json = ?, updated_at = ? WHERE id = ?",
            (text, dumps(info.model_dump()), now, note_id),
        )
        row = _row(conn, note_id)
        filled = False
        if text and not row["text"].strip() and row["status"] == "draft":
            new = {"text": text, "block_id": row["block_id"], "status": "draft"}
            _apply(conn, row, new, change_kind="transcribed", actor=MACHINE_ACTOR, now=now)
            filled = True
        summary = (
            "Transcrição local pronta: texto em rascunho para conferir."
            if filled
            else "Transcrição local concluída (o texto já digitado foi mantido)."
            if text
            else f"Transcrição local sem texto: {info.message or 'nada reconhecido'}."
        )
        record_history(
            conn, row["project_id"], "direction_note_transcribed", summary, MACHINE_ACTOR,
            subject_type="direction_note", subject_id=note_id, details={"state": info.state, **info.method}, now=now,
        )  # fmt: skip
        return _view(conn, _row(conn, note_id))
