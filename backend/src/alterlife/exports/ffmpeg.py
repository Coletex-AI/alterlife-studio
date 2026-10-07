"""Montagem MP4 da linha do tempo pelo FFmpeg: prévia (etapa 6) e MP4 final (Fase 2), do MESMO filtro — muda só o
perfil (tamanho, qualidade e trilha). Só junta o que já existe e foi aprovado; não gera nada por modelo.

- Imagem: o clip aprovado de cada bloco, cortado no fim do bloco; o que falta do bloco fica **preto** — ou, na obra
  autoral com a decisão “congelar o último quadro” (D-F2-1), o último quadro repetido; bloco sem resultado fica
  **cinza escuro** (cena faltando). Tudo no mesmo tamanho e a 30 quadros por segundo.
- Som, modo ``original`` (padrão): o **áudio original inteiro**, do começo ao fim, sem corte nem mudança de
  velocidade. O áudio dos clips só entra nos blocos em que a pessoa liberou; no resto fica mudo.
- Som, modo ``adaptation``: **nenhum áudio original**; entra o áudio de cada vídeo gerado aprovado (a fala da
  adaptação; na obra autoral, o áudio de cada clipe), no tempo do seu bloco; bloco sem esse áudio fica em silêncio.
- Trecho: a linha do tempo recebida já pode ser só de alguns blocos (tempos a partir de zero); o áudio original,
  quando usado, é cortado a partir de ``source_offset_us``. Final de um trecho (F2-20): ``silence_after_us`` deixa o
  áudio original em silêncio desse instante (tempo do trecho) até o fim — a fala que começa ali fica para o trecho
  seguinte; o áudio liberado dos clipes não muda.
- Perfil ``preview``: os argumentos de sempre (referência de ouro em ``tests/dados/previa_argumentos_ouro.json``).
  Perfil ``final``: lado menor 720 (9:16 → 720×1280), 30 fps, H.264 High CRF 18, AAC 192 kbps 48 kHz, ``+faststart``.
  Exportar em 720p não melhora fonte menor: ``upscaled_results`` diz quais clipes foram ampliados.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal

from ..domain.assembly import USABLE_STATUSES, TimelineView
from ..domain.errors import ToolFailed
from ..jobs.process import run_process

FPS = 30
MAX_HEIGHT = 960
FINAL_SHORT_SIDE = 720
MISSING_COLOR = "0x262626"
FILL_COLOR = "black"
FRAME_TOLERANCE_US = 34_000  # um quadro a 30 fps, arredondado para cima

Profile = Literal["preview", "final"]
PROFILE_ARGS: dict[str, dict[str, list[str]]] = {
    "preview": {
        "video": ["-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-pix_fmt", "yuv420p"],
        "audio": ["-c:a", "aac", "-b:a", "160k"],
    },
    "final": {
        "video": [
            "-c:v",
            "libx264",
            "-profile:v",
            "high",
            "-preset",
            "medium",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            "-r",
            str(FPS),
        ],  # fmt: skip
        "audio": ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"],
    },
}


def _sec(us: int) -> str:
    return f"{us / 1_000_000:.6f}"


def preview_size(width: int | None, height: int | None) -> tuple[int, int]:
    """Tamanho da prévia: proporção do original, no máximo 960 de altura, lados pares."""
    if not width or not height:
        return 540, 960
    h = min(MAX_HEIGHT, height)
    w = round(width * h / height / 2) * 2
    return max(2, w), h - h % 2


def final_size(width: int | None, height: int | None) -> tuple[int, int]:
    """Tamanho do MP4 final: lado menor 720, proporção do projeto, lados pares (sem dado: 9:16 → 720×1280)."""
    if not width or not height:
        return FINAL_SHORT_SIDE, 1280
    if width <= height:
        return FINAL_SHORT_SIDE, max(2, round(height * FINAL_SHORT_SIDE / width / 2) * 2)
    return max(2, round(width * FINAL_SHORT_SIDE / height / 2) * 2), FINAL_SHORT_SIDE


def upscaled_results(dims: dict[str, tuple[int | None, int | None]], size: tuple[int, int]) -> list[str]:
    """Resultados cujo lado menor fica abaixo do lado menor da saída: entram ampliados, sem ganho de detalhe."""
    target = min(size)
    return sorted(rid for rid, (w, h) in dims.items() if w and h and min(w, h) < target)


def montage_args(
    ffmpeg: str,
    timeline: TimelineView,
    source: Path | None,
    source_has_audio: bool,
    clip_files: dict[str, Path],
    size: tuple[int, int],
    out: Path,
    *,
    audio_mode: str = "original",
    source_offset_us: int = 0,
    profile: Profile = "preview",
    silence_after_us: int | None = None,
    progress_file: Path | None = None,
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
            cut = clip.edit is not None and clip.edit.in_frame is not None
            if cut:
                # Montagem fina: primeiro a grade de 30 fps (o fit tem fps=30), depois o corte por tempo — que cai
                # exatamente num quadro —, no mesmo intervalo do áudio; sem preenchimento (a cena dura o trecho).
                chains.append(
                    f"[{index}:v]{fit},trim=start={_sec(clip.source_in_us)}:end={_sec(clip.source_out_us)},"
                    f"setpts=PTS-STARTPTS,trim=duration={_sec(length)}[v{index}]"
                )
            else:
                pad = _sec(clip.fill_us + 100_000)
                # Preencher o fim que falta: preto (sempre foi assim) ou o último quadro, por decisão (obra autoral).
                tpad = (
                    f"tpad=stop_mode=clone:stop_duration={pad}"
                    if clip.fill_mode == "freeze"
                    else f"tpad=stop_mode=add:stop_duration={pad}:color={FILL_COLOR}"
                )
                chains.append(
                    f"[{index}:v]trim=end={_sec(clip.source_out_us)},setpts=PTS-STARTPTS,{fit},"
                    f"{tpad},trim=duration={_sec(length)}[v{index}]"
                )
            wanted = clip.audio_policy in ("generated", "preserve") if audio_mode == "original" else True
            if wanted and clip.has_generated_audio:
                delay = round(clip.timeline_start_us / 1000)
                trim = (
                    f"atrim=start={_sec(clip.source_in_us)}:end={_sec(clip.source_out_us)}"
                    if cut
                    else f"atrim=end={_sec(clip.source_out_us)}"
                )
                # Ganho do ajuste: só quando tem efeito (áudio preservado) e é diferente de 0 dB.
                gain = f",volume={clip.gain_db:.1f}dB" if clip.gain_applied and clip.gain_db else ""
                chains.append(
                    f"[{index}:a:0]{trim},asetpts=PTS-STARTPTS,aresample=48000,"
                    f"aformat=channel_layouts=stereo{gain},adelay=delays={delay}:all=1[g{index}]"
                )
                generated_audio.append(f"[g{index}]")
        labels.append(f"[v{index}]")
        index += 1
    if cursor < timeline.duration_us:
        blank(timeline.duration_us - cursor, FILL_COLOR)

    total = _sec(timeline.duration_us)
    chains.append(f"{''.join(labels)}concat=n={len(labels)}:v=1:a=0,trim=duration={total}[vout]")
    if audio_mode == "original" and source_has_audio and source is not None:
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
        if silence_after_us is not None:
            silence += f",volume=enable='gte(t,{_sec(silence_after_us)})':volume=0"
        chains.append(f"[{index}:a:0]{trim}aresample=48000,aformat=channel_layouts=stereo{silence}[orig]")
    else:  # sem áudio original (o vídeo não tem, modo adaptação ou obra autoral): base de silêncio na duração
        inputs.extend(["-f", "lavfi", "-t", total, "-i", "anullsrc=r=48000:cl=stereo"])
        chains.append(f"[{index}:a]anull[orig]")
    if generated_audio:
        chains.append(
            f"[orig]{''.join(generated_audio)}amix=inputs={1 + len(generated_audio)}:duration=first:normalize=0[aout]"
        )
    else:
        chains.append("[orig]anull[aout]")
    if profile == "final":
        title = "Dramatika — MP4 final"
    else:
        title = "AlterLife — prévia" + ("" if timeline.complete else " incompleta")
        if audio_mode == "adaptation":
            title += " (áudio da adaptação)"
    progress = ["-progress", str(progress_file), "-nostats"] if progress_file is not None else []
    return [
        ffmpeg, "-hide_banner", "-nostdin", "-loglevel", "error", "-y", *progress,
        *inputs,
        "-filter_complex", ";".join(chains),
        "-map", "[vout]", "-map", "[aout]",
        *PROFILE_ARGS[profile]["video"],
        *PROFILE_ARGS[profile]["audio"],
        "-t", total, "-movflags", "+faststart",
        "-metadata", f"title={title}", "-metadata", f"comment=linha do tempo {timeline.timeline_sha256}",
        str(out),
    ]  # fmt: skip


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
    """Prévia: o perfil ``preview`` de ``montage_args`` (argumentos iguais aos de antes da Fase 2)."""
    return montage_args(
        ffmpeg, timeline, source, source_has_audio, clip_files, size, out,
        audio_mode=audio_mode, source_offset_us=source_offset_us, profile="preview",
    )  # fmt: skip


def _progress_reader(
    progress_file: Path, total_us: int, on_progress: Callable[[float], None]
) -> Callable[[], None]:
    """Lê o ``-progress`` do FFmpeg (out_time_us) e informa a fração (0–1)."""

    def read() -> None:
        try:
            text = progress_file.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return
        values = [line.split("=", 1)[1] for line in text.splitlines() if line.startswith("out_time_us=")]
        for value in reversed(values):
            try:
                done = int(value)
            except ValueError:
                continue
            on_progress(max(0.0, min(1.0, done / total_us)) if total_us else 0.0)
            return

    return read


def render_montage(
    ffmpeg: str,
    timeline: TimelineView,
    source: Path | None,
    source_has_audio: bool,
    clip_files: dict[str, Path],
    size: tuple[int, int],
    out: Path,
    *,
    cancel: Callable[[], bool] | None = None,
    audio_mode: str = "original",
    source_offset_us: int = 0,
    profile: Profile = "preview",
    silence_after_us: int | None = None,
    on_progress: Callable[[float], None] | None = None,
) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    progress_file = out.with_name(out.name + ".progresso") if on_progress is not None else None
    args = montage_args(
        ffmpeg, timeline, source, source_has_audio, clip_files, size, out,
        audio_mode=audio_mode, source_offset_us=source_offset_us, profile=profile, progress_file=progress_file,
        silence_after_us=silence_after_us,
    )  # fmt: skip
    timeout = max(300.0, timeline.duration_us / 1_000_000 * (40 if profile == "final" else 20))
    reader = (
        _progress_reader(progress_file, timeline.duration_us, on_progress)
        if progress_file is not None and on_progress is not None
        else None
    )

    def poll() -> bool:
        if reader is not None:
            reader()
        return bool(cancel and cancel())

    try:
        run = run_process(args, timeout_s=timeout, cancel=poll)
    finally:
        if progress_file is not None:
            progress_file.unlink(missing_ok=True)
    if run.returncode != 0 or not out.is_file():
        what = "o MP4 final" if profile == "final" else "a prévia"
        raise ToolFailed(
            f"O FFmpeg não montou {what}. {run.stderr_tail.strip()[-400:]}", code="ffmpeg_failed"
        )
    return out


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
    return render_montage(
        ffmpeg, timeline, source, source_has_audio, clip_files, size, out,
        cancel=cancel, audio_mode=audio_mode, source_offset_us=source_offset_us, profile="preview",
    )  # fmt: skip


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


def top_level_atoms(path: Path) -> list[str]:
    """Caixas de primeiro nível do MP4, na ordem do arquivo (para conferir ``moov`` antes de ``mdat``)."""
    found: list[str] = []
    size = path.stat().st_size
    with path.open("rb") as handle:
        offset = 0
        while offset + 8 <= size and len(found) < 64:
            handle.seek(offset)
            header = handle.read(8)
            box = int.from_bytes(header[:4], "big")
            kind = header[4:8].decode("latin-1")
            if box == 1:
                box = int.from_bytes(handle.read(8), "big")
            elif box == 0:
                box = size - offset
            if box < 8:
                break
            found.append(kind)
            offset += box
    return found


def verify_final(ffprobe: str, path: Path, expected_us: int, size: tuple[int, int]) -> dict[str, Any]:
    """Conferência do MP4 final (Contrato 4) antes de registrar: dimensões, fps, codecs, durações (± 1 quadro),
    faixa de áudio e ``moov`` antes de ``mdat``. ``ok`` só se tudo bater; ``problems`` diz o que não bateu."""
    fields = "stream=codec_type,codec_name,profile,width,height,r_frame_rate,sample_rate,duration"
    # Só os campos usados: a saída do processo é guardada pelo fim (cauda), e o JSON completo não caberia.
    run = run_process(
        [ffprobe, "-v", "error", "-show_entries", fields, "-of", "json", str(path)], timeout_s=120
    )
    problems: list[str] = []
    data: dict[str, Any] = {}
    if run.returncode == 0:
        try:
            data = json.loads(run.stdout_tail)
        except json.JSONDecodeError:
            data = {}
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)

    def us(stream: dict | None) -> int | None:
        if not stream or stream.get("duration") in (None, "N/A"):
            return None
        return round(float(stream["duration"]) * 1_000_000)

    check: dict[str, Any] = {
        "width": video.get("width") if video else None,
        "height": video.get("height") if video else None,
        "fps": video.get("r_frame_rate") if video else None,
        "video_codec": video.get("codec_name") if video else None,
        "video_profile": video.get("profile") if video else None,
        "audio_codec": audio.get("codec_name") if audio else None,
        "sample_rate": int(audio["sample_rate"]) if audio and audio.get("sample_rate") else None,
        "video_us": us(video),
        "audio_us": us(audio),
        "expected_us": expected_us,
    }
    atoms = top_level_atoms(path) if path.is_file() else []
    check["faststart"] = "moov" in atoms and "mdat" in atoms and atoms.index("moov") < atoms.index("mdat")
    if video is None:
        problems.append("sem faixa de vídeo")
    else:
        if (check["width"], check["height"]) != tuple(size):
            problems.append(f"tamanho {check['width']}×{check['height']} (esperado {size[0]}×{size[1]})")
        if check["fps"] != f"{FPS}/1":
            problems.append(f"quadros por segundo {check['fps']} (esperado {FPS})")
        if check["video_codec"] != "h264" or str(check["video_profile"]).lower() != "high":
            problems.append(f"vídeo {check['video_codec']} {check['video_profile']} (esperado h264 High)")
        if check["video_us"] is None or abs(check["video_us"] - expected_us) > FRAME_TOLERANCE_US:
            problems.append(f"duração do vídeo {check['video_us']} µs (esperado {expected_us} ± 1 quadro)")
    if audio is None:
        problems.append("sem faixa de áudio")
    else:
        if check["audio_codec"] != "aac" or check["sample_rate"] != 48000:
            problems.append(f"áudio {check['audio_codec']} {check['sample_rate']} Hz (esperado aac 48 kHz)")
        if check["audio_us"] is None or abs(check["audio_us"] - expected_us) > FRAME_TOLERANCE_US:
            problems.append(f"duração do áudio {check['audio_us']} µs (esperado {expected_us} ± 1 quadro)")
    if not check["faststart"]:
        problems.append("o índice (moov) não vem antes dos dados (mdat): falta +faststart")
    check["problems"] = problems
    check["ok"] = not problems
    return check
