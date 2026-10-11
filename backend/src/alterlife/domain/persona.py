"""Formato aberto alterlife.persona/1; somente cadastro e arquivos portáteis, sem contas."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .influencer import InfluencerFields, InfluencerLook
from .library import EntityCreate, VariantCreate
from .models import ReviewState


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class File(Strict):
    path: str = Field(min_length=1, max_length=180)
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    bytes: int = Field(gt=0, le=25 * 1024 * 1024)
    # A ausência de conferência anterior nunca herda aprovação.
    verified: bool = False


class Reference(Strict):
    key: str = Field(min_length=1, max_length=64)
    variant_key: str | None = None
    caption: str = Field(default="", max_length=1200)
    state: ReviewState
    file: File


class Variant(Strict):
    key: str = Field(min_length=1, max_length=64)
    data: VariantCreate
    origin: str = Field(max_length=80)
    state: ReviewState
    unchanged: bool = False


class Entity(Strict):
    key: str = Field(min_length=1, max_length=64)
    data: EntityCreate
    origin: str = Field(max_length=80)
    state: ReviewState
    unchanged: bool = False
    variants: list[Variant] = Field(default_factory=list, max_length=100)
    references: list[Reference] = Field(default_factory=list, max_length=200)


class Influencer(Strict):
    fields: InfluencerFields
    look: InfluencerLook
    state: Literal["draft", "approved", "rejected"]
    unchanged: bool = False
    sources_current: bool = False


class Audio(Strict):
    file: File
    origin: str = Field(default="", max_length=600)
    state: Literal["draft", "approved"] = "draft"


class Persona(Strict):
    schema_version: Literal["alterlife.persona/1"]
    name: str = Field(min_length=1, max_length=120)
    origin: str = Field(max_length=300)
    character: Entity
    objects: list[Entity] = Field(default_factory=list, max_length=100)
    influencer: Influencer | None = None
    audio: Audio | None = None


class PersonaImportResult(Strict):
    project_id: str
    entity_id: str
    object_ids: list[str]
    package_sha256: str
    created: bool
    message: str
