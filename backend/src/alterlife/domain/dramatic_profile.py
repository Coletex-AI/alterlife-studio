"""Ficha dramática do personagem (04/10/2026, D2): o que muda a escrita — função, o que quer, medo ou segredo,
contradição, voz, relações e, opcionalmente, como o visual comunica (cita a identidade aprovada, não a edita).

Registro próprio ao lado do item da Biblioteca, com revisões, autoria, decisão e as versões exatas das fontes. As
fontes são conferidas duas vezes: ao propor (as versões que quem escreveu leu precisam ser as atuais) e ao aprovar
(as gravadas na revisão precisam continuar atuais). Se uma fonte mudar depois, a ficha aparece como “precisa de
revisão”; nada é alterado sozinho. Pelo MCP o agente lê e propõe; a decisão é da interface e registra quem decidiu e
o tipo (pessoa ou agente, numa tarefa delegada)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ProfileStatus = Literal["proposed", "approved", "rejected"]
ProfileField = Literal[
    "role", "wants", "fear_secret", "contradiction", "voice", "relationships", "visual_note"
]
SourceKind = Literal["identidade", "aparencia", "roteiro", "papel", "sinopse"]

FIELD_LABELS: dict[str, str] = {
    "role": "Função na história",
    "wants": "O que quer",
    "fear_secret": "Medo ou segredo",
    "contradiction": "Contradição",
    "voice": "Voz e jeito de falar",
    "relationships": "Relações",
    "visual_note": "Como o visual comunica",
}

# Estado de uma fonte no momento da leitura (FD1/FD2 da revisão do Codex): aprovação do cadastro, da aparência e do
# roteiro; validade da sinopse aprovada usada; o papel da adaptação não tem aprovação própria.
STATE_LABELS: dict[str, str] = {
    "approved": "aprovado",
    "needs_review": "a revisar",
    "stale": "desatualizado",
    "draft": "rascunho",
    "rejected": "recusado",
    "registrado": "registrado",
    "synopsis_ok": "aprovada e em dia com os roteiros",
    "synopsis_needs_review": "aprovada, mas precisa de revisão (roteiros dela mudaram)",
}


class ProfileFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: str = Field(min_length=1, max_length=600, description="Função na história.")
    wants: str = Field(default="", max_length=1000, description="O que quer.")
    fear_secret: str = Field(default="", max_length=1000, description="Medo ou segredo.")
    contradiction: str = Field(default="", max_length=1000)
    voice: str = Field(default="", max_length=1000, description="Voz e jeito de falar.")
    relationships: str = Field(
        default="", max_length=1000, description="Quem precisa de quem, quem atrapalha quem."
    )
    visual_note: str = Field(
        default="",
        max_length=1000,
        description="Como o visual comunica. Cita a identidade e as aparências aprovadas; não as reescreve.",
    )


class ProfileFieldSource(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field: ProfileField
    positions: list[int] = Field(
        default_factory=list, max_length=60, description="Cenas que sustentam o campo."
    )
    note: str | None = Field(default=None, max_length=400)


class ProfileSourceRef(BaseModel):
    """Uma fonte como quem escreveu a leu: tipo, id, revisão, estado e a decisão que o produziu. Envie as
    current_sources como vieram (rótulos/posição são metadados conhecidos, não versões de fontes)."""

    model_config = ConfigDict(extra="forbid")

    kind: SourceKind
    ref_id: str = Field(min_length=1, max_length=200)
    revision: int = Field(ge=1)
    state: str | None = Field(
        default=None, max_length=40, description="Estado lido. Sem ele, a leitura não vale."
    )
    decision_id: str | None = Field(default=None, max_length=200)
    label: str | None = None
    position: int | None = None
    state_label: str | None = None


class ProfileSource(BaseModel):
    kind: SourceKind
    ref_id: str
    revision: int
    label: str
    position: int | None = None
    state: str | None = Field(
        default=None,
        description="Estado no momento da leitura (STATE_LABELS). None = não registrado (revisões anteriores à "
        "correção FD1/FD2).",
    )
    state_label: str | None = None
    decision_id: str | None = Field(default=None, description="A decisão que produziu o estado, se houver.")


class ProfileChange(BaseModel):
    kind: Literal["revisao", "estado", "retirado", "novo"]
    source_kind: SourceKind
    ref_id: str
    label: str
    recorded_revision: int | None
    current_revision: int | None
    message: str


class ProfilePropose(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=0, description="Revisão mais nova da ficha (0 = ainda não existe).")
    fields: ProfileFields
    sources_read: list[ProfileSourceRef] = Field(
        max_length=400,
        description="As versões das fontes que você leu (current_sources da leitura). Se alguma mudou depois, nada "
        "é gravado e as mudanças voltam no erro.",
    )
    field_sources: list[ProfileFieldSource] = Field(default_factory=list, max_length=40)
    note: str | None = Field(default=None, max_length=1000)


class ProfileDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    decision: Literal["approved", "rejected"]
    note: str | None = Field(default=None, max_length=1000)


class ProfileRevision(BaseModel):
    revision: int
    fields: ProfileFields
    field_sources: list[ProfileFieldSource]
    sources: list[ProfileSource]
    author: str
    author_kind: Literal["human", "agent"]
    note: str | None
    created_at: str
    status: ProfileStatus
    status_label: str
    decided_by: str | None
    decided_kind: Literal["human", "agent"] | None
    decided_at: str | None
    decision_note: str | None


class DramaticProfileView(BaseModel):
    project_id: str
    entity_id: str
    entity_name: str
    current: ProfileRevision | None = Field(
        description="A revisão mais nova (proposta, aprovada ou recusada)."
    )
    approved: ProfileRevision | None = Field(description="A aprovada mais nova, se houver.")
    shown: ProfileRevision | None = Field(
        description="A que a Biblioteca mostra: a mais nova; se ela foi recusada, a aprovada mais nova (se houver)."
    )
    changes: list[ProfileChange] = Field(description="Fontes que mudaram desde a revisão mais nova.")
    needs_review: bool
    shown_changes: list[ProfileChange] = Field(description="Fontes que mudaram desde a revisão MOSTRADA.")
    shown_needs_review: bool
    current_sources: list[ProfileSource] = Field(
        description="As fontes de agora, com as versões. Uma proposta nova envia estas em sources_read."
    )
    revisions: list[ProfileRevision] = Field(description="Da mais nova para a mais antiga.")


class CharacterProfilesView(BaseModel):
    project_id: str
    profiles: list[DramaticProfileView] = Field(description="Todos os personagens ativos, com ou sem ficha.")
