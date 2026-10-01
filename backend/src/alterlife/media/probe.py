"""Identificação de qualquer vídeo pelo ffprobe: duração, imagem, codecs e **todas** as trilhas de áudio.

O ffprobe vem junto com o FFmpeg: procura-se ao lado do FFmpeg configurado ou no PATH.
"""

from __future__ import annotations

import json
import shutil
import tempfile
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import Any

from ..config import Settings
from ..domain.errors import ImportRejected, ToolUnavailable
from ..domain.timecode import seconds_to_us
from ..jobs.process import ProcessTimeout, run_process
from .mp4 import format_fps


@dataclass
class AudioTrack:
    position: int  # ordem entre as trilhas de áudio (0 = primeira)
    stream_index: int
    codec: str | None
    channels: int | None
    sample_rate: int | None
    language: str | None
    title: str | None
    default: bool

    def label(self) -> str:
        parts = [f"Trilha {self.position + 1}"]
        if self.language and self.language != "und":
            parts.append(f"idioma {self.language}")
        if self.title:
            parts.append(self.title)
        if self.codec:
            parts.append(self.codec)
        return " · ".join(parts)


@dataclass
class MediaProbe:
    duration_us: int
    container: str
    width: int | None
    height: int | None
    fps: str | None
    fps_fraction: Fraction | None
    video_codec: str | None
    audio_tracks: list[AudioTrack]
    size_bytes: int
    bit_rate: int | None
    rotation: int
    raw: dict[str, Any] = field(repr=False, default_factory=dict)

    @property
    def audio_codec(self) -> str | None:
        return self.audio_tracks[0].codec if self.audio_tracks else None

    def summary(self) -> dict[str, Any]:
        return {
            "duration_us": self.duration_us,
            "container": self.container,
            "width": self.width,
            "height": self.height,
            "fps": self.fps,
            "video_codec": self.video_codec,
            "rotation": self.rotation,
            "bit_rate": self.bit_rate,
            "audio_tracks": [
                {
                    "position": t.position,
                    "stream_index": t.stream_index,
                    "codec": t.codec,
                    "channels": t.channels,
                    "sample_rate": t.sample_rate,
                    "language": t.language,
                    "title": t.title,
                    "default": t.default,
                }
                for t in self.audio_tracks
            ],
        }


def find_ffprobe(settings: Settings) -> str | None:
    if settings.ffmpeg_path:
        configured = Path(settings.ffmpeg_path)
        for name in ("ffprobe.exe", "ffprobe"):
            candidate = configured.with_name(name)
            if candidate.is_file():
                return str(candidate)
    return shutil.which("ffprobe")


def find_ffmpeg(settings: Settings) -> str | None:
    if settings.ffmpeg_path:
        return settings.ffmpeg_path if Path(settings.ffmpeg_path).is_file() else None
    return shutil.which("ffmpeg")


def _fraction(text: Any) -> Fraction | None:
    try:
        value = Fraction(str(text))
    except (ValueError, ZeroDivisionError):
        return None
    return value if value > 0 else None


def _int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _rotation(stream: dict[str, Any]) -> int:
    for side in stream.get("side_data_list") or []:
        if "rotation" in side:
            return int(round(float(side["rotation"]))) % 360
    tag = (stream.get("tags") or {}).get("rotate")
    return int(tag) % 360 if tag and str(tag).lstrip("-").isdigit() else 0


def probe_media(path: Path, settings: Settings, timeout_s: float = 60) -> MediaProbe:
    """Lê o arquivo com o ffprobe. Não é vídeo → ImportRejected. Sem ffprobe → ToolUnavailable."""
    ffprobe = find_ffprobe(settings)
    if ffprobe is None:
        raise ToolUnavailable(
            "ffprobe não encontrado (ele vem com o FFmpeg). Instale o FFmpeg ou informe o caminho em alterlife.toml "
            "([ferramentas] ffmpeg).",
            code="ffprobe_missing",
        )
    with tempfile.TemporaryDirectory(prefix="alterlife-ffprobe-") as work:
        target = Path(work) / "probe.json"
        try:
            run = run_process(
                [ffprobe, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", "-o", str(target),
                 "-i", str(path)],
                timeout_s=timeout_s,
            )  # fmt: skip
        except ProcessTimeout as exc:
            raise ImportRejected(f"O ffprobe não terminou de ler o arquivo em {timeout_s:g} s.") from exc
        try:
            data = (
                json.loads(target.read_text(encoding="utf-8"))
                if run.returncode == 0 and target.is_file()
                else {}
            )
        except (OSError, json.JSONDecodeError):
            data = {}
    streams = data.get("streams") or []
    video = next((s for s in streams if s.get("codec_type") == "video" and not _is_cover(s)), None)
    fmt = data.get("format") or {}
    duration_text = fmt.get("duration") or (video or {}).get("duration")
    if run.returncode != 0 or video is None or not duration_text:
        raise ImportRejected(
            "Este arquivo não é um vídeo que o FFmpeg reconheça (sem trilha de imagem ou sem duração).",
            detail=(run.stderr_tail or "").strip()[-400:],
        )
    duration_us, _ = seconds_to_us(str(duration_text))
    if duration_us <= 0:
        raise ImportRejected("O vídeo tem duração zero.")
    rotation = _rotation(video)
    width, height = _int(video.get("width")), _int(video.get("height"))
    if rotation in (90, 270) and width and height:
        width, height = height, width
    fps = _fraction(video.get("avg_frame_rate")) or _fraction(video.get("r_frame_rate"))
    audio = [s for s in streams if s.get("codec_type") == "audio"]
    tracks = [
        AudioTrack(
            position=i,
            stream_index=int(s.get("index", i)),
            codec=s.get("codec_name"),
            channels=_int(s.get("channels")),
            sample_rate=_int(s.get("sample_rate")),
            language=((s.get("tags") or {}).get("language") or None),
            title=((s.get("tags") or {}).get("title") or (s.get("tags") or {}).get("handler_name") or None),
            default=bool((s.get("disposition") or {}).get("default")),
        )
        for i, s in enumerate(audio)
    ]
    return MediaProbe(
        duration_us=duration_us,
        container=str(fmt.get("format_name") or ""),
        width=width,
        height=height,
        fps=format_fps(fps),
        fps_fraction=fps,
        video_codec=video.get("codec_name"),
        audio_tracks=tracks,
        size_bytes=path.stat().st_size,
        bit_rate=_int(fmt.get("bit_rate")),
        rotation=rotation,
        raw={"format": fmt, "streams": streams},
    )


def _is_cover(stream: dict[str, Any]) -> bool:
    return bool((stream.get("disposition") or {}).get("attached_pic"))
