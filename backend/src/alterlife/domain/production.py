"""Produção (etapa 5): pacote para gerar no Flow e os resultados que voltam. Nada aqui gera mídia.

A exportação leva só prompts aprovados na revisão atual, com um manifesto que liga cada item à revisão exata do
prompt, do bloco e das referências. O resultado importado é associado a um item pelo código no nome do arquivo
ou pela escolha da pessoa; só ela aprova ou rejeita, e um resultado de prompt que mudou depois fica desatualizado.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..production.returns import CriterionIn, IdentityCheck, IdentityCheckIn, ResultStages, TaskRequirements

MediaKind = Literal["image", "video"]
Association = Literal["matched", "chosen", "unassigned"]
ResultStatus = Literal["needs_review", "approved", "rejected", "superseded"]

FLOW_EXPORT_FORMAT = "alterlife.flow_export/1"
RESULT_STATUS_LABELS: dict[str, str] = {
    "needs_review": "a revisar",
    "approved": "aprovado",
    "rejected": "rejeitado",
    "superseded": "substituído",
}
MEDIA_KIND_LABELS: dict[str, str] = {"image": "imagem", "video": "vídeo"}


class ExportedReference(BaseModel):
    reference_id: str
    reference_revision: int
    entity_id: str
    entity_name: str
    entity_revision: int
    variant_name: str | None = None
    asset_id: str
    sha256: str
    caption: str = ""
    role_label: str = Field(default="", description="Função da imagem na geração, ex.: “Personagem: Maria”.")
    use: str = Field(
        default="aparencia",
        description="aparencia: imagem da aparência da cena | apoio_identidade: imagem de outra aparência, só apoio.",
    )
    appearance_of: str | None = Field(
        default=None, description="De que aparência é a imagem (“principal” ou o nome da aparência)."
    )
    file: str | None = Field(
        default=None, description="Caminho dentro do pacote (ausente se o arquivo faltou)."
    )


class PinnedFrame(BaseModel):
    """Quadro da cena fixado no pacote, na versão exata (resultado, tentativa da fila, decisão)."""

    role: Literal["inicio", "fim"]
    result_id: str
    sha256: str
    export_code: str = Field(description="Pacote do quadro que gerou este resultado.")
    item_code: str
    attempt_id: str | None = Field(
        default=None, description="Tentativa da fila que trouxe o resultado (se veio da fila)."
    )
    decided_at: str | None = None
    decided_by: str | None = None
    decision: str = Field(description="Situação do resultado ao montar o pacote (approved).")
    review: str | None = Field(
        default=None, description="Etapa da revisão ao montar (aprovado, provisório…), quando registrada."
    )
    continuation: dict[str, Any] | None = Field(
        default=None,
        description="F2-34: o quadro é o último quadro nítido do vídeo de outra cena (cena, resultado, instante e "
        "sha256 do vídeo de origem): o vídeo desta cena continua exatamente dele, sem corte.",
    )


class FlowExportItem(BaseModel):
    reference_mode: str = Field(
        default="nao_avaliado",
        description="completo | parcial | texto | sem_personagens: personagens com imagem de identidade no pacote.",
    )
    identity_gaps: list[str] = Field(
        default_factory=list, description="Personagens que vão só pelo texto (e por quê)."
    )
    appearance_references: list[dict] = Field(
        default_factory=list,
        description="Aparências sem imagem própria: a decisão sobre a imagem principal (apoio, remover, preparar), quem e quando.",
    )
    visual_consistency: str = Field(
        default="nao_validada",
        description="O estúdio não valida consistência visual: só o resultado gerado e revisado.",
    )
    duration_fit: dict | None = Field(
        default=None, description="A cena cabe no clipe do modelo? Opções se não."
    )
    stale_reason: str | None = Field(
        default=None, description="O prompt mudou ou perdeu a aprovação depois desta exportação."
    )
    code: str = Field(description="Código do item (ex.: B03).")
    file_prefix: str = Field(description="Prefixo para nomear o arquivo gerado (ex.: AL-3f9a2c-B03).")
    block_id: str
    block_position: int
    block_revision: int
    block_title: str
    prompt_id: str
    prompt_revision: int
    planned_duration_us: int
    text: str
    reference_versions: list[ExportedReference]
    excluded_references: list[ExportedReference] = Field(
        default_factory=list,
        description="Escolhidas no prompt, mas fora desta operação pelo limite do modelo.",
    )
    reference_warnings: list[str] = Field(default_factory=list)
    composition_frame: str | None = Field(
        default=None,
        description="Frame do vídeo original como guia de enquadramento (observação, não adaptação).",
    )
    pinned_frames: list[PinnedFrame] = Field(
        default_factory=list,
        description="Quadros fixados no pacote (vídeo: o inicial e, em Frames, o final; quadro final: o inicial de "
        "partida). Vazio nos pacotes anteriores a 04/10/2026.",
    )
    text_changes: list[str] = Field(
        default_factory=list,
        description="Transformações registradas do texto aprovado para este pacote (ex.: vídeo em Elementos — "
        "abertura aprovada; declarações de apoio retiradas porque a imagem não vai anexada).",
    )
    video_reference_choice: dict | None = Field(
        default=None,
        description="Elementos: de onde veio a escolha das imagens do vídeo (manual ou regra padrão do agente, quem, "
        "revisão e motivos). null = sem escolha (só o Quadro A) ou outro tipo de pacote.",
    )


class SkippedBlock(BaseModel):
    block_id: str
    block_position: int
    block_title: str
    reason: str


class FlowExportView(BaseModel):
    id: str
    project_id: str
    code: str
    media_kind: MediaKind
    created_at: str
    actor: str
    items: list[FlowExportItem]
    skipped: list[SkippedBlock]
    package_sha256: str
    mode: Literal["reconstruction", "adaptation"] = "reconstruction"
    flow_model: dict[str, Any] | None = Field(
        default=None,
        description="Modelo/modalidade do Flow para o qual o pacote foi montado (e o limite usado).",
    )
    note: str = "Pacote para gerar fora do estúdio: nada foi gerado e nenhum crédito foi gasto."
    superseded_by: str | None = Field(
        default=None,
        description="Pacote mais novo que cobre todos os itens atuais deste: não use este para gerar.",
    )
    superseded_by_code: str | None = None
    superseded_at: str | None = None
    frame: Literal["inicio", "fim"] | None = Field(
        default=None,
        description="Pacote de QUADRO da cena (início ou fim), para o vídeo em Frames; o resultado aprovado não é o "
        "resultado final da cena nem entra na montagem.",
    )
    video_mode: Literal["Frames", "Elementos"] | None = Field(
        default=None,
        description="Vídeo: modo registrado no pacote (o texto de Elementos tem abertura própria).",
    )
    video_mode_origin: Literal["pacote", "fila", "filas_divergentes", "sem_registro"] | None = Field(
        default=None,
        description="pacote: escolhido ao montar; fila: pacotes anteriores, pelo modo das filas; filas_divergentes e "
        "sem_registro: pacotes anteriores sem modo único — sinalizados.",
    )
    continuation: dict[str, Any] | None = Field(
        default=None,
        description="F2-34: pacote de quadro registrado pelo “continuar deste vídeo” (o quadro foi extraído do vídeo "
        "de outra cena): não vai ao Flow, nada a gerar.",
    )


CheckStatus = Literal["ok", "falta", "diverge", "impedimento"]


class PackageCheckEntry(BaseModel):
    """Um item conferido do pacote, com o trecho exato esperado e o encontrado."""

    key: str
    label: str
    status: CheckStatus
    expected: str | None = None
    found: str | None = None
    detail: str = ""


class PackageItemCheck(BaseModel):
    item_code: str
    file_prefix: str
    block_position: int
    prompt_id: str
    prompt_revision: int
    status: CheckStatus = Field(description="O pior dos itens: impedimento > diverge > falta > ok.")
    entries: list[PackageCheckEntry]
    warnings: list[str] = Field(
        default_factory=list, description="Avisos do pacote para este item, como estão no manifesto."
    )


class FlowPackageCheck(BaseModel):
    """Conferência de um pacote de VÍDEO exportado contra o roteiro aprovado, pelo texto exato do zip (o que vai ao
    Flow). Só leitura: não grava, não gera, não envia."""

    export_id: str
    code: str
    video_mode: str | None
    flow_model: str | None
    package_sha256: str
    package_file: CheckStatus = Field(description="O zip existe e o SHA-256 confere com o registrado.")
    status: CheckStatus
    items: list[PackageItemCheck]


class FlowExportCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    media_kind: MediaKind = "video"
    block_ids: list[str] | None = Field(
        default=None, description="Só estes blocos; vazio = todos os aprovados."
    )
    model: str | None = Field(
        default=None,
        max_length=40,
        description="Modelo/modalidade do Flow (ex.: video-omni); define quantas imagens vão. Vazio = não informado.",
    )
    mode: Literal["reconstruction", "adaptation"] = Field(
        default="reconstruction",
        description=(
            "reconstruction: refaz o vídeo original (o frame original vai como guia de enquadramento). adaptation: "
            "história nova com assets próprios — sem frame nem recortes do vídeo original no pacote."
        ),
    )
    requirements: TaskRequirements | None = Field(
        default=None,
        description="Exigências do arquivo nesta tarefa (resolução exata, duração máxima), quando o executor as tem. "
        "Vão no manifesto e no prompts.txt; o resultado fora delas fica não conforme. Vazio = nada exigido.",
    )
    duration_strategies: dict[str, Literal["adaptar", "dividir"]] = Field(
        default_factory=dict,
        description="Bloco → estratégia confirmada agora para a duração planejada diferente da cena (adaptar o "
        "ritmo ou dividir). Sem decisão, a exportação dessa cena é recusada.",
    )
    frame: Literal["inicio", "fim"] | None = Field(
        default=None,
        description="Só imagem: o QUADRO inicial (ou final) da cena, como imagem parada, a partir do prompt aprovado "
        "(o instante de “Começa:”/“Termina:” e o enquadramento). O aprovado vai como Início/Fim do vídeo em Frames.",
    )

    video_mode: Literal["Frames", "Elementos"] | None = Field(
        default=None,
        description="Só vídeo: Elementos (padrão: o quadro inicial aprovado é a referência principal) ou Frames "
        "(quadro inicial E final aprovados como Início e Fim).",
    )

    @model_validator(mode="after")
    def _frame_only_image(self) -> FlowExportCreate:
        if self.frame is not None and self.media_kind != "image":
            raise ValueError("Quadro inicial/final é um pacote de imagem.")
        if self.video_mode is not None and self.media_kind != "video":
            raise ValueError("Frames/Elementos só vale para pacote de vídeo.")
        return self


class GenerationResultView(BaseModel):
    id: str
    project_id: str
    media_kind: MediaKind
    original_name: str | None
    mime_type: str
    sha256: str
    size_bytes: int
    duration_us: int | None
    width: int | None
    height: int | None
    has_audio: bool | None
    speech_end_us: int | None = Field(
        default=None,
        description="Onde termina a última fala do vídeo (medida ao importar); None = não medida.",
    )
    media_check: Literal["ok", "invalid", "unchecked"] = Field(
        description="ok = conferido; invalid = arquivo inválido (não pode ser aprovado); unchecked = a ferramenta "
        "faltou (é conferido de novo ao aprovar)."
    )
    media_problem: str | None
    export_id: str | None
    export_code: str | None
    item_code: str | None
    block_id: str | None
    block_position: int | None = Field(
        description="Posição atual do bloco (None se o bloco não existe mais)."
    )
    prompt_id: str | None
    prompt_revision: int | None
    planned_duration_us: int | None
    duration_delta_us: int | None = Field(
        description="Duração do vídeo menos a planejada (negativo = mais curto)."
    )
    association: Association
    association_note: str | None
    status: ResultStatus
    status_label: str
    stale: bool = Field(description="O prompt mudou (ou perdeu a aprovação) depois da exportação deste item.")
    stale_reason: str | None
    competing: int = Field(description="Outros resultados ainda válidos (não rejeitados) para o mesmo bloco.")
    revision: int
    decided_by: str | None
    decided_at: str | None
    decision_note: str | None
    created_at: str
    decided_kind: str | None = Field(
        default=None, description="human | agent | None (decisão anterior a 0025: tipo não registrado)."
    )
    frame: Literal["inicio", "fim"] | None = Field(
        default=None,
        description="Resultado de um pacote de QUADRO da cena (início ou fim), não o resultado final.",
    )
    audio_default: str | None = Field(
        default=None,
        description="Política de áudio padrão na montagem: preserve (resultados novos) ou None/mute (anteriores).",
    )
    stages: ResultStages | None = Field(
        default=None, description="Recebido, verificação técnica e revisão audiovisual, separados."
    )


class ResultImported(BaseModel):
    result: GenerationResultView
    created: bool = Field(description="Falso quando o mesmo arquivo já tinha sido importado.")


class ResultAssign(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    export_id: str
    item_code: str = Field(min_length=1, max_length=10)


class VideoReviewFinding(BaseModel):
    model_config = ConfigDict(extra="forbid")
    time_us: int = Field(ge=0)
    frame_id: str = Field(min_length=1)
    category: Literal["identidade/rosto", "gênero", "roupa", "continuidade", "cenário", "gancho 0–2 s", "boca/fala", "artefato"]
    confidence: float = Field(ge=0, le=1)
    observation: str = Field(min_length=1, max_length=500)


class ResultReviewProposal(BaseModel):
    """Parecer do agente, sem transição do estado de aprovação nem reenvio."""

    model_config = ConfigDict(extra="forbid")
    expected_revision: int = Field(ge=1)
    recommendation: Literal["accept", "redo", "advisory"] = "advisory"
    rationale: str = Field(min_length=1, max_length=1000)
    frames_viewed: list[str] = Field(min_length=1)
    findings: list[VideoReviewFinding] = Field(default_factory=list, max_length=12)
    limitations: list[str] = Field(default_factory=list, max_length=20)
    request_id: str | None = None


class ResultDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    decision: Literal["approved", "provisional", "rejected"] = Field(
        description="approved: revisão audiovisual concluída (todos os critérios avaliados); provisional: uso "
        "provisório com nota (entra na montagem, mas não conta como validado); rejected."
    )
    note: str | None = Field(default=None, max_length=1000)
    replace: bool = Field(
        default=False,
        description="Aprovar mesmo havendo outro aprovado para o bloco (o outro vira substituído).",
    )
    criteria: dict[str, CriterionIn] = Field(
        default_factory=dict,
        description="Critérios da revisão audiovisual; os omitidos ficam “não avaliado” (pendentes).",
    )
    identity: list[IdentityCheckIn] = Field(
        default_factory=list,
        max_length=30,
        description="Imagem de cena (quadro A/B): conferência de identidade de CADA personagem do elenco contra a "
        "referência aprovada dele (ok/falha + nota). Obrigatória para aprovar ou usar em provisório (F2-24); "
        "veja GET /api/flow-results/{id}/identity.",
    )


class IdentityReference(BaseModel):
    reference_id: str
    asset_id: str
    sha256: str
    caption: str = ""
    appearance: str | None = Field(default=None, description="De que aparência é a imagem (ou “principal”).")
    in_package: bool = Field(description="A imagem foi anexada ao pacote que gerou este quadro.")
    url: str = Field(description="Conteúdo da imagem (GET).")


class IdentityCharacter(BaseModel):
    entity_id: str
    entity_name: str
    variant_name: str | None = None
    references: list[IdentityReference] = Field(
        description="Referência(s) aprovada(s) do personagem: as anexadas ao pacote do quadro; sem nenhuma anexada, "
        "as da revisão do roteiro."
    )
    check: IdentityCheck | None = Field(default=None, description="Conferência registrada na decisão atual.")


class IdentitySheet(BaseModel):
    """Folha de identidade de um resultado de imagem da cena (F2-24): o quadro e a referência aprovada de cada
    personagem do elenco, lado a lado. Só leitura."""

    result_id: str
    project_id: str
    block_id: str | None
    block_position: int | None
    frame: Literal["inicio", "fim"] | None
    media_kind: MediaKind
    status: ResultStatus
    result_url: str
    sheet_url: str = Field(description="A composição (JPEG): o quadro à esquerda e as referências, na ordem do elenco.")
    required: bool = Field(description="Aprovar este resultado exige a conferência (imagem de cena com personagens).")
    characters: list[IdentityCharacter]
    complete: bool = Field(description="A decisão atual registra a conferência de todos os personagens.")
    passed: bool = Field(description="Completa e sem falha (ou não exigida).")
    approved_now: bool = Field(
        description="Aprovado agora: aprovado, o aprovado vigente da cena para este quadro e não desatualizado."
    )
    problem: str | None = Field(default=None, description="Por que não está aprovado agora.")
    checklist: str = Field(description="O que conferir, por personagem.")
