"""P56: contexto e transcrição dos bytes avaliados, sem mutação de mídia/aprovações."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

from ..analysis.audio import extract_wav
from ..domain.errors import DomainError, InvalidOperation
from ..integrations import local_tools
from ..media.probe import find_ffmpeg, probe_media
from ..timeline.file_integrity import verified_copy
from ..timeline.outputs import output_file
from . import flow


def context(settings, db, store, result_id: str, source: str, *, transcribe: bool = False) -> dict:
    with db.read() as conn:
        row = flow._review_result(conn, result_id, source)
        expected_scene = None
        if source == "scene":
            item = flow._item(conn, row["export_id"], row["item_code"])
            if item:
                revision = conn.execute(
                    "SELECT snapshot_json FROM prompt_revisions WHERE prompt_id = ? AND revision = ?",
                    (item["prompt_id"], item["prompt_revision"]),
                ).fetchone()
                if revision:
                    expected_scene = {"prompt_id": item["prompt_id"], "revision": item["prompt_revision"],
                                      "fields": json.loads(revision["snapshot_json"])["fields"],
                                      "note": "Texto planejado da geração, não transcrição do áudio."}
    if source == "assembly":
        path = output_file(db, store, result_id)[0]
    elif source == "scene":
        if row["media_kind"] != "video":
            raise InvalidOperation("Escolha um vídeo.", code="review_video_required")
        path = flow.result_file(db, store, result_id)[0]
    else:
        raise InvalidOperation("Origem inválida para vídeo.", code="invalid_source")
    copy = verified_copy(path, row["size_bytes"], row["sha256"], settings.data_dir / "tmp" / "video-review")
    try:
        probe = probe_media(copy, settings)
        transcript = {"available": False, "segments": [], "reason": "Transcrição não pedida."}
        if transcribe:
            if not probe.audio_tracks:
                transcript["reason"] = "Vídeo sem áudio; boca/fala não avaliável."
            else:
                ffmpeg = find_ffmpeg(settings)
                if not ffmpeg:
                    raise InvalidOperation("FFmpeg não encontrado.", code="ffmpeg_unavailable")
                try:
                    with tempfile.TemporaryDirectory(prefix="review-audio-") as folder:
                        wav = extract_wav(ffmpeg, copy, 0, Path(folder) / "audio.wav", tracks=len(probe.audio_tracks))
                        text = local_tools.run_tvideo_transcribe(settings, wav, duration_us=probe.duration_us)
                    transcript = {"available": True, "segments": [
                        {"start_us": s.start_us, "end_us": s.end_us, "text": s.text} for s in text.segments
                    ], "method": text.method, "reason": None}
                except DomainError as exc:
                    transcript["reason"] = f"Fala não transcrita: {exc.message}. Boca/fala não avaliável."
        return {"result_id": result_id, "source": source, "project_id": row["project_id"],
                "revision": row["revision"], "sha256": row["sha256"], "duration_us": probe.duration_us,
                "transcript": transcript, "expected_scene": expected_scene}
    finally:
        copy.unlink(missing_ok=True)


def frame(settings, db, store, result_id: str, source: str, time_us: int,
          revision: int, sha256: str) -> bytes:
    from .continuation_media import extract_png

    with db.read() as conn:
        row = flow._review_result(conn, result_id, source)
    if row["revision"] != revision or row["sha256"] != sha256:
        raise InvalidOperation("O vídeo mudou depois do parecer; releia a avaliação.", code="stale_review")
    path = (output_file(db, store, result_id) if source == "assembly" else flow.result_file(db, store, result_id))[0]
    copy = verified_copy(path, row["size_bytes"], row["sha256"], settings.data_dir / "tmp" / "video-review")
    try:
        duration = probe_media(copy, settings).duration_us
        if time_us < 0 or time_us >= duration:
            raise InvalidOperation("Instante fora do vídeo.", code="frame_out_of_range")
        ffmpeg = find_ffmpeg(settings)
        if not ffmpeg:
            raise InvalidOperation("FFmpeg não encontrado.", code="ffmpeg_unavailable")
        return extract_png(ffmpeg, copy, time_us)
    finally:
        copy.unlink(missing_ok=True)
