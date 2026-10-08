"""Vídeos sintéticos para os testes da etapa 3, gerados pelo FFmpeg (fontes lavfi). Nada vem da internet.

Cada cena é uma fonte de teste diferente (com textura, para a nitidez fazer sentido). O áudio é um tom com trechos
de silêncio em instantes conhecidos.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

def _find_tool(name: str) -> str | None:
    choco = Path(rf"C:\ProgramData\chocolatey\bin\{name}.exe")
    if choco.is_file():
        return str(choco)
    return shutil.which(name)

FFMPEG = _find_tool("ffmpeg")
FFPROBE = _find_tool("ffprobe")
needs_ffmpeg = pytest.mark.skipif(FFMPEG is None or FFPROBE is None, reason="precisa do FFmpeg e do ffprobe")

SIZE = "144x256"  # retrato 9:16, pequeno para os testes serem rápidos
SOURCES = {
    "grade": "testsrc2=size={size}:rate={fps}",
    "barras": "smptehdbars=size={size}:rate={fps}",
    "cores": "rgbtestsrc=size={size}:rate={fps}",
    "mandelbrot": "mandelbrot=size={size}:rate={fps}",
    "cinza": "color=c=0x808080:size={size}:rate={fps}",
    "escuro": "testsrc2=size={size}:rate={fps},eq=brightness=-0.9",
    "desfocado": "testsrc2=size={size}:rate={fps},boxblur=8:4",
}


def _run(args: list[str]) -> None:
    assert FFMPEG is not None
    subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", *args], check=True, timeout=120)


def make_video(
    path: Path,
    scenes: list[tuple[str, float]],
    *,
    fps: int = 30,
    fade: float = 0.0,
    audio: list[tuple[float, float]] | None = None,
    tracks: list[str] | None = None,
) -> Path:
    """Cenas (fonte, duração em s). ``audio``: trechos (início, fim) com tom; fora deles, silêncio.
    ``tracks``: idiomas das trilhas de áudio (cada uma com o mesmo padrão; tom diferente). ``fade``: duração da
    transição em dissolução entre cenas (s)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    inputs: list[str] = []
    for source, duration in scenes:
        spec = SOURCES[source].format(size=SIZE, fps=fps)
        inputs += ["-f", "lavfi", "-t", f"{duration + (fade if fade else 0)}", "-i", spec]
    total = sum(d for _, d in scenes)
    chains = [f"[{i}:v]format=yuv420p,setsar=1,settb=AVTB[v{i}]" for i in range(len(scenes))]
    if fade and len(scenes) > 1:
        offset = 0.0
        previous = "v0"
        for i in range(1, len(scenes)):
            offset += scenes[i - 1][1]
            label = f"x{i}"
            chains.append(
                f"[{previous}][v{i}]xfade=transition=fade:duration={fade}:offset={offset - fade * 0}[{label}]"
            )
            previous = label
        chains.append(f"[{previous}]trim=duration={total},setpts=PTS-STARTPTS[vout]")
    else:
        chains.append(
            "".join(f"[v{i}]" for i in range(len(scenes))) + f"concat=n={len(scenes)}:v=1:a=0[vout]"
        )
    maps = ["-map", "[vout]"]
    languages = tracks if tracks is not None else (["und"] if audio is not None else [])
    base_index = len(scenes)
    for t, _language in enumerate(languages):
        spans = audio if audio is not None else [(0.0, total)]
        gate = "+".join(f"between(t,{a},{b})" for a, b in spans) or "0"
        freq = 330 + 110 * t
        inputs += ["-f", "lavfi", "-t", f"{total}", "-i", f"sine=frequency={freq}:sample_rate=16000"]
        chains.append(
            f"[{base_index + t}:a]volume='if({gate},0.6,0)':eval=frame,aformat=channel_layouts=mono[a{t}]"
        )
        maps += ["-map", f"[a{t}]"]
    meta: list[str] = []
    for t, lang in enumerate(languages):
        meta += [f"-metadata:s:a:{t}", f"language={lang}"]
    codec = ["-c:v", "libx264", "-preset", "ultrafast", "-g", str(fps), "-pix_fmt", "yuv420p"]
    if languages:
        codec += ["-c:a", "aac", "-b:a", "64k"]
    _run([*inputs, "-filter_complex", ";".join(chains), *maps, *codec, *meta, "-t", f"{total}", str(path)])
    return path
