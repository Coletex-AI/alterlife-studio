"""V06: medição V05, prévia separada e revisão reversível da montagem autoral."""
from __future__ import annotations

import json
import subprocess
import uuid
from pathlib import Path
from types import SimpleNamespace

import cv2
from fastapi import Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from ..domain.assembly import ClipEditIn, ClipEditProposal
from ..domain.errors import InvalidOperation, NotFound, RevisionConflict
from ..media.audio_shift import audio_shift_filter
from ..media.probe import find_ffmpeg, find_ffprobe
from ..storage.media import check_uuid
from . import edit_service, lip_sync_measure


class MeasureIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mouth: tuple[int, int, int, int]
    anchor: tuple[int, int, int, int]
    expected_timeline_sha256: str = Field(min_length=64, max_length=64)


class RevisionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_timeline_sha256: str = Field(min_length=64, max_length=64)


def context(db, store, project_id, block_id, expected=None):
    timeline, state = edit_service._read(db, store, project_id, block_id)
    if expected is not None and timeline.timeline_sha256 != expected:
        raise RevisionConflict("A montagem mudou. Meça de novo; nada foi aplicado.", current=timeline.timeline_sha256)
    inputs = edit_service._usable(state)
    if not state.has_audio or state.policy != "preserve":
        raise InvalidOperation("Sincronia exige vídeo com áudio preservado nesta cena.", code="sync_not_applicable")
    path = edit_service._file(db, store, inputs)
    clip = next(c for c in timeline.clips if c.block_id == block_id)
    return timeline, state, inputs, path, clip


def directory(store, project_id: str, measurement_id: str) -> Path:
    return store.project_dir(project_id) / "lip-sync" / check_uuid(measurement_id)


