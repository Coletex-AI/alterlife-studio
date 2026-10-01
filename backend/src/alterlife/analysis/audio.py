"""3A — áudio: trilha escolhida em WAV 16 kHz mono, envelope de energia, pausas e som sem fala transcrita.

Tudo é **relativo ao próprio áudio** (percentis do envelope), porque música contínua ou ruído de fundo tornam
inúteis os limiares fixos de silêncio. Se a variação de volume for pequena demais, o estúdio diz que não achou
pausas, em vez de inventar. Som alto fora das falas vira ponto de atenção ("pode ser riso, música ou fala não
reconhecida"), nunca palavra.
"""

from __future__ import annotations

import math
import operator
import wave
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from ..domain.errors import InvalidOperation, ToolFailed
from ..jobs.process import run_process

SAMPLE_RATE = 16_000
WINDOW_US = 50_000
FLOOR_DB = -100.0
MIN_PAUSE_US = 250_000
MIN_RANGE_DB = 12.0
PAUSE_FRACTION = 0.35
SILENCE_DB = -55.0
LOUD_MARGIN_DB = 6.0
MIN_SOUND_US = 400_000
SPEECH_MARGIN_US = 100_000


@dataclass
class AudioEnvelope:
    window_us: int
    db: list[float]
    params: dict[str, Any] = field(default_factory=dict)

    @property
    def duration_us(self) -> int:
        return len(self.db) * self.window_us

    def to_json(self) -> dict[str, Any]:
        return {"window_us": self.window_us, "db": self.db, "params": self.params}

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> AudioEnvelope:
        return cls(window_us=data["window_us"], db=list(data["db"]), params=dict(data.get("params", {})))


@dataclass(frozen=True)
class Span:
    start_us: int
    end_us: int
    mean_db: float

    def to_json(self) -> dict[str, Any]:
        return asdict(self)


def extract_wav(
    ffmpeg: str,
    media: Path,
    position: int,
    out: Path,
    *,
    tracks: int,
    timeout_s: float = 900,
    cancel: Callable[[], bool] | None = None,
) -> Path:
    """Extrai a trilha ``position`` (0 = primeira) em WAV PCM 16 bits, mono, 16 kHz."""
    if tracks <= 0:
        raise InvalidOperation("O vídeo não tem trilha de áudio.", code="no_audio")
    if position >= tracks:
        raise InvalidOperation(
            f"A trilha {position + 1} não existe (o vídeo tem {tracks}).", code="audio_track_missing"
        )
    out.parent.mkdir(parents=True, exist_ok=True)
    run = run_process(
        [
            ffmpeg,
            "-hide_banner",
            "-nostdin",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(media),
            "-map",
            f"0:a:{position}",
            "-vn",
            "-sn",
            "-ac",
            "1",
            "-ar",
            str(SAMPLE_RATE),
            "-c:a",
            "pcm_s16le",
            str(out),
        ],  # fmt: skip
        timeout_s=timeout_s,
        cancel=cancel,
    )
    if run.returncode != 0 or not out.is_file():
        raise ToolFailed(
            f"O FFmpeg não extraiu o áudio. {run.stderr_tail.strip()[-300:]}", code="ffmpeg_failed"
        )
    return out


def _percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return FLOOR_DB
    index = min(len(ordered) - 1, max(0, round(fraction * (len(ordered) - 1))))
    return ordered[index]


def envelope(wav_path: Path, window_us: int = WINDOW_US) -> AudioEnvelope:
    """Energia (dBFS) por janela de 50 ms."""
    with wave.open(str(wav_path), "rb") as handle:
        if handle.getsampwidth() != 2 or handle.getnchannels() != 1:
            raise ToolFailed("WAV inesperado (esperado PCM 16 bits mono).", code="wav_format")
        rate = handle.getframerate()
        data = handle.readframes(handle.getnframes())
    import array  # noqa: PLC0415

    samples = array.array("h")
    samples.frombytes(data[: len(data) // 2 * 2])
    per_window = max(1, rate * window_us // 1_000_000)
    values: list[float] = []
    for start in range(0, len(samples), per_window):
        chunk = samples[start : start + per_window]
        if len(chunk) < per_window // 2:
            break
        power = sum(map(operator.mul, chunk, chunk)) / len(chunk)
        rms = math.sqrt(power)
        values.append(round(max(FLOOR_DB, 20 * math.log10(rms / 32768)) if rms > 0 else FLOOR_DB, 1))
    p10, p50, p90 = _percentile(values, 0.1), _percentile(values, 0.5), _percentile(values, 0.9)
    threshold = p10 + PAUSE_FRACTION * (p90 - p10)
    return AudioEnvelope(
        window_us=window_us,
        db=values,
        params={
            "p10_db": p10,
            "p50_db": p50,
            "p90_db": p90,
            "range_db": round(p90 - p10, 1),
            "threshold_db": round(threshold, 1),
            "pause_rule": f"abaixo de p10 + {PAUSE_FRACTION}·(p90 − p10) por ≥ {MIN_PAUSE_US // 1000} ms, ou abaixo de "
            f"{SILENCE_DB:g} dBFS",
            "min_range_db": MIN_RANGE_DB,
        },
    )


def _runs(flags: list[bool], window_us: int, min_us: int, db: list[float]) -> list[Span]:
    spans: list[Span] = []
    start = None
    for i, flag in enumerate([*flags, False]):
        if flag and start is None:
            start = i
        elif not flag and start is not None:
            if (i - start) * window_us >= min_us:
                part = db[start:i]
                spans.append(Span(start * window_us, i * window_us, round(sum(part) / len(part), 1)))
            start = None
    return spans


def find_pauses(env: AudioEnvelope, min_us: int = MIN_PAUSE_US) -> list[Span]:
    """Trechos mais baixos que o resto do áudio. Sem variação suficiente de volume: nenhuma pausa."""
    if not env.db:
        return []
    params = env.params
    has_range = params.get("range_db", 0) >= MIN_RANGE_DB
    threshold = params.get("threshold_db", FLOOR_DB)
    flags = [(has_range and value < threshold) or value < SILENCE_DB for value in env.db]
    if all(flags):
        return []
    return _runs(flags, env.window_us, min_us, env.db)


def sound_without_speech(
    env: AudioEnvelope, speech: list[tuple[int, int]], min_us: int = MIN_SOUND_US
) -> list[Span]:
    """Som bem mais alto que o fundo, fora de qualquer fala transcrita (possível riso, música ou fala perdida)."""
    if not env.db or not speech:
        return []
    covered = [False] * len(env.db)
    for start, end in speech:
        first = max(0, (start - SPEECH_MARGIN_US) // env.window_us)
        last = min(len(env.db), (end + SPEECH_MARGIN_US) // env.window_us + 1)
        for i in range(first, last):
            covered[i] = True
    outside = [value for value, inside in zip(env.db, covered, strict=True) if not inside]
    if not outside:
        return []
    background = _percentile(outside, 0.5)
    level = max(background + LOUD_MARGIN_DB, SILENCE_DB)
    flags = [not inside and value >= level for value, inside in zip(env.db, covered, strict=True)]
    return _runs(flags, env.window_us, min_us, env.db)
