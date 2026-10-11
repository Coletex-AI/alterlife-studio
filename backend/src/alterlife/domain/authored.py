"""Obra autoral (fase 1): roteiro autoral com revisões, autoria, decisão e fontes conferidas.

Plano: ``docs/planejamento/plano-autoral-nativo-2026-10-05.md``. O roteiro autoral aprovado é a fonte da verdade da
história (D-P3): cenas (ordem, duração, conteúdo), falas e os itens da Biblioteca de cada cena. Aprovar materializa
cenas, falas, vínculos e roteiros de produção em rascunho; a aprovação decide as cenas e as falas daquela revisão
(D-P2), não a Biblioteca, os roteiros de produção, a geração nem os resultados.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .speech_budget import SpeechBudget

MIN_SCENE_US = 1_000_000
MAX_SCENE_US = 20_000_000
MAX_TOTAL_US = 180_000_000
MAX_SCENES = 60
MAX_LINES_PER_SCENE = 40
MIN_LINE_US = 10_000
MAX_PROPS = 6
SCENE_KEY = re.compile(r"^c[0-9]{2,4}$")
LINE_KEY = re.compile(r"^f[0-9]{2,5}$")
STATUS_LABELS: dict[str, str] = {"proposed": "proposta", "approved": "aprovada", "rejected": "recusada"}
SCRIPT_SOURCE_METHOD = "roteiro"  # source_method das falas planejadas


def _clean(value: str | None) -> str:
    return " ".join((value or "").split()) if value is not None else ""


class ItemRef(BaseModel):
    """Um item da Biblioteca citado pela cena, com a aparência (variante) opcional."""

    model_config = ConfigDict(extra="forbid")

    entity_id: str = Field(min_length=1, max_length=80)
    variant_id: str | None = Field(default=None, max_length=80)


class ActingNote(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entity_id: str = Field(min_length=1, max_length=80)
    visible: str = Field(default="", max_length=600, description="O que se vê na atuação.")
    emotion: str = Field(default="", max_length=200, description="Emoção a transmitir pelo que se vê.")

    @field_validator("visible", "emotion")
    @classmethod
    def _text(cls, value: str) -> str:
        return _clean(value)


class PlannedLine(BaseModel):
    """Fala planejada. Tempos relativos ao início da cena. `key` null = fala nova (o estúdio dá a chave)."""

    model_config = ConfigDict(extra="forbid")

    key: str | None = Field(default=None, max_length=12)
    speaker_entity_id: str | None = Field(default=None, max_length=80)
    speaker_label: str | None = Field(
        default=None, max_length=80, description="Rótulo livre (voz, narrador…) quando não é um personagem."
    )
    text: str = Field(min_length=1, max_length=600)
    start_us: int = Field(ge=0)
    end_us: int = Field(gt=0)

    @field_validator("text")
    @classmethod
    def _text(cls, value: str) -> str:
        text = _clean(value)
        if not text:
            raise ValueError("a fala não pode ficar vazia")
        return text

    @field_validator("speaker_label")
    @classmethod
    def _label(cls, value: str | None) -> str | None:
        return _clean(value) or None

    @model_validator(mode="after")
    def _speaker(self) -> PlannedLine:
        if (self.speaker_entity_id is None) == (self.speaker_label is None):
            raise ValueError(
                "informe o locutor: um personagem do elenco (speaker_entity_id) ou um rótulo livre"
            )
        if self.end_us - self.start_us < MIN_LINE_US:
            raise ValueError("a fala precisa ter pelo menos 0,01 s")
        return self


class PlannedScene(BaseModel):
    """Cena planejada. `key` null = cena nova (o estúdio dá a chave, nunca reaproveitada)."""

    model_config = ConfigDict(extra="forbid")

    key: str | None = Field(default=None, max_length=12)
    title: str = Field(min_length=1, max_length=160)
    planned_duration_us: int = Field(ge=MIN_SCENE_US, le=MAX_SCENE_US)
    where: str = Field(default="", max_length=600)
    what: str = Field(default="", max_length=1500)
    starts: str = Field(default="", max_length=600)
    ends: str = Field(default="", max_length=600)
    acting: list[ActingNote] = Field(default_factory=list, max_length=12)
    objects: str = Field(default="", max_length=600)
    camera: str = Field(default="", max_length=600)
    cast: list[ItemRef] = Field(default_factory=list, max_length=12, description="Personagens da cena.")
    setting: ItemRef | None = Field(default=None, description="Cenário da cena (0 ou 1).")
    props: list[ItemRef] = Field(default_factory=list, max_length=MAX_PROPS, description="Objetos da cena.")
    derived_from: list[str] = Field(
        default_factory=list, max_length=4, description="Chaves da revisão anterior de onde a cena veio."
    )
    lines: list[PlannedLine] = Field(default_factory=list, max_length=MAX_LINES_PER_SCENE)

    @field_validator("title", "where", "what", "starts", "ends", "objects", "camera")
    @classmethod
    def _text(cls, value: str) -> str:
        return _clean(value)

    def content(self) -> dict:
        """O que conta como conteúdo da cena para a revisão do bloco (sem chave, origem nem falas)."""
        return self.model_dump(exclude={"key", "derived_from", "lines"})


class AuthoredStory(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=160)
    logline: str = Field(default="", max_length=600)
    synopsis: str = Field(default="", max_length=6000)
    cast: list[ItemRef] = Field(default_factory=list, max_length=20)

    @field_validator("title", "logline")
    @classmethod
    def _text(cls, value: str) -> str:
        return _clean(value)


SourceKind = Literal["identidade", "aparencia"]


class AuthoredSourceRef(BaseModel):
    """Uma fonte como quem escreveu a leu (envie as `current_sources` como vieram)."""

    model_config = ConfigDict(extra="forbid")

    kind: SourceKind
    ref_id: str = Field(min_length=1, max_length=200)
    revision: int = Field(ge=1)
    state: str | None = Field(
        default=None, max_length=40, description="Estado lido. Sem ele, a leitura não vale."
    )
    decision_id: str | None = Field(default=None, max_length=200)
    label: str | None = None
    state_label: str | None = None


class AuthoredSource(BaseModel):
    kind: SourceKind
    ref_id: str
    revision: int
    label: str
    state: str | None = None
    state_label: str | None = None
    decision_id: str | None = None


class AuthoredSourceChange(BaseModel):
    kind: Literal["revisao", "estado", "retirado", "nao_lido"]
    source_kind: SourceKind
    ref_id: str
    label: str
    recorded_revision: int | None
    current_revision: int | None
    message: str


class AuthoredScriptPropose(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=0, description="Revisão mais nova do roteiro (0 = ainda não existe).")
    story: AuthoredStory
    scenes: list[PlannedScene] = Field(min_length=1, max_length=MAX_SCENES)
    sources_read: list[AuthoredSourceRef] = Field(default_factory=list, max_length=400)
    note: str | None = Field(default=None, max_length=1000)


class AuthoredScriptDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    decision: Literal["approved", "rejected"]
    note: str | None = Field(default=None, max_length=1000)


class AuthoredScriptRevision(BaseModel):
    revision: int
    story: AuthoredStory
    scenes: list[PlannedScene]
    total_us: int
    sources: list[AuthoredSource]
    author: str
    author_kind: Literal["human", "agent"]
    note: str | None
    created_at: str
    status: Literal["proposed", "approved", "rejected"]
    status_label: str
    decided_by: str | None
    decided_kind: Literal["human", "agent"] | None
    decided_at: str | None
    decision_note: str | None
    materialized_at: str | None


OriginKind = Literal["video", "autoral", "vazio"]


class AuthoredScriptView(BaseModel):
    project_id: str
    project_revision: int = 1
    speech_rate: float = 2.5
    speech_budgets: list[SpeechBudget] = Field(default_factory=list)
    origin_kind: OriginKind
    current: AuthoredScriptRevision | None = Field(
        description="A revisão mais nova (proposta, aprovada ou recusada)."
    )
    approved: AuthoredScriptRevision | None = Field(
        description="A aprovada mais nova (a que está materializada)."
    )
    shown: AuthoredScriptRevision | None = Field(
        description="A mostrada: a mais nova, ou a aprovada anterior quando a mais nova foi recusada."
    )
    changes: list[AuthoredSourceChange] = Field(
        description="Fontes da mais nova que mudaram desde a proposta: só fontes alteradas (EA1)."
    )
    needs_review: bool
    shown_changes: list[AuthoredSourceChange] = Field(
        default_factory=list, description="Fontes alteradas da mostrada (EA1)."
    )
    shown_needs_review: bool = False
    current_sources: list[AuthoredSource] = Field(
        description="Cadastro e aparências de cada item ativo da Biblioteca, com versão, estado e decisão de agora. "
        "Ao propor, envie em sources_read as dos itens que a revisão cita."
    )
    revisions: list[AuthoredScriptRevision]
    approval_updates: list[AuthoredSourceChange] = Field(
        default_factory=list,
        description="EA1: fontes da revisão mais nova que só passaram a aprovadas (mesma revisão): aviso, não pede "
        "revisão.",
    )
    shown_approval_updates: list[AuthoredSourceChange] = Field(default_factory=list)
    approved_changes: list[AuthoredSourceChange] = Field(
        default_factory=list, description="Fontes alteradas da revisão APROVADA (a que a Esteira segue)."
    )
    approved_needs_review: bool = False
    approved_approval_updates: list[AuthoredSourceChange] = Field(default_factory=list)
