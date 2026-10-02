"""Tarefa ``transcribe_voice``: áudio da nota → WAV 16 kHz → TVideo (local) → rascunho editável.

Sem FFmpeg ou sem TVideo a tarefa termina sem texto e diz o motivo: a gravação continua guardada e a pessoa pode
digitar. A tarefa nunca confirma a nota nem dispara outra ação.
"""

from __future__ import annotations

import shutil
import wave
from pathlib import Path
from typing import Any

from ..analysis import audio
from ..config import Settings
from ..domain.direction import TranscriptionInfo
from ..domain.errors import InvalidOperation, ToolFailed, ToolUnavailable
from ..domain.jobs import JobView
from ..domain.timecode import format_seconds_ptbr
from ..integrations import local_tools
from ..jobs.worker import Step, StepContext, StepUnavailable
from ..media.probe import find_ffmpeg
from ..storage.database import Database
from ..storage.media import MediaStore
from . import service
from .service import KIND_TRANSCRIBE_VOICE, MAX_VOICE_US


class VoiceHandlers:
    def __init__(self, db: Database, store: MediaStore, settings: Settings) -> None:
        self.db = db
        self.store = store
        self.settings = settings

    def as_dict(self) -> dict[str, Any]:
        return {KIND_TRANSCRIBE_VOICE: self.transcribe_voice}

    def _work_dir(self, job: JobView) -> Path:
        return self.settings.data_dir / "tmp" / f"voz-{job.id}"

    def transcribe_voice(self, job: JobView) -> list[Step]:
        note_id = job.params["note_id"]
        settings = self.settings

        def prepare(ctx: StepContext) -> dict[str, Any]:
            ctx.result["project_id"] = job.params["project_id"]
            ctx.result["note_id"] = note_id
            ffmpeg = find_ffmpeg(settings)
            if ffmpeg is None:
                raise StepUnavailable(
                    "O FFmpeg não foi encontrado: sem ele a gravação não pode ser convertida para transcrição. "
                    "Digite o texto da nota.",
                    code="ffmpeg_missing",
                )
            path, _ = service.audio_file(self.db, self.store, note_id)
            ctx.progress(0.2, "Convertendo a gravação…", force=True)
            try:
                wav = audio.extract_wav(
                    ffmpeg, path, 0, self._work_dir(job) / "voz.wav", tracks=1, cancel=ctx.cancelled
                )
            except ToolFailed as exc:
                raise StepUnavailable(
                    f"Não foi possível ler a gravação: {exc.message}", code="audio_unreadable"
                ) from exc
            with wave.open(str(wav), "rb") as handle:
                duration_us = round(handle.getnframes() * 1_000_000 / handle.getframerate())
            if duration_us > MAX_VOICE_US:
                raise InvalidOperation(
                    f"Gravação longa demais ({format_seconds_ptbr(duration_us)} s; máximo "
                    f"{format_seconds_ptbr(MAX_VOICE_US)} s). Grave um trecho curto.",
                    code="audio_too_long",
                )
            return {"wav_path": str(wav), "duration_us": duration_us}

        def transcribe(ctx: StepContext) -> dict[str, Any]:
            prep = ctx.outputs["prepare"]
            if prep.get("available") is False:
                raise StepUnavailable(prep["reason"], code=prep.get("code", "unavailable"))
            ctx.progress(0.05, "Transcrevendo com o TVideo…", force=True)
            try:
                result = local_tools.run_tvideo_transcribe(
                    settings,
                    Path(prep["wav_path"]),
                    duration_us=prep["duration_us"],
                    profile="basic",
                    word_timestamps=False,
                    cancel=ctx.cancelled,
                )
            except ToolUnavailable as exc:
                raise StepUnavailable(f"TVideo indisponível: {exc.message}", code=exc.code) from exc
            except ToolFailed as exc:
                raise StepUnavailable(f"A transcrição falhou: {exc.message}", code=exc.code) from exc
            text = " ".join(" ".join(s.text.split()) for s in result.segments if s.text.strip()).strip()
            return {
                "available": True,
                "text": text,
                "language": result.language,
                "elapsed_s": result.elapsed_s,
                "method": result.method,
                "duration_us": prep["duration_us"],
            }

        def apply(ctx: StepContext) -> dict[str, Any]:
            out = ctx.outputs["transcribe"]
            if out.get("available") is False:
                info = TranscriptionInfo(state="unavailable", message=out.get("reason"))
                text = None
            else:
                method = {
                    "tool": "TVideo",
                    "language": out.get("language"),
                    "elapsed_s": out.get("elapsed_s"),
                    "duration_us": out.get("duration_us"),
                    **{
                        k: v
                        for k, v in (out.get("method") or {}).items()
                        if k in ("model", "function", "profile")
                    },
                }
                text = out["text"] or None
                info = TranscriptionInfo(
                    state="done",
                    message=None if text else "A transcrição não reconheceu fala na gravação.",
                    method=method,
                )
            service.record_transcription(self.db, note_id, text=text, info=info)
            shutil.rmtree(self._work_dir(job), ignore_errors=True)
            return {"note_id": note_id, "has_text": bool(text), "_result": {"note_id": note_id}}

        return [
            Step("prepare", "Converter a gravação (FFmpeg)", prepare, weight=1),
            Step("transcribe", "Transcrever localmente (TVideo)", transcribe, weight=4),
            Step("apply", "Pôr o texto em rascunho para conferir", apply, weight=0.5),
        ]
