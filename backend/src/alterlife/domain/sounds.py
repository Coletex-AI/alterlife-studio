"""Anotações de sons (riso, música, aplauso...): uma camada separada das falas.

Uma anotação nunca vira fala: não entra na transcrição e o SRT só a inclui quando a pessoa pede, e então só as
conferidas, como legenda à parte entre colchetes. A pessoa pode marcar à mão (já conferida). A análise pode
sugerir, sempre dizendo de onde veio a pista e o que não se sabe; a sugestão espera confirmação ou descarte.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .models import Microseconds

SoundKind = Literal["laugh", "music", "applause", "noise", "other", "unknown"]
SoundOrigin = Literal["human", "analysis"]
SoundStatus = Literal["suggested", "confirmed", "dismissed"]

SOUND_KIND_LABELS: dict[str, str] = {
    "laugh": "riso",
    "music": "música",
    "applause": "aplauso",
    "noise": "ruído",
    "other": "outro som",
    "unknown": "som não identificado",
}
SOUND_STATUS_LABELS: dict[str, str] = {
    "suggested": "sugestão a conferir",
    "confirmed": "conferida",
    "dismissed": "descartada",
}


def _clean_note(value: str | None) -> str | None:
    if value is None:
        return None
    return " ".join(value.split())


class SoundAnnotationView(BaseModel):
    id: str
    project_id: str
    source_media_id: str
    start_us: int
    end_us: int
    kind: SoundKind
    kind_label: str
    note: str
    origin: SoundOrigin
    status: SoundStatus
    status_label: str
    analysis_run_id: str | None = None
    method: str | None = None
    uncertainty: str | None = None
    revision: int
    created_at: str
    updated_at: str


class SoundAnnotationCreate(BaseModel):
    """Marcação manual: a pessoa ouviu e marcou, então já entra conferida."""

    model_config = ConfigDict(extra="forbid")

    start_us: Microseconds
    end_us: Microseconds
    kind: SoundKind = "laugh"
    note: str = Field(default="", max_length=500)

    @field_validator("kind")
    @classmethod
    def _kind(cls, value: str) -> str:
        if value == "unknown":
            raise ValueError("escolha o tipo do som; 'não identificado' é só para sugestões automáticas")
        return value

    @field_validator("note")
    @classmethod
    def _note(cls, value: str) -> str:
        return _clean_note(value) or ""

    @model_validator(mode="after")
    def _interval(self) -> SoundAnnotationCreate:
        if self.end_us <= self.start_us:
            raise ValueError("o som deve terminar depois de começar")
        return self


class SoundAnnotationPatch(BaseModel):
    """Campos editáveis. `status` confirma ou descarta (ou devolve uma sugestão para conferir)."""

    model_config = ConfigDict(extra="forbid")

    start_us: Microseconds | None = None
    end_us: Microseconds | None = None
    kind: SoundKind | None = None
    note: str | None = Field(default=None, max_length=500)
    status: SoundStatus | None = None

    @field_validator("note")
    @classmethod
    def _note(cls, value: str | None) -> str | None:
        return _clean_note(value)

    def changed_fields(self) -> dict[str, Any]:
        return {k: v for k, v in self.model_dump(exclude_unset=True).items() if v is not None}


class SoundAnnotationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    patch: SoundAnnotationPatch


class SoundSuggestionsResult(BaseModel):
    run_id: str
    created: int
    already_present: int
    annotations: list[SoundAnnotationView]
