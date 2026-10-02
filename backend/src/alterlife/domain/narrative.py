"""Leitura narrativa do vídeo: contexto da história e leitura estruturada por bloco, com evidência e base.

Quem escreve é um agente (Claude, pelo MCP ou por arquivo); quem decide é o usuário, ou o agente numa delegação, com
o tipo de ator registrado. Cada afirmação diz a sua BASE:
- observado: visto nos frames (exige frame como evidência);
- dito: está nas falas (exige trecho da transcrição como evidência);
- inferido: interpretação a partir do que foi visto/dito;
- proposto: sugestão criativa (não é fato do vídeo).
Uma imagem não comprova movimento, parentesco nem locutor: isso fica inferido, com a confiança declarada.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Basis = Literal["observado", "dito", "inferido", "proposto"]
Confidence = Literal["alta", "media", "baixa"]
ProposalStatus = Literal["pending", "accepted", "partial", "discarded"]
NARRATIVE_FORMAT = "alterlife.narrative-reading/1"
MAX_TEXT = 2000


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Evidence(_Strict):
    frame_ids: list[str] = Field(default_factory=list, max_length=20)
    segment_ids: list[str] = Field(default_factory=list, max_length=40)


class Claim(_Strict):
    text: str = Field(min_length=1, max_length=MAX_TEXT)
    basis: Basis
    confidence: Confidence = "media"
    evidence: Evidence = Field(default_factory=Evidence)

    @field_validator("text")
    @classmethod
    def _clean(cls, value: str) -> str:
        return " ".join(value.split())


class CharacterInBlock(_Strict):
    name: str = Field(
        min_length=1, max_length=120, description="Nome dito no vídeo ou descritivo (ex.: “mulher de rosa”)."
    )
    appearance: Claim | None = Field(
        default=None, description="Como aparece neste bloco (roupa, forma, idade)."
    )
    emotion: Claim | None = Field(default=None, description="Emoção sugerida e intensidade, em palavras.")
    intention: Claim | None = Field(default=None, description="Objetivo/intenção neste bloco.")
    behavior: list[Claim] = Field(
        default_factory=list, max_length=12, description="Gesto, olhar, postura, expressão, voz."
    )
    change: Claim | None = Field(default=None, description="Mudança emocional do início ao fim do bloco.")


class DialogueLink(_Strict):
    segment_id: str
    speaker: str | None = Field(
        default=None, max_length=120, description="Quem fala; vazio = não identificado."
    )
    basis: Basis = "inferido"
    confidence: Confidence = "media"
    note: str | None = Field(default=None, max_length=500)


class BlockReading(_Strict):
    block_id: str
    title: str = Field(min_length=1, max_length=200, description="Título descritivo (não a primeira fala).")
    setting: Claim | None = None
    characters: list[CharacterInBlock] = Field(default_factory=list, max_length=12)
    objects: list[Claim] = Field(default_factory=list, max_length=12)
    action: Claim | None = None
    initial_state: Claim | None = None
    final_state: Claim | None = None
    dialogue: list[DialogueLink] = Field(default_factory=list, max_length=40)
    narrative_function: Claim | None = Field(default=None, description="Papel do bloco na história.")
    atmosphere: Claim | None = Field(
        default=None, description="Atmosfera da cena (não é a emoção de um personagem)."
    )
    audience_effect: Claim | None = Field(default=None, description="Efeito pretendido no público.")
    uncertainties: list[str] = Field(default_factory=list, max_length=12)


class StoryCharacter(_Strict):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(min_length=1, max_length=MAX_TEXT)
    basis: Basis = "inferido"


class StoryContext(_Strict):
    synopsis: str = Field(min_length=1, max_length=4000)
    premise: str | None = Field(default=None, max_length=MAX_TEXT)
    conflict: str | None = Field(default=None, max_length=MAX_TEXT)
    structure: str | None = Field(
        default=None,
        max_length=MAX_TEXT,
        description="Só se o vídeo tiver: não forçar atos, moral ou virada.",
    )
    characters: list[StoryCharacter] = Field(default_factory=list, max_length=30)
    main_events: list[Claim] = Field(default_factory=list, max_length=30)
    uncertainties: list[str] = Field(default_factory=list, max_length=20)


class NarrativeReadingDoc(_Strict):
    """O documento que o agente envia (MCP) ou que volta em arquivo JSON."""

    format: Literal["alterlife.narrative-reading/1"] = NARRATIVE_FORMAT
    project_id: str
    agent: str = Field(min_length=1, max_length=80)
    context: StoryContext | None = None
    blocks: list[BlockReading] = Field(default_factory=list, max_length=500)
    notes: str | None = Field(default=None, max_length=MAX_TEXT)


class NarrativeProposalView(BaseModel):
    id: str
    project_id: str
    agent: str
    via: Literal["mcp", "arquivo"]
    status: ProposalStatus
    created_at: str
    has_context: bool
    block_ids: list[str]
    accepted_block_ids: list[str] = Field(default_factory=list)
    context_accepted: bool = False
    resolved_by: str | None = None
    resolved_actor_kind: str | None = None
    resolved_at: str | None = None
    warnings: list[str] = Field(default_factory=list)
    document: NarrativeReadingDoc


class BlockReadingEntry(BaseModel):
    block_id: str
    position: int
    current_title: str
    start_us: int
    end_us: int
    reading: BlockReading | None = Field(default=None, description="Leitura aceita (a mais recente).")
    proposal_id: str | None = None
    agent: str | None = None
    accepted_by: str | None = None
    accepted_actor_kind: str | None = None
    pending_proposals: int = 0


class NarrativeView(BaseModel):
    project_id: str
    context: StoryContext | None = None
    context_proposal_id: str | None = None
    context_agent: str | None = None
    context_accepted_by: str | None = None
    blocks: list[BlockReadingEntry]
    coverage: dict[str, int] = Field(description="blocos, com_leitura, pendentes, sem_leitura")
    proposals: list[NarrativeProposalView]


class NarrativeAccept(_Strict):
    block_ids: list[str] | None = Field(
        default=None, description="Só estes blocos; vazio = todos os da proposta."
    )
    include_context: bool = True
    note: str | None = Field(default=None, max_length=1000)


class NarrativeImportResult(BaseModel):
    proposal: NarrativeProposalView
    created: bool = Field(description="Falso quando o mesmo documento já tinha sido recebido.")
