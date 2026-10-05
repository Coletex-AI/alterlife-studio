"""3B — leitura das imagens do vídeo: medidas por quadro amostrado e candidatos de mudança visual.

O FFmpeg entrega uma sequência reduzida em tons de cinza (``fps`` limitado pela duração, ``SCAN_WIDTH`` px de
largura); as medidas são calculadas em Python puro, sempre do mesmo jeito:

- **exposição**: luminância média (0–255); **escuro** abaixo de ``DARK_LUMA``;
- **contraste**: desvio-padrão da luminância;
- **nitidez**: gradiente médio (horizontal + vertical); **desfocado** quando bem abaixo da mediana do vídeo;
- **mudança**: média entre a diferença de pixels e a diferença de histograma para o quadro anterior (0–1).

Mudanças candidatas são picos **relativos ao próprio vídeo** (mediana + k·MAD, com piso absoluto), com espaçamento
mínimo. Uma sequência de quadros acima do patamar vira **transição gradual** (dissolução, fade), cujos quadros são
marcados para não servirem de única referência. Cortes secos são refinados no quadro exato. Nada disso é um
detector validado de cenas: são pistas, com as medidas registradas.
"""

from __future__ import annotations

import hashlib
import math
import operator
import statistics
import subprocess
import threading
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import Any

from ..domain.errors import ToolFailed
from ..jobs.process import ProcessCancelled, bind_to_studio, kill_tree, popen_options, run_process

SCAN_WIDTH = 96
MAX_SCAN_FRAMES = 2400
MAX_SCAN_FPS = 4.0
MIN_SCAN_FPS = 0.5
DARK_LUMA = 30.0
BLURRY_RATIO = 0.35
PEAK_K = 6.0
PEAK_FLOOR = 0.02
WINDOW_K = 2.0
WINDOW_PEAK_FRACTION = 0.35
MIN_GAP_US = 800_000
MAX_REFINED_CHANGES = 80
CUT_DOMINANCE = 2.5
HIST_BINS = 16


@dataclass(frozen=True)
class FrameMetrics:
    exposure: float
    contrast: float
    sharpness: float
    change: float
    dark: bool = False
    blurry: bool = False
    in_transition: bool = False
    # Miniatura 8×8 (médias em tons de cinza, hex) para agrupar frames parecidos.
    signature: str = ""


@dataclass(frozen=True)
class VisualChange:
    time_us: int
    score: float  # mudança medida no pico (0–1)
    strength: float  # quantos MAD acima da mediana do vídeo
    kind: str  # cut | gradual
    window_start_us: int
    window_end_us: int
    refined: bool = False


@dataclass
class VisualScan:
    times_us: list[int]
    metrics: list[FrameMetrics]
    changes: list[VisualChange]
    analysis_fps: float
    width: int
    height: int
    params: dict[str, Any]
    stats: dict[str, Any]
    limitations: list[str] = field(default_factory=list)

    def to_json(self) -> dict[str, Any]:
        return {
            "times_us": self.times_us,
            "metrics": [asdict(m) for m in self.metrics],
            "changes": [asdict(c) for c in self.changes],
            "analysis_fps": self.analysis_fps,
            "width": self.width,
            "height": self.height,
            "params": self.params,
            "stats": self.stats,
            "limitations": self.limitations,
        }

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> VisualScan:
        return cls(
            times_us=list(data["times_us"]),
            metrics=[FrameMetrics(**m) for m in data["metrics"]],
            changes=[VisualChange(**c) for c in data["changes"]],
            analysis_fps=data["analysis_fps"],
            width=data["width"],
            height=data["height"],
            params=data["params"],
            stats=data["stats"],
            limitations=list(data.get("limitations", [])),
        )


@dataclass
class ExtractedFrame:
    time_us: int
    path: Path
    width: int | None
    height: int | None
    sha256: str
    size_bytes: int


NTSC_BASES = (24, 30, 48, 60, 120, 240)


def fps_fraction(fps: str | None) -> Fraction | None:
    if not fps:
        return None
    try:
        value = Fraction(str(fps))
    except (ValueError, ZeroDivisionError):
        return None
    if value <= 0:
        return None
    # Taxas NTSC chegam arredondadas ("29.97", "23.976"): o quadro real é k·1001/30000 s, não k/29,97 s.
    for base in NTSC_BASES:
        ntsc = Fraction(base * 1000, 1001)
        if abs(value - ntsc) < Fraction(1, 2000):
            return ntsc
    return value.limit_denominator(1001)


