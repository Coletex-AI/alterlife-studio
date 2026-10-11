"""Fila de imagens no Flow a partir dos pacotes de imagens da Biblioteca — MODO DIRETO do Flow (Agente desligado).

Um item da fila é um item R<nn> de um pacote de imagens. A extensão AlterLife Flow, no navegador da pessoa e na sessão
que ela já abriu, usa a caixa da GRADE (não o assistente): lê o “Gatilho de configurações” (modo, modelo, formato,
quantidade) e o custo indicado, anexa as imagens de apoio na ordem, cola o texto inteiro do item, avisa o estúdio
imediatamente antes de clicar em “Iniciar geração” (clicar já gera e gasta), e depois olha só os blocos NOVOS da grade
(linha de base de antes do clique). Cada bloco novo é aberto no editor (/edit/<id>): o histórico precisa trazer o texto
COMPLETO e os anexos na quantidade e ordem pedidas; o arquivo é baixado pelo endereço efetivamente exibido. Cada
resultado vira uma tentativa do item (``AL-<código>-R<nn>_tentativa<k>``), “a revisar” na tela da cena. Nada é aprovado
sozinho; nada é enviado sem a pessoa iniciar a fila; nada é reenviado sozinho.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from .flow_capabilities import video_cost, video_model
from .flow_queue import FlowAccount

AssetRunStatus = Literal["ready", "queued", "turn", "running", "paused", "stopped", "done"]
AssetItemState = Literal["waiting", "retry", "skipped", "blocked", "finished"]
AssetAttemptState = Literal[
    "claimed", "checking", "attaching", "ready_to_send", "sending", "sent", "generating", "retrieving", "importing",
    "done", "failed", "uncertain", "error", "abandoned", "not_accepted",
]  # fmt: skip

MAX_ASSET_RUN_ITEMS = 20
# Antes de “sending” nada foi gasto; a partir dele a extensão pode ter clicado em “Iniciar geração”.
ASSET_PRE_SEND: frozenset[str] = frozenset({"claimed", "checking", "attaching", "ready_to_send"})
ASSET_IN_FLIGHT: frozenset[str] = frozenset({"sending", "sent", "generating", "retrieving", "importing"})
ASSET_FINAL: frozenset[str] = frozenset(
    {"done", "failed", "uncertain", "error", "abandoned", "not_accepted", "not_located"}
)

ASSET_ATTEMPT_LABELS: dict[str, str] = {
    "claimed": "na vez (nada enviado)",
    "checking": "conferindo as configurações da caixa",
    "attaching": "anexando as imagens de apoio",
    "ready_to_send": "pronto para enviar (nada enviado)",
    "sending": "enviando",
    "sent": "aceito pelo Flow",
    "generating": "gerando",
    "retrieving": "trazendo os resultados",
    "importing": "importando",
    "done": "concluído (a revisar)",
    "failed": "o Flow recusou ou falhou",
    "uncertain": "incerto",
    "error": "erro",
    "abandoned": "descartado antes de enviar",
    "not_accepted": "não aceito pelo Flow (nada enviado)",
    "not_located": "não localizada nesta busca (nada enviado)",
}
ASSET_RUN_LABELS: dict[str, str] = {
    "ready": "pronta (nada enviado)",
    "queued": "aguardando a vez (nada enviado)",
    "turn": "na vez: lendo a caixa do Flow (nada enviado)",
    "running": "em andamento",
    "paused": "pausada",
    "stopped": "parada",
    "done": "concluída",
}
# Vez global (F2-29): uma fila ativa por vez, entre todos os projetos. “queued” espera na ordem de chegada; “turn” é a
# vez dela, até a leitura sem envio feita NA VEZ decidir o início.
ASSET_TURN_STATES: frozenset[str] = frozenset({"queued", "turn"})
ASPECTS = ("16:9", "4:3", "1:1", "3:4", "9:16")
IMAGE_MODELS = ("Nano Banana Pro", "Nano Banana 2", "Nano Banana 2 Lite")


class FlowSettings(BaseModel):
    """Configurações da caixa da grade (modo direto). A extensão só LÊ e confere; nunca muda nem salva.

    Imagem: grátis em todos os modelos (informado pelo usuário em 03/10/2026). Vídeo: sempre **720p**, x1; o modelo e a
    duração escolhidos ao criar a fila definem o custo esperado (tabela em ``flow_capabilities``), conferido com o rótulo
    do Flow (“A geração vai usar N créditos”) antes de iniciar e antes de cada envio.
    """

    mode: Literal["Imagem", "Vídeo"] = "Imagem"
    video_mode: Literal["Frames", "Elementos"] | None = Field(
        default=None,
        description="Vídeo: vem do pacote (Elementos é o padrão dos pacotes novos desde 04/10/2026; Frames quando o "
        "pacote foi montado em Frames). Filas anteriores guardam o modo com que foram criadas.",
    )
    aspect: Literal["16:9", "4:3", "1:1", "3:4", "9:16"] = "9:16"
    count: int = Field(default=1, ge=1, le=4, description="Leitura/histórico x1 a x4; novos envios sempre x1.")
    model: str = Field(
        default="Nano Banana Pro", max_length=60, description="O mesmo das imagens já aprovadas."
    )
    resolution: Literal["720p"] | None = Field(default=None, description="Vídeo: sempre 720p.")
    duration_s: int | None = Field(default=None, ge=1, le=60, description="Vídeo: duração escolhida (s).")
    cost_credits: int | None = Field(
        default=None, ge=0, description="Custo esperado por envio (calculado: imagem 0; vídeo pela tabela)."
    )

    @model_validator(mode="after")
    def _video_rules(self) -> FlowSettings:
        if self.mode == "Imagem":
            if self.video_mode or self.resolution or self.duration_s:
                raise ValueError("Formato de vídeo, resolução e duração só valem para vídeo.")
            self.cost_credits = 0
            return self
        cap = video_model(self.model)
        if cap is None:
            raise ValueError(
                f"Modelo de vídeo desconhecido: {self.model}. Use Omni 1.1 Flash ou Veo 3.1 Lite/Fast/Quality."
            )
        if self.duration_s not in cap.durations_s:
            durations = ", ".join(f"{d} s" for d in cap.durations_s)
            raise ValueError(f"{cap.flow_label} tem {durations}; escolha uma dessas durações.")
        if self.count != 1:
            raise ValueError("Vídeo vai x1 (um envio por cena).")
        self.resolution = "720p"
        self.model = cap.flow_label
        self.cost_credits = video_cost(cap.flow_label, self.duration_s)
        return self


class AssetRunCreate(BaseModel):
    export_id: str
    item_codes: list[str] = Field(min_length=1, max_length=MAX_ASSET_RUN_ITEMS)
    max_attempts: int = Field(default=1, ge=1, le=3, description="Envios por item (cada envio traz x1).")
    expected: FlowSettings = Field(default_factory=FlowSettings)
    source: Literal["asset", "scene_image", "scene_video"] = Field(
        default="asset",
        description="asset: pacote de imagens da Biblioteca; scene_image: quadros das cenas; scene_video: vídeo das cenas.",
    )

    @model_validator(mode="after")
    def _source_matches_mode(self) -> AssetRunCreate:
        if self.expected.count != 1:
            raise ValueError("Envios do Flow são sempre x1: uma imagem por vez; refaça se der errado.")
        if (self.source == "scene_video") != (self.expected.mode == "Vídeo"):
            raise ValueError(
                "Vídeo das cenas pede o modo Vídeo; imagem (Biblioteca ou quadros) pede o modo Imagem."
            )
        return self


class AssetRunAction(BaseModel):
    action: Literal["start", "pause", "stop", "leave"] = Field(
        description="start: inicia ou, com outra fila ativa (de qualquer projeto), entra na vez global; leave: sai da "
        "espera (aguardando a vez ou na vez, antes de começar), sem enviar nada."
    )
    expected_revision: int = Field(ge=1)
    confirm_spend: bool = Field(
        default=False,
        description="Iniciar exige confirmar que a fila pode gastar créditos. Na espera, a confirmação vale para a "
        "vez desta fila, conferida pela leitura feita na vez.",
    )
    flow_project: str | None = Field(
        default=None, max_length=80, description="Projeto do Flow escolhido ao iniciar."
    )
    allow_copy: bool = Field(
        default=False,
        description="Se na vez a extensão estiver em outro projeto do Flow (conta ou projeto trocado), seguir no "
        "projeto aberto e subir de novo as imagens que faltam lá. Sem isto, a fila pausa com o motivo.",
    )


class AssetItemAction(BaseModel):
    action: Literal[
        "retry",
        "verify",
        "skip",
        "not_sent",
        "sent_by_hand",
        "note",
        "search_again",
        "allow_copy",
        "manual_pick",
        "search_result",
    ]
    expected_revision: int = Field(ge=1)
    index: int | None = Field(
        default=None,
        ge=0,
        description="Imagem do item (0 = a primeira) para procurar, copiar ou escolher à mão.",
    )
    term: str | None = Field(
        default=None, max_length=200, description="“search_again”: termo digitado para buscar no Flow."
    )
    note: str | None = Field(
        default=None,
        max_length=500,
        description="“note”: anotação no item (vale em qualquer estado; não envia).",
    )


class AssetResultView(BaseModel):
    file_name: str | None
    result_id: str | None = Field(
        default=None,
        description="Resultado importado desta opção (vínculo gravado na entrega); None = ainda não importada.",
    )
    edit_id: str | None = Field(
        description="Id do editor (/edit/<id>): abre o histórico; não identifica a versão."
    )
    file_id: str | None = Field(
        description="Id do arquivo exibido (/image/<uuid>): identifica a versão baixada."
    )
    sha256: str | None
    width: int | None
    height: int | None
    mime: str | None
    history_check: str | None
    contract: str | None = Field(
        default=None,
        description="Vídeo: o contrato conferido no arquivo (ffprobe): resolução, duração e áudio.",
    )


class AssetAttemptView(BaseModel):
    id: str
    conta_flow: FlowAccount | None = None
    number: int
    state: str
    state_label: str
    may_have_spent: bool
    message: str | None
    stage: str | None
    settings_seen: dict | None
    attached: list[dict] = Field(
        default_factory=list,
        description="Anexos conferidos na caixa: nome, id do arquivo e como entrou (projeto, soltar, colar…).",
    )
    results: list[AssetResultView] = Field(default_factory=list)
    timings: dict[str, str | None] = Field(
        default_factory=dict, description="Clique, aceitação, primeiro resultado, fim e downloads (ISO)."
    )
    updated_at: str


class AssetRunItemView(BaseModel):
    id: str
    conta_flow: FlowAccount | None = None
    item_code: str
    file_prefix: str
    label: str
    entity_name: str
    variant_name: str | None
    entity_id: str | None = None
    variant_id: str | None = None
    block_id: str | None = Field(default=None, description="Quadro ou vídeo da cena: o bloco (cena) do item.")
    block_position: int | None = None
    references: int
    state: str
    status_label: str
    blocked_reason: str | None
    blocked_code: str | None = Field(
        default=None,
        description="Código próprio do bloqueio, quando há (start_frame_not_approved: o quadro anexado não está "
        "aprovado agora; nada foi enviado).",
    )
    attempts: list[AssetAttemptView]
    actions: list[
        Literal[
            "retry",
            "verify",
            "skip",
            "not_sent",
            "sent_by_hand",
            "search_again",
            "allow_copy",
            "manual_pick",
            "search_result",
        ]
    ]
    recovery: dict | None = Field(
        default=None,
        description="Recuperação do item: não localizada (motivo, termos, candidatas), termos digitados, cópia "
        "autorizada (por quem, quando, consumida), escolha manual e a procura sem reenvio do resultado de um envio já "
        "aceito (``result_search``: tentativa, candidatos antigos fora da procura, situação e resultado encontrado).",
    )


class AssetTurnOutcome(BaseModel):
    code: str = Field(
        description="started (começou na vez), followed_open_project (começou no projeto aberto, com allow_copy), "
        "flow_project_changed / flow_settings_differ (pausada na vez; nada enviado), left (saiu da espera), stopped."
    )
    message: str
    at: str


class AssetTurnView(BaseModel):
    """O último pedido de vez desta fila (F2-29): quem pediu e quando; na espera, a posição."""

    waiting: bool = Field(description="Aguardando a vez agora.")
    position: int | None = Field(default=None, description="Na espera: 1 = a próxima a receber a vez.")
    waiting_total: int | None = None
    requested_at: str
    requested_by: str = Field(description="Quem pediu: o agente (cabeçalho X-Alterlife-Agente) ou a pessoa.")
    requested_kind: Literal["human", "agent"]
    allow_copy: bool
    flow_project: str | None = Field(default=None, description="Projeto do Flow escolhido ao pedir a vez.")
    granted_at: str | None = Field(default=None, description="Quando a vez chegou.")
    outcome: AssetTurnOutcome | None = None


class AssetRunView(BaseModel):
    id: str
    project_id: str
    export_id: str
    export_code: str
    source: Literal["asset", "scene_image", "scene_video"] = "asset"
    source_label: str = "pacote de imagens da Biblioteca"
    status: str
    status_label: str
    pause_reason: str | None
    max_attempts: int
    expected: FlowSettings
    flow_seen: dict | None = Field(
        default=None,
        description="Leitura prévia da caixa pela extensão, sem enviar: configurações e custo indicado.",
    )
    flow_seen_at: str | None = None
    flow_project: str | None
    conta_flow: FlowAccount | None = None
    human_wait: str | None = None
    revision: int
    items: list[AssetRunItemView]
    created_at: str
    updated_at: str
    turn: AssetTurnView | None = Field(
        default=None, description="Vez global do Flow: o último pedido (aguardando, na vez, ou o desfecho)."
    )


class FlowTurnEntry(BaseModel):
    run_id: str
    project_id: str
    project_name: str
    export_code: str
    source: str
    source_label: str
    status: str
    status_label: str
    revision: int
    position: int | None = Field(default=None, description="Na espera: 1 = a próxima.")
    requested_at: str | None = None
    requested_by: str | None = None
    requested_kind: Literal["human", "agent"] | None = None
    granted_at: str | None = None
    flow_project: str | None = None
    allow_copy: bool = False
    in_flight: bool = Field(default=False, description="Tem envio ainda sem resultado confirmado.")


class FlowTurnOverview(BaseModel):
    """A vez global do Flow: a fila ativa agora (de qualquer projeto) e as que aguardam, na ordem de chegada."""

    active: FlowTurnEntry | None
    active_note: str | None = None
    waiting: list[FlowTurnEntry]


class FlowDashboardEntry(FlowTurnEntry):
    pause_reason: str | None = None


class FlowDashboard(BaseModel):
    """Todas as filas abertas e contas observadas, sem limitar ao histórico recente de um projeto."""

    queues: list[FlowDashboardEntry]
    accounts: list[FlowAccount]


class KnownMedia(BaseModel):
    """Mídia do mesmo conteúdo já no projeto do Flow (id lido num anexo ou num resultado)."""

    file_id: str
    title: str | None = None
    origin: Literal["gerada", "enviada"]
    preferred: bool


class AssetMediaSeen(BaseModel):
    """Anexo confirmado na caixa: a mídia do Flow (id lido no anexo) e como entrou."""

    index: int = Field(ge=0)
    sha256: str = Field(min_length=64, max_length=64)
    file_id: str = Field(min_length=4, max_length=80)
    title: str | None = Field(default=None, max_length=300)
    how: Literal["enviada", "reusada", "escolha_manual"] = Field(
        description="enviada: subida NESTA tentativa (primeira vez ou cópia autorizada); reusada: candidata do "
        "seletor com id do grupo; escolha_manual: incluída à mão pela pessoa (id do grupo)."
    )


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
    slot: Literal["inicio", "fim"] | None = Field(
        default=None, description="Vídeo em Frames: o espaço da caixa (Início ou Fim) onde a imagem entra."
    )
    known_media: list[KnownMedia] = Field(
        default_factory=list,
        description="Mídias deste conteúdo já no projeto do Flow (a preferida primeiro).",
    )
    search_terms: list[str] = Field(
        default_factory=list, description="Termos digitados pela pessoa para buscar."
    )
    copy_allowed: bool = Field(
        default=False,
        description="Subir uma cópia nova desta imagem foi autorizado (registrado, ainda não usado).",
    )
    manual_pick: bool = Field(default=False, description="Esperar a pessoa incluir à mão (o id é conferido).")


class AssetBridgeTask(BaseModel):
    source: Literal["asset_item"] = "asset_item"
    mode: Literal["direto"] = "direto"
    queue_source: Literal["asset", "scene_image", "scene_video"] = "asset"
    media: Literal["image", "video"] = "image"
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
    expected: FlowSettings
    required_flow_project: str | None
    flow_project: str | None = None
    conta_flow: FlowAccount | None = None
    baseline: list[str] | None = Field(
        default=None, description="Blocos da grade antes do clique (já enviado)."
    )
    submitted_at: str | None = None
    accepted: bool = Field(default=False, description="O Flow já aceitou o envio (a caixa esvaziou)?")
    uncertain_after_enter: bool = Field(
        default=False,
        description="O Enter já foi tentado e os anexos mudaram sem sinal de aceite: o efeito é incerto. A procura não "
        "conclui “nada enviado” pela caixa; procura o resultado sem reenviar.",
    )
    previous_unsent: dict | None = Field(
        default=None,
        description="Tentativa anterior do item que ficou “não aceito” e ainda não foi conferida: antes de enviar, a "
        "extensão olha a grade desde a linha de base dela (attempt_id, number, baseline).",
    )


class AssetNextAction(BaseModel):
    action: Literal["wait", "probe", "send", "verify"]
    reason: str | None = None
    task: AssetBridgeTask | None = None
    probe_run_id: str | None = Field(
        default=None, description="“probe”: só ler a caixa (configurações e custo)."
    )
    expected: FlowSettings | None = None


class AssetProbe(BaseModel):
    """Leitura da caixa da grade, sem enviar nada."""

    settings_seen: dict | None = None
    conta_flow: FlowAccount | None = None
    agent_on: bool | None = Field(default=None, description="O Agente estava ligado na caixa?")
    cost_credits: int | None = Field(
        default=None, ge=0, description="Créditos indicados pelo Flow antes do envio."
    )
    cost_text: str | None = Field(default=None, max_length=200)
    message: str | None = Field(default=None, max_length=500)


class NotLocated(BaseModel):
    """A imagem com mídia conhecida no projeto do Flow não foi localizada NESTA busca (não prova que sumiu)."""

    index: int = Field(ge=0)
    reason: Literal[
        "limite", "sem_titulo", "sem_candidata", "falha_de_leitura", "escolha_manual_errada",
        "escolha_manual_sem_inclusao", "nenhuma_confere",
    ]  # fmt: skip
    terms: list[str] = Field(default_factory=list, max_length=10)
    candidates: list[dict] = Field(default_factory=list, max_length=10)


class AssetEvent(BaseModel):
    state: Literal["checking", "attaching", "ready_to_send", "sending", "sent", "generating", "failed", "uncertain",
                   "error", "not_accepted", "not_located", "enter_uncertain"]  # fmt: skip
    not_located: NotLocated | None = Field(
        default=None,
        description="“not_located”: qual imagem, o motivo, os termos e as candidatas conferidas.",
    )
    message: str | None = Field(default=None, max_length=1000)
    settings_seen: dict | None = Field(default=None, description="O que a extensão leu na caixa da grade.")
    agent_on: bool | None = None
    cost_credits: int | None = Field(
        default=None,
        ge=0,
        description="Créditos indicados pelo Flow agora (comparados com os mostrados ao iniciar).",
    )
    attached: list[dict] | None = Field(default=None, max_length=10)
    flow_project: str | None = Field(default=None, max_length=80)
    conta_flow: FlowAccount | None = None
    baseline: list[str] | None = Field(
        default=None, max_length=5000, description="Blocos da grade antes do clique."
    )


class AssetEventAnswer(BaseModel):
    ok: bool
    state: str
    abort: bool = Field(
        default=False, description="Não siga: algo mudou ou não foi confirmado. Nada é enviado."
    )
    message: str | None = None
    code: str | None = Field(default=None, description="Código próprio da recusa (ex.: start_frame_not_approved).")


class AssetResultSeen(BaseModel):
    """Um bloco NOVO da grade (fora da linha de base), como a extensão o viu ao abrir o editor."""

    key: str = Field(
        min_length=1, max_length=400, description="Identificador do bloco na grade (prévia, sem query)."
    )
    loaded: bool = True
    edit_id: str | None = Field(default=None, max_length=80)
    file_id: str | None = Field(default=None, max_length=80)
    history_text: str | None = Field(
        default=None, max_length=20_000, description="Texto COMPLETO do histórico."
    )
    history_ref_count: int | None = Field(default=None, ge=0)
    history_ref_ids: list[str] | None = Field(default=None, max_length=10)
    title: str | None = Field(
        default=None,
        max_length=300,
        description="Título do bloco na grade do Flow (rodapé), para buscar depois.",
    )


class AssetResultsReport(BaseModel):
    results: list[AssetResultSeen] = Field(max_length=8)
    conta_flow: FlowAccount | None = None
    done: bool = Field(
        default=False, description="Todos os blocos novos carregados, sem progresso nem falha."
    )
    final: bool = Field(default=False, description="A extensão desistiu de esperar (tempo esgotado).")
    failure: str | None = Field(
        default=None, max_length=1000, description="Recusa, cota, falha ou alerta visível."
    )


class AssetRecheck(BaseModel):
    """Conferência, antes de enviar de novo, da grade desde a tentativa anterior que ficou “não aceito”."""

    results: list[AssetResultSeen] = Field(default_factory=list, max_length=8)
    pending: int = Field(default=0, ge=0, description="Blocos novos ainda gerando.")
    new_tiles: int = Field(default=0, ge=0, description="Blocos novos desde a linha de base anterior.")


class AssetRecheckDecision(BaseModel):
    decision: Literal["send", "wait", "found"]
    message: str


class AssetResultsDecision(BaseModel):
    decision: Literal["wait", "download", "uncertain", "failed"]
    keys: list[str] = Field(default_factory=list)
    state: str
    message: str | None = None


class AssetBrowserDownload(BaseModel):
    """Vídeo baixado pelo navegador (menu “Baixar mídia” do Flow): o caminho no disco, lido pelo estúdio local."""

    path: str = Field(min_length=3, max_length=1000)
    option: str = Field(min_length=1, max_length=300)
    file_id: str | None = Field(default=None, max_length=80)


class AssetDelivered(BaseModel):
    file_name: str
    result_id: str
    created: bool
    remaining: int
    sha256: str
    width: int
    height: int
