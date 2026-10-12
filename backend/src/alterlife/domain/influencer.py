"""Módulo Influencer, MVP1 (F2-26): ficha do influencer, banco de movimentos (drivers) e rascunho de post.

O influencer é uma PESSOA adulta fictícia com um traço absurdo-marca, ligada a um personagem (CHARACTER) da
Biblioteca. A ficha não copia a aparência: aponta a aparência (variante) e as imagens da Biblioteca escolhidas
(mestra e vistas) e guarda a revisão, o estado e a decisão de cada uma; se algo muda, a ficha precisa de revisão.
Movimentos guardam o original (SHA-256), o trecho escolhido e os direitos; “só pesquisa” nunca vai para um post.
Post é só rascunho: nada é enviado, gerado ou posto em fila.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .library import ImageAsset
from .models import _clean_text

ProfileStatus = Literal["draft", "approved", "rejected"]
SourceKind = Literal["identidade", "aparencia", "imagem"]
ViewKind = Literal["frente", "tres_quartos", "perfil", "corpo_inteiro", "outra"]
MotionKind = Literal["danca", "gesto"]
Rights = Literal["own", "licensed", "third_party", "research_only"]
Route = Literal["image_to_video", "guided_motion"]

STATUS_LABELS: dict[str, str] = {"draft": "rascunho", "approved": "aprovada", "rejected": "recusada"}
STATE_LABELS: dict[str, str] = {
    "approved": "aprovado",
    "needs_review": "a revisar",
    "stale": "desatualizado",
    "draft": "rascunho",
    "rejected": "recusado",
}
VIEW_LABELS: dict[str, str] = {
    "frente": "Frente",
    "tres_quartos": "Três-quartos",
    "perfil": "Perfil",
    "corpo_inteiro": "Corpo inteiro",
    "outra": "Outra vista",
}
RIGHTS_LABELS: dict[str, str] = {
    "own": "gravado por nós",
    "licensed": "licenciado",
    "third_party": "referência de terceiro",
    "research_only": "só pesquisa",
}
KIND_LABELS: dict[str, str] = {"danca": "dança", "gesto": "gesto"}
ROUTE_LABELS: dict[str, str] = {"image_to_video": "imagem → vídeo", "guided_motion": "movimento guiado"}
DEFAULT_DISCLOSURE = "Personagem virtual criado com IA."
DEFAULT_AI_LABEL = "Conteúdo criado com IA · personagem virtual."

# Banco: corte de 3–180 s; importação inicia com até 10 s. Troca exige ao menos 4 s; só Flow aceita mais de 10 s.
MIN_TRIM_US = 3_000_000
MAX_TRIM_US = 10_000_000
VERTICAL_RATIO = 9 / 16
RATIO_TOLERANCE = 0.03


def _text(value: str | None) -> str:
    return _clean_text(value) or ""


# ---------------------------------------------------------------- ficha


class InfluencerFields(BaseModel):
    """Persona, pessoa e voz. A pessoa (rosto, cabelo, barba, pele, corpo, traço-marca) descreve o que conferir em
    cada resultado; a aparência que vai à geração continua sendo a da Biblioteca (identidade + imagens aprovadas)."""

    model_config = ConfigDict(extra="forbid")

    handle: str = Field(default="", max_length=60, description="@ do perfil (ex.: @bigode.do.zeca).")
    adult_age: str = Field(
        default="", max_length=60, description="Faixa adulta declarada (ex.: “uns 35 anos”)."
    )
    persona: str = Field(
        default="", max_length=1500, description="Quem é e a personalidade em poucos traços."
    )
    niche: str = Field(default="", max_length=200)
    language: str = Field(default="português do Brasil", max_length=100, description="Idioma e sotaque.")
    catchphrases: list[str] = Field(default_factory=list, max_length=3, description="Até 3 bordões em PT-BR.")
    signature_dance: str = Field(default="", max_length=1000, description="Dança-assinatura.")
    recurring_bit: str = Field(default="", max_length=1000, description="A “coisa maluca” recorrente.")
    limits: str = Field(default="", max_length=1000, description="O que o personagem nunca faz.")
    face: str = Field(default="", max_length=600)
    hair: str = Field(default="", max_length=600)
    beard: str = Field(default="", max_length=600, description="Barba ou bigode (ou “sem”).")
    skin: str = Field(default="", max_length=600)
    body: str = Field(default="", max_length=600)
    signature_trait: str = Field(
        default="", max_length=600, description="Traço absurdo-marca, reconhecível em meio segundo."
    )
    voice: str = Field(default="", max_length=600, description="Voz (opcional): descrição ou preset.")
    voice_rights: str = Field(default="", max_length=600, description="Origem e consentimento da voz.")
    disclosure: str = Field(default=DEFAULT_DISCLOSURE, max_length=300, description="Indicação de ficção/IA.")

    @field_validator(
        "handle", "adult_age", "persona", "niche", "language", "signature_dance", "recurring_bit", "limits",
        "face", "hair", "beard", "skin", "body", "signature_trait", "voice", "voice_rights", "disclosure",
    )  # fmt: skip
    @classmethod
    def _clean(cls, value: str) -> str:
        return _text(value)

    @field_validator("catchphrases")
    @classmethod
    def _phrases(cls, value: list[str]) -> list[str]:
        cleaned = [_text(p) for p in value]
        if any(len(p) > 200 for p in cleaned):
            raise ValueError("cada bordão tem até 200 caracteres")
        return [p for p in cleaned if p]


class LookView(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reference_id: str = Field(min_length=1, max_length=64)
    view: ViewKind


class InfluencerLook(BaseModel):
    """A aparência travada: a variante da Biblioteca (None = aparência principal), a imagem-mestra e as vistas."""

    model_config = ConfigDict(extra="forbid")

    variant_id: str | None = Field(default=None, max_length=64)
    master_reference_id: str | None = Field(default=None, max_length=64)
    views: list[LookView] = Field(default_factory=list, max_length=8)


class SourceRef(BaseModel):
    """Uma fonte como a tela a leu (tipo, id, revisão, estado, decisão). Envie as opções como vieram."""

    model_config = ConfigDict(extra="forbid")

    kind: SourceKind
    ref_id: str = Field(min_length=1, max_length=64)
    revision: int = Field(ge=1)
    state: str | None = Field(default=None, max_length=40)
    decision_id: str | None = Field(default=None, max_length=64)
    label: str | None = None
    state_label: str | None = None


class ProfileSource(BaseModel):
    kind: SourceKind
    ref_id: str
    revision: int
    label: str
    state: str | None = None
    state_label: str | None = None
    decision_id: str | None = None


class ProfileChange(BaseModel):
    kind: Literal["revisao", "estado", "retirado"]
    source_kind: SourceKind
    ref_id: str
    label: str
    recorded_revision: int | None
    current_revision: int | None
    message: str


class ProfileSave(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(
        ge=0, description="Revisão mais nova da ficha que a tela leu (0 = sem ficha)."
    )
    fields: InfluencerFields
    look: InfluencerLook
    sources_read: list[SourceRef] = Field(
        max_length=200, description="As opções (identidade, aparências, imagens) como a tela as leu."
    )
    note: str | None = Field(default=None, max_length=1000)


class ProfileDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    decision: Literal["approved", "rejected"]
    note: str | None = Field(default=None, max_length=1000)


class ProfileRevision(BaseModel):
    revision: int
    fields: InfluencerFields
    look: InfluencerLook
    sources: list[ProfileSource]
    author: str
    author_kind: str
    note: str | None
    created_at: str
    status: ProfileStatus
    status_label: str
    decided_by: str | None
    decided_kind: str | None
    decided_at: str | None
    decision_note: str | None


class VariantOption(BaseModel):
    id: str
    name: str
    revision: int
    state: str
    state_label: str
    decision_id: str | None


class ReferenceOption(BaseModel):
    id: str
    variant_id: str | None
    caption: str
    asset: ImageAsset
    revision: int
    state: str
    state_label: str
    decision_id: str | None


class ProfileOptions(BaseModel):
    """O que a Biblioteca tem agora para este personagem (para escolher e para enviar como `sources_read`)."""

    entity_revision: int
    entity_state: str
    entity_state_label: str
    entity_decision_id: str | None
    identity_spec: str
    variants: list[VariantOption]
    references: list[ReferenceOption]


class InfluencerProfileView(BaseModel):
    project_id: str
    entity_id: str
    entity_name: str
    current: ProfileRevision | None = Field(description="A revisão mais nova.")
    approved: ProfileRevision | None = Field(description="A aprovada mais nova.")
    shown: ProfileRevision | None = Field(
        description="A que vale para os posts: a mais nova; se recusada, a aprovada anterior."
    )
    changes: list[ProfileChange] = Field(description="O que mudou desde a revisão mais nova.")
    needs_review: bool
    shown_changes: list[ProfileChange]
    shown_needs_review: bool
    approval_blockers: list[str] = Field(
        description="Por que a revisão mais nova (rascunho) não pode ser aprovada."
    )
    options: ProfileOptions
    revisions: list[ProfileRevision] = Field(description="Da mais nova para a mais antiga.")


class InfluencerSummary(BaseModel):
    entity_id: str
    entity_name: str
    handle: str
    niche: str
    signature_trait: str
    status: ProfileStatus
    status_label: str
    revision: int
    approved_revision: int | None
    needs_review: bool
    master: ImageAsset | None
    posts: int
    ready_posts: int


class CharacterOption(BaseModel):
    entity_id: str
    name: str
    revision: int


class InfluencerListView(BaseModel):
    project_id: str
    project_name: str
    influencers: list[InfluencerSummary]
    candidates: list[CharacterOption] = Field(
        description="Personagens da Biblioteca ainda sem ficha de influencer."
    )


# ---------------------------------------------------------------- movimentos


class MotionChecks(BaseModel):
    """Conferência visual do trecho: None = não conferido."""

    model_config = ConfigDict(extra="forbid")

    full_body: bool | None = None
    single_person: bool | None = None
    no_cuts: bool | None = None
    # T60: pessoa anônima (não é figura pública). O Flow recusou o vídeo do estádio (jogador de uniforme oficial) por
    # “pessoas famosas”; sem True o Flow Omni não aceita o movimento.
    anonymous_person: bool | None = None


class MotionPatch(BaseModel):
    """Campos editáveis de um movimento. Omitido = não muda. Trecho ou áudio novos refazem os derivados."""

    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    title: str | None = Field(default=None, min_length=1, max_length=120)
    kind: MotionKind | None = None
    origin: str | None = Field(default=None, max_length=1000)
    performer: str | None = Field(default=None, max_length=300)
    rights: Rights | None = None
    rights_note: str | None = Field(default=None, max_length=1000)
    keep_audio: bool | None = None
    trim_start_us: int | None = Field(default=None, ge=0)
    trim_end_us: int | None = Field(default=None, gt=0)
    checks: MotionChecks | None = None
    notes: str | None = Field(default=None, max_length=2000)
    note: str | None = Field(default=None, max_length=1000, description="Nota da alteração (histórico).")


class MotionDerived(BaseModel):
    revision: int
    trim_sha256: str
    trim_bytes: int
    trim_has_audio: bool
    sheet_frames: int
    sheet_fps: int


class MotionCompat(BaseModel):
    trim_duration_us: int
    duration_ok: bool
    aspect_label: str
    aspect_ok: bool
    blockers: list[str] = Field(description="Impedem o uso num post (com o motivo).")
    warnings: list[str] = Field(
        description="Avisos que não impedem (ex.: Kling pede uma pessoa e sem cortes)."
    )
    usable: bool


class MotionView(BaseModel):
    id: str
    project_id: str
    title: str
    kind: MotionKind
    kind_label: str
    original_name: str | None
    original_sha256: str
    original_bytes: int
    duration_us: int
    width: int | None
    height: int | None
    fps: str | None
    has_audio: bool
    origin: str
    performer: str
    rights: Rights
    rights_label: str
    rights_note: str
    keep_audio: bool
    trim_start_us: int
    trim_end_us: int
    checks: MotionChecks
    notes: str
    derived: MotionDerived | None = Field(
        description="Trecho, miniatura e folha desta revisão (None = falhou)."
    )
    compat: MotionCompat
    revision: int
    created_at: str
    updated_at: str


class RevisionLog(BaseModel):
    revision: int
    change_kind: str
    changed_fields: list[str]
    actor: str
    note: str | None
    created_at: str


# ---------------------------------------------------------------- posts


class PostWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(default=0, ge=0, description="0 = post novo.")
    entity_id: str = Field(min_length=1, max_length=64)
    profile_revision: int = Field(ge=1, description="Revisão aprovada da ficha que o post usa.")
    title: str = Field(default="", max_length=120)
    route: Route
    motion_id: str | None = Field(default=None, max_length=64)
    motion_revision: int | None = Field(default=None, ge=1)
    hook: str = Field(min_length=1, max_length=200, description="O que aparece nos 0–2 s.")
    caption: str = Field(default="", max_length=2000)
    ai_label: str = Field(default=DEFAULT_AI_LABEL, min_length=1, max_length=200, description="Rótulo de IA.")
    note: str | None = Field(default=None, max_length=1000)

    @field_validator("title", "hook", "caption", "ai_label")
    @classmethod
    def _clean(cls, value: str) -> str:
        return _text(value)


class PostVideoCandidate(BaseModel):
    request_id: str
    engine: str
    review: str
    video_url: str
    sheet_url: str


class PostView(BaseModel):
    id: str
    project_id: str
    entity_id: str
    entity_name: str
    profile_revision: int
    title: str
    route: Route
    route_label: str
    motion_id: str | None
    motion_revision: int | None
    motion_title: str | None
    hook: str
    caption: str
    ai_label: str
    full_caption: str = Field(description="Legenda com o rótulo de IA, como iria para a rede.")
    status: Literal["draft"]
    ready: bool = Field(
        description="Entradas conferidas (ficha aprovada em vigor, movimento usável). Nada é enviado."
    )
    blockers: list[str]
    revision: int
    created_at: str
    updated_at: str
    video_candidates: list[PostVideoCandidate] = Field(default_factory=list)


# ---------------------------------------------------------------- área Influencers (T40)


class HubInfluencer(BaseModel):
    """Um influencer (personagem com ficha) em qualquer projeto, com o que falta para fazer vídeos."""

    project_id: str
    project_name: str
    entity_id: str
    entity_name: str
    niche: str
    signature_trait: str
    master: ImageAsset | None
    ready: bool = Field(description="Ficha aprovada em vigor, sem fontes alteradas: pode fazer vídeos.")
    profile_status: ProfileStatus
    revision: int
    approved_revision: int | None
    missing: list[str] = Field(description="O que falta para ficar pronto (vazio quando pronto).")
    videos: int = Field(description="Pedidos de vídeo (trocar a pessoa) já feitos com este influencer.")
    to_review: int = Field(description="Vídeos prontos esperando a conferência humana.")


class HubCharacter(BaseModel):
    """Personagem da Biblioteca sem ficha de influencer: pode virar influencer."""

    project_id: str
    project_name: str
    entity_id: str
    name: str
    image: ImageAsset | None


class HubProject(BaseModel):
    id: str
    name: str
    influencers: int


class InfluencerHub(BaseModel):
    """Leitura da área Influencers: todos os projetos. Não grava nada."""

    influencers: list[HubInfluencer]
    characters: list[HubCharacter]
    motions: list[MotionView] = Field(description="Banco de vídeos de movimento de todos os projetos.")
    projects: list[HubProject]
    requests: list[dict] = Field(description="Todos os pedidos de troca, mais recentes primeiro, em todos os projetos.")
    home_project_id: str | None = Field(
        description="Onde nasce um influencer novo: o projeto com mais fichas, ou um com “influencer” no nome."
    )


class InfluencerVideoCreate(BaseModel):
    """Novo vídeo do influencer (3 passos): o rascunho de movimento guiado é criado (ou reaproveitado) sozinho e o
    pedido de troca é proposto, sem enviar. O motor e as regras dele são do backend de troca."""

    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=36, max_length=36, description="UUID da intenção (idempotente).")
    entity_id: str = Field(min_length=1, max_length=64)
    motion_id: str = Field(min_length=1, max_length=64)
    motion_revision: int = Field(ge=1)
    replace: str = Field(
        min_length=1, max_length=1000, description="Quem trocar no vídeo (ex.: “a mulher de vestido”)."
    )
    engine: str = Field(min_length=1, max_length=40)
    duration: Literal[5, 10] = 5
    resolution: Literal["480p", "720p"] = "480p"
    keep_audio: bool = False


class MotionLinkImport(BaseModel):
    """Vídeo de movimento por link público (YouTube, TikTok, Instagram…): o vTower baixa; entra como referência de
    terceiro, com link, autor/canal e data na origem."""

    model_config = ConfigDict(extra="forbid")
    url: str = Field(min_length=8, max_length=2000)
    title: str = Field(default="", max_length=120, description="Vazio = o título do vídeo.")
    kind: MotionKind = "danca"


class RecipeRole(BaseModel):
    papel: str
    acao: str


class MotionRecipe(BaseModel):
    """Receita do vídeo de referência (conjunto Fenaky): o que se vê e quem faz o quê."""

    titulo: str
    categoria: str
    formato: str
    pessoas_min: int | None = None
    pessoas_max: int | None = None
    papeis: list[RecipeRole] = Field(default_factory=list)
    prompt_visivel: str = ""


class MotionReference(BaseModel):
    """De onde veio o vídeo do banco (conjunto importado ou busca), com a receita quando houver."""

    motion_id: str
    source: Literal["fenaky", "pexels"]
    keys: list[str]
    page_url: str | None = None
    author: str | None = None
    # O conjunto Fenaky tem vídeos idênticos com receitas diferentes: o vídeo entra uma vez, com todas.
    recipes: list[MotionRecipe] = Field(default_factory=list)


class FenakyImportResult(BaseModel):
    folder: str
    total: int
    imported: int = Field(description="Vídeos novos no banco (cada um com a sua receita).")
    linked: int = Field(description="Receitas ligadas a um vídeo idêntico que já estava no banco.")
    already: int = Field(description="Receitas que já estavam ligadas (rodar de novo).")
    failed: list[str]
    playback: list[str] = Field(
        default_factory=list,
        description="Receitas sem original em alta conferido: o vídeo veio de videos/playback.",
    )
    upgraded: list[str] = Field(
        default_factory=list,
        description="Receitas cujo movimento trocou a cópia leve pelo original (revisão nova do mesmo movimento, "
        "com trecho e conferências).",
    )


class PexelsVideo(BaseModel):
    id: int
    page_url: str
    title: str
    author: str
    duration_s: int
    width: int
    height: int
    image: str
    preview_url: str | None


class PexelsSearch(BaseModel):
    """Sem chave: `configured` falso e nada é buscado; `key_path` diz onde pôr a chave."""

    configured: bool
    key_path: str
    query: str
    page: int
    total: int
    videos: list[PexelsVideo]


class PexelsImport(BaseModel):
    model_config = ConfigDict(extra="forbid")
    video_id: int = Field(ge=1)
    kind: MotionKind = "danca"