def snap_to_frame(time_us: int, fps: str | None) -> int:
    """Instante do início do quadro mais próximo (vídeo de taxa constante); sem taxa, o próprio instante."""
    rate = fps_fraction(fps)
    if rate is None:
        return time_us
    index = round(Fraction(time_us, 1_000_000) * rate)
    return round(Fraction(index) / rate * 1_000_000)


# ------------------------------------------------------------------ onde há quadro de vídeo

# Quanto do fim do vídeo o ffprobe decodifica para achar o último quadro (segundos); se não achar, uma 2.ª tentativa.
TAIL_WINDOWS_S = (3.0, 30.0)


@dataclass(frozen=True)
class FrameTimeline:
    """Onde existem quadros de vídeo: do primeiro ao ÚLTIMO QUADRO DECODIFICÁVEL (não a duração do contêiner).

    A duração do contêiner é um fim exclusivo e pode ser maior que a imagem (áudio mais longo). Pedir um quadro ali
    não devolve nada; por isso todo instante pedido é levado ao quadro mais próximo DENTRO deste intervalo.
    """

    first_us: int
    last_us: int
    rate: Fraction | None
    source: str  # "quadros decodificados" | "metadados da trilha de vídeo" | "duração do contêiner"

    def snap(self, time_us: int) -> int:
        """Início do quadro mais próximo, sem passar do primeiro nem do último quadro."""
        t = min(max(time_us, self.first_us), self.last_us)
        if self.rate is None:
            return t
        last_index = round(Fraction(self.last_us - self.first_us, 1_000_000) * self.rate)
        index = min(max(round(Fraction(t - self.first_us, 1_000_000) * self.rate), 0), last_index)
        return self.first_us + round(Fraction(index) / self.rate * 1_000_000)

    def to_json(self) -> dict[str, Any]:
        return {
            "first_us": self.first_us,
            "last_us": self.last_us,
            "rate": str(self.rate) if self.rate is not None else None,
            "source": self.source,
        }


def _us(text: Any) -> int | None:
    try:
        value = Fraction(str(text).strip())
    except (ValueError, ZeroDivisionError):
        return None
    return round(value * 1_000_000)


def _ffprobe_for(ffmpeg: str) -> str | None:
    sibling = Path(ffmpeg).with_name("ffprobe.exe" if ffmpeg.lower().endswith(".exe") else "ffprobe")
    if sibling.is_file():
        return str(sibling)
    import shutil  # noqa: PLC0415

    return shutil.which("ffprobe")


