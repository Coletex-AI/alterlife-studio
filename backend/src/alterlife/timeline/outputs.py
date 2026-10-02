"""Saídas da montagem (etapa 6): prévia MP4 (tarefa em segundo plano), pacote CapCut e a marcação de final.

Cada saída guarda o hash da linha do tempo usada; a interface mostra se ainda é a atual. Saída feita com algo
faltando se chama “prévia incompleta”. Marcar como final exige linha do tempo completa e todas as falas aprovadas.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import uuid
from pathlib import Path
from typing import Any

from ..config import Settings
from ..domain.assembly import (
    USABLE_STATUSES,
    AssemblyOutputView,
    FinalizeRequest,
    PackageCheck,
    PreviewStarted,
    TimelineView,
)
from ..domain.errors import DomainError, InvalidOperation, NotFound, RevisionConflict
from ..exports import capcut
from ..exports.storyboard import slugify, srt_text
from ..jobs import service as jobs
from ..jobs.process import run_process
from ..media.compat import media_file
from ..media.probe import find_ffmpeg
from ..production.flow import recheck_media, result_file
from ..projects.service import get_workspace
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history
from ..storage.media import MediaStore
from .service import build_timeline, get_timeline, original_media, output_view

KIND_RENDER_PREVIEW = "render_preview"
MAX_PACKAGE_BYTES = 2 * 1024 * 1024 * 1024


def clip_files(db: Database, store: MediaStore, timeline: TimelineView) -> dict[str, Path]:
    """Arquivo de cada resultado usado. A linha do tempo já tira do caminho o que está ausente; se um arquivo some
    depois disso, a montagem para em vez de sair com preto no lugar e o rótulo errado."""
    found: dict[str, Path] = {}
    for clip in timeline.clips:
        if clip.result_id and clip.status in USABLE_STATUSES:
            try:
                found[clip.result_id] = result_file(db, store, clip.result_id)[0]
            except DomainError as exc:
                raise InvalidOperation(
                    f"Bloco {clip.block_position:02d}: o arquivo aprovado sumiu durante a montagem. "
                    "Recarregue a página e confira a linha do tempo.",
                    code="file_missing",
                ) from exc
    return found


def recheck_approved(db: Database, store: MediaStore, settings: Settings, project_id: str) -> None:
    """Vídeo aprovado que não pôde ser conferido na importação é conferido de novo antes de montar."""
    with db.read() as conn:
        ids = [
            row["id"]
            for row in conn.execute(
                "SELECT id FROM generation_results WHERE project_id = ? AND status = 'approved' "
                "AND media_kind = 'video' AND media_check = 'unchecked'",
                (project_id,),
            )
        ]
    for result_id in ids:
        recheck_media(db, store, settings, result_id)


def source_file(db: Database, store: MediaStore, timeline: TimelineView) -> Path:
    try:
        return media_file(db, store, str(timeline.audio_source["media_id"]))[0]
    except DomainError as exc:
        raise InvalidOperation(
            "O vídeo original (fonte do áudio) não está acessível.", code="media_missing"
        ) from exc


def save_output(
    db: Database,
    store: MediaStore,
    *,
    project_id: str,
    kind: str,
    timeline: TimelineView,
    file_path: Path | None,
    manifest: dict[str, Any],
    actor: str,
    job_id: str | None = None,
) -> AssemblyOutputView:
    output_id = str(uuid.uuid4())
    now = utc_now()
    manifest = {**manifest, "speech_sha256": timeline.speech_sha256}
    relative = sha = size = None
    if file_path is not None:
        project_dir = store.project_dir(project_id)
        relative = file_path.relative_to(project_dir).as_posix()
        data_hash = hashlib.sha256()
        with file_path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                data_hash.update(chunk)
        sha = data_hash.hexdigest()
        size = file_path.stat().st_size
    complete = timeline.complete if kind != "final" else True
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO assembly_outputs (id, project_id, kind, complete, timeline_sha256, manifest_json, "
            "relative_path, sha256, size_bytes, job_id, actor, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (output_id, project_id, kind, int(complete), timeline.timeline_sha256, dumps(manifest), relative, sha,
             size, job_id, actor, now),
        )  # fmt: skip
        row = conn.execute("SELECT * FROM assembly_outputs WHERE id = ?", (output_id,)).fetchone()
        view = output_view(row, timeline.timeline_sha256, timeline.speech_sha256)
        summary = {
            "preview": f"Prévia MP4 montada ({view.label}). Nada foi gerado: só o que já estava aprovado.",
            "capcut": f"Pacote para o CapCut montado ({view.label}); não é um projeto do CapCut.",
            "final": "Montagem marcada como final: todos os blocos com cena aprovada e todas as falas revisadas.",
        }[kind]
        record_history(
            conn, project_id, f"assembly_{kind}", summary, actor,
            subject_type="assembly_output", subject_id=output_id,
            details={"timeline_sha256": timeline.timeline_sha256, "complete": complete, "sha256": sha}, now=now,
        )  # fmt: skip
    return view


# ------------------------------------------------------------------ prévia


def start_preview(db: Database, store: MediaStore, project_id: str, actor: str) -> PreviewStarted:
    """Põe a prévia na fila. A mesma linha do tempo reaproveita a tarefa (e a prévia) que já existe."""
    timeline = get_timeline(db, store, project_id)
    job, created = jobs.enqueue_job(
        db,
        kind=KIND_RENDER_PREVIEW,
        project_id=project_id,
        input_revision=None,
        idempotency_key=f"previa:{project_id}:{timeline.timeline_sha256}",
        params={"project_id": project_id, "timeline_sha256": timeline.timeline_sha256, "actor": actor},
    )
    return PreviewStarted(job_id=job.id, reused=not created)


def render_preview_now(
    db: Database,
    store: MediaStore,
    settings: Settings,
    project_id: str,
    *,
    cancel=None,
    progress=None,
) -> tuple[TimelineView, Path, dict[str, Any]]:
    """Monta a prévia com a linha do tempo atual e devolve (linha do tempo, arquivo, manifesto)."""
    from ..exports.ffmpeg import preview_size, render_preview, stream_durations
    from ..media.probe import find_ffprobe

    ffmpeg = find_ffmpeg(settings)
    if ffmpeg is None:
        raise InvalidOperation("O FFmpeg não foi encontrado: sem ele não há prévia.", code="ffmpeg_missing")
    recheck_approved(db, store, settings, project_id)
    ws = get_workspace(db, store, project_id)
    with db.read() as conn:
        timeline = build_timeline(conn, ws, store)
    original = original_media(ws)
    source = source_file(db, store, timeline)
    files = clip_files(db, store, timeline)
    size = preview_size(original.width, original.height)
    folder = store.project_dir(project_id) / "montagem" / "previas"
    name = f"previa{'' if timeline.complete else '-incompleta'}-{timeline.timeline_sha256[:8]}.mp4"
    partial = folder / f".{uuid.uuid4().hex}.parcial.mp4"
    if progress:
        progress(0.1, "Montando a prévia com o FFmpeg…")
    try:
        render_preview(
            ffmpeg, timeline, source, original.audio_codec is not None, files, size, partial, cancel=cancel
        )
        target = folder / name
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)
    ffprobe = find_ffprobe(settings)
    measured = stream_durations(ffprobe, target) if ffprobe else {"video_us": None, "audio_us": None}
    manifest = {
        "file_name": name,
        "size": {"width": size[0], "height": size[1]},
        "measured": measured,
        "expected_duration_us": timeline.duration_us,
        "complete": timeline.complete,
        "issues": [i.message for i in timeline.issues if i.severity in ("conflict", "warning")],
        "clips": [
            {
                "block_id": c.block_id,
                "result_id": c.result_id,
                "status": c.status,
                "audio_policy": c.audio_policy,
            }
            for c in timeline.clips
        ],
    }
    return timeline, target, manifest


# ------------------------------------------------------------------ pacote CapCut


def _extract_audio(settings: Settings, source: Path, out: Path) -> tuple[Path | None, str]:
    ffmpeg = find_ffmpeg(settings)
    if ffmpeg is None:
        return None, "FFmpeg não encontrado; use o áudio do vídeo original"
    out.parent.mkdir(parents=True, exist_ok=True)
    run = run_process(
        [ffmpeg, "-hide_banner", "-nostdin", "-loglevel", "error", "-y", "-i", str(source),
         "-map", "0:a:0", "-vn", "-sn", "-dn", "-c:a", "aac", "-b:a", "192k", str(out)],
        timeout_s=600,
    )  # fmt: skip
    if run.returncode != 0 or not out.is_file():
        return None, "o FFmpeg não extraiu o áudio; use o áudio do vídeo original"
    return out, "áudio do vídeo original, convertido para AAC sem corte"


def build_capcut_package(
    db: Database, store: MediaStore, settings: Settings, project_id: str, actor: str
) -> AssemblyOutputView:
    recheck_approved(db, store, settings, project_id)
    ws = get_workspace(db, store, project_id)
    with db.read() as conn:
        timeline = build_timeline(conn, ws, store)
    original = original_media(ws)
    source = source_file(db, store, timeline)
    files = clip_files(db, store, timeline)
    folder = store.project_dir(project_id) / "montagem" / "capcut"
    work = folder / f".{uuid.uuid4().hex}"
    try:
        audio, note = (None, "o vídeo original não tem áudio")
        if original.audio_codec is not None:
            audio, note = _extract_audio(settings, source, work / "audio.m4a")
        aspect = (
            f"{original.width}×{original.height}" if original.width and original.height else "do original"
        )
        if original.width and original.height and original.width * 16 == original.height * 9:
            aspect = "9:16"
        data, manifest = capcut.package_bytes(
            project_name=ws.project.name, timeline=timeline, clip_files=files, audio_file=audio,
            audio_note=note, srt=srt_text(ws), aspect=aspect,
        )  # fmt: skip
        if len(data) > MAX_PACKAGE_BYTES:
            raise InvalidOperation("O pacote passou de 2 GB.", code="package_too_large")
        state = "" if timeline.complete else "-previa-incompleta"
        name = f"capcut-{slugify(ws.project.name)}{state}-{timeline.timeline_sha256[:8]}.zip"
        target = folder / name
        folder.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    manifest_summary = {
        "file_name": name,
        "complete": timeline.complete,
        "clips": len([c for c in manifest["clips"] if c["file"]]),
        "audio": manifest["audio"]["packaged"],
        "measured": {},
    }
    return save_output(
        db, store, project_id=project_id, kind="capcut", timeline=timeline, file_path=target,
        manifest=manifest_summary, actor=actor,
    )  # fmt: skip


def verify_capcut_package(
    db: Database, store: MediaStore, project_id: str, data: bytes | Path
) -> PackageCheck:
    """Confere um pacote trazido de volta contra a linha do tempo atual. Não grava nada."""
    if (len(data) if isinstance(data, bytes) else data.stat().st_size) == 0:
        raise InvalidOperation("Arquivo vazio.", code="empty_file")
    return capcut.check_package(data, get_timeline(db, store, project_id))


# ------------------------------------------------------------------ final e arquivos


def finalize(
    db: Database, store: MediaStore, project_id: str, request: FinalizeRequest, actor: str
) -> AssemblyOutputView:
    if not actor.strip():
        raise InvalidOperation("Decisões precisam identificar o revisor humano.")
    timeline = get_timeline(db, store, project_id)
    if timeline.timeline_sha256 != request.expected_timeline_sha256:
        raise RevisionConflict(
            "A linha do tempo mudou desde que você a viu. Nada foi marcado; confira de novo.",
            current=timeline.timeline_sha256,
        )
    if timeline.final_blockers:
        raise InvalidOperation(
            "Ainda não dá para marcar como final: " + " ".join(timeline.final_blockers),
            code="not_final",
            blockers=timeline.final_blockers,
        )
    manifest = {
        "file_name": None,
        "clips": [
            {"block_id": c.block_id, "block_revision": c.block_revision, "result_id": c.result_id,
             "timeline_start_us": c.timeline_start_us, "timeline_end_us": c.timeline_end_us,
             "audio_policy": c.audio_policy}
            for c in timeline.clips
        ],
        "speech": timeline.speech,
        "measured": {},
    }  # fmt: skip
    return save_output(
        db, store, project_id=project_id, kind="final", timeline=timeline, file_path=None,
        manifest=manifest, actor=actor,
    )  # fmt: skip


def output_file(db: Database, store: MediaStore, output_id: str) -> tuple[Path, str, str]:
    with db.read() as conn:
        row = conn.execute("SELECT * FROM assembly_outputs WHERE id = ?", (output_id,)).fetchone()
    if row is None:
        raise NotFound("Saída não encontrada.", output_id=output_id)
    if row["relative_path"] is None:
        raise NotFound("Esta saída não tem arquivo.", code="file_missing")
    path = store.resolve(
        project_id=row["project_id"], storage="project", relative_path=row["relative_path"], linked_root=None
    )
    if not path.is_file():
        raise NotFound("Arquivo da saída ausente.", code="file_missing")
    mime = "video/mp4" if row["kind"] == "preview" else "application/zip"
    return path, mime, json.loads(row["manifest_json"]).get("file_name") or path.name
