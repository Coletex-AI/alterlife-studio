"""Notas de direção: instruções do usuário, por voz (transcrição local editável) ou digitadas.

A transcrição só preenche um rascunho. A nota só vale como instrução depois que a pessoa confere o texto e
confirma; mesmo confirmada, nada é gerado nem executado automaticamente.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

NoteOrigin = Literal["voice", "typed"]
NoteStatus = Literal["draft", "confirmed", "discarded"]
TranscriptionState = Literal["pending", "done", "unavailable", "failed", "cancelled", "interrupted"]

MAX_NOTE_CHARS = 4_000
NOTE_STATUS_LABELS: dict[str, str] = {
    "draft": "rascunho (ainda não é instrução)",
    "confirmed": "instrução confirmada",
    "discarded": "descartada",
}


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    lines = [" ".join(line.split()) for line in value.replace("\r\n", "\n").split("\n")]
    return "\n".join(lines).strip()


class TranscriptionInfo(BaseModel):
    state: TranscriptionState
    message: str | None = None
    method: dict[str, Any] = Field(
        default_factory=dict, description="Ferramenta, modelo, idioma e tempo gasto."
    )


class DirectionNoteView(BaseModel):
    id: str
    project_id: str
    block_id: str | None = None
    block_position: int | None = Field(default=None, description="Posição atual do bloco (1 = primeiro).")
    origin: NoteOrigin
    text: str
    status: NoteStatus
    status_label: str
    has_audio: bool
    audio_bytes: int | None = None
    job_id: str | None = None
    machine_text: str | None = Field(
        default=None, description="Texto exatamente como a transcrição devolveu."
    )
    edited_from_machine: bool = Field(description="O texto atual difere do que a transcrição devolveu.")
    transcription: TranscriptionInfo | None = None
    revision: int
    confirmed_by: str | None = None
    confirmed_at: str | None = None
    created_at: str
    updated_at: str


class DirectionNoteCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=MAX_NOTE_CHARS)
    block_id: str | None = None

    @field_validator("text")
    @classmethod
    def _text(cls, value: str) -> str:
        cleaned = _clean(value) or ""
        if not cleaned:
            raise ValueError("escreva a instrução")
        return cleaned


class DirectionNotePatch(BaseModel):
    """Edição do texto ou do bloco. Editar uma instrução confirmada a devolve para rascunho."""

    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    text: str | None = Field(default=None, max_length=MAX_NOTE_CHARS)
    block_id: str | None = Field(
        default=None, description="Bloco ao qual a nota se refere; vazio = projeto todo."
    )
    clear_block: bool = Field(
        default=False, description="Desvincula a nota do bloco (vale para o projeto todo)."
    )

    @field_validator("text")
    @classmethod
    def _text(cls, value: str | None) -> str | None:
        return _clean(value)


class DirectionNoteDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)


class VoiceNoteCreated(BaseModel):
    note: DirectionNoteView
    job_id: str
