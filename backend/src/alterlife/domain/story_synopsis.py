"""Sinopse da história que está sendo produzida (04/10/2026): texto próprio do projeto, com autoria, revisões, decisão
e as versões exatas dos roteiros de produção em que se baseou. Se algum desses roteiros mudar depois (outra revisão,
roteiro retirado ou cena nova), a sinopse aparece como “precisa de revisão”; nada é alterado sozinho."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SynopsisStatus = Literal["proposed", "approved", "rejected"]
STATUS_LABELS: dict[str, str] = {"proposed": "proposta", "approved": "aprovada", "rejected": "recusada"}


class SynopsisExcerpt(BaseModel):
    model_config = ConfigDict(extra="forbid")

    excerpt: str = Field(min_length=1, max_length=400)
    positions: list[int] = Field(
        default_factory=list, max_length=60, description="Cenas que sustentam o trecho."
    )


class SynopsisSource(BaseModel):
    block_id: str
    position: int
    prompt_id: str
    prompt_revision: int
    review_state: str
    text_sha256: str


class SynopsisPropose(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=0, description="Revisão atual da sinopse (0 = ainda não existe).")
    logline: str = Field(min_length=1, max_length=600)
    synopsis: str = Field(min_length=1, max_length=6000)
    source_map: list[SynopsisExcerpt] = Field(default_factory=list, max_length=60)
    note: str | None = Field(default=None, max_length=1000)


class SynopsisDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    decision: Literal["approved", "rejected"]
    note: str | None = Field(default=None, max_length=1000)


class SynopsisRevision(BaseModel):
    revision: int
    logline: str
    synopsis: str
    source_map: list[SynopsisExcerpt]
    sources: list[SynopsisSource]
    author: str
    author_kind: Literal["human", "agent"]
    note: str | None
    created_at: str
    status: SynopsisStatus
    status_label: str
    decided_by: str | None
    decided_kind: Literal["human", "agent"] | None
    decided_at: str | None
    decision_note: str | None


class SourceChange(BaseModel):
    kind: Literal["revisao", "retirado", "novo"]
    block_id: str
    position: int | None
    prompt_id: str | None
    recorded_revision: int | None
    current_revision: int | None
    message: str


class StorySynopsisView(BaseModel):
    project_id: str
    current: SynopsisRevision | None = Field(
        description="A revisão mais nova (proposta, aprovada ou recusada)."
    )
    approved: SynopsisRevision | None = Field(description="A revisão aprovada mais nova, se houver.")
    changes: list[SourceChange] = Field(
        description="Roteiros que mudaram desde a revisão mais nova (vazio = a sinopse está em dia com os roteiros)."
    )
    needs_review: bool
    shown: SynopsisRevision | None = Field(
        default=None,
        description="O texto que a abertura mostra: a revisão mais nova; se ela foi recusada, a aprovada mais nova "
        "(se houver). Pode ser uma revisão diferente de `current` (revisão S1 do Codex, 04/10/2026).",
    )
    shown_changes: list[SourceChange] = Field(
        default_factory=list,
        description="Roteiros que mudaram desde a revisão MOSTRADA (conferidos pelas fontes dela, não da mais nova).",
    )
    shown_needs_review: bool = False
    revisions: list[SynopsisRevision] = Field(
        description="Todas as revisões, da mais nova para a mais antiga."
    )
