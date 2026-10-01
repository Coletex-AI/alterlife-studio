"""Contratos da análise da etapa 3 (parâmetros e resultados revisáveis). Não dependem da API nem do banco."""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

_LANGUAGE_RE = re.compile(r"^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$")

TranscriptionProfile = Literal["basic", "precise", "none", "keep"]
TRANSCRIPTION_LABELS = {
    "basic": "Perfil básico (Whisper base pelo TVideo, a mesma linha de base do piloto)",
    "precise": "Perfil preciso (modelo maior pelo TVideo, só se já estiver no computador)",
    "none": "Sem transcrição",
    "keep": "Manter as falas atuais do projeto",
}


class AnalysisParams(BaseModel):
    """O que a pessoa escolhe antes de analisar. Os mesmos parâmetros sobre a mesma mídia dão o mesmo resultado."""

    model_config = ConfigDict(extra="forbid")

    transcription: TranscriptionProfile = "basic"
    speech_language: str | None = Field(default=None, description="Idioma da fala; vazio = detectar.")
    audio_track: int = Field(default=0, ge=0, le=31, description="Posição da trilha de áudio (0 = primeira).")
    sample_interval_s: float | None = Field(
        default=None,
        ge=0.5,
        le=60,
        description="Amostragem regular de frames; vazio = automático pela duração.",
    )
    min_block_s: float = Field(default=1.5, ge=0.5, le=30)
    target_block_s: float = Field(default=6.0, ge=1, le=60)
    max_block_s: float = Field(default=15.0, ge=2, le=300)
    ocr: bool = False

    @field_validator("speech_language")
    @classmethod
    def _language(cls, value: str | None) -> str | None:
        if value is None or not value.strip() or value.strip() == "auto":
            return None
        value = value.strip()
        if not _LANGUAGE_RE.match(value):
            raise ValueError("idioma deve ser um código como pt, en ou pt-BR")
        return value

    def summary(self) -> dict[str, Any]:
        return self.model_dump()


class UrlImportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: str = Field(min_length=1, max_length=2000)
    name: str | None = Field(default=None, max_length=200)
    language: str | None = Field(default=None, max_length=20)
    allow_duplicate: bool = False
    analysis: AnalysisParams = AnalysisParams()


class AnalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    analysis: AnalysisParams = AnalysisParams()
    force: bool = Field(
        default=False, description="Analisar de novo mesmo com o mesmo vídeo e os mesmos parâmetros."
    )
