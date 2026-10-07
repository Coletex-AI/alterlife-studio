"""Medição do trecho proposto de um corte (montagem fina, Tarefa 3). Só lê o arquivo; nada é gravado aqui.

- **Pico de amostra** do trecho (FFmpeg ``atrim`` + ``volumedetect``, ``max_volume``). Não é o pico real entre amostras
  (true peak) e não garante ausência de saturação depois da codificação AAC.
- **Som retirado** (energia em janelas de 50 ms, o mesmo envelope e o mesmo limiar da medição do clipe): quanto há de
  trechos de pelo menos 100 ms acima do limiar na parte retirada do começo e na do fim. Energia não reconhece fala.
"""

from __future__ import annotations

import re
import tempfile
from pathlib import Path

from ..analysis.audio import envelope, extract_wav
from ..config import Settings
from ..domain.assembly import IntervalMeasure
from ..domain.errors import DomainError
from ..jobs.process import run_process
from ..media.probe import find_ffmpeg
from ..production.audio_measure import SPEECH_BELOW_P90_DB, SPEECH_FLOOR_DB, _percentiles

MIN_RUN_WINDOWS = 2  # 100 ms com janelas de 50 ms (= SPEECH_MIN_WINDOWS de production/flow.py)
_MAX_VOLUME = re.compile(r"max_volume:\s*(-?\d+(?:\.\d+)?|-inf)\s*dB")


def _sec(us: int) -> str:
    return f"{us / 1_000_000:.6f}"


def _peak(ffmpeg: str, path: Path, in_us: int, out_us: int) -> float | None:
    run = run_process(
        [ffmpeg, "-hide_banner", "-nostdin", "-i", str(path), "-map", "0:a:0", "-vn", "-sn", "-af",
         f"atrim=start={_sec(in_us)}:end={_sec(out_us)},volumedetect", "-f", "null", "-"],
        timeout_s=60,
    )  # fmt: skip
    found = _MAX_VOLUME.findall(run.stderr_tail)
    if run.returncode != 0 or not found or found[-1] == "-inf":
        return None
    return float(found[-1])


def removed_sound_us(
    db: list[float], window_us: int, in_us: int, out_us: int, threshold: float
) -> tuple[int, int]:
    """(som retirado do começo, do fim), em µs: janelas de trechos ≥ 100 ms acima do limiar fora de [in, out)."""
    head = tail = 0
    run: list[int] = []

    def close() -> None:
        nonlocal head, tail
        if len(run) >= MIN_RUN_WINDOWS:
            for index in run:
                start, end = index * window_us, (index + 1) * window_us
                head += max(0, min(end, in_us) - start)
                tail += max(0, end - max(start, out_us))
        run.clear()

    for index, value in enumerate(db):
        if value >= threshold:
            run.append(index)
        else:
            close()
    close()
    return head, tail


def measure_interval(
    settings: Settings,
    path: Path,
    *,
    file_sha256: str,
    in_us: int,
    out_us: int,
    has_audio: bool,
    threshold_db: float | None = None,
) -> IntervalMeasure:
    base = {"file_sha256": file_sha256, "in_us": in_us, "out_us": out_us}
    if not has_audio:
        return IntervalMeasure(**base, reason="sem_trilha")
    ffmpeg = find_ffmpeg(settings)
    if ffmpeg is None:
        return IntervalMeasure(**base, reason="ffmpeg_ausente")
    peak = _peak(ffmpeg, path, in_us, out_us)
    with tempfile.TemporaryDirectory(prefix="alterlife-corte-") as folder:
        try:
            wav = extract_wav(ffmpeg, path, 0, Path(folder) / "audio.wav", tracks=1, timeout_s=120)
            env = envelope(wav)
        except (DomainError, OSError):
            return IntervalMeasure(**base, peak_dbfs=peak, reason="extracao_falhou")
    if not env.db:
        return IntervalMeasure(**base, peak_dbfs=peak, reason="envelope_vazio")
    if threshold_db is None:
        _, p90 = _percentiles(env.db)
        threshold_db = min(SPEECH_FLOOR_DB, p90 - SPEECH_BELOW_P90_DB)
    head, tail = removed_sound_us(env.db, env.window_us, in_us, out_us, threshold_db)
    return IntervalMeasure(**base, peak_dbfs=peak, head_sound_us=head, tail_sound_us=tail)