def read_measurement(store, project_id, block_id, measurement_id):
    folder = directory(store, project_id, measurement_id)
    try:
        data = json.loads((folder / "measurement.json").read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise NotFound("Medição não encontrada.") from exc
    if data["block_id"] != block_id:
        raise NotFound("Medição não encontrada nesta cena.")
    return folder, data


def proposal_for(clip, shift_us):
    edit = clip.edit
    return ClipEditProposal(
        source_in_us=edit.source_in_us if edit else None,
        source_out_us=edit.source_out_us if edit else None,
        gain_db=edit.gain_db or 0 if edit else 0,
        audio_shift_us=shift_us,
    )


def measure(db, store, settings, project_id, block_id, body):
    timeline, _, inputs, path, clip = context(db, store, project_id, block_id, body.expected_timeline_sha256)
    ffmpeg, ffprobe = find_ffmpeg(settings), find_ffprobe(settings)
    if not ffmpeg or not ffprobe:
        raise InvalidOperation("FFmpeg e FFprobe são necessários para medir a sincronia.")
    measurement_id = str(uuid.uuid4())
    folder = directory(store, project_id, measurement_id)
    previous_shift = clip.edit.audio_shift_us if clip.edit else 0
    args = SimpleNamespace(
        output=folder, video=path, audio=None, ffmpeg=ffmpeg, ffprobe=ffprobe,
        anchor=body.anchor, mouth=body.mouth, dark_threshold=35, min_tracking=0.6,
        max_lag_s=0.75, audio_offset_ms=previous_shift / 1000,
    )
    try:
        result = lip_sync_measure.diagnose(args)
    except (ValueError, subprocess.SubprocessError, cv2.error) as exc:
        raise InvalidOperation(f"Não deu para medir: {exc}", code="sync_measure_failed") from exc
    delta = result.get("audio_shift_proposal_ms")
    reliable = delta is not None and result.get("correlation", 0) >= 0.5
    total_shift = previous_shift + round(delta * 1000) if reliable else None
    if total_shift is not None and abs(total_shift) > 750_000:
        reliable, total_shift = False, None
    response = {
        "id": measurement_id, "measured": reliable,
        "message": "Estimativa de envelope; assista e ouça a prévia antes de aplicar." if reliable else "não deu para medir",
        "correlation": result.get("correlation"),
        "audio_delay_ms": -result["mouth_minus_audio_ms"] if reliable else None,
        "correction_ms": delta if reliable else None,
        "resolution_ms": result.get("resolution_ms"),
    }
    if reliable:
        # Mesmo deslocamento usado na montagem; antes do corte. Nunca sobrescreve a fonte.
        sync = audio_shift_filter(total_shift, inputs.clip_duration_us)
        start, end = clip.source_in_us / 1e6, clip.source_out_us / 1e6
        af = f"{sync}atrim=start={start:.6f}:end={end:.6f},asetpts=PTS-STARTPTS,volume={clip.gain_db:.1f}dB"
        vf = f"trim=start={start:.6f}:end={end:.6f},setpts=PTS-STARTPTS"
        try:
            subprocess.run(  # noqa: S603 - executável configurado, mídia por ID e sem shell
                [ffmpeg, "-v", "error", "-n", "-i", str(path), "-vf", vf, "-af", af,
                 "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p",
                 "-c:a", "aac", "-movflags", "+faststart", str(folder / "preview.mp4")],
                check=True, capture_output=True, timeout=180,
            )
        except subprocess.SubprocessError as exc:
            raise InvalidOperation("A prévia corrigida falhou; nenhum ajuste foi gravado.", code="sync_preview_failed") from exc
    (folder / "measurement.json").write_text(json.dumps({
        "block_id": block_id, "timeline_sha256": timeline.timeline_sha256,
        "result_sha256": inputs.result_sha256, "audio_shift_us": total_shift,
        "response": response,
    }, ensure_ascii=False), encoding="utf-8")
    return response


def save_shift(db, store, settings, project_id, block_id, body, actor, actor_kind, shift_us):
    _, _, _, _, clip = context(db, store, project_id, block_id, body.expected_timeline_sha256)
    proposal = proposal_for(clip, shift_us)
    checked = edit_service.check_clip_edit(db, store, settings, project_id, block_id, proposal)
    if not checked.ok:
        raise InvalidOperation("; ".join(checked.problems))
    if clip.edit and clip.edit.audio_shift_us == shift_us or not clip.edit and shift_us == 0:
        raise InvalidOperation("A sincronia já está neste valor.", code="no_change")
    # Mantém corte, volume e as confirmações do ajuste atual. Não aceita riscos novos silenciosamente.
    previous = clip.edit.acknowledged_risks if clip.edit else []
    risks = [r.key for r in checked.risks]
    if sorted(risks) != sorted(previous):
        raise InvalidOperation("Os riscos do corte mudaram. Confira o corte antes de aplicar a sincronia.")
    note = (clip.edit.note if clip.edit else None) or "Sincronia medida pela V05 e prévia conferida no Estúdio."
    data = ClipEditIn(
        **proposal.model_dump(), expected_timeline_sha256=body.expected_timeline_sha256,
        base_edit_id=checked.base_edit_id, expected_proposal_sha256=checked.proposal_sha256,
        acknowledged_risks=risks, note=note,
    )
    return edit_service.edit_clip(db, store, settings, project_id, block_id, data, actor, actor_kind)


def register_routes(app, settings, db, store):
    base = "/api/projects/{project_id}/timeline/blocks/{block_id}/lip-sync"

    @app.get(base + "/frame", tags=["montagem"])
    async def first_frame(project_id: str, block_id: str):
        def frame():
            _, _, _, path, _ = context(db, store, project_id, block_id)
            cap = cv2.VideoCapture(str(path))
            try:
                ok, image = cap.read()
            finally:
                cap.release()
            if not ok:
                raise InvalidOperation("Não deu para ler o primeiro quadro.")
            encoded, jpg = cv2.imencode(".jpg", image)
            if not encoded:
                raise InvalidOperation("Não deu para mostrar o primeiro quadro.")
            return Response(jpg.tobytes(), media_type="image/jpeg")
        return await run_in_threadpool(frame)

    @app.post(base, tags=["montagem"])
    async def measure_sync(project_id: str, block_id: str, body: MeasureIn):
        return await run_in_threadpool(measure, db, store, settings, project_id, block_id, body)

    @app.get(base + "/{measurement_id}/preview", tags=["montagem"])
    def preview_sync(project_id: str, block_id: str, measurement_id: str):
        folder, data = read_measurement(store, project_id, block_id, measurement_id)
        if not data["response"]["measured"]:
            raise InvalidOperation("não deu para medir")
        return FileResponse(folder / "preview.mp4", media_type="video/mp4")

    @app.post(base + "/{measurement_id}/apply", tags=["montagem"], operation_id="apply_lip_sync")
    async def apply_sync(project_id: str, block_id: str, measurement_id: str, body: RevisionIn):
        def apply():
            _, data = read_measurement(store, project_id, block_id, measurement_id)
            if not data["response"]["measured"] or data["audio_shift_us"] is None:
                raise InvalidOperation("não deu para medir")
            if body.expected_timeline_sha256 != data["timeline_sha256"]:
                raise RevisionConflict("Esta medição é de outra revisão. Meça de novo.", current=data["timeline_sha256"])
            return save_shift(db, store, settings, project_id, block_id, body, settings.reviewer_name,
                              settings.reviewer_kind, data["audio_shift_us"])
        return await run_in_threadpool(apply)

    @app.post(base + "/reset", tags=["montagem"], operation_id="reset_lip_sync")
    async def reset_sync(project_id: str, block_id: str, body: RevisionIn):
        return await run_in_threadpool(save_shift, db, store, settings, project_id, block_id, body,
                                      settings.reviewer_name, settings.reviewer_kind, 0)
