"""Prévia MP4 da linha do tempo pelo FFmpeg (etapa 6): só junta o que já existe, para conferir sequência e
sincronia antes de montar no CapCut. Não é a montagem final e não gera nada por modelo.

- Imagem: o clip aprovado de cada bloco, cortado no fim do bloco; o que falta do bloco fica **preto**; bloco sem
  resultado fica **cinza escuro** (cena faltando). Tudo no mesmo tamanho e a 30 quadros por segundo.
- Som, modo ``original`` (padrão): o **áudio original inteiro**, do começo ao fim, sem corte nem mudança de
  velocidade. O áudio dos clips só entra nos blocos em que a pessoa liberou; no resto fica mudo.
- Som, modo ``adaptation``: **nenhum áudio original**; entra o áudio de cada vídeo gerado aprovado (a fala da
  adaptação), no tempo do seu bloco; bloco sem esse áudio fica em silêncio.
- Trecho: a linha do tempo recebida já pode ser só de alguns blocos (tempos a partir de zero); o áudio original,
  quando usado, é cortado a partir de ``source_offset_us``.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from ..domain.assembly import USABLE_STATUSES, TimelineView
from ..domain.errors import ToolFailed
from ..jobs.process import run_process

FPS = 30
MAX_HEIGHT = 960
MISSING_COLOR = "0x262626"
FILL_COLOR = "black"


def _sec(us: int) -> str:
    return f"{us / 1_000_000:.6f}"


def preview_size(width: int | None, height: int | None) -> tuple[int, int]:
    """Tamanho da prévia: proporção do original, no máximo 960 de altura, lados pares."""
    if not width or not height:
        return 540, 960
    h = min(MAX_HEIGHT, height)
    w = round(width * h / height / 2) * 2
    return max(2, w), h - h % 2


def preview_args(
    ffmpeg: str,
    timeline: TimelineView,
    source: Path,
    source_has_audio: bool,
    clip_files: dict[str, Path],
    size: tuple[int, int],
    out: Path,
    *,
    audio_mode: str = "original",
    source_offset_us: int = 0,
) -> list[str]:
    """Argumentos do FFmpeg (sem shell). ``clip_files``: arquivo de cada resultado usado, pelo id."""
    w, h = size
    fit = (
        f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black,"
        f"setsar=1,fps={FPS},format=yuv420p"
    )
    inputs: list[str] = []
    chains: list[str] = []
    labels: list[str] = []
    generated_audio: list[str] = []
    index = 0

    def blank(length_us: int, color: str) -> None:
        nonlocal index
        inputs.extend(["-f", "lavfi", "-t", _sec(length_us), "-i", f"color=c={color}:s={w}x{h}:r={FPS}"])
        chains.append(f"[{index}:v]setsar=1,format=yuv420p,trim=duration={_sec(length_us)}[v{index}]")
        labels.append(f"[v{index}]")
        index += 1

    cursor = 0
    for clip in sorted(timeline.clips, key=lambda c: c.timeline_start_us):
        if clip.timeline_start_us > cursor:
            blank(clip.timeline_start_us - cursor, FILL_COLOR)
        length = clip.timeline_end_us - clip.timeline_start_us
        cursor = clip.timeline_end_us
        path = clip_files.get(clip.result_id or "")
        if clip.status not in USABLE_STATUSES or path is None:
            blank(length, MISSING_COLOR)
            continue
        if clip.media_kind == "image":
            inputs.extend(["-loop", "1", "-framerate", str(FPS), "-t", _sec(length), "-i", str(path)])
            chains.append(f"[{index}:v]{fit},trim=duration={_sec(length)}[v{index}]")
        else:
            inputs.extend(["-i", str(path)])
            pad = _sec(clip.fill_us + 100_000)
            chains.append(
                f"[{index}:v]trim=end={_sec(clip.source_out_us)},setpts=PTS-STARTPTS,{fit},"
                f"tpad=stop_mode=add:stop_duration={pad}:color={FILL_COLOR},trim=duration={_sec(length)}[v{index}]"
            )
            wanted = clip.audio_policy in ("generated", "preserve") if audio_mode == "original" else True
            if wanted and clip.has_generated_audio:
                delay = round(clip.timeline_start_us / 1000)
                chains.append(
                    f"[{index}:a:0]atrim=end={_sec(clip.source_out_us)},asetpts=PTS-STARTPTS,aresample=48000,"
                    f"aformat=channel_layouts=stereo,adelay=delays={delay}:all=1[g{index}]"
                )
                generated_audio.append(f"[g{index}]")
        labels.append(f"[v{index}]")
        index += 1
    if cursor < timeline.duration_us:
        blank(timeline.duration_us - cursor, FILL_COLOR)

    total = _sec(timeline.duration_us)
    chains.append(f"{''.join(labels)}concat=n={len(labels)}:v=1:a=0,trim=duration={total}[vout]")
    if audio_mode == "original" and source_has_audio:
        inputs.extend(["-i", str(source)])
        trim = (
            f"atrim=start={_sec(source_offset_us)}:duration={total},asetpts=PTS-STARTPTS,"
            if source_offset_us
            else ""
        )
        # “preservar”: o áudio aprovado do vídeo entra NO LUGAR do original naquele bloco (o original fica mudo lá).
        silence = "".join(
            f",volume=enable='between(t,{_sec(c.timeline_start_us)},{_sec(c.timeline_end_us)})':volume=0"
            for c in timeline.clips
            if c.audio_policy == "preserve"
            and c.has_generated_audio
            and c.status in USABLE_STATUSES
            and clip_files.get(c.result_id or "") is not None
        )
        chains.append(f"[{index}:a:0]{trim}aresample=48000,aformat=channel_layouts=stereo{silence}[orig]")
    else:  # sem áudio original (o vídeo não tem, ou modo adaptação): base de silêncio na duração da prévia
        inputs.extend(["-f", "lavfi", "-t", total, "-i", "anullsrc=r=48000:cl=stereo"])
        chains.append(f"[{index}:a]anull[orig]")
    if generated_audio:
        chains.append(
            f"[orig]{''.join(generated_audio)}amix=inputs={1 + len(generated_audio)}:duration=first:normalize=0[aout]"
        )
    else:
        chains.append("[orig]anull[aout]")
    title = "AlterLife — prévia" + ("" if timeline.complete else " incompleta")
    if audio_mode == "adaptation":
        title += " (áudio da adaptação)"
    return [
        ffmpeg, "-hide_banner", "-nostdin", "-loglevel", "error", "-y",
        *inputs,
        "-filter_complex", ";".join(chains),
        "-map", "[vout]", "-map", "[aout]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k",
        "-t", total, "-movflags", "+faststart",
        "-metadata", f"title={title}", "-metadata", f"comment=linha do tempo {timeline.timeline_sha256}",
        str(out),
    ]  # fmt: skip


def render_preview(
    ffmpeg: str,
    timeline: TimelineView,
    source: Path,
    source_has_audio: bool,
    clip_files: dict[str, Path],
    size: tuple[int, int],
    out: Path,
    *,
    cancel: Callable[[], bool] | None = None,
    audio_mode: str = "original",
    source_offset_us: int = 0,
) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    args = preview_args(
        ffmpeg, timeline, source, source_has_audio, clip_files, size, out,
        audio_mode=audio_mode, source_offset_us=source_offset_us,
    )  # fmt: skip
    timeout = max(300.0, timeline.duration_us / 1_000_000 * 20)
    run = run_process(args, timeout_s=timeout, cancel=cancel)
    if run.returncode != 0 or not out.is_file():
        raise ToolFailed(
            f"O FFmpeg não montou a prévia. {run.stderr_tail.strip()[-400:]}", code="ffmpeg_failed"
        )
    return out


def stream_durations(ffprobe: str, path: Path) -> dict[str, int | None]:
    """Duração medida da primeira trilha de vídeo e da primeira de áudio (µs), pelo ffprobe."""
    run = run_process(
        [ffprobe, "-v", "error", "-show_entries", "stream=codec_type,duration", "-of", "json", str(path)],
        timeout_s=60,
    )
    found: dict[str, int | None] = {"video_us": None, "audio_us": None}
    if run.returncode != 0:
        return found
    try:
        streams = json.loads(run.stdout_tail).get("streams", [])
    except json.JSONDecodeError:
        return found
    for stream in streams:
        key = f"{stream.get('codec_type')}_us"
        if key in found and found[key] is None and stream.get("duration") not in (None, "N/A"):
            found[key] = round(float(stream["duration"]) * 1_000_000)
    return found
