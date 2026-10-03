"""Fila de imagens no Flow a partir dos pacotes de imagens da Biblioteca (tela de conversa do Flow, agente).

Um item da fila é um item R<nn> de um pacote de imagens. A extensão AlterLife Flow, no navegador da pessoa e na sessão
que ela já abriu, faz para cada item: confere as configurações do agente (só lê), anexa as imagens de apoio na ordem,
cola o texto inteiro do item, avisa o estúdio antes de enviar, envia, confirma (quando o agente pede) e traz TODAS as
opções da bolha de resposta logo depois da nossa mensagem, em arquivo inteiro. Cada opção vira uma tentativa do item
(``AL-<código>-R<nn>_tentativa<k>``), “a revisar” na tela da cena. Nada é aprovado sozinho; nada é enviado sem a
pessoa iniciar a fila.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

AssetRunStatus = Literal["ready", "running", "paused", "stopped", "done"]
AssetItemState = Literal["waiting", "retry", "skipped", "blocked", "finished"]
AssetAttemptState = Literal[
    "claimed", "checking", "attaching", "ready_to_send", "sending", "sent", "confirmed", "generating", "retrieving",
    "importing", "done", "failed", "uncertain", "error", "abandoned",
]  # fmt: skip

MAX_ASSET_RUN_ITEMS = 20
# Antes de “sending” nada foi gasto; a partir dele a extensão pode ter clicado em enviar.
ASSET_PRE_SEND: frozenset[str] = frozenset({"claimed", "checking", "attaching", "ready_to_send"})
ASSET_IN_FLIGHT: frozenset[str] = frozenset(
    {"sending", "sent", "confirmed", "generating", "retrieving", "importing"}
)
ASSET_FINAL: frozenset[str] = frozenset({"done", "failed", "uncertain", "error", "abandoned"})

ASSET_ATTEMPT_LABELS: dict[str, str] = {
    "claimed": "na vez (nada enviado)",
    "checking": "conferindo as configurações do agente",
    "attaching": "anexando as imagens de apoio",
    "ready_to_send": "pronto para enviar (nada enviado)",
    "sending": "enviando",
    "sent": "enviado",
    "confirmed": "geração confirmada",
    "generating": "gerando",
    "retrieving": "trazendo as opções",
    "importing": "importando",
    "done": "concluído (a revisar)",
    "failed": "o Flow recusou",
    "uncertain": "incerto",
    "error": "erro",
    "abandoned": "descartado antes de enviar",
}
ASSET_RUN_LABELS: dict[str, str] = {
    "ready": "pronta (nada enviado)",
    "running": "em andamento",
    "paused": "pausada",
    "stopped": "parada",
    "done": "concluída",
}
ASPECTS = ("16:9", "4:3", "1:1", "3:4", "9:16")
IMAGE_MODELS = ("Nano Banana Pro", "Nano Banana 2", "Nano Banana 2 Lite")


class AgentSettings(BaseModel):
    """Configurações do agente do Flow para imagem. A extensão só LÊ e confere; nunca muda nem salva."""

    aspect: Literal["16:9", "4:3", "1:1", "3:4", "9:16"] = "9:16"
    count: int = Field(default=2, ge=1, le=4, description="Quantidade por envio (x1 a x4).")
    model: str = Field(default="Nano Banana Pro", max_length=60)


class AssetRunCreate(BaseModel):
    export_id: str
    item_codes: list[str] = Field(min_length=1, max_length=MAX_ASSET_RUN_ITEMS)
    max_attempts: int = Field(
        default=1, ge=1, le=3, description="Envios por item (cada envio traz várias opções)."
    )
    expected: AgentSettings = Field(default_factory=AgentSettings)


class AssetRunAction(BaseModel):
    action: Literal["start", "pause", "stop"]
    expected_revision: int = Field(ge=1)
    confirm_spend: bool = Field(
        default=False, description="Iniciar exige confirmar que a fila pode gastar créditos."
    )
    flow_project: str | None = Field(
        default=None, max_length=80, description="Projeto do Flow escolhido ao iniciar."
    )


class AssetItemAction(BaseModel):
    action: Literal["retry", "verify", "skip"]
    expected_revision: int = Field(ge=1)


class AssetAttemptView(BaseModel):
    id: str
    number: int
    state: str
    state_label: str
    may_have_spent: bool
    message: str | None
    stage: str | None
    settings_seen: dict | None
    files: list[str] = Field(default_factory=list, description="Arquivos importados desta tentativa.")
    updated_at: str


class AssetRunItemView(BaseModel):
    id: str
    item_code: str
    file_prefix: str
    label: str
    entity_name: str
    variant_name: str | None
    state: str
    status_label: str
    blocked_reason: str | None
    attempts: list[AssetAttemptView]
    actions: list[Literal["retry", "verify", "skip"]]


class AssetRunView(BaseModel):
    id: str
    project_id: str
    export_id: str
    export_code: str
    status: str
    status_label: str
    pause_reason: str | None
    max_attempts: int
    expected: AgentSettings
    flow_project: str | None
    revision: int
    items: list[AssetRunItemView]
    created_at: str
    updated_at: str


class AssetBridgeReference(BaseModel):
    index: int
    entity_name: str
    variant_name: str | None
    role_label: str
    sha256: str
    upload_name: str = Field(
        description="Nome do arquivo no Flow: inclui o hash do conteúdo (reaproveitar sem trocar)."
    )
    url: str


class AssetBridgeTask(BaseModel):
    source: Literal["asset_item"] = "asset_item"
    attempt_id: str
    run_id: str
    project_id: str
    export_code: str
    item_code: str
    file_prefix: str
    label: str
    attempt_number: int
    text: str = Field(description="Texto inteiro do item do pacote, como está. Sem prefixo nem metadados.")
    references: list[AssetBridgeReference]
    expected: AgentSettings
    required_flow_project: str | None
    flow_project: str | None = None
    user_messages_before: int | None = None
    submitted_at: str | None = None


class AssetNextAction(BaseModel):
    action: Literal["wait", "send", "verify"]
    reason: str | None = None
    task: AssetBridgeTask | None = None


class AssetEvent(BaseModel):
    state: Literal["checking", "attaching", "ready_to_send", "sending", "sent", "confirmed", "generating", "failed",
                   "uncertain", "error"]  # fmt: skip
    message: str | None = Field(default=None, max_length=1000)
    settings_seen: dict | None = Field(
        default=None, description="O que a extensão leu nas configurações do agente."
    )
    attached: list[dict] | None = Field(default=None, max_length=10)
    flow_project: str | None = Field(default=None, max_length=80)
    user_messages_before: int | None = Field(default=None, ge=0)


class AssetEventAnswer(BaseModel):
    ok: bool
    state: str
    abort: bool = Field(
        default=False, description="Não siga: algo mudou ou não foi confirmado. Nada é enviado."
    )
    message: str | None = None


class AssetOption(BaseModel):
    key: str = Field(
        min_length=1, max_length=400, description="Identificador da opção (caminho da prévia, sem query)."
    )
    alt: str | None = Field(default=None, max_length=200)
    history: Literal["confere", "difere", "indisponivel"] = Field(
        default="indisponivel",
        description="Segunda prova: o histórico da página da mídia (só lido) começa com o nosso texto?",
    )
    media_id: str | None = Field(default=None, max_length=80)


class AssetOptionsReport(BaseModel):
    """As opções da bolha de resposta logo depois da nossa mensagem (a extensão não olha o resto da conversa)."""

    options: list[AssetOption] = Field(max_length=8)
    agent_done: bool = Field(
        default=False, description="O agente terminou a resposta (não está mais gerando)."
    )
    final: bool = Field(default=False, description="A extensão desistiu de esperar (tempo esgotado).")
    agent_text: str | None = Field(default=None, max_length=2000, description="Texto da resposta do agente.")


class AssetOptionsDecision(BaseModel):
    decision: Literal["wait", "download", "uncertain"]
    keys: list[str] = Field(default_factory=list)
    state: str
    message: str | None = None


class AssetDelivered(BaseModel):
    file_name: str
    result_id: str
    created: bool
    remaining: int
