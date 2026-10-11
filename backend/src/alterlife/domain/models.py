"""Contratos de domínio da etapa 1 (projeto, mídia, frames, falas, blocos, aprovações).

Os da biblioteca e dos prompts (etapa 2) estão em library.py e prompts.py.

Tempos são inteiros em microssegundos. Estes modelos não dependem da API nem do banco.
"""

from __future__ import annotations

import re
from enum import StrEnum
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

# Limite de sanidade para qualquer instante: 24 h.
MAX_TIME_US = 24 * 3600 * 1_000_000
# Menor bloco aceito ao editar, dividir ou importar.
MIN_BLOCK_US = 100_000
# Menor fala aceita.
MIN_SEGMENT_US = 10_000

Microseconds = Annotated[int, Field(ge=0, le=MAX_TIME_US)]

_ASPECT_RE = re.compile(r"^[1-9][0-9]{0,3}:[1-9][0-9]{0,3}$")
_LANGUAGE_RE = re.compile(r"^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$")


class ReviewState(StrEnum):
    DRAFT = "draft"  # editado pelo revisor, ainda sem decisão
    NEEDS_REVIEW = "needs_review"  # conteúdo automático/importado nunca revisado
    APPROVED = "approved"  # decisão humana sobre a revisão atual
    REJECTED = "rejected"  # decisão humana sobre a revisão atual
    STALE = "stale"  # havia aprovação, mas o conteúdo mudou depois


class Decision(StrEnum):
    APPROVED = "approved"
    REJECTED = "rejected"
    REVOKED = "revoked"  # retira uma aprovação da revisão atual


class SubjectType(StrEnum):
    STORYBOARD_BLOCK = "storyboard_block"
    TRANSCRIPT_SEGMENT = "transcript_segment"
    STORYBOARD = "storyboard"  # revisão inteira do storyboard de um projeto
    TRANSCRIPT = "transcript"  # revisão inteira da transcrição de um projeto
    LIBRARY_ENTITY = "library_entity"  # personagem, cenário ou objeto da biblioteca (etapa 2)
    LIBRARY_VARIANT = "library_variant"  # variante de um item da biblioteca
    LIBRARY_REFERENCE = "library_reference"  # imagem de referência da adaptação
    PROMPT = "prompt"  # prompt estruturado de um bloco


class BoundaryKind(StrEnum):
    APPROXIMATE_EDITORIAL_GROUP = "approximate_editorial_group"
    HUMAN_ADJUSTED = "human_adjusted"
    PLANNED = "planned"  # cena da obra autoral (tempos = soma das durações planejadas)


class Availability(StrEnum):
    AVAILABLE = "available"
    MISSING = "missing"


class Diagnostic(BaseModel):
    level: Literal["info", "warning", "error"]
    code: str
    message: str
    path: str | None = None


def _clean_text(value: str | None) -> str | None:
    if value is None:
        return None
    return value.replace("\r\n", "\n").replace("\r", "\n").strip()


# Campos de patch: omitido = não muda; presente = valor obrigatório. null explícito é recusado na
# validação (422), antes de chegar ao serviço; para limpar um texto, envie "".


def _schema_without_null(schema: dict[str, Any]) -> None:
    """OpenAPI: o campo pode ser omitido, mas não aceita null."""
    variants = schema.pop("anyOf", None)
    if variants is not None:
        kept = [variant for variant in variants if variant.get("type") != "null"]
        if len(kept) == 1:
            schema.update(kept[0])
        else:
            schema["anyOf"] = kept
    schema.pop("default", None)


def _omissible(**constraints: Any) -> Any:
    return Field(default=None, json_schema_extra=_schema_without_null, **constraints)


def _reject_null(value: Any) -> Any:
    if value is None:
        raise ValueError("null não é aceito; omita o campo para mantê-lo como está")
    return value


# ---------------------------------------------------------------- entradas


def _validate_name(value: str) -> str:
    value = _clean_text(value) or ""
    if not value:
        raise ValueError("o nome não pode ficar vazio")
    return value


def _validate_language(value: str) -> str:
    value = value.strip()
    if not _LANGUAGE_RE.match(value):
        raise ValueError("idioma deve ser um código como en, pt-BR ou es")
    return value


def _validate_aspect(value: str) -> str:
    value = value.strip()
    if not _ASPECT_RE.match(value):
        raise ValueError("proporção deve ter o formato largura:altura, ex.: 9:16")
    return value


class ProjectCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    language: str = Field(default="pt-BR", max_length=35, description="Código BCP 47, ex.: en, pt-BR.")
    aspect_ratio: str = Field(default="9:16", description="Proporção largura:altura, ex.: 9:16.")
    speech_rate: float = Field(default=2.5, gt=0, le=10, multiple_of=0.01, allow_inf_nan=False)

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        return _validate_name(value)

    @field_validator("language")
    @classmethod
    def _language(cls, value: str) -> str:
        return _validate_language(value)

    @field_validator("aspect_ratio")
    @classmethod
    def _aspect(cls, value: str) -> str:
        return _validate_aspect(value)


class ProjectPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=120)
    language: str | None = Field(default=None, max_length=35)
    aspect_ratio: str | None = None
    speech_rate: float | None = Field(default=None, gt=0, le=10, multiple_of=0.01, allow_inf_nan=False)

    @field_validator("name")
    @classmethod
    def _name(cls, value: str | None) -> str | None:
        return None if value is None else _validate_name(value)

    @field_validator("language")
    @classmethod
    def _language(cls, value: str | None) -> str | None:
        return None if value is None else _validate_language(value)

    @field_validator("aspect_ratio")
    @classmethod
    def _aspect(cls, value: str | None) -> str | None:
        return None if value is None else _validate_aspect(value)


class BlockPatch(BaseModel):
    """Campos editáveis de um bloco. Campos omitidos não mudam; nenhum aceita null."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = _omissible(max_length=200)
    source_start_us: Microseconds | None = _omissible()
    source_end_us: Microseconds | None = _omissible()
    observed_visual: str | None = _omissible(max_length=20_000)
    narrative_inference: str | None = _omissible(max_length=20_000)
    uncertainty_notes: str | None = _omissible(max_length=20_000)
    frame_asset_ids: list[str] | None = _omissible(max_length=100)

    @field_validator(
        "title",
        "source_start_us",
        "source_end_us",
        "observed_visual",
        "narrative_inference",
        "uncertainty_notes",
        "frame_asset_ids",
        mode="before",
    )
    @classmethod
    def _not_null(cls, value: Any) -> Any:
        return _reject_null(value)

    @field_validator("title", "observed_visual", "narrative_inference", "uncertainty_notes")
    @classmethod
    def _text(cls, value: str | None) -> str | None:
        return _clean_text(value)

    @field_validator("title")
    @classmethod
    def _title(cls, value: str | None) -> str | None:
        if value is not None and not value:
            raise ValueError("o título não pode ficar vazio")
        return value

    @field_validator("frame_asset_ids")
    @classmethod
    def _frames(cls, value: list[str] | None) -> list[str] | None:
        if value is not None and len(set(value)) != len(value):
            raise ValueError("frame repetido na lista")
        return value

    def changed_fields(self) -> dict[str, Any]:
        return self.model_dump(exclude_unset=True)


class SegmentPatch(BaseModel):
    """Campos editáveis de uma fala. Campos omitidos não mudam; só `speaker_label` aceita null (limpa)."""

    model_config = ConfigDict(extra="forbid")

    start_us: Microseconds | None = _omissible()
    end_us: Microseconds | None = _omissible()
    text: str | None = _omissible(max_length=5_000)
    speaker_label: str | None = Field(default=None, max_length=80, description="null ou vazio limpa.")

    @field_validator("start_us", "end_us", "text", mode="before")
    @classmethod
    def _not_null(cls, value: Any) -> Any:
        return _reject_null(value)

    @field_validator("text")
    @classmethod
    def _text(cls, value: str | None) -> str | None:
        value = _clean_text(value)
        if value is not None and not value:
            raise ValueError("o texto da fala não pode ficar vazio")
        return value

    @field_validator("speaker_label")
    @classmethod
    def _speaker(cls, value: str | None) -> str | None:
        return _clean_text(value)

    def changed_fields(self) -> dict[str, Any]:
        data = self.model_dump(exclude_unset=True)
        if data.get("speaker_label") == "":
            data["speaker_label"] = None
        return data


# ---------------------------------------------------------------- saídas


class DecisionInfo(BaseModel):
    id: str
    decision: Decision
    subject_revision: int
    actor_kind: Literal["human", "agent", "not_recorded"] = Field(
        default="not_recorded",
        description="Quem decidiu: pessoa ou agente. Decisões sem esse registro (antigas) ficam “not_recorded”.",
    )
    actor_name: str
    note: str | None = None
    created_at: str


class ReviewInfo(BaseModel):
    state: ReviewState
    last_decision: DecisionInfo | None = None
    approved_revision: int | None = Field(
        default=None, description="Última revisão aprovada, mesmo que já desatualizada."
    )


class AggregateReview(BaseModel):
    subject_type: SubjectType
    subject_id: str
    revision: int
    state: ReviewState
    total: int
    counts: dict[ReviewState, int]
    can_approve: bool = Field(
        description="Verdadeiro quando todos os itens estão aprovados e o conjunto não tem problemas."
    )
    problems: list[str] = Field(
        default_factory=list,
        description="Por que o conjunto em si não pode ser aprovado (ex.: trecho do vídeo fora dos blocos).",
    )
    last_decision: DecisionInfo | None = None


class ProjectSummary(BaseModel):
    id: str
    name: str
    language: str
    aspect_ratio: str
    revision: int
    speech_rate: float = 2.5
    storyboard_revision: int
    transcript_revision: int
    created_at: str
    updated_at: str
    block_count: int = 0
    segment_count: int = 0
    derived_from_project_id: str | None = Field(default=None, description="Projeto de origem (adaptação derivada).")
    derived_from_name: str | None = None
    frame_count: int = 0
    blocks_approved: int = 0
    segments_approved: int = 0
    duration_us: int | None = None
    has_media: bool = False
    storyboard_counts: dict[ReviewState, int] = Field(default_factory=dict, description="Blocos por estado.")
    transcript_counts: dict[ReviewState, int] = Field(default_factory=dict, description="Falas por estado.")
    storyboard_state: ReviewState | None = Field(default=None, description="Estado do storyboard inteiro.")
    transcript_state: ReviewState | None = Field(default=None, description="Estado da transcrição inteira.")
    cover_frame_id: str | None = Field(
        default=None, description="Frame candidato do primeiro bloco, para a capa do projeto (se disponível)."
    )
    origin_kind: Literal["video", "autoral", "vazio"] = Field(
        default="video",
        description="video: há mídia de origem; autoral: obra autoral com roteiro aprovado; vazio: nenhuma das duas.",
    )


class MediaInfo(BaseModel):
    id: str
    role: Literal["original", "compat_copy"]
    derived_from_id: str | None = None
    source_url: str | None = None
    storage: Literal["project", "linked"]
    file_name: str
    sha256: str | None = None
    declared_sha256: str | None = None
    size_bytes: int | None = None
    duration_us: int
    measured_duration_us: int | None = None
    width: int | None = None
    height: int | None = None
    fps: str | None = None
    container: str | None = None
    mime_type: str
    video_codec: str | None = None
    audio_codec: str | None = None
    codecs: str | None = Field(default=None, description="Codecs no formato RFC 6381, para canPlayType.")
    availability: Availability
    provenance: dict[str, Any]
    created_at: str


class FrameInfo(BaseModel):
    id: str
    time_us: int
    file_name: str
    sha256: str | None = None
    size_bytes: int | None = None
    width: int | None = None
    height: int | None = None
    availability: Availability
    provenance: dict[str, Any]


class BlockView(BaseModel):
    id: str
    position: int = Field(description="Ordem atual (1 = primeiro bloco).")
    original_label: str | None = Field(default=None, description="Identificador no pacote importado.")
    revision: int
    title: str
    source_start_us: int
    source_end_us: int
    observed_visual: str
    narrative_inference: str
    uncertainty_notes: str
    boundary_kind: BoundaryKind
    frame_asset_ids: list[str]
    transcript_segment_ids: list[str] = Field(
        description="Falas que se sobrepõem ao intervalo (referência por ID, sem duplicar a fala)."
    )
    review: ReviewInfo
    updated_at: str
    scene_key: str | None = Field(default=None, description="Chave estável da cena no roteiro autoral (obra autoral).")


class SegmentView(BaseModel):
    id: str
    position: int
    source_index: int | None = Field(default=None, description="Posição na transcrição importada (1…N).")
    revision: int
    start_us: int
    end_us: int
    text: str
    speaker_label: str | None = None
    source_method: str
    review: ReviewInfo
    block_ids: list[str] = Field(description="Blocos cujo intervalo a fala atravessa ou ocupa.")
    crosses_boundary: bool
    updated_at: str
    line_key: str | None = Field(default=None, description="Chave estável da fala no roteiro autoral (obra autoral).")


class ImportInfo(BaseModel):
    id: str
    package_kind: str
    package_root: str
    mode: Literal["copy", "link"]
    source_url: str | None = None
    method: str | None = None
    flags: dict[str, Any]
    notes: list[str]
    diagnostics: list[Diagnostic]
    created_at: str


class Workspace(BaseModel):
    """Tudo o que a tela de revisão precisa para um projeto."""

    project: ProjectSummary
    media: list[MediaInfo]
    frames: list[FrameInfo]
    blocks: list[BlockView]
    segments: list[SegmentView]
    storyboard_review: AggregateReview
    transcript_review: AggregateReview
    imports: list[ImportInfo]


class RevisionEntry(BaseModel):
    revision: int
    change_kind: str
    changed_fields: list[str]
    snapshot: dict[str, Any]
    actor: str
    note: str | None = None
    created_at: str


class HistoryEntry(BaseModel):
    id: int
    event_kind: str
    subject_type: str | None = None
    subject_id: str | None = None
    subject_revision: int | None = None
    summary: str
    details: dict[str, Any]
    actor: str
    created_at: str