def video_timeline(
    ffprobe: str | None, path: Path, *, duration_us: int | None, fps: str | None, timeout_s: float = 120
) -> FrameTimeline:
    """Primeiro e último quadro da trilha de vídeo. O último vem dos quadros DECODIFICADOS no fim do vídeo (o que o
    FFmpeg consegue extrair de fato); só se isso falhar, dos metadados da trilha (início, duração, nº de quadros)."""
    rate = fps_fraction(fps)
    stream: dict[str, Any] = {}
    if ffprobe:
        run = run_process(
            [ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries",
             "stream=start_time,duration,nb_frames", "-of", "default=noprint_wrappers=1", str(path)],
            timeout_s=timeout_s,
        )  # fmt: skip
        if run.returncode == 0:
            for line in run.stdout_tail.splitlines():
                key, _, value = line.partition("=")
                if value and value != "N/A":
                    stream[key.strip()] = value.strip()
    first_us = max(0, _us(stream.get("start_time")) or 0)
    stream_end_us = None
    if stream.get("duration") and _us(stream["duration"]):
        stream_end_us = first_us + (_us(stream["duration"]) or 0)
    known = [d for d in (duration_us, stream_end_us) if d]
    end_us = min(known) if known else None
    if ffprobe:
        for window in TAIL_WINDOWS_S if end_us else (None,):
            start_s = max(0.0, end_us / 1_000_000 - window) if end_us and window else 0.0
            run = run_process(
                [ffprobe, "-v", "error", "-select_streams", "v:0", "-read_intervals", f"{start_s:.6f}%",
                 "-show_entries", "frame=best_effort_timestamp_time", "-of", "csv=p=0", str(path)],
                timeout_s=timeout_s,
            )  # fmt: skip
            lines = [line for line in run.stdout_tail.splitlines() if line.strip()]  # "378.166667," (csv)
            # Só o final da saída volta: a primeira linha pode estar cortada ao meio ("66667" de "378.166667").
            ceiling = max(known) + 2_000_000 if known else None
            decoded = [
                t
                for t in (_us(line.split(",")[0]) for line in (lines[1:] if len(lines) > 1 else lines))
                if t is not None and t >= first_us and (ceiling is None or t <= ceiling)
            ]
            if run.returncode == 0 and decoded:
                last = max(decoded)
                return FrameTimeline(first_us, max(first_us, last), rate, "quadros decodificados")
    frames = int(stream["nb_frames"]) if str(stream.get("nb_frames", "")).isdigit() else None
    if rate is not None and frames:
        last = first_us + round(Fraction(frames - 1) / rate * 1_000_000)
        return FrameTimeline(first_us, last, rate, "metadados da trilha de vídeo")
    if end_us is None:
        raise ToolFailed("Não foi possível saber onde termina a imagem do vídeo.", code="video_end_unknown")
    if rate is not None:
        # O último quadro começa ANTES do fim exclusivo: o maior índice k com início < fim.
        index = math.ceil(Fraction(end_us - first_us, 1_000_000) * rate) - 1
        last = first_us + round(Fraction(max(index, 0)) / rate * 1_000_000)
        source = "metadados da trilha de vídeo" if stream_end_us else "duração do contêiner"
        return FrameTimeline(first_us, last, rate, source)
    return FrameTimeline(first_us, max(first_us, end_us - 1), None, "duração do contêiner")


def analysis_fps_for(duration_us: int) -> float:
    seconds = max(duration_us / 1_000_000, 0.001)
    return round(max(MIN_SCAN_FPS, min(MAX_SCAN_FPS, MAX_SCAN_FRAMES / seconds)), 3)


def scan_size(width: int | None, height: int | None, target: int = SCAN_WIDTH) -> tuple[int, int]:
    if not width or not height:
        return target, int(target * 9 / 16) // 2 * 2
    h = max(2, int(round(target * height / width / 2)) * 2)
    return target, h


# ------------------------------------------------------------------ leitura dos quadros


