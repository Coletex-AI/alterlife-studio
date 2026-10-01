"""Contratos da biblioteca (etapa 2): personagens, cenários e objetos, variantes e referências da adaptação.

- A identidade (o que não pode mudar) e o estilo (como deve parecer na adaptação) de cada item são
  versionados; uma variante descreve o que muda em relação à identidade (figurino, forma, idade...).
- Referências são imagens carregadas pelo usuário para a adaptação. Frames observados do vídeo original
  continuam no storyboard: são observação, não material da adaptação.
- Vínculos dizem quem e o que aparece em cada bloco; não mudam a revisão do bloco do storyboard.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .models import Availability, ReviewInfo, ReviewState, _clean_text, _omissible, _reject_null

MAX_SPEC_CHARS = 10_000
MAX_NAME_CHARS = 120
MAX_CAPTION_CHARS = 500


class EntityKind(StrEnum):
    CHARACTER = "character"
    SETTING = "setting"
    PROP = "prop"


KIND_LABELS = {
    EntityKind.CHARACTER: "Personagem",
    EntityKind.SETTING: "Cenário",
    EntityKind.PROP: "Objeto",
}


class LibraryOrigin(StrEnum):
    USER = "user"
    PILOT_SUGGESTION = "pilot_suggestion"


def _required_name(value: str | None) -> str | None:
    value = _clean_text(value)
    if value is not None and not value:
        raise ValueError("o nome não pode ficar vazio")
    return value


# ---------------------------------------------------------------- entradas


class EntityCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: EntityKind
    name: str = Field(min_length=1, max_length=MAX_NAME_CHARS)
    identity_spec: str = Field(
        default="",
        max_length=MAX_SPEC_CHARS,
        description="Identidade: o que define o item e não pode mudar entre os blocos (forma, cores, traços).",
    )
    style_spec: str = Field(
        default="", max_length=MAX_SPEC_CHARS, description="Estilo: como deve parecer na adaptação."
    )
    notes: str = Field(
        default="", max_length=MAX_SPEC_CHARS, description="Notas e incertezas (não entram no prompt)."
    )

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        return _required_name(value) or ""

    @field_validator("identity_spec", "style_spec", "notes")
    @classmethod
    def _text(cls, value: str) -> str:
        return _clean_text(value) or ""


class EntityPatch(BaseModel):
    """Campos editáveis de um item. Omitido = não muda; null é recusado."""

    model_config = ConfigDict(extra="forbid")

    kind: EntityKind | None = _omissible()
    name: str | None = _omissible(max_length=MAX_NAME_CHARS)
    identity_spec: str | None = _omissible(max_length=MAX_SPEC_CHARS)
    style_spec: str | None = _omissible(max_length=MAX_SPEC_CHARS)
    notes: str | None = _omissible(max_length=MAX_SPEC_CHARS)

    @field_validator("kind", "name", "identity_spec", "style_spec", "notes", mode="before")
    @classmethod
    def _not_null(cls, value: Any) -> Any:
        return _reject_null(value)

    @field_validator("name")
    @classmethod
    def _name(cls, value: str | None) -> str | None:
        return _required_name(value)

    @field_validator("identity_spec", "style_spec", "notes")
    @classmethod
    def _text(cls, value: str | None) -> str | None:
        return _clean_text(value)

    def changed_fields(self) -> dict[str, Any]:
        return self.model_dump(exclude_unset=True)


class VariantCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=MAX_NAME_CHARS)
    variant_spec: str = Field(
        default="", max_length=MAX_SPEC_CHARS, description="O que muda em relação à identidade do item."
    )
    notes: str = Field(default="", max_length=MAX_SPEC_CHARS)

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        return _required_name(value) or ""

    @field_validator("variant_spec", "notes")
    @classmethod
    def _text(cls, value: str) -> str:
        return _clean_text(value) or ""


class VariantPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = _omissible(max_length=MAX_NAME_CHARS)
    variant_spec: str | None = _omissible(max_length=MAX_SPEC_CHARS)
    notes: str | None = _omissible(max_length=MAX_SPEC_CHARS)

    @field_validator("name", "variant_spec", "notes", mode="before")
    @classmethod
    def _not_null(cls, value: Any) -> Any:
        return _reject_null(value)

    @field_validator("name")
    @classmethod
    def _name(cls, value: str | None) -> str | None:
        return _required_name(value)

    @field_validator("variant_spec", "notes")
    @classmethod
    def _text(cls, value: str | None) -> str | None:
        return _clean_text(value)

    def changed_fields(self) -> dict[str, Any]:
        return self.model_dump(exclude_unset=True)


class ReferenceAttach(BaseModel):
    model_config = ConfigDict(extra="forbid")

    asset_id: str = Field(description="Imagem carregada (POST .../library/uploads).")
    variant_id: str | None = Field(
        default=None, description="Variante a que a imagem se aplica; omitido = ao item todo."
    )
    caption: str = Field(default="", max_length=MAX_CAPTION_CHARS)

    @field_validator("caption")
    @classmethod
    def _text(cls, value: str) -> str:
        return _clean_text(value) or ""


class ReferencePatch(BaseModel):
    """Trocar a imagem, a legenda ou a variante. Aqui `variant_id: null` tem sentido: vale para o item todo."""

    model_config = ConfigDict(extra="forbid")

    asset_id: str | None = _omissible()
    caption: str | None = _omissible(max_length=MAX_CAPTION_CHARS)
    variant_id: str | None = Field(default=None, description="null: a imagem vale para o item todo.")

    @field_validator("asset_id", "caption", mode="before")
    @classmethod
    def _not_null(cls, value: Any) -> Any:
        return _reject_null(value)

    @field_validator("caption")
    @classmethod
    def _text(cls, value: str | None) -> str | None:
        return _clean_text(value)

    def changed_fields(self) -> dict[str, Any]:
        return self.model_dump(exclude_unset=True)


class CastLink(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entity_id: str
    variant_id: str | None = None


class BlockCastUpdate(BaseModel):
    """Elenco completo do bloco (substitui o anterior)."""

    model_config = ConfigDict(extra="forbid")

    links: list[CastLink] = Field(max_length=60)

    @model_validator(mode="after")
    def _unique(self) -> BlockCastUpdate:
        ids = [link.entity_id for link in self.links]
        if len(ids) != len(set(ids)):
            raise ValueError("o mesmo item aparece duas vezes no elenco")
        return self


class EntityBlockLink(BaseModel):
    model_config = ConfigDict(extra="forbid")

    block_id: str
    variant_id: str | None = None


class EntityBlocksUpdate(BaseModel):
    """Blocos em que o item aparece (substitui os anteriores deste item)."""

    model_config = ConfigDict(extra="forbid")

    blocks: list[EntityBlockLink] = Field(max_length=2000)

    @model_validator(mode="after")
    def _unique(self) -> EntityBlocksUpdate:
        ids = [link.block_id for link in self.blocks]
        if len(ids) != len(set(ids)):
            raise ValueError("o mesmo bloco aparece duas vezes")
        return self


# ---------------------------------------------------------------- saídas


class ImageAsset(BaseModel):
    """Imagem carregada pelo usuário para a adaptação (nunca um frame do vídeo original)."""

    id: str
    kind: Literal["reference_image"] = "reference_image"
    file_name: str
    original_name: str | None = None
    mime_type: str
    sha256: str
    size_bytes: int
    width: int | None = None
    height: int | None = None
    availability: Availability
    created_at: str


class UploadResult(BaseModel):
    asset: ImageAsset
    created: bool = Field(description="Falso quando a mesma imagem (mesmo SHA-256) já estava no projeto.")


class ReferenceView(BaseModel):
    id: str
    entity_id: str
    variant_id: str | None = None
    caption: str
    asset: ImageAsset
    revision: int
    review: ReviewInfo
    created_at: str
    updated_at: str


class VariantView(BaseModel):
    id: str
    entity_id: str
    name: str
    variant_spec: str
    notes: str
    origin: LibraryOrigin
    revision: int
    review: ReviewInfo
    created_at: str
    updated_at: str


class EntityBlock(BaseModel):
    block_id: str
    position: int
    title: str
    variant_id: str | None = None


class EntityView(BaseModel):
    id: str
    project_id: str
    kind: EntityKind
    name: str
    identity_spec: str
    style_spec: str
    notes: str
    origin: LibraryOrigin
    suggestion_key: str | None = None
    revision: int
    review: ReviewInfo
    variants: list[VariantView]
    references: list[ReferenceView] = Field(
        description="Imagens da adaptação; `variant_id` indica a variante."
    )
    blocks: list[EntityBlock] = Field(description="Blocos em que o item aparece (vínculos do elenco).")
    created_at: str
    updated_at: str


class LibraryView(BaseModel):
    project_id: str
    entities: list[EntityView]
    counts: dict[ReviewState, int] = Field(description="Itens por estado de revisão.")
    suggestions_available: bool = Field(
        description="Há sugestões do piloto ainda não acrescentadas (só em projeto importado do piloto)."
    )


class ReferenceBrief(BaseModel):
    id: str
    asset_id: str
    revision: int
    state: ReviewState
    caption: str
    variant_id: str | None = None


class CastMember(BaseModel):
    """Um item do elenco de um bloco, com as versões e estados atuais."""

    entity_id: str
    kind: EntityKind
    name: str
    entity_revision: int
    entity_state: ReviewState
    variant_id: str | None = None
    variant_name: str | None = None
    variant_revision: int | None = None
    variant_state: ReviewState | None = None
    references: list[ReferenceBrief] = Field(
        description="Imagens usadas: as do item todo e as da variante escolhida (rejeitadas ficam de fora)."
    )


class BlockCast(BaseModel):
    block_id: str
    members: list[CastMember]


# ---------------------------------------------------------------- sugestões do piloto


class SuggestionVariantView(BaseModel):
    key: str
    name: str
    variant_spec: str


class SuggestionView(BaseModel):
    key: str
    kind: EntityKind
    name: str
    identity_spec: str
    style_spec: str
    notes: str
    variants: list[SuggestionVariantView]
    block_labels: list[str] = Field(description="Rótulos originais dos blocos (01–12) em que o item aparece.")
    already_added: bool


class PilotExampleFrame(BaseModel):
    """Frame observado do vídeo de referência usado para explicar um conceito; não é imagem da adaptação."""

    label: str
    time_us: int
    file_name: str
    asset_id: str | None = Field(
        default=None,
        description="Frame observado do projeto (GET /api/assets/{id}/content); null se não existe.",
    )
    availability: Availability


class PilotExampleView(BaseModel):
    """Exemplo de aparências do mesmo personagem na história original (só no projeto do piloto)."""

    entity_key: str = Field(description="Sugestão a que o exemplo se refere (ex.: 6-verde).")
    frames: list[PilotExampleFrame]


class PilotSuggestionsView(BaseModel):
    available: bool = Field(description="Há sugestões ainda não acrescentadas neste projeto.")
    reason: str | None = Field(default=None, description="Por que não há sugestões (ex.: não é o piloto).")
    items: list[SuggestionView]
    example: PilotExampleView | None = Field(
        default=None,
        description="Frames da referência que ilustram duas aparências (só no projeto do piloto).",
    )


class SuggestionsApply(BaseModel):
    model_config = ConfigDict(extra="forbid")

    keys: list[str] = Field(min_length=1, max_length=20, description="Sugestões escolhidas pelo usuário.")
    link_blocks: bool = Field(default=True, description="Também vincular aos blocos sugeridos.")

    @field_validator("keys")
    @classmethod
    def _unique(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise ValueError("sugestão repetida")
        return value


class SuggestionsApplied(BaseModel):
    created: list[EntityView]
    skipped: list[str] = Field(description="Chaves já acrescentadas antes (não duplicadas).")
    links_created: int
    missing_block_labels: list[str] = Field(
        description="Rótulos de bloco sugeridos que não existem mais (ex.: blocos unidos)."
    )
