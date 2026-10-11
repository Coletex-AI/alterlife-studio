"""Evidência de voz por fala: altura (F0 mediana), fração vozeada e energia, medidas no WAV da análise.

Heurística, não diarização: a altura separa voz grave de voz aguda (indício de homem ou mulher), mas não identifica
quem fala nem distingue duas pessoas de voz parecida. Voz caricata (personagem que fala fino de propósito) engana.
"""

from __future__ import annotations

import wave
from pathlib import Path
from typing import Any

import numpy as np

from ..domain.errors import ToolFailed

WINDOW = 1024  # 64 ms a 16 kHz
HOP = 256  # 16 ms
MIN_HZ, MAX_HZ = 70, 400
SILENT_RMS = 0.01  # janela abaixo de -40 dBFS não entra na altura
VOICED_CORRELATION = 0.45  # autocorrelação normalizada mínima para a janela contar como vozeada
MIN_VOICED_WINDOWS = 5
# Abaixo de GRAVE_MAX_HZ = grave; acima de AGUDA_MIN_HZ = aguda; entre os dois = indefinida.
GRAVE_MAX_HZ = 155.0
AGUDA_MIN_HZ = 175.0
FLOOR_DB = -100.0

F0_KEY, VOICED_KEY, ENERGY_KEY = "voice_f0_hz", "voice_voiced_fraction", "voice_energy_db"


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as handle:
        if handle.getsampwidth() != 2 or handle.getnchannels() != 1:
            raise ToolFailed("WAV inesperado (esperado PCM 16 bits mono).", code="wav_format")
        rate = handle.getframerate()
        data = handle.readframes(handle.getnframes())
    return np.frombuffer(data[: len(data) // 2 * 2], dtype="<i2").astype(np.float32) / 32768, rate


def measure_span(x: np.ndarray, rate: int) -> dict[str, float]:
    """Medidas de um trecho: energia (dBFS), fração de janelas vozeadas e, se houver voz bastante, F0 mediana."""
    power = float(np.mean(np.square(x, dtype=np.float64))) if len(x) else 0.0
    out = {ENERGY_KEY: round(10 * np.log10(power), 1) if power > 0 else FLOOR_DB, VOICED_KEY: 0.0}
    if len(x) < WINDOW:
        return out
    frames = np.lib.stride_tricks.sliding_window_view(x, WINDOW)[::HOP] * np.hanning(WINDOW).astype(
        np.float32
    )
    loud = np.sqrt(np.mean(np.square(frames), axis=1)) >= SILENT_RMS
    lo, hi = rate // MAX_HZ, rate // MIN_HZ
    hz: list[float] = []
    if loud.any():
        ac = np.fft.irfft(np.abs(np.fft.rfft(frames[loud], 2 * WINDOW, axis=1)) ** 2, axis=1)[:, :WINDOW]
        lag = lo + np.argmax(ac[:, lo:hi], axis=1)
        energy = ac[:, 0]
        peak = ac[np.arange(len(ac)), lag]
        voiced = (energy > 0) & (peak > VOICED_CORRELATION * energy)
        hz = (rate / lag[voiced]).tolist()
    out[VOICED_KEY] = round(len(hz) / len(frames), 2)
    if len(hz) >= MIN_VOICED_WINDOWS:
        out[F0_KEY] = round(float(np.median(hz)), 1)
    return out


def measure_segments(wav_path: Path, segments: list[dict[str, Any]]) -> list[dict[str, float]]:
    """Uma medida por fala (mesma ordem). Fala sem duração recebe medida vazia."""
    x, rate = read_wav(wav_path)
    return [
        measure_span(x[s["start_us"] * rate // 1_000_000 : s["end_us"] * rate // 1_000_000], rate)
        if s["end_us"] > s["start_us"]
        else {}
        for s in segments
    ]


def describe(measures: dict[str, Any] | None) -> dict[str, Any]:
    """`voz` do pacote: grave/aguda/indefinida, com Hz e o motivo quando indefinida."""
    if not measures or ENERGY_KEY not in measures:
        return {
            "voz": "indefinida",
            "voz_hz": None,
            "voz_motivo": "fala sem medida de voz (analise o vídeo de novo)",
        }
    hz = measures.get(F0_KEY)
    base = {"voz_hz": hz, "voz_vozeada": measures.get(VOICED_KEY), "voz_energia_db": measures[ENERGY_KEY]}
    if hz is None:
        return {"voz": "indefinida", **base, "voz_motivo": "pouca voz medida na fala"}
    if hz < GRAVE_MAX_HZ:
        return {"voz": "grave", **base}
    if hz > AGUDA_MIN_HZ:
        return {"voz": "aguda", **base}
    return {"voz": "indefinida", **base, "voz_motivo": f"altura entre {GRAVE_MAX_HZ:g} e {AGUDA_MIN_HZ:g} Hz"}
