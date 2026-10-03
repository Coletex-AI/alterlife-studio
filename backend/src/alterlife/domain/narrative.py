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


class NamedClaim(Claim):
    """Afirmação sobre algo que pode virar item da Biblioteca (objeto): com nome curto, se houver."""

    name: str | None = Field(
        default=None, max_length=120, description="Nome curto do objeto (ex.: “vassoura”)."
    )


class CharacterInBlock(_Strict):
    name: str = Field(
        min_length=1, max_length=120, description="Nome dito no vídeo ou descritivo (ex.: “mulher de rosa”)."
    )
    appearance_label: str | None = Field(
        default=None,
        max_length=80,
        description="Nome curto da aparência neste bloco (ex.: “bebê”, “moça”). Mesmo rótulo = mesma aparência.",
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
    setting_name: str | None = Field(
        default=None, max_length=120, description="Nome curto do cenário (ex.: “sala da casa”)."
    )
    setting_appearance_label: str | None = Field(
        default=None, max_length=80, description="Aparência do cenário nesta cena (ex.: “noite de chuva”)."
    )
    setting: Claim | None = None
    characters: list[CharacterInBlock] = Field(default_factory=list, max_length=12)
    objects: list[NamedClaim] = Field(default_factory=list, max_length=12)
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
    description: str = Field(min_length=1, max_length=MAX_TEXT, description="Papel na história (narrativo).")
    basis: Basis = "inferido"
    identity: str | None = Field(
        default=None,
        max_length=MAX_TEXT,
        description="Traços visuais permanentes (vão para a ficha). Nada de emoção ou roupa de uma cena.",
    )


ContextField = Literal["synopsis", "premise", "conflict", "structure", "characters", "main_events", "uncertainties"]
CONTEXT_FIELD_LABELS: dict[str, str] = {
    "synopsis": "Sinopse",
    "premise": "Premissa",
    "conflict": "Conflito",
    "structure": "Estrutura",
    "characters": "Personagens",
    "main_events": "Principais acontecimentos",
    "uncertainties": "Dúvidas",
}


class StoryContext(_Strict):
    """Contexto da história inteira.

    Numa proposta, campo ausente/vazio = NÃO INFORMADO (o contexto aceito fica como está); remover exige pedido
    explícito em ``remove`` / ``remove_characters``. No contexto aceito, ``remove`` fica sempre vazio.
    """

    synopsis: str | None = Field(default=None, min_length=1, max_length=4000)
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
    remove: list[ContextField] = Field(
        default_factory=list,
        max_length=7,
        description="Campos que a leitura propõe APAGAR do contexto aceito. Ausente = não informado (mantém).",
    )
    remove_characters: list[str] = Field(
        default_factory=list,
        max_length=30,
        description="Personagens (pelo nome) que a leitura propõe tirar do contexto aceito.",
    )

    def informed(self) -> bool:
        """Diz alguma coisa (valor ou remoção explícita); um contexto todo vazio vale como não informado."""
        return bool(
            self.synopsis or self.premise or self.conflict or self.structure or self.characters
            or self.main_events or self.uncertainties or self.remove or self.remove_characters
        )  # fmt: skip


class SkippedBlock(_Strict):
    """Bloco do pacote que o agente não leu, com o motivo (cobertura explícita; nada inventado)."""

    block_id: str
    reason: str = Field(min_length=1, max_length=500)


class NarrativeReadingDoc(_Strict):
    """O documento que o agente envia (MCP) ou que volta em arquivo JSON."""

    format: Literal["alterlife.narrative-reading/1"] = NARRATIVE_FORMAT
    project_id: str
    agent: str = Field(min_length=1, max_length=80)
    context: StoryContext | None = None
    blocks: list[BlockReading] = Field(default_factory=list, max_length=500)
    notes: str | None = Field(default=None, max_length=MAX_TEXT)
    base_proposal_id: str | None = Field(
        default=None, description="Leitura aceita que esta corrige (nova revisão)."
    )
    package_id: str | None = Field(
        default=None, description="Pacote de análise (sem MCP) que esta resposta responde."
    )
    skipped_blocks: list[SkippedBlock] = Field(
        default_factory=list, max_length=500, description="Blocos do pacote não lidos, com o motivo."
    )


ContextChangeKind = Literal["add", "replace", "remove"]


class ContextChange(BaseModel):
    """Uma mudança que a leitura propõe no contexto aceito, para a pessoa ver antes de aplicar."""

    key: str = Field(description="Identifica a mudança no aceite (``context_changes``).")
    field: str
    label: str
    kind: ContextChangeKind = Field(
        description="add: campo vazio ou item novo; replace: troca o que está aceito; remove: apaga (pedido explícito)."
    )
    current: str | None = None
    proposed: str | None = None
    default: bool = Field(description="Marcada por padrão (só acréscimos; substituir e remover começam desmarcados).")


class ContextPlan(BaseModel):
    """O que aceitar o contexto desta leitura faria no contexto aceito (nada é aplicado na prévia)."""

    base_version: str | None = Field(description="Versão do contexto aceito usada na comparação (None = sem contexto).")
    changes: list[ContextChange]
    kept: list[str] = Field(
        default_factory=list, description="Campos do contexto aceito que a leitura não informa: ficam como estão."
    )
    partial: bool = Field(description="A leitura cobre só parte das cenas do projeto.")
    blocks_read: int
    blocks_in_project: int
    notes: list[str] = Field(default_factory=list)


class OtherShotEvidence(BaseModel):
    """Afirmação que usa como evidência um frame provavelmente do plano vizinho (pelo corte visual: o mesmo cálculo
    do pacote de análise, para leituras por pacote, MCP ou arquivo, e para a leitura aceita)."""

    block_id: str
    position: int
    field: str = Field(description="Onde está a afirmação, como a página História a mostra (ex.: “Onde”).")
    basis: str
    text: str
    frame_id: str
    time: str
    mark: str = Field(description="A marca do pacote (provável, não certa).")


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
    stale_blocks: list[str] = Field(
        default_factory=list, description="Blocos que já têm leitura aceita mais nova do que esta proposta."
    )
    package_id: str | None = None
    package_code: str | None = None
    version_warnings: list[str] = Field(
        default_factory=list,
        description="O que mudou entre a exportação do pacote e a importação (resposta baseada em versão antiga).",
    )
    package_coverage: dict | None = Field(
        default=None, description="Cobertura em relação aos blocos do pacote: lidos, pulados com motivo, sem resposta."
    )
    version_changes_now: list[str] = Field(
        default_factory=list,
        description="O que mudou desde o pacote, conferido agora (não só na importação).",
    )
    old_version_blocks: list[str] = Field(
        default_factory=list,
        description="Blocos da resposta que mudaram depois do pacote: aceitar exige confirmação.",
    )
    context_plan: ContextPlan | None = Field(
        default=None, description="Mudanças propostas no contexto aceito (só enquanto o contexto não foi decidido)."
    )
    context_decision: dict | None = Field(
        default=None, description="O que foi decidido sobre o contexto desta leitura (aplicado e recusado)."
    )
    other_shot_evidence: list[OtherShotEvidence] = Field(
        default_factory=list,
        description="Afirmações que usam frame provavelmente de outro plano, pelo corte visual (aviso, não recusa).",
    )
    resolution_note: str | None = Field(default=None, description="Motivo registrado ao descartar.")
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
    versions: int = Field(
        default=0, description="Quantas leituras aceitas este bloco já teve (a atual é a última)."
    )
    previous_proposal_id: str | None = None
    other_shot_evidence: list[OtherShotEvidence] = Field(
        default_factory=list,
        description="Na leitura aceita: afirmações que usam frame provavelmente de outro plano (pelo corte visual).",
    )


class NarrativeView(BaseModel):
    project_id: str
    context: StoryContext | None = None
    context_proposal_id: str | None = None
    context_version: str | None = Field(
        default=None, description="Muda a cada decisão que altera o contexto aceito (para conferir antes de aplicar)."
    )
    context_agent: str | None = None
    context_accepted_by: str | None = None
    context_sources: list[dict] = Field(
        default_factory=list, description="Decisões que montaram o contexto aceito (leitura, quem aceitou, campos)."
    )
    blocks: list[BlockReadingEntry]
    coverage: dict[str, int] = Field(
        description="blocos, com_leitura, pendentes (cenas sem leitura aceita com leitura aguardando), sem_leitura, "
        "leituras_aguardando (propostas pendentes ou parciais) e blocos_aguardando (cenas com leitura aguardando)"
    )
    proposals: list[NarrativeProposalView]


class NarrativeAccept(_Strict):
    block_ids: list[str] | None = Field(
        default=None, description="Só estes blocos; vazio = todos os da proposta."
    )
    include_context: bool = True
    context_changes: list[str] | None = Field(
        default=None,
        description="Mudanças do contexto a aplicar (chaves do context_plan). Ausente = só os acréscimos; "
        "substituir ou remover exige a chave explícita.",
    )
    context_base: str | None = Field(
        default=None,
        description="Versão do contexto vista na prévia; se o contexto mudou desde então, nada é aplicado (409).",
    )
    confirm_old_version: bool = Field(
        default=False, description="Aceitar mesmo com cenas que mudaram depois do pacote de análise."
    )
    note: str | None = Field(default=None, max_length=1000)


class NarrativeDiscard(_Strict):
    reason: str | None = Field(default=None, max_length=1000, description="Por que a leitura foi descartada.")


class NarrativeImportResult(BaseModel):
    proposal: NarrativeProposalView
    created: bool = Field(description="Falso quando o mesmo documento já tinha sido recebido.")


# ------------------------------------------------------------------ da leitura para a Biblioteca (entrega 2.2)

# "decide": há item parecido pelo nome, mas é preciso escolher (nome parecido não prova que é o mesmo).
PlanAction = Literal["create", "reuse", "skip", "decide"]


class PlanSuggestion(BaseModel):
    entity_id: str
    name: str
    state: str
    score: float


class PlanVariant(BaseModel):
    label: str
    spec: str = Field(description="Aparência lida na primeira cena com este rótulo.")
    action: Literal["create", "reuse"]
    variant_id: str | None = None
    blocks: list[int] = Field(description="Cenas (posição) com esta aparência.")
    evidence: list[str] = Field(default_factory=list, description="Frames de evidência.")


class PlanLink(BaseModel):
    block_id: str
    position: int
    variant_label: str | None = None
    action: Literal["add", "exists", "change"]


class PlanOccurrence(BaseModel):
    """Uma grafia da leitura que aponta para a mesma ficha de outra (linhas agrupadas na prévia)."""

    key: str
    name: str
    positions: list[int] = Field(description="Cenas (posição) em que a leitura usa esta grafia.")
    variants: list[PlanVariant] = Field(default_factory=list)
    sources: dict[str, str] = Field(default_factory=dict)
    link_reason: Literal["remembered", "linked_scenes", "single_candidate"] | None = None


class PlanItem(BaseModel):
    key: str = Field(description="tipo:nome normalizado — identifica o item da leitura entre aplicações.")
    kind: Literal["character", "setting", "prop"]
    name: str
    action: PlanAction = Field(description="Sugestão do estúdio (a pessoa pode trocar).")
    entity_id: str | None = None
    entity_name: str | None = None
    entity_state: str | None = None
    remembered: bool = Field(default=False, description="Ligação lembrada de uma aplicação anterior.")
    link_reason: Literal["remembered", "linked_scenes", "single_candidate"] | None = Field(
        default=None,
        description="Por que reaproveita: ligação lembrada, item parecido já vinculado a estas cenas (confirmado) ou "
        "único candidato do mesmo tipo (pré-selecionado, a conferir).",
    )
    preselected: bool = Field(default=False, description="Pré-selecionado na revisão em lote: confira antes de aplicar.")
    suggestions: list[PlanSuggestion] = Field(default_factory=list)
    identity: str | None = Field(default=None, description="Identidade lida (só entra em item novo).")
    identity_note: str | None = Field(default=None, description="Por que a identidade não será aplicada.")
    notes: str = Field(
        description="Papel na história, dúvidas, evidências e autoria (vão para as notas da ficha)."
    )
    variants: list[PlanVariant] = Field(default_factory=list)
    links: list[PlanLink] = Field(default_factory=list)
    sources: dict[str, str] = Field(default_factory=dict, description="bloco → proposta de leitura usada.")
    stale: list[str] = Field(
        default_factory=list, description="Mudanças da leitura desde a última aplicação."
    )
    warnings: list[str] = Field(default_factory=list)
    differences: list[str] = Field(
        default_factory=list,
        description="O que a ficha sugerida traz e a leitura não cita (ex.: um balde que a cena não mostra).",
    )
    aliases: list[str] = Field(
        default_factory=list, description="Grafias da leitura agrupadas nesta linha (mesma ficha, vínculo confirmado)."
    )
    occurrences: list[PlanOccurrence] = Field(
        default_factory=list, description="Cada grafia agrupada, com as suas aparências, cenas e evidências."
    )


class LibraryPlan(BaseModel):
    project_id: str
    reading_version: str = Field(
        description="Impressão da leitura aceita usada na prévia (para não aplicar outra)."
    )
    items: list[PlanItem]
    left_out: list[str] = Field(
        default_factory=list, description="O que a leitura cita mas não vira item (e por quê)."
    )
    rules: list[str]
    last_application: dict | None = None


class PlanChoice(_Strict):
    key: str
    action: PlanAction
    entity_id: str | None = None


class LibraryApply(_Strict):
    reading_version: str
    choices: list[PlanChoice] = Field(min_length=1, max_length=500)
    block_ids: list[str] | None = Field(
        default=None,
        max_length=500,
        description="Só estas cenas (esteira): vínculos e aparências das outras cenas ficam para depois.",
    )


class LibraryApplyResult(BaseModel):
    application_id: str
    created: list[str]
    reused: list[str]
    skipped: list[str]
    variants_created: int
    links_added: int
    links_changed: int
    errors: list[str] = Field(default_factory=list)
    message: str
