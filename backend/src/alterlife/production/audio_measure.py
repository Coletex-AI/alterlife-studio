"""Classificação do som de um clipe (Fase 2, MF1): o que a energia permite dizer, sem afirmar reconhecimento de fala.

Regras, nesta ordem (a primeira que valer decide; a mesma entrada dá sempre o mesmo resultado):

1. ``sem_trilha`` — o arquivo não tem faixa de áudio;
2. ``nao_medido`` — sem FFmpeg, falha da extração/decodificação ou envelope vazio (o motivo vai em ``reason``);
3. ``muda`` — nenhuma janela chega a ``SILENCE_ABS_DB`` (−60 dBFS). Inclui o silêncio digital, que tem p90−p10 = 0;
4. ``continuo`` — sem dinâmica (p90 − p10 < 12 dB): som constante audível, música, ruído ou sinal baixo constante;
   não dá para separar fala de fundo;
5. ``som_ate`` — com dinâmica: fim do último trecho de ≥ 100 ms acima do limiar (``last_sound_us``, sem mudança);
   é o fim do SOM medido por energia, não da fala;
6. ``muda`` (``reason = so_estalos``) — com dinâmica, mas só janelas isoladas acima do limiar.

A medição antiga (``speech_end_us``) continua calculada como antes e é devolvida ao lado (``measure_sound``), para a
importação gravar os dois; ``classify_sound`` nunca muda ``last_sound_us``.
"""

from __future__ import annotations

import hashlib
import json
import tempfile
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from ..analysis.audio import FLOOR_DB, WINDOW_US
from ..config import Settings
from ..domain.errors import DomainError
from ..media.probe import find_ffmpeg

SILENCE_ABS_DB = (
    -60.0
)  # abaixo disso em todas as janelas: trilha muda (fala mais baixa que isso também conta como muda)
MIN_DYNAMIC_DB = 12.0  # = SPEECH_MIN_RANGE_DB de production/flow.py
SPEECH_FLOOR_DB = -40.0  # = SPEECH_FLOOR_DB de production/flow.py
SPEECH_BELOW_P90_DB = 24.0  # = SPEECH_BELOW_P90_DB de production/flow.py
VERSION = 1

SoundStatus = Literal["sem_trilha", "nao_medido", "muda", "continuo", "som_ate"]
STATUS_LABELS: dict[str, str] = {
    "sem_trilha": "o arquivo não tem áudio",
    "nao_medido": "não deu para medir o som",
    "muda": "trilha muda (nada acima de −60 dBFS)",
    "continuo": "som contínuo (música, ruído ou tom): não dá para separar fala de fundo",
    "som_ate": "som detectado até {end} s (energia; não reconhece fala)",
}


class SoundMeasure(BaseModel):
    version: int = VERSION
    status: SoundStatus
    end_us: int | None = None
    reason: str | None = None
    peak_db: float | None = None
    p10_db: float | None = None
    p90_db: float | None = None
    threshold_db: float | None = None
    window_us: int | None = None
    floor_db: float = FLOOR_DB

    def to_json(self) -> str:
        return json.dumps(self.model_dump(), ensure_ascii=False, sort_keys=True, separators=(",", ":"))

    def sha256(self) -> str:
        return hashlib.sha256(self.to_json().encode("utf-8")).hexdigest()

    @classmethod
    def from_json(cls, text: str | None) -> SoundMeasure | None:
        return None if not text else cls.model_validate(json.loads(text))


def _percentiles(values: list[float]) -> tuple[float, float]:
    """Os mesmos p10 e p90 de ``last_sound_us`` (posição arredondada na lista ordenada)."""
    ordered = sorted(values)
    p10 = ordered[round(0.1 * (len(ordered) - 1))]
    p90 = ordered[min(len(ordered) - 1, round(0.9 * (len(ordered) - 1)))]
    return p10, p90


def classify_sound(
    db_values: list[float] | None, window_us: int, has_audio: bool, error: str | None = None
) -> SoundMeasure:
    from .flow import last_sound_us  # noqa: PLC0415 - flow importa este módulo

    if not has_audio:
        return SoundMeasure(status="sem_trilha", window_us=window_us)
    if error or not db_values:
        return SoundMeasure(status="nao_medido", reason=error or "envelope_vazio", window_us=window_us)
    peak = max(db_values)
    p10, p90 = _percentiles(db_values)
    stats = {"peak_db": peak, "p10_db": p10, "p90_db": p90, "window_us": window_us}
    if peak < SILENCE_ABS_DB:
        return SoundMeasure(status="muda", reason="abaixo_de_menos_60", **stats)
    if p90 - p10 < MIN_DYNAMIC_DB:
        return SoundMeasure(status="continuo", reason="sem_dinamica", **stats)
    threshold = min(SPEECH_FLOOR_DB, p90 - SPEECH_BELOW_P90_DB)
    end = last_sound_us(db_values, window_us)
    if end is None:
        return SoundMeasure(status="muda", reason="so_estalos", threshold_db=threshold, **stats)
    return SoundMeasure(status="som_ate", end_us=end, threshold_db=threshold, **stats)


def measure_sound(
    target: Path, settings: Settings, duration_us: int, has_audio: bool
) -> tuple[SoundMeasure, int | None]:
    """(classificação, fim antigo). O fim antigo é calculado exatamente como ``speech_end_us`` (``production/flow.py``)."""
    from ..analysis.audio import envelope, extract_wav  # noqa: PLC0415 - só quando há vídeo com áudio
    from .flow import last_sound_us  # noqa: PLC0415

    if not has_audio:
        return classify_sound(None, WINDOW_US, has_audio=False), None
    ffmpeg = find_ffmpeg(settings)
    if ffmpeg is None:
        return classify_sound(None, WINDOW_US, has_audio=True, error="ffmpeg_ausente"), None
    with tempfile.TemporaryDirectory(prefix="alterlife-som-") as folder:
        try:
            wav = extract_wav(ffmpeg, target, 0, Path(folder) / "audio.wav", tracks=1, timeout_s=120)
            env = envelope(wav)
        except (DomainError, OSError):
            return classify_sound(None, WINDOW_US, has_audio=True, error="extracao_falhou"), None
    measure = classify_sound(env.db, env.window_us, has_audio=True)
    end = last_sound_us(env.db, env.window_us)
    legacy = None if end is None else min(end, duration_us)
    if measure.end_us is not None:
        measure = measure.model_copy(update={"end_us": min(measure.end_us, duration_us)})
    return measure, legacy


def label(measure: SoundMeasure | None) -> str:
    if measure is None:
        return "não medido (resultado anterior à medição do som)"
    if measure.status == "som_ate":
        from ..domain.timecode import format_seconds_ptbr  # noqa: PLC0415

        return STATUS_LABELS["som_ate"].format(end=format_seconds_ptbr(measure.end_us or 0))
    return STATUS_LABELS[measure.status]
