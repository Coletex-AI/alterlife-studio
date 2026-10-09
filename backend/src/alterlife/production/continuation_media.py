"""F2-34 — medidas de imagem do “continuar deste vídeo” (FFmpeg; Python puro nas contas).

- **Último quadro nítido**: decodifica TODOS os quadros dos últimos ``TAIL_WINDOW_US`` do vídeo (sem reamostrar: o
  ``showinfo`` dá o instante exato de cada um), mede a nitidez de cada um (gradiente médio em tons de cinza, a mesma
  medida da análise de vídeo, numa redução de ``MEASURE_WIDTH`` px) e escolhe o mais nítido; empate (até
  ``TIE_RATIO``) fica com o mais perto do fim. O quadro escolhido sai em PNG no tamanho do vídeo, do mesmo instante.
- **Salto na emenda**: diferença média de pixels (0–1) entre o último quadro usado de A e o primeiro usado de B, em
  tons de cinza reduzidos (``JUMP_WIDTH`` px). É uma pista: não reconhece pose nem movimento.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from ..analysis.visual import _measure
from ..domain.errors import ToolFailed
from ..jobs.process import popen_options

TAIL_WINDOW_US = 500_000
MEASURE_WIDTH = 320
JUMP_WIDTH = 96
TIE_RATIO = 0.95  # nitidez a 5 % da maior conta como empate: vale o quadro mais perto do fim (mais continuidade)
TIMEOUT_S = 120
_SHOWINFO = re.compile(r"\bn:\s*(\d+)\s+pts:\s*(-?\d+)\s+pts_time:\s*(-?[0-9.]+(?:e-?\d+)?)")


@dataclass(frozen=True)
class Candidate:
    time_us: int
    sharpness: float
    frames_from_end: int


@dataclass(frozen=True)
class Selection:
    window_us: int
    candidates: list[Candidate]
    chosen: Candidate

    def to_json(self) -> dict:
        return {
            "window_us": self.window_us,
            "method": f"todos os quadros dos últimos {self.window_us / 1e6:g} s; nitidez = gradiente médio "
            f"(tons de cinza, {MEASURE_WIDTH} px); empate até {round((1 - TIE_RATIO) * 100)} % fica com o mais "
            "perto do fim",
            "candidates": [
                {
                    "time_us": c.time_us,
                    "sharpness": round(c.sharpness, 4),
                    "frames_from_end": c.frames_from_end,
                }
                for c in self.candidates
            ],
            "chosen_time_us": self.chosen.time_us,
            "chosen_sharpness": round(self.chosen.sharpness, 4),
            "chosen_frames_from_end": self.chosen.frames_from_end,
            "last_time_us": self.candidates[-1].time_us,
        }


def _size(width: int | None, height: int | None, target: int) -> tuple[int, int]:
    if not width or not height:
        return target, max(2, round(target * 16 / 9 / 2) * 2)
    return target, max(2, round(target * height / width / 2) * 2)


def _run(args: list[str]) -> subprocess.CompletedProcess[bytes]:
    try:
        return subprocess.run(  # noqa: S603 - lista de argumentos montada pelo estúdio, sem shell
            args,
            capture_output=True,
            timeout=TIMEOUT_S,
            check=False,
            stdin=subprocess.DEVNULL,
            **popen_options(),
        )
    except subprocess.TimeoutExpired as exc:
        raise ToolFailed(f"O FFmpeg excedeu {TIMEOUT_S} s ao ler os quadros.", code="tool_timeout") from exc


def _gray_frames(
    ffmpeg: str, path: Path, start_us: int, size: tuple[int, int], *, limit: int | None = None
) -> list[tuple[int, bytes]]:
    """Quadros decodificados a partir de ``start_us`` (instante absoluto do vídeo), em tons de cinza, com o instante
    de cada um (``showinfo``)."""
    w, h = size
    seek = max(0, start_us - 2_000_000) / 1e6
    args = [ffmpeg, "-hide_banner", "-nostdin", "-loglevel", "info", "-ss", f"{seek:.6f}", "-copyts", "-i", str(path),
            "-an", "-vf", f"select='gte(t\\,{start_us / 1e6:.6f})',showinfo,scale={w}:{h}:flags=area,format=gray",
            "-fps_mode", "passthrough"]  # fmt: skip
    if limit is not None:
        args += ["-frames:v", str(limit)]
    run = _run([*args, "-f", "rawvideo", "pipe:1"])
    times = [
        round(float(m.group(3)) * 1_000_000)
        for m in _SHOWINFO.finditer(run.stderr.decode("utf-8", "replace"))
    ]
    frame_bytes = w * h
    data = run.stdout
    count = len(data) // frame_bytes
    if run.returncode != 0 or count == 0 or len(times) < count:
        detail = run.stderr.decode("utf-8", "replace").strip()[-300:]
        raise ToolFailed(f"O FFmpeg não conseguiu ler os quadros do vídeo. {detail}", code="ffmpeg_failed")
    return [(times[i], data[i * frame_bytes : (i + 1) * frame_bytes]) for i in range(count)]


def pick_last_sharp_frame(
    ffmpeg: str,
    path: Path,
    duration_us: int,
    width: int | None,
    height: int | None,
    window_us: int = TAIL_WINDOW_US,
) -> Selection:
    """O quadro mais nítido dos últimos ``window_us`` (empate: o mais perto do fim)."""
    size = _size(width, height, MEASURE_WIDTH)
    frames = _gray_frames(ffmpeg, path, max(0, duration_us - window_us), size)
    total = len(frames)
    candidates = [
        Candidate(time_us=t, sharpness=_measure(gray, size[0])[2], frames_from_end=total - 1 - i)
        for i, (t, gray) in enumerate(frames)
    ]
    best = max(c.sharpness for c in candidates)
    chosen = next(c for c in reversed(candidates) if c.sharpness >= best * TIE_RATIO)
    return Selection(window_us=window_us, candidates=candidates, chosen=chosen)


def extract_png(ffmpeg: str, path: Path, time_us: int) -> bytes:
    """O quadro do instante ``time_us`` (o primeiro com início a partir de meio milissegundo antes), em PNG, no tamanho
    do vídeo."""
    seek = max(0, time_us - 2_000_000) / 1e6
    run = _run([ffmpeg, "-hide_banner", "-nostdin", "-loglevel", "error", "-ss", f"{seek:.6f}", "-copyts", "-i",
                str(path), "-an", "-vf", f"select='gte(t\\,{(time_us - 500) / 1e6:.6f})'", "-frames:v", "1",
                "-fps_mode", "passthrough", "-c:v", "png", "-f", "image2pipe", "pipe:1"])  # fmt: skip
    if run.returncode != 0 or not run.stdout.startswith(b"\x89PNG"):
        detail = run.stderr.decode("utf-8", "replace").strip()[-300:]
        raise ToolFailed(f"O FFmpeg não conseguiu extrair o quadro. {detail}", code="ffmpeg_failed")
    return run.stdout


@lru_cache(maxsize=256)
def _frame_at(ffmpeg: str, path: str, sha256: str, time_us: int, size: tuple[int, int]) -> bytes:
    """Quadro (cinza, reduzido) do instante; ``sha256`` entra na chave do cache (arquivo trocado = outra medida)."""
    del sha256
    frames = _gray_frames(ffmpeg, Path(path), time_us, size, limit=1)
    return frames[0][1]


def last_frame_before(ffmpeg: str, path: Path, sha256: str, end_us: int, size: tuple[int, int]) -> bytes:
    """O último quadro que começa antes de ``end_us`` (o último usado de um clipe cortado em ``end_us``)."""
    return _last_before(ffmpeg, str(path), sha256, end_us, size)


@lru_cache(maxsize=256)
def _last_before(ffmpeg: str, path: str, sha256: str, end_us: int, size: tuple[int, int]) -> bytes:
    del sha256
    frames = _gray_frames(ffmpeg, Path(path), max(0, end_us - 200_000), size)
    before = [gray for t, gray in frames if t < end_us]
    return (before or [frames[0][1]])[-1]


def frame_at(ffmpeg: str, path: Path, sha256: str, time_us: int, size: tuple[int, int]) -> bytes:
    return _frame_at(ffmpeg, str(path), sha256, time_us, size)


def jump_size(width: int | None, height: int | None) -> tuple[int, int]:
    return _size(width, height, JUMP_WIDTH)


def difference(a: bytes, b: bytes) -> float:
    """Diferença média de pixels (0 = iguais, 1 = opostos)."""
    if len(a) != len(b) or not a:
        raise ValueError("quadros de tamanhos diferentes")
    return sum(abs(x - y) for x, y in zip(a, b, strict=True)) / (255 * len(a))