def _read_gray(
    ffmpeg: str,
    args: list[str],
    frame_bytes: int,
    timeout_s: float,
    cancel: Callable[[], bool] | None,
    on_frame: Callable[[int], None] | None = None,
) -> list[bytes]:
    """Roda o FFmpeg com saída rawvideo gray no stdout e devolve os quadros."""
    process = subprocess.Popen(  # noqa: S603 - lista de argumentos montada pelo estúdio, sem shell
        [ffmpeg, "-hide_banner", "-nostdin", "-loglevel", "error", *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        stdin=subprocess.DEVNULL,
        **popen_options(),
    )
    bind_to_studio(process)
    frames: list[bytes] = []
    errors: list[bytes] = []
    reader = threading.Thread(
        target=lambda: errors.append(process.stderr.read() if process.stderr else b""), daemon=True
    )
    reader.start()
    deadline = time.monotonic() + timeout_s
    try:
        assert process.stdout is not None
        while True:
            chunk = process.stdout.read(frame_bytes)
            if not chunk:
                break
            if len(chunk) < frame_bytes:
                rest = process.stdout.read(frame_bytes - len(chunk))
                chunk += rest
                if len(chunk) < frame_bytes:
                    break
            frames.append(chunk)
            if on_frame is not None:
                on_frame(len(frames))
            if cancel is not None and len(frames) % 20 == 0 and cancel():
                kill_tree(process)
                raise ProcessCancelled("Cancelado pelo usuário; o processo foi encerrado.")
            if time.monotonic() > deadline:
                kill_tree(process)
                raise ToolFailed(f"A leitura das imagens excedeu {timeout_s:g} s.", code="tool_timeout")
        process.wait(30)
    except BaseException:
        kill_tree(process)
        raise
    reader.join(5)
    if process.returncode != 0 and not frames:
        detail = (errors[0] if errors else b"").decode("utf-8", "replace").strip()[-400:]
        raise ToolFailed(f"O FFmpeg não conseguiu ler as imagens do vídeo. {detail}", code="ffmpeg_failed")
    return frames


def signature_of(frame: bytes, width: int, height: int, cells: int = 8) -> str:
    """Média de cada uma das 8×8 regiões do quadro (somas por fatia, em C)."""
    out = bytearray()
    for row in range(cells):
        top, bottom = row * height // cells, (row + 1) * height // cells
        for col in range(cells):
            left, right = col * width // cells, (col + 1) * width // cells
            total = sum(sum(frame[y * width + left : y * width + right]) for y in range(top, bottom))
            count = max(1, (bottom - top) * (right - left))
            out.append(total // count)
    return out.hex()


def _measure(frame: bytes, width: int) -> tuple[float, float, float, list[float]]:
    n = len(frame)
    total = sum(frame)
    mean = total / n
    squares = sum(map(operator.mul, frame, frame))
    contrast = math.sqrt(max(0.0, squares / n - mean * mean))
    horizontal = sum(map(abs, map(operator.sub, frame[1:], frame[:-1])))
    vertical = sum(map(abs, map(operator.sub, frame[width:], frame[:-width])))
    sharpness = (horizontal + vertical) / (2 * n)
    hist = [0] * HIST_BINS
    shift = 256 // HIST_BINS
    for value in frame[::2]:
        hist[value // shift] += 1
    count = sum(hist) or 1
    return mean, contrast, sharpness, [h / count for h in hist]


def scan_video(
    ffmpeg: str,
    path: Path,
    *,
    duration_us: int,
    width: int | None,
    height: int | None,
    fps: str | None,
    timeout_s: float = 1800,
    cancel: Callable[[], bool] | None = None,
    progress: Callable[[float], None] | None = None,
) -> VisualScan:
    """Lê o vídeo em baixa resolução e calcula medidas e mudanças candidatas."""
    w, h = scan_size(width, height)
    rate = analysis_fps_for(duration_us)
    expected = max(1, int(duration_us / 1_000_000 * rate))
    raw = _read_gray(
        ffmpeg,
        [
            "-i",
            str(path),
            "-an",
            "-sn",
            "-vf",
            f"fps={rate},scale={w}:{h}:flags=area,format=gray",
            "-f",
            "rawvideo",
            "pipe:1",
        ],  # fmt: skip
        w * h,
        timeout_s,
        cancel,
        (lambda n: progress(min(1.0, n / expected))) if progress else None,
    )
    if not raw:
        raise ToolFailed("O FFmpeg não devolveu nenhuma imagem do vídeo.", code="no_frames")
    times = [round(i * 1_000_000 / rate) for i in range(len(raw))]
    measured = [_measure(frame, w) for frame in raw]
    changes_raw = [0.0]
    for i in range(1, len(raw)):
        diff = sum(map(abs, map(operator.sub, raw[i], raw[i - 1]))) / (len(raw[i]) * 255)
        hist = sum(abs(a - b) for a, b in zip(measured[i][3], measured[i - 1][3], strict=True)) / 2
        changes_raw.append(0.5 * diff + 0.5 * hist)

    median = statistics.median(changes_raw[1:]) if len(changes_raw) > 1 else 0.0
    mad = statistics.median(abs(c - median) for c in changes_raw[1:]) if len(changes_raw) > 1 else 0.0
    mad_eff = max(mad, 0.002)
    peak_level = max(median + PEAK_K * mad_eff, PEAK_FLOOR)
    window_level = max(median + WINDOW_K * mad_eff, PEAK_FLOOR * 0.5)

    order = sorted(range(1, len(changes_raw)), key=lambda i: (-changes_raw[i], i))
    chosen: list[int] = []
    for i in order:
        if changes_raw[i] < peak_level:
            break
        if all(abs(times[i] - times[j]) >= MIN_GAP_US for j in chosen):
            chosen.append(i)
    chosen.sort()

    transition = [False] * len(raw)
    changes: list[VisualChange] = []
    spans: list[tuple[int, int]] = []
    for i in sorted(chosen, key=lambda k: (-changes_raw[k], k)):
        # A janela só cresce enquanto a mudança continua perto do pico: movimento comum não alarga um corte.
        level = max(window_level, WINDOW_PEAK_FRACTION * changes_raw[i])
        left = i
        while left - 1 >= 1 and changes_raw[left - 1] >= level:
            left -= 1
        right = i
        while right + 1 < len(changes_raw) and changes_raw[right + 1] >= level:
            right += 1
        if any(left <= b and a <= right for a, b in spans):
            continue  # mesma transição de um pico mais forte
        spans.append((left, right))
    for left, right in sorted(spans):
        i = max(range(left, right + 1), key=lambda k: (changes_raw[k], -k))
        gradual = right - left + 1 >= 2
        start_us, end_us = times[left - 1], times[right]
        if gradual:
            for k in range(left, right):
                transition[k] = True
            time_us = (start_us + end_us) // 2
        else:
            time_us = times[i]
        changes.append(
            VisualChange(
                time_us=time_us,
                score=round(changes_raw[i], 5),
                strength=round((changes_raw[i] - median) / mad_eff, 2),
                kind="gradual" if gradual else "cut",
                window_start_us=start_us,
                window_end_us=end_us,
            )
        )

    sharp_values = [m[2] for m in measured if m[0] >= DARK_LUMA]
    sharp_median = statistics.median(sharp_values) if sharp_values else 0.0
    metrics = [
        FrameMetrics(
            exposure=round(m[0], 3),
            contrast=round(m[1], 3),
            sharpness=round(m[2], 4),
            change=round(changes_raw[i], 5),
            dark=m[0] < DARK_LUMA,
            blurry=bool(sharp_median) and m[2] < BLURRY_RATIO * sharp_median and m[0] >= DARK_LUMA,
            in_transition=transition[i],
            signature=signature_of(raw[i], w, h),
        )
        for i, m in enumerate(measured)
    ]
    limitations = []
    if not changes:
        limitations.append(
            "Nenhuma mudança visual clara foi encontrada com estes parâmetros. Isso não prova que o vídeo tem uma "
            "cena só: confira assistindo; a amostragem regular continua disponível."
        )
    if any(c.kind == "gradual" for c in changes):
        limitations.append(
            "Há transições graduais (dissolução ou fade): o instante exato do limite é uma escolha; os quadros de "
            "mistura ficam marcados."
        )
    return VisualScan(
        times_us=times,
        metrics=metrics,
        changes=changes,
        analysis_fps=rate,
        width=w,
        height=h,
        params={
            "width": w,
            "height": h,
            "fps": rate,
            "peak_k_mad": PEAK_K,
            "peak_floor": PEAK_FLOOR,
            "window_k_mad": WINDOW_K,
            "window_peak_fraction": WINDOW_PEAK_FRACTION,
            "min_gap_us": MIN_GAP_US,
            "dark_luma": DARK_LUMA,
            "blurry_ratio": BLURRY_RATIO,
            "change_measure": "0,5·diferença média de pixels + 0,5·diferença de histograma (16 faixas)",
            "sharpness_measure": "gradiente médio horizontal + vertical (tons de cinza)",
        },
        stats={
            "frames": len(raw),
            "change_median": round(median, 5),
            "change_mad": round(mad, 5),
            "peak_level": round(peak_level, 5),
            "window_level": round(window_level, 5),
            "sharpness_median": round(sharp_median, 4),
            "dark_frames": sum(1 for m in metrics if m.dark),
            "blurry_frames": sum(1 for m in metrics if m.blurry),
        },
        limitations=limitations,
    )


def refine_changes(
    ffmpeg: str,
    path: Path,
    scan: VisualScan,
    fps: str | None,
    *,
    cancel: Callable[[], bool] | None = None,
    timeout_s: float = 120,
) -> VisualScan:
    """Relê ±0,5 s em volta de cada mudança na taxa original do vídeo. Se um quadro concentra a diferença
    (≥ ``CUT_DOMINANCE``× o segundo maior), é um **corte** naquele quadro; senão é uma **transição gradual** cuja
    janela vai dos quadros com pelo menos metade da maior diferença."""
    rate = fps_fraction(fps)
    if rate is None:
        return scan
    w, h = scan.width, scan.height
    refined: list[VisualChange] = []
    for number, change in enumerate(scan.changes):
        if number >= MAX_REFINED_CHANGES:
            refined.append(change)
            continue
        start = snap_to_frame(max(0, change.time_us - 500_000), fps)
        frames = _read_gray(
            ffmpeg,
            [
                "-ss",
                f"{start / 1_000_000:.6f}",
                "-i",
                str(path),
                "-t",
                "1.0",
                "-an",
                "-sn",
                "-vf",
                f"scale={w}:{h}:flags=area,format=gray",
                "-f",
                "rawvideo",
                "pipe:1",
            ],  # fmt: skip
            w * h,
            timeout_s,
            cancel,
        )
        if len(frames) < 4:
            refined.append(change)
            continue
        diffs = [sum(map(abs, map(operator.sub, frames[i], frames[i - 1]))) for i in range(1, len(frames))]
        best = max(range(len(diffs)), key=lambda i: (diffs[i], -i))
        second = max((d for i, d in enumerate(diffs) if abs(i - best) > 1), default=0)
        neighbour = max([diffs[i] for i in (best - 1, best + 1) if 0 <= i < len(diffs)], default=0)

        def at(index: int, start: int = start) -> int:
            # quadro "index" da releitura (0 = primeiro lido)
            return round((Fraction(start, 1_000_000) + Fraction(index) / rate) * 1_000_000)

        if diffs[best] >= CUT_DOMINANCE * max(second, neighbour, 1):
            exact = at(best + 1)
            refined.append(
                VisualChange(
                    time_us=exact,
                    score=change.score,
                    strength=change.strength,
                    kind="cut",
                    window_start_us=at(best),
                    window_end_us=exact,
                    refined=True,
                )
            )
            continue
        half = diffs[best] / 2
        left = best
        while left - 1 >= 0 and diffs[left - 1] >= half:
            left -= 1
        right = best
        while right + 1 < len(diffs) and diffs[right + 1] >= half:
            right += 1
        window_start, window_end = at(left), at(right + 1)
        refined.append(
            VisualChange(
                time_us=snap_to_frame((window_start + window_end) // 2, fps),
                score=change.score,
                strength=change.strength,
                kind="gradual",
                window_start_us=window_start,
                window_end_us=window_end,
                refined=True,
            )
        )
    metrics = list(scan.metrics)
    windows = [(c.window_start_us, c.window_end_us) for c in refined if c.kind == "gradual"]
    metrics = [
        FrameMetrics(**{**asdict(m), "in_transition": any(a < t < b for a, b in windows)})
        for t, m in zip(scan.times_us, metrics, strict=True)
    ]
    limitations = [x for x in scan.limitations if "transições graduais" not in x]
    if windows:
        limitations.append(
            "Há transições graduais (dissolução ou fade): o instante exato do limite é uma escolha; os quadros de "
            "mistura ficam marcados."
        )
    return VisualScan(
        times_us=scan.times_us,
        metrics=metrics,
        changes=refined,
        analysis_fps=scan.analysis_fps,
        width=scan.width,
        height=scan.height,
        params={**scan.params, "refined_at_source_fps": True, "cut_dominance": CUT_DOMINANCE},
        stats={
            **scan.stats,
            "refined": sum(1 for c in refined if c.refined),
            "cuts": sum(1 for c in refined if c.kind == "cut"),
            "gradual": sum(1 for c in refined if c.kind == "gradual"),
        },
        limitations=limitations,
    )


# ------------------------------------------------------------------ extração dos frames escolhidos


def _jpeg_size(data: bytes) -> tuple[int | None, int | None]:
    i = 2
    while i + 9 < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xC0, 0xC1, 0xC2):
            return int.from_bytes(data[i + 7 : i + 9], "big"), int.from_bytes(data[i + 5 : i + 7], "big")
        length = int.from_bytes(data[i + 2 : i + 4], "big")
        i += 2 + length
    return None, None


def frame_file_name(index: int, time_us: int) -> str:
    return f"frame_{index:03d}_{time_us / 1_000_000:07.3f}.jpg"


def _finish(paths: list[Path], times: list[int], out_dir: Path) -> list[ExtractedFrame]:
    result = []
    for index, (path, time_us) in enumerate(zip(paths, times, strict=True), start=1):
        final = out_dir / frame_file_name(index, time_us)
        path.replace(final)
        data = final.read_bytes()
        width, height = _jpeg_size(data)
        result.append(
            ExtractedFrame(
                time_us=time_us,
                path=final,
                width=width,
                height=height,
                sha256=hashlib.sha256(data).hexdigest(),
                size_bytes=len(data),
            )
        )
    return result


def extract_frames(
    ffmpeg: str,
    path: Path,
    times_us: list[int],
    out_dir: Path,
    *,
    fps: str | None,
    cancel: Callable[[], bool] | None = None,
    timeout_s: float = 900,
    timeline: FrameTimeline | None = None,
    duration_us: int | None = None,
) -> list[ExtractedFrame]:
    """Extrai em JPEG os quadros nos instantes pedidos, numa só leitura. Cada instante vai ao início do quadro mais
    próximo DENTRO do vídeo (``timeline``): nunca ao fim exclusivo nem depois do último quadro decodificável. O
    instante devolvido é o do quadro extraído."""
    out_dir.mkdir(parents=True, exist_ok=True)
    if timeline is None:
        timeline = video_timeline(_ffprobe_for(ffmpeg), path, duration_us=duration_us, fps=fps)
    times = sorted({timeline.snap(t) for t in times_us})
    if not times:
        return []
    work = out_dir / ".extraindo"
    work.mkdir(exist_ok=True)
    for old in work.glob("*.jpg"):
        old.unlink()
    rate = fps_fraction(fps)
    paths: list[Path] = []
    if rate is not None:
        half = float(Fraction(1, 2) / rate) * 0.98
        for start in range(0, len(times), 300):
            chunk = times[start : start + 300]
            expr = "+".join(f"lt(abs(t-{t / 1_000_000:.6f}),{half:.6f})" for t in chunk)
            first = chunk[0] / 1_000_000
            seek = max(0.0, first - 2.0)
            run = run_process(
                [
                    ffmpeg,
                    "-hide_banner",
                    "-nostdin",
                    "-loglevel",
                    "error",
                    "-y",
                    "-ss",
                    f"{seek:.6f}",
                    "-copyts",
                    "-i",
                    str(path),
                    "-an",
                    "-sn",
                    "-vf",
                    f"select='{expr}'",
                    "-fps_mode",
                    "passthrough",
                    "-q:v",
                    "3",
                    "-start_number",
                    str(start + 1),
                    str(work / "q%05d.jpg"),
                ],  # fmt: skip
                timeout_s=timeout_s,
                cancel=cancel,
            )
            if run.returncode != 0:
                break
        paths = sorted(work.glob("q*.jpg"))
    if len(paths) != len(times):
        for old in work.glob("*.jpg"):
            old.unlink()
        paths = []
        for index, t in enumerate(times, start=1):
            target = work / f"s{index:05d}.jpg"
            run = run_process(
                [
                    ffmpeg,
                    "-hide_banner",
                    "-nostdin",
                    "-loglevel",
                    "error",
                    "-y",
                    "-ss",
                    f"{t / 1_000_000:.6f}",
                    "-i",
                    str(path),
                    "-frames:v",
                    "1",
                    "-q:v",
                    "3",
                    str(target),
                ],  # fmt: skip
                timeout_s=120,
                cancel=cancel,
            )
            if run.returncode != 0 or not target.is_file():
                # Dentro do intervalo de quadros: é falha real de decodificação, não fim do vídeo. Não troca por
                # outra imagem.
                detail = (run.stderr_tail or "").strip()[-400:]
                raise ToolFailed(
                    f"O FFmpeg não decodificou o quadro de {t / 1_000_000:.3f} s, que está dentro do vídeo (último "
                    f"quadro em {timeline.last_us / 1_000_000:.3f} s, por {timeline.source}). "
                    f"{detail or f'Código de saída {run.returncode}.'}",
                    code="frame_not_decoded",
                )
            paths.append(target)
    frames = _finish(paths, times, out_dir)
    work.rmdir() if not any(work.iterdir()) else None
    return frames
