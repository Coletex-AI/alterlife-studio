"""Contratos dos prompts revisáveis (etapa 2).

Um prompt por bloco, com campos estruturados. Cada revisão guarda as **versões exatas** do que usou:
a revisão do bloco, de cada item do elenco, da variante e de cada imagem de referência. Quando uma
dessas versões muda, a aprovação do prompt fica desatualizada (sem apagar nada do histórico); prompts que
não dependem da mudança não são afetados.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .library import CastMember, EntityKind
from .models import ReviewInfo, ReviewState, _clean_text, _omissible, _reject_null
from .speech_budget import SpeechBudget

TEXT_FIELDS = (
    "identity", "style", "composition", "action", "still", "camera", "dialogue", "continuity", "negatives",
)  # fmt: skip
ALL_FIELDS = (*TEXT_FIELDS, "planned_duration_us")
# Sem estes campos preenchidos o prompt não pode ser aprovado (continuidade e negativos são opcionais).
REQUIRED_FOR_APPROVAL = ("identity", "style", "composition", "action", "camera")
FIELD_LABELS = {
    "identity": "Identidade",
    "style": "Estilo",
    "composition": "Composição",
    "action": "Ação",
    "still": "Quadro inicial (imagem)",
    "camera": "Câmera",
    "dialogue": "Falas (pt-BR)",
    "continuity": "Continuidade",
    "negatives": "Evitar",
    "planned_duration_us": "Duração planejada",
}
MAX_FIELD_CHARS = 8_000
MIN_PLANNED_US = 100_000
MAX_PLANNED_US = 10 * 60 * 1_000_000
PROPOSAL_FORMAT = "alterlife.prompt_proposal/1"
PACKAGE_FORMAT = "alterlife.prompt_package/1"


class PromptFields(BaseModel):
    """Campos estruturados de uma revisão do prompt. Textos vazios = ainda a definir."""

    model_config = ConfigDict(extra="forbid")

    identity: str = Field(
        default="", max_length=MAX_FIELD_CHARS, description="Quem/o que aparece, com identidade."
    )
    style: str = Field(default="", max_length=MAX_FIELD_CHARS, description="Estilo visual da adaptação.")
    composition: str = Field(default="", max_length=MAX_FIELD_CHARS, description="Enquadramento e formato.")
    action: str = Field(default="", max_length=MAX_FIELD_CHARS, description="O que acontece no bloco.")
    still: str = Field(
        default="",
        max_length=MAX_FIELD_CHARS,
        description=(
            "A imagem parada que abre a cena (para gerar a imagem ou o quadro inicial do vídeo). Entra só no texto "
            "de imagem, no lugar da ação; vazio = o texto de imagem usa a ação."
        ),
    )
    camera: str = Field(default="", max_length=MAX_FIELD_CHARS, description="Plano e movimento de câmera.")
    dialogue: str = Field(
        default="",
        max_length=MAX_FIELD_CHARS,
        description=(
            "Falas da adaptação em português brasileiro, com locutor (ou dúvida explícita). Camada própria: a "
            "transcrição original não muda. Entra só no texto de vídeo; vazio = bloco sem fala."
        ),
    )
    continuity: str = Field(
        default="", max_length=MAX_FIELD_CHARS, description="O que precisa manter-se igual."
    )
    negatives: str = Field(default="", max_length=MAX_FIELD_CHARS, description="O que evitar.")
    planned_duration_us: int = Field(
        ge=MIN_PLANNED_US, le=MAX_PLANNED_US, description="Duração planejada (µs)."
    )

    @field_validator(*TEXT_FIELDS)
    @classmethod
    def _text(cls, value: str) -> str:
        return _clean_text(value) or ""


class PromptFieldsPatch(BaseModel):
    """Campos alterados. Omitido = não muda; null é recusado; texto vazio limpa o campo."""

    model_config = ConfigDict(extra="forbid")

    identity: str | None = _omissible(max_length=MAX_FIELD_CHARS)
    style: str | None = _omissible(max_length=MAX_FIELD_CHARS)
    composition: str | None = _omissible(max_length=MAX_FIELD_CHARS)
    action: str | None = _omissible(max_length=MAX_FIELD_CHARS)
    still: str | None = _omissible(max_length=MAX_FIELD_CHARS)
    camera: str | None = _omissible(max_length=MAX_FIELD_CHARS)
    dialogue: str | None = _omissible(max_length=MAX_FIELD_CHARS)
    continuity: str | None = _omissible(max_length=MAX_FIELD_CHARS)
    negatives: str | None = _omissible(max_length=MAX_FIELD_CHARS)
    planned_duration_us: int | None = _omissible(ge=MIN_PLANNED_US, le=MAX_PLANNED_US)

    @field_validator(*ALL_FIELDS, mode="before")
    @classmethod
    def _not_null(cls, value: Any) -> Any:
        return _reject_null(value)

    @field_validator(*TEXT_FIELDS)
    @classmethod
    def _text(cls, value: str | None) -> str | None:
        return _clean_text(value)

    def changed_fields(self) -> dict[str, Any]:
        return self.model_dump(exclude_unset=True)


# ---------------------------------------------------------------- versões exatas


class ReferenceVersion(BaseModel):
    reference_id: str
    reference_revision: int
    asset_id: str
    sha256: str
    caption: str = ""
    scope: Literal["aparencia", "principal"] | None = Field(
        default=None,
        description=(
            "“aparencia”: imagem da aparência que a cena usa; “principal”: imagem da aparência principal do item numa "
            "cena que usa outra aparência (só apoio de identidade). null: revisão antiga, sem o registro."
        ),
    )


class AppearanceSupport(BaseModel):
    """Decisão sobre a imagem principal numa aparência sem imagem própria, como estava ao gravar a revisão."""

    decision: Literal["apoio", "remover", "preparar"]
    reference_ids: list[str] = Field(default_factory=list, description="Imagens principais avaliadas.")
    note: str = ""
    actor: str
    actor_kind: str
    at: str


class CastVersion(BaseModel):
    entity_id: str
    entity_revision: int
    entity_kind: EntityKind
    entity_name: str
    variant_id: str | None = None
    variant_revision: int | None = None
    variant_name: str | None = None
    references: list[ReferenceVersion] = Field(default_factory=list)
    support: AppearanceSupport | None = Field(
        default=None,
        description="Aparência sem imagem própria e com imagem principal: a decisão sobre ela (null = sem decisão).",
    )


class PromptDependencies(BaseModel):
    """O que esta revisão do prompt usou, nas versões exatas."""

    block_id: str
    block_revision: int
    block_position: int = Field(description="Posição do bloco quando a revisão foi criada.")
    block_title: str
    block_start_us: int
    block_end_us: int
    cast: list[CastVersion]
    composition_frame_id: str | None = Field(
        default=None, description="Frame observado do vídeo original usado como guia de enquadramento."
    )
    block_content_revision: int | None = Field(
        default=None,
        description="Revisão de CONTEÚDO do bloco (A2): a última que não é só de posição (retimed). É ela que o "
        "roteiro grava e compara; null nas revisões antigas, lidas como block_revision (iguais nos projetos com vídeo).",
    )
    origin_kind: str | None = Field(
        default=None,
        description="“autoral”: obra autoral, cujo texto de geração não leva número nem tempo absoluto (D-P2b). "
        "null: projeto com vídeo (texto como sempre).",
    )
    flow_reference_ids: list[str] | None = Field(
        default=None,
        max_length=8,
        description=(
            "Imagens escolhidas para ir ao Flow, em ordem; omitido = escolha automática. O limite de cada "
            "operação/modelo é aplicado na exportação, que lista o que ficar de fora."
        ),
    )
    essential_entity_ids: list[str] | None = Field(
        default=None,
        max_length=60,
        description="Itens que não podem faltar nesta cena (ex.: o objeto que dispara a história).",
    )
    video_reference_ids: list[str] | None = Field(
        default=None,
        max_length=8,
        description=(
            "Vídeo em Elementos: imagens do elenco que vão JUNTO do quadro inicial aprovado, em ordem. Vazio ou "
            "omitido = só o quadro inicial. Imagem escolhida que deixar de existir ou de ser utilizável fica como "
            "pendência (nunca é retirada sozinha). O total (quadro + estas) acima do confirmado do modelo bloqueia a "
            "preparação até a pessoa escolher quais conservar."
        ),
    )


class FlowReference(BaseModel):
    """Imagem que vai ao Flow com este prompt, com a função dela na geração."""

    reference_id: str
    reference_revision: int
    asset_id: str
    sha256: str
    caption: str = ""
    entity_id: str
    entity_name: str
    entity_kind: EntityKind
    variant_name: str | None = None
    role_label: str = Field(description="Função na geração, ex.: “Personagem: Maria (vestido azul)”.")
    essential: bool = Field(default=False, description="O item é essencial nesta cena.")
    use: Literal["aparencia", "apoio_identidade"] = Field(
        default="aparencia",
        description="Imagem da aparência da cena, ou imagem de outra aparência que vai só como apoio de identidade.",
    )


class FlowReferencesUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    reference_ids: list[str] | None = Field(
        default=None,
        max_length=8,
        description="Imagens do elenco, em ordem; null = voltar à escolha automática.",
    )


class VideoReferencesUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    reference_ids: list[str] = Field(
        default_factory=list,
        max_length=8,
        description="Imagens do elenco, em ordem; vazio = só o quadro inicial.",
    )


class VideoReferencesDefaultApply(BaseModel):
    """Aplica a escolha padrão das imagens do vídeo (regra do agente) numa cena SEM escolha. Revisão nova, rascunho."""

    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    model: str = Field(
        description="Modelo de vídeo (chave de /api/flow/capabilities, ex.: video-omni): o confirmado dele é o "
        "limite, contando o Quadro A."
    )


class VideoReferenceCandidate(BaseModel):
    reference_id: str
    entity_id: str
    entity_name: str
    role_label: str
    reason: str = Field(description="Por que a regra a escolhe (ex.: essencial com imagem da própria aparência).")


class VideoReferenceDefault(BaseModel):
    """Escolha padrão PROPOSTA (regra do agente) para uma cena sem escolha das imagens do vídeo. Não vale até ser
    aplicada; aplicada, vira revisão em rascunho com autor “regra do agente”."""

    rule: str
    rule_label: str
    candidates: list[VideoReferenceCandidate] = Field(
        default_factory=list, description="Em ordem, sem corte; o limite do modelo vale ao aplicar."
    )
    pending: list[str] = Field(
        default_factory=list, description="Essenciais sem imagem utilizável (vão só pelo texto e pelo Quadro A)."
    )


class VideoReferenceChoice(BaseModel):
    """De onde veio a escolha das imagens do vídeo em vigor nesta revisão."""

    origin: Literal["manual", "regra_padrao"] = Field(
        description="manual: escolhida por alguém na cena; regra_padrao: escolha padrão aplicada (regra do agente)."
    )
    actor: str
    revision: int | None = Field(default=None, description="Revisão do roteiro que gravou a escolha.")
    at: str | None = None
    requested_by: str | None = Field(default=None, description="Regra padrão: quem pediu a aplicação.")
    requested_by_kind: str | None = None
    reasons: list[str] = Field(default_factory=list, description="Regra padrão: o motivo de cada imagem e o que ficou fora.")


class EssentialsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    entity_ids: list[str] = Field(
        default_factory=list, max_length=60, description="Itens essenciais da cena."
    )


class DependencyChange(BaseModel):
    """Algo de que o prompt depende mudou depois desta revisão."""

    kind: Literal["block", "entity", "variant", "reference", "cast"]
    subject_id: str | None = None
    label: str
    recorded_revision: int | None = None
    current_revision: int | None = Field(default=None, description="null: removido.")
    message: str


class ApprovalBlocker(BaseModel):
    """Por que o prompt ainda não pode ser aprovado."""

    kind: Literal[
        "block", "entity", "variant", "reference", "field", "dependencies", "doubt", "technical", "appearance"
    ]
    subject_id: str | None = None
    label: str
    message: str


class PromptView(BaseModel):
    id: str
    project_id: str
    block_id: str
    revision: int
    fields: PromptFields
    speech_budget: SpeechBudget | None = None
    text: str = Field(
        description="Texto final para vídeo, montado a partir dos campos (para copiar ou exportar)."
    )
    image_text: str = Field(
        default="",
        description="Texto final para imagem: sem câmera nem falas; o quadro inicial (ou a ação) no lugar da ação.",
    )
    flow_references: list[FlowReference] = Field(
        default_factory=list,
        description="Imagens que vão ao Flow nesta geração (até 3); as outras ficam na Biblioteca.",
    )
    flow_references_auto: bool = Field(default=True, description="A escolha das imagens é a automática.")
    video_references: list[FlowReference] = Field(
        default_factory=list,
        description="Vídeo em Elementos: imagens do elenco que vão junto do quadro inicial.",
    )
    video_reference_problems: list[str] = Field(
        default_factory=list,
        description="Imagens escolhidas para o vídeo que deixaram de existir ou de ser utilizáveis (com o motivo): "
        "revise a escolha na tela da cena antes do pacote de vídeo.",
    )
    video_reference_choice: VideoReferenceChoice | None = Field(
        default=None,
        description="Origem da escolha das imagens do vídeo (pessoa ou regra do agente); null = cena sem escolha "
        "(em Elementos o pacote leva só o Quadro A).",
    )
    video_reference_default: VideoReferenceDefault | None = Field(
        default=None,
        description="Cena sem escolha: a escolha padrão proposta (regra do agente), para aplicar explicitamente.",
    )
    essential_entity_ids: list[str] = Field(default_factory=list, description="Itens essenciais desta cena.")
    missing_essentials: list[str] = Field(
        default_factory=list, description="Essenciais sem imagem na escolha (vão só pelo texto)."
    )
    dependencies: PromptDependencies
    changes: list[DependencyChange] = Field(
        description="Dependências que mudaram desde esta revisão. Com aprovação, ela fica desatualizada."
    )
    blockers: list[ApprovalBlocker] = Field(description="Vazio quando o prompt pode ser aprovado.")
    can_approve: bool
    review: ReviewInfo
    provenance: dict[str, Any]
    pending_proposals: int = 0
    duration_fits: list[dict] = Field(
        default_factory=list,
        description="A cena cabe no clipe de cada modelo de vídeo com duração confirmada?",
    )
    reading_notice: str | None = Field(
        default=None, description="O texto veio de uma leitura narrativa que já não é a atual da cena."
    )
    duration_divergence: dict | None = Field(
        default=None,
        description="Duração planejada (direção) diferente da cena, com a estratégia decidida (ou pendente).",
    )
    reading_doubts: list[dict] = Field(
        default_factory=list,
        description="Dúvidas essenciais da leitura (locutor, identidade, ação): resolver ou assumir antes de aprovar.",
    )
    reading_notes: list[str] = Field(
        default_factory=list,
        description="Notas técnicas da leitura (frames, cortes, análise): só revisão, não vão ao texto de geração.",
    )
    technical_markers: list[str] = Field(
        default_factory=list,
        description="Notas da análise encontradas no texto de geração (não devem ir ao Flow).",
    )
    composition_without_origin: str | None = Field(
        default=None,
        description="A Composição cita o tempo e o bloco do frame do original (nota de origem): este é o texto sem a "
        "nota, para a direção aplicar se quiser (nova revisão).",
    )
    created_at: str
    updated_at: str


class DoubtDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doubt_key: str = Field(min_length=1, max_length=300)
    decision: Literal["resolvida", "assumida"]
    note: str | None = Field(default=None, max_length=1000)


class DurationDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    strategy: Literal["adaptar", "dividir"]
    expected_planned_us: int = Field(ge=0)
    expected_scene_us: int = Field(ge=0)
    note: str | None = Field(default=None, max_length=1000)


class PromptRevisionEntry(BaseModel):
    revision: int
    change_kind: str
    changed_fields: list[str]
    fields: PromptFields
    text: str
    dependencies: PromptDependencies
    provenance: dict[str, Any]
    actor: str
    note: str | None = None
    created_at: str


# ---------------------------------------------------------------- entradas


class CastVersionRef(BaseModel):
    """Elenco e versões que o usuário estava vendo (o servidor confere com as atuais)."""

    model_config = ConfigDict(extra="forbid")

    entity_id: str
    entity_revision: int = Field(ge=1)
    variant_id: str | None = None
    variant_revision: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def _variant_pair(self) -> CastVersionRef:
        if (self.variant_id is None) != (self.variant_revision is None):
            raise ValueError("variant_id e variant_revision andam juntos")
        return self


class PromptCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_block_revision: int = Field(ge=1)
    entity_versions: list[CastVersionRef] = Field(
        default_factory=list, max_length=60, description="Elenco do bloco nas versões vistas pelo usuário."
    )
    fields: PromptFieldsPatch | None = Field(
        default=None, description="Campos iniciais; os omitidos vêm do modelo determinístico."
    )


class PromptUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    patch: PromptFieldsPatch


class PromptRefresh(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    expected_block_revision: int = Field(ge=1)
    entity_versions: list[CastVersionRef] = Field(default_factory=list, max_length=60)
    mode: Literal["keep_fields", "regenerate"] = Field(
        description="keep_fields: só passa a usar as versões atuais; regenerate: refaz os campos pelo modelo."
    )


# ---------------------------------------------------------------- propostas de agente


class ProposalItemIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prompt_id: str = Field(min_length=1, max_length=64)
    base_revision: int = Field(ge=1, description="Revisão do prompt que o agente leu.")
    fields: PromptFieldsPatch
    rationale: str | None = Field(default=None, max_length=4_000)

    @model_validator(mode="after")
    def _some_field(self) -> ProposalItemIn:
        if not self.fields.changed_fields():
            raise ValueError("a proposta não traz nenhum campo")
        return self


class ProposalFileIn(BaseModel):
    """Arquivo de proposta devolvido pelo agente. Só dados: nada nele é executado nem aprova algo."""

    model_config = ConfigDict(extra="forbid")

    format: Literal["alterlife.prompt_proposal/1"]
    project_id: str = Field(min_length=1, max_length=64)
    agent: str | None = Field(default=None, max_length=200)
    notes: str | None = Field(default=None, max_length=4_000)
    proposals: list[ProposalItemIn] = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def _unique(self) -> ProposalFileIn:
        ids = [item.prompt_id for item in self.proposals]
        if len(ids) != len(set(ids)):
            raise ValueError("o mesmo prompt aparece em mais de uma proposta do arquivo")
        return self


class ProposalView(BaseModel):
    id: str
    import_id: str
    prompt_id: str
    block_id: str
    base_revision: int
    current_revision: int
    based_on_old_revision: bool = Field(
        description="O prompt mudou depois da revisão que o agente leu: compare com o texto atual antes de aceitar."
    )
    fields: dict[str, Any] = Field(description="Campos propostos (só os que o agente enviou).")
    differences: list[str] = Field(description="Campos propostos diferentes da revisão atual.")
    rationale: str | None = None
    status: Literal["pending", "accepted", "discarded"]
    resolved_revision: int | None = None
    resolved_fields: list[str] | None = None
    resolved_by: str | None = None
    resolved_at: str | None = None
    superseded_by: str | None = Field(
        default=None,
        description="Proposta mais nova que propõe todos os campos desta: esta fica no histórico, superada.",
    )
    superseded_at: str | None = None
    agent: str | None = None
    file_name: str | None = None
    imported_at: str


class ProposalImportResult(BaseModel):
    import_id: str
    created: bool = Field(description="Falso quando o mesmo arquivo já tinha sido importado.")
    agent: str | None = None
    proposals: list[ProposalView]


class ProposalAccept(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_prompt_revision: int = Field(ge=1, description="Revisão atual do prompt vista na comparação.")
    fields: list[str] = Field(min_length=1, max_length=len(ALL_FIELDS), description="Campos aceitos.")

    @field_validator("fields")
    @classmethod
    def _known(cls, value: list[str]) -> list[str]:
        unknown = [name for name in value if name not in ALL_FIELDS]
        if unknown:
            raise ValueError(f"campo desconhecido: {', '.join(unknown)}")
        if len(set(value)) != len(value):
            raise ValueError("campo repetido")
        return value


# ---------------------------------------------------------------- painel de prompts


class BlockPromptEntry(BaseModel):
    block_id: str
    position: int
    revision: int = Field(description="Revisão atual do bloco.")
    cast: list[CastMember] = Field(description="Elenco atual do bloco, com versões e estados de agora.")
    prompt: PromptView | None = None


class PromptsBoard(BaseModel):
    project_id: str
    entries: list[BlockPromptEntry]
    counts: dict[ReviewState, int] = Field(description="Prompts por estado.")
    without_prompt: int
    pending_proposals: int
    orphans: list[PromptView] = Field(
        description="Prompts de blocos que não existem mais (unidos ou removidos); só leitura."
    )


class CastBrief(BaseModel):
    entity_id: str
    kind: EntityKind
    name: str
    variant_name: str | None = None


class LibraryOverview(BaseModel):
    items: int = Field(description="Personagens, cenários e objetos ativos.")
    counts: dict[ReviewState, int] = Field(description="Itens por estado de revisão.")
    pending: int = Field(description="Itens, variantes e imagens sem aprovação na revisão atual.")
    stale: int = Field(description="Itens, variantes e imagens com aprovação desatualizada.")
    suggestions_available: bool


class PromptsOverview(BaseModel):
    blocks: int
    counts: dict[ReviewState, int] = Field(description="Prompts por estado.")
    without_prompt: int
    pending_proposals: int


class AdaptationOverview(BaseModel):
    """Resumo leve da biblioteca e dos prompts, para a navegação do estúdio."""

    project_id: str
    library: LibraryOverview
    prompts: PromptsOverview


class BlockAdaptation(BaseModel):
    """Resumo da adaptação de um bloco, para o estúdio."""

    block_id: str
    cast: list[CastBrief]
    prompt_id: str | None = None
    prompt_revision: int | None = None
    prompt_state: ReviewState | None = None
