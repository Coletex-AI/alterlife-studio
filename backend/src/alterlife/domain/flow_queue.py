"""Fila de imagens no Flow pela extensão adaptada (complemento da etapa 5).

O estúdio não abre o Flow nem fala com o Google: quem age é a extensão, no navegador da pessoa e na sessão que ela já
abriu. O estúdio decide **o que** pode ser enviado (prompt aprovado na revisão atual, referências aprovadas com o
arquivo presente), guarda **o que aconteceu** em cada tentativa e decide se o que voltou pertence mesmo à tentativa.
Nada é aprovado sozinho: os arquivos entram como resultados "a revisar" da etapa 5.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

RunStatus = Literal["ready", "running", "paused", "stopped", "done"]
ItemState = Literal["waiting", "retry", "skipped", "blocked", "finished"]
AttemptState = Literal[
    "claimed", "attaching", "ready_to_send", "sending", "sent", "generating", "retrieving", "importing",
    "done", "failed", "uncertain", "needs_choice", "error", "abandoned",
]  # fmt: skip
ReferenceRole = Literal["character", "setting", "prop"]
Transport = Literal["extension", "cdp"]

MAX_RUN_ITEMS = 20
PAIRING_MINUTES = 10
ONLINE_SECONDS = 20
# Tentativa ainda antes do envio parada há mais que isto com um consumidor: outro do mesmo transporte pode retomá-la
# (nada foi gasto; o antigo não consegue mais avisar o envio, então não clica).
CLAIM_STALE_SECONDS = 120
TRANSPORT_LABELS: dict[str, str] = {
    "extension": "a extensão AlterLife Flow",
    "cdp": "o Chrome por CDP (Playwright)",
}

# Antes do envio nada foi gasto; daqui em diante a extensão pode ter clicado em "Criar".
PRE_SEND: frozenset[str] = frozenset({"claimed", "attaching", "ready_to_send"})
IN_FLIGHT: frozenset[str] = frozenset({"sending", "sent", "generating", "retrieving", "importing"})
FINAL: frozenset[str] = frozenset({"done", "failed", "uncertain", "needs_choice", "error", "abandoned"})

RUN_LABELS: dict[str, str] = {
    "ready": "pronta (nada enviado)",
    "running": "em andamento",
    "paused": "pausada",
    "stopped": "parada",
    "done": "concluída",
}
ATTEMPT_LABELS: dict[str, str] = {
    "claimed": "aguardando upload das referências",
    "attaching": "anexando referências",
    "ready_to_send": "referências conferidas",
    "sending": "enviando",
    "sent": "enviado",
    "generating": "gerando",
    "retrieving": "recuperando",
    "importing": "importando",
    "done": "concluído (a revisar)",
    "failed": "o Flow recusou",
    "uncertain": "incerto",
    "needs_choice": "escolha o item",
    "error": "erro",
    "abandoned": "descartado antes de enviar",
}
ROLE_LABELS: dict[str, str] = {"character": "personagem", "setting": "cenário", "prop": "objeto"}


# ------------------------------------------------------------------ vínculo da extensão

class FlowAccount(BaseModel):
    indice: int = Field(ge=0)
    email_mascarado: str | None = Field(default=None, max_length=200, pattern=r"^.\*\*\*@[^@\s]+$")


LinkRole = Literal["flow", "gemini", "both"]
LINK_ROLE_LABELS: dict[str, str] = {"flow": "Flow (vídeos)", "gemini": "Gemini (imagens)", "both": "os dois"}


class BridgeLinkView(BaseModel):
    id: str
    label: str
    origin: str
    created_at: str
    last_seen_at: str | None
    online: bool = Field(description=f"A extensão deu sinal nos últimos {ONLINE_SECONDS} s.")
    flow_open: bool | None = Field(description="A extensão viu um projeto do Flow aberto (último sinal).")
    flow_project: str | None = Field(
        default=None, description="Projeto do Flow aberto na extensão (último sinal)."
    )
    conta_flow: FlowAccount | None = None
    extension_version: str | None
    role: LinkRole = Field(
        default="both", description="Que fila este navegador atende: Flow (vídeos), Gemini (imagens) ou as duas."
    )
    browser: str | None = Field(default=None, description="Navegador informado pela extensão (Edge, Chrome).")
    conta_gemini: int | None = Field(default=None, description="Conta do Gemini do último pedido deste vínculo.")
    activity: str | None = Field(
        default=None, description="O que este vínculo está fazendo agora (envio do Flow ou imagem do Gemini)."
    )


class LinkRoleUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    role: LinkRole
    label: str | None = Field(default=None, min_length=1, max_length=80, description="Nome amigável do navegador.")


class BridgeRequestView(BaseModel):
    """Pedido de vínculo de uma extensão, esperando a pessoa autorizar ou recusar no estúdio."""

    id: str
    origin: str = Field(
        description="chrome-extension://<id> exato de quem pediu (confira em chrome://extensions)."
    )
    extension_id: str
    check_code: str = Field(description="O mesmo código aparece no painel da extensão que pediu.")
    label: str
    created_at: str
    expires_at: str


class BridgeStatus(BaseModel):
    links: list[BridgeLinkView]
    requests: list[BridgeRequestView] = Field(
        default_factory=list, description="Pedidos de vínculo esperando autorização (nenhum vincula sozinho)."
    )
    available: bool = Field(description="Alguma extensão vinculada deu sinal agora há pouco.")
    flow_open: bool = Field(description="E viu um projeto do Flow aberto.")


class PairingCode(BaseModel):
    code: str = Field(description="Digite na extensão. Vale uma vez, por pouco tempo.")
    expires_at: str


class PairRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=4, max_length=20)
    label: str = Field(default="Extensão AlterLife Flow", max_length=80)


class PairAsk(BaseModel):
    """A extensão pede vínculo sem código: nada é vinculado até a pessoa autorizar no estúdio."""

    model_config = ConfigDict(extra="forbid")

    label: str = Field(default="Extensão AlterLife Flow", max_length=80)


class PairPending(BaseModel):
    request_id: str
    secret: str = Field(
        description="Só a extensão que pediu recebe; é exigido para buscar o token (uma vez)."
    )
    check_code: str = Field(description="Mostre ao usuário: o mesmo código aparece no estúdio.")
    expires_at: str


class PairCollect(BaseModel):
    model_config = ConfigDict(extra="forbid")

    secret: str = Field(min_length=16, max_length=100)


class PairCollected(BaseModel):
    state: Literal["pending", "approved"]
    link_id: str | None = None
    token: str | None = Field(default=None, description="Entregue uma única vez, depois da autorização.")


class PairResult(BaseModel):
    link_id: str
    token: str = Field(description="Guardado só na extensão; o estúdio guarda o hash.")


class Heartbeat(BaseModel):
    model_config = ConfigDict(extra="forbid")

    flow_open: bool
    flow_project: str | None = Field(default=None, max_length=80)
    conta_flow: FlowAccount | None = None
    direitos_imagem: bool = False
    extension_version: str = Field(max_length=40)
    navegador: str | None = Field(default=None, max_length=40, description="Edge, Chrome… (lido pela extensão).")
    at_token: str | None = Field(default=None, max_length=4096)  # CSRF token do Flow, capturado pela extensão


# ------------------------------------------------------------------ conferência e fila


class QueueReference(BaseModel):
    """Referência aprovada que vai para o Flow com o item. O frame do vídeo original nunca entra aqui."""

    index: int
    reference_id: str
    reference_revision: int
    entity_id: str
    entity_name: str
    role: ReferenceRole
    role_label: str
    variant_name: str | None
    caption: str
    asset_id: str
    sha256: str
    file_ok: bool
    problem: str | None = None


class PreflightItem(BaseModel):
    block_id: str
    block_position: int
    block_title: str
    prompt_id: str | None
    prompt_revision: int | None
    text: str | None
    references: list[QueueReference]
    composition_frame_asset_id: str | None = Field(
        description="Frame do vídeo original (guia de enquadramento). Não é enviado ao Flow como identidade."
    )
    ok: bool
    problems: list[str] = Field(description="Por que o item não pode ir (e como resolver).")
    warnings: list[str]


class PreflightRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    block_ids: list[str] = Field(min_length=1, max_length=MAX_RUN_ITEMS)


class RunCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    block_ids: list[str] = Field(min_length=1, max_length=MAX_RUN_ITEMS)
    max_attempts: int = Field(
        default=2, ge=1, le=5, description="Tentativas por item, contando as repetições."
    )


class RunAction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["start", "pause", "stop"]
    expected_revision: int = Field(ge=1)
    confirm_spend: bool = Field(
        default=False,
        description="Iniciar/continuar exige a confirmação de que pode gastar créditos do Flow.",
    )
    transport: Transport | None = Field(
        default=None, description="Iniciar: quem envia, escolhido pela pessoa (extensão ou Chrome por CDP)."
    )
    flow_project: str | None = Field(
        default=None, min_length=1, max_length=80,
        description="Iniciar: o projeto do Flow que recebe os pedidos (nunca a primeira aba encontrada).",
    )  # fmt: skip


class ItemAction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["retry", "verify", "skip"]
    expected_revision: int = Field(ge=1, description="Revisão da fila.")


class AttemptView(BaseModel):
    id: str
    number: int
    file_stem: str = Field(
        description="AL-<código>-B<nn>_tentativa<n> (o nome do arquivo, não o texto do prompt)."
    )
    state: AttemptState
    state_label: str
    may_have_spent: bool
    message: str | None
    stage: str | None
    attached: list[dict[str, object]]
    result_ids: list[str]
    updated_at: str


class RunItemView(BaseModel):
    id: str
    item_code: str
    file_prefix: str
    block_id: str
    block_position: int | None
    block_title: str
    prompt_id: str
    prompt_revision: int
    state: ItemState
    label: str = Field(description="Situação curta para a pessoa.")
    blocked_reason: str | None
    references: list[QueueReference]
    attempts: list[AttemptView]
    actions: list[Literal["retry", "verify", "skip"]]


class RunView(BaseModel):
    id: str
    project_id: str
    export_id: str
    export_code: str
    status: RunStatus
    status_label: str
    pause_reason: str | None
    max_attempts: int
    revision: int
    transport: Transport | None = Field(default=None, description="Quem envia, escolhido ao iniciar.")
    flow_project: str | None = Field(default=None, description="Projeto do Flow escolhido ao iniciar.")
    items: list[RunItemView]
    created_at: str
    updated_at: str


# ------------------------------------------------------------------ protocolo da extensão


class BridgeReference(BaseModel):
    index: int
    entity_name: str
    role: ReferenceRole
    variant_name: str | None
    sha256: str
    url: str = Field(description="Caminho no estúdio para buscar os bytes (POST com o token da extensão).")


class BridgeTask(BaseModel):
    attempt_id: str
    run_id: str
    project_id: str
    export_id: str
    export_code: str
    item_code: str
    block_id: str
    prompt_id: str
    prompt_revision: int
    attempt_number: int
    file_stem: str
    media_kind: Literal["image"] = "image"
    text: str = Field(description="Texto do prompt, exatamente como aprovado. Sem prefixo nem metadados.")
    references: list[BridgeReference]
    submitted_at: str | None = None
    flow_project: str | None = None
    required_flow_project: str | None = Field(
        default=None,
        description="Projeto do Flow escolhido para a fila; o envio em outro projeto é recusado.",
    )
    baseline: list[str] = Field(default_factory=list)


class NextAction(BaseModel):
    action: Literal["wait", "send", "verify"]
    reason: str | None = None
    task: BridgeTask | None = None


class AttemptEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    state: Literal[
        "attaching", "ready_to_send", "sending", "sent", "generating", "failed", "uncertain", "error"
    ]
    message: str | None = Field(default=None, max_length=1000)
    attached: list[dict[str, str | int | None]] | None = Field(
        default=None, description="ready_to_send: o que a extensão confirmou anexado (índice e hash)."
    )
    flow_project: str | None = Field(default=None, max_length=80)
    baseline: list[str] | None = Field(default=None, max_length=5000)


class EventAnswer(BaseModel):
    ok: bool
    state: AttemptState
    abort: bool = Field(default=False, description="Não envie: algo mudou ou não foi confirmado.")
    message: str | None = None


class FlowCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=200, description="Identificador da mídia no Flow.")
    kind: Literal["image", "video"]
    prompt: str = Field(max_length=20_000)
    create_time: str | None = Field(default=None, max_length=60)
    workflow_id: str | None = Field(default=None, max_length=200)


class CandidateReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    candidates: list[FlowCandidate] = Field(max_length=5000)
    final: bool = Field(default=False, description="A extensão desistiu de esperar (tempo esgotado).")


class CandidateDecision(BaseModel):
    decision: Literal["wait", "download", "ambiguous", "uncertain"]
    names: list[str] = Field(
        default_factory=list, description="Mídias do Flow a recuperar e enviar ao estúdio."
    )
    message: str | None = None
    state: AttemptState


class DeliveredFile(BaseModel):
    result_id: str
    created: bool
    file_name: str
    remaining: int = Field(description="Mídias desta tentativa ainda sem arquivo no estúdio.")


# ------------------------------------------------------------------ Playwright CDP (sem extensão)


class PlaywrightStatus(BaseModel):
    """Status do modo de automação via Playwright CDP (alternativa à extensão)."""

    chrome_available: bool
    flow_open: bool
    project_id: str | None = Field(default=None, description="Só quando há exatamente um projeto aberto.")
    open_projects: list[str] = Field(
        default_factory=list,
        description="Projetos do Flow abertos no Chrome; a pessoa escolhe um ao iniciar a fila.",
    )
    worker_running: bool
    error: str | None = None
    how_to_enable: str = (
        "Abra o Chrome com: chrome.exe --remote-debugging-port=9222 --profile-directory=Default"
    )
