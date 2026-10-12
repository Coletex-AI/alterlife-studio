"""Montagem (etapa 6): linha do tempo canônica, prévia MP4 e pacote para o CapCut. Nada aqui gera mídia nova
por modelo: a prévia só junta o que a pessoa aprovou, por cima do áudio original.

A linha do tempo segue os blocos atuais (tempos do vídeo original) com o **áudio original inteiro** como fonte de
fala. Cada bloco recebe o resultado aprovado dele; o que falta, o que é curto demais e o que deixaria fala sem
imagem aparece como pendência. O áudio do vídeo gerado vem **mudo por padrão**; a pessoa pode liberar por bloco.
A fala nunca é esticada nem cortada.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from .continuation import ClipJoin

CAPCUT_FORMAT = "alterlife.capcut_package/1"
INCOMPLETE_LABEL = "prévia incompleta"

ClipStatus = Literal["ready", "short", "missing", "stale", "unusable"]
AudioPolicy = Literal["mute", "generated", "preserve"]
IssueKind = Literal[
    "missing",
    "stale",
    "file_missing",
    "invalid_media",
    "short",
    "speech_uncovered",
    "speech_cut",
    "double_voice",
    "image_still",
    "coverage",
    "speech_crosses",
    # obra autoral (Fase 2): só no ramo autoral da linha do tempo
    "no_audio",
    "speech_unmeasured",
    "trimmed",
    "new_junction",
    "filled",
    "sound_declared",
    # montagem fina (corte e ganho por cena): só no ramo autoral
    "edited",
    "edit_not_applied",
]
Severity = Literal["conflict", "warning", "info"]
OutputKind = Literal["preview", "capcut", "final", "final_mp4", "segment_final", "segment_final_mp4"]
DecisionKind = Literal["fill_freeze", "fill_black", "not_speech_after", "speech_checked"]
DECISION_LABELS: dict[str, str] = {
    "fill_freeze": "congelar o último quadro",
    "fill_black": "deixar preto",
    "not_speech_after": "o som depois de X não é fala",
    "speech_checked": "conferido: a fala cabe",
}
AUTHORED_AUDIO_LABEL = "Áudio dos vídeos gerados (obra autoral, sem vídeo original)"
X_STEP_US = 10_000  # “o som depois de X”: X em µs relativos ao início do clipe, arredondado para 10 ms

# Montagem fina (corte de entrada/saída e ganho por cena; plano de 06/10/2026, aceito em 628defa).
FRAME_RATE = 30  # a grade da saída: entrada e saída são guardadas em quadros inteiros a 30 fps
MIN_EDIT_FRAMES = 15  # 0,5 s
GAIN_MIN_TENTHS_DB, GAIN_MAX_TENTHS_DB, GAIN_STEP_TENTHS_DB = -240, 120, 5  # −24 a +12 dB, passos de 0,5 dB
HEADROOM_DBFS = -1.0  # teto para AUMENTAR o ganho, pelo pico de amostra medido (não é true peak)
NEAR_EDGE_US = 200_000  # fala planejada a menos disto de uma borda: só aviso
MIN_SOUND_RUN_US = 100_000  # som (energia) retirado que pede confirmação
EditAction = Literal["set", "restore"]
FileState = Literal["ok", "ausente", "alterado", "ilegivel"]

CLIP_STATUS_LABELS: dict[str, str] = {
    "ready": "pronto",
    "short": "mais curto que o bloco",
    "missing": "sem resultado aprovado",
    "stale": "resultado desatualizado",
    "unusable": "arquivo ausente ou inválido",
}
# Só estes entram na prévia e no pacote; os demais viram preto na prévia e ficam fora do pacote.
USABLE_STATUSES: frozenset[str] = frozenset({"ready", "short"})
PreviewAudioMode = Literal["original", "adaptation"]
PREVIEW_AUDIO_LABELS: dict[str, str] = {
    "original": "áudio original inteiro (padrão)",
    "adaptation": "só o áudio da adaptação (sem o áudio original)",
}

AUDIO_POLICY_LABELS: dict[str, str] = {
    "mute": "áudio do vídeo mudo (fica o áudio original)",
    "generated": "áudio do vídeo somado ao original (risco de dupla voz)",
    "preserve": "áudio aprovado do vídeo, no lugar do original neste bloco",
}


class TimelineIssue(BaseModel):
    kind: IssueKind
    severity: Severity = Field(description="conflict e warning impedem marcar como final; info só avisa.")
    block_id: str | None
    block_position: int | None
    message: str
    options: list[str] = Field(
        default_factory=list, description="Saídas editoriais possíveis (a pessoa decide)."
    )


class DecisionInputs(BaseModel):
    """Impressão dos insumos de uma decisão por bloco (MF4): ela só vale enquanto todos forem iguais aos de agora.
    Nenhum campo depende da posição do bloco na obra (deslocar a cena preserva a decisão)."""

    result_id: str
    result_revision: int
    result_sha256: str
    review_state: str | None = Field(description="Modo da revisão audiovisual do resultado (concluído ou provisório).")
    block_duration_us: int
    clip_duration_us: int | None
    measure_sha256: str | None = Field(description="Hash da classificação do som usada (MF1).")
    content_sha256: str = Field(description="Conteúdo da cena no roteiro aprovado, com as falas e tempos relativos.")
    cut_key: str | None = Field(
        default=None, description="Corte de montagem vigente quando decidiu (“12-141”, em quadros); None = sem corte."
    )


class BlockDecisionView(BaseModel):
    id: str
    block_id: str
    kind: DecisionKind
    label: str
    value_us: int | None
    note: str | None
    actor: str
    actor_kind: str
    created_at: str
    superseded_at: str | None
    valid: bool = Field(description="Vigente e com os insumos iguais aos de agora.")
    invalid_reason: str | None = Field(default=None, description="Por que deixou de valer (fica no histórico).")
    inputs: DecisionInputs


class BlockDecisionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: DecisionKind
    value_us: int | None = Field(
        default=None, description="Só em not_speech_after: µs relativos ao início do clipe (0 a duração do clipe)."
    )
    note: str | None = Field(default=None, max_length=500)
    expected_timeline_sha256: str = Field(min_length=64, max_length=64)


class JunctionView(BaseModel):
    """Emenda nova (obra autoral): dois clipes vizinhos agora que nunca foram aprovados vizinhos."""

    key: str = Field(description="“c01>c03”: chave da cena de antes e da de depois.")
    before_block_id: str
    after_block_id: str
    before_position: int
    after_position: int
    message: str
    reason: Literal["ordem", "corte"] = Field(
        default="ordem", description="ordem: vizinhos nunca aprovados juntos; corte: a passagem mudou por um corte."
    )


class EditRisk(BaseModel):
    """Risco de uma proposta de corte que exige confirmação exata (com nota) para ESTA proposta (MF-P1)."""

    key: str = Field(description="“fala:<chave da fala>”, “som:inicio” ou “som:fim”.")
    kind: Literal["speech_planned", "sound_removed"]
    message: str


class IntervalMeasure(BaseModel):
    """Medição do trecho proposto: pico de amostra (``volumedetect``; não é true peak) e som (energia) retirado."""

    version: int = 1
    file_sha256: str
    in_us: int
    out_us: int
    peak_dbfs: float | None = None
    head_sound_us: int | None = None
    tail_sound_us: int | None = None
    reason: str | None = Field(default=None, description="Por que não mediu (sem trilha, sem FFmpeg, falha).")


class ClipEditProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_in_us: int | None = Field(default=None, description="Ausente = 0 (ou sem corte, se os dois faltarem).")
    source_out_us: int | None = Field(default=None, description="Ausente = o fim usado hoje.")
    # MF-I4: finito e na faixa ANTES de qualquer conta (1e308, 1e400, NaN → 422 de validação, nunca 500)
    gain_db: float = Field(
        default=0.0, ge=-24.0, le=12.0, allow_inf_nan=False, description="Múltiplo de 0,5, de −24 a +12; 0 = neutro."
    )
    audio_shift_us: int = Field(default=0, ge=-750_000, le=750_000, description="Deslocamento reversível do áudio; negativo adianta.")


class ClipEditIn(ClipEditProposal):
    action: EditAction = "set"
    note: str | None = Field(default=None, max_length=500)
    acknowledged_risks: list[str] = Field(default_factory=list, max_length=100)
    expected_timeline_sha256: str = Field(min_length=64, max_length=64)
    base_edit_id: str | None = Field(default=None, description="O ajuste vigente que a pessoa viu (None = nenhum).")
    expected_proposal_sha256: str | None = Field(
        default=None, min_length=64, max_length=64,
        description="MF-P1: obrigatório em set (o proposal_sha256 do check da proposta de agora); ignorado em restore.",
    )  # fmt: skip


class ClipEditCheck(BaseModel):
    ok: bool
    proposal_sha256: str | None = Field(description="Proposta normalizada + insumos vistos + medição (MF-P1).")
    timeline_sha256: str
    base_edit_id: str | None
    problems: list[str] = Field(description="O que impede gravar (limites, ganho).")
    codes: list[str] = Field(default_factory=list, description="Códigos dos problemas (edit_invalid, gain_clips…).")
    in_frame: int | None
    out_frame: int | None
    source_in_us: int
    source_out_us: int
    planned_duration_us: int
    source_duration_us: int
    montage_duration_us: int
    removed_head_us: int
    removed_tail_us: int
    gain_tenths_db: int
    gain_max_by_peak_db: float | None = Field(description="Teto para AUMENTAR, pelo pico de amostra medido.")
    peak_dbfs: float | None = Field(description="Pico de amostra do trecho (não é true peak).")
    source_above_ceiling: bool
    risks: list[EditRisk]
    notices: list[str]
    measure: IntervalMeasure | None


class ClipEditView(BaseModel):
    id: str
    block_id: str
    action: EditAction
    in_frame: int | None
    out_frame: int | None
    source_in_us: int | None
    source_out_us: int | None
    gain_db: float | None
    audio_shift_us: int = 0
    note: str | None
    acknowledged_risks: list[str]
    actor: str
    actor_kind: str
    created_at: str
    superseded_at: str | None
    applied: bool = Field(description="É o vigente e se aplica agora.")
    not_applied_reason: str | None = None
    result_id: str | None
    result_revision: int | None


class TimelineClip(BaseModel):
    block_id: str
    block_position: int
    block_revision: int
    block_title: str
    timeline_start_us: int = Field(description="Início no tempo do vídeo original (= início do bloco).")
    timeline_end_us: int
    status: ClipStatus
    status_label: str
    result_id: str | None
    result_name: str | None
    result_sha256: str | None
    media_kind: Literal["image", "video"] | None
    clip_duration_us: int | None = Field(description="Duração do vídeo aprovado (None para imagem).")
    source_in_us: int = 0
    source_out_us: int = Field(description="Até onde o clip é usado (0 quando não há clip).")
    fill_us: int = Field(description="Tempo do bloco sem imagem do clip (preenchido de preto na prévia).")
    trimmed_us: int = Field(description="Sobra do clip cortada no fim do bloco.")
    has_generated_audio: bool
    speech_end_us: int | None = Field(default=None, description="Onde termina a fala do vídeo gerado (medida).")
    audio_policy: AudioPolicy
    audio_policy_label: str
    audio_policy_is_default: bool
    audio_policy_reason: str = Field(
        default="", description="Por que esta política vale (padrão ou escolha)."
    )
    audio_origin: str | None = Field(
        default=None, description="Origem da voz/áudio pelo recibo (desconhecida quando não informada)."
    )
    audio_treatment: str | None = Field(default=None, description="Tratamento do áudio pelo recibo.")
    speech_segment_ids: list[str]
    # obra autoral (Fase 2); nos projetos com vídeo ficam vazios
    sound_status: str | None = Field(default=None, description="Classificação do som (MF1); None = não medido.")
    sound_label: str | None = None
    sound_end_us: int | None = Field(default=None, description="Fim do SOM medido por energia (não da fala).")
    fill_mode: Literal["freeze", "black"] | None = Field(
        default=None, description="Como o fim que falta é preenchido, por decisão (D-F2-1)."
    )
    review_mode: str | None = Field(
        default=None, description="Revisão audiovisual do resultado: concluido ou provisorio (D-F2-3)."
    )
    decisions: list[BlockDecisionView] = Field(default_factory=list, description="Vigentes e históricas.")
    # montagem fina (obra autoral); nos projetos com vídeo ficam no padrão
    planned_start_us: int | None = Field(default=None, description="Início planejado no roteiro autoral.")
    planned_duration_us: int | None = Field(default=None, description="Duração planejada no roteiro autoral.")
    montage_duration_us: int | None = Field(default=None, description="Duração na montagem (o trecho escolhido).")
    gain_db: float = Field(default=0.0, description="Ganho do ajuste vigente aplicado (0 = neutro).")
    gain_applied: bool = Field(default=False, description="O ganho tem efeito (áudio preservado e diferente de 0).")
    edit: ClipEditView | None = Field(default=None, description="O ajuste aplicado (corte e/ou ganho).")
    edits: list[ClipEditView] = Field(default_factory=list, description="Histórico de ajustes (mais novo primeiro).")
    edit_limits: dict[str, Any] = Field(default_factory=dict, description="Limites do painel de corte e volume.")
    continues_from: ClipJoin | None = Field(
        default=None,
        description="F2-34: este clipe continua do anterior (último quadro do vídeo dele): corte seco ou fusão.",
    )


class SpeechItem(BaseModel):
    """Fala como vai para o ``falas.srt`` do pacote: o que muda o arquivo exportado (texto e tempos)."""

    id: str
    number: int = Field(description="Ordem pelo início (1 = primeira fala).")
    revision: int
    start_us: int
    end_us: int
    text: str
    text_sha256: str


class AssemblyOutputView(BaseModel):
    id: str
    project_id: str
    kind: OutputKind
    complete: bool
    label: str = Field(description="“prévia incompleta” quando falta algo; senão o nome da saída.")
    timeline_sha256: str
    speech_sha256: str | None = Field(default=None, description="Falas exportadas quando a saída foi feita.")
    current: bool = Field(
        description="Feita com a linha do tempo atual (e, para pacote e final, com as falas atuais)."
    )
    file_name: str | None
    sha256: str | None
    size_bytes: int | None
    job_id: str | None
    audio_mode: PreviewAudioMode = Field(default="original", description="Só para prévias.")
    segment: dict[str, Any] | None = Field(
        default=None, description="Trecho da prévia (início, fim e blocos); vazio = vídeo inteiro."
    )
    silent_blocks: list[int] = Field(
        default_factory=list,
        description="Modo adaptação: blocos sem áudio da adaptação (silêncio na prévia).",
    )
    speech_notes: list[str] = Field(
        default_factory=list,
        description="Prévia de trecho: falas que começam antes dele ou terminam depois (o texto e o tempo originais "
        "não mudam).",
    )
    measured: dict[str, int | None] = Field(
        default_factory=dict, description="Durações medidas na saída (µs): vídeo e áudio."
    )
    actor: str
    created_at: str
    snapshot_sha256: str | None = Field(
        default=None, description="Snapshot efetivamente usado (saídas novas); None = regra antiga (D-F2-4)."
    )
    final_kind: Literal["marcacao_antiga", "marcacao_nova", "mp4"] | None = Field(
        default=None, description="MF3: marcação anterior à 0034, marcação nova ou MP4 final."
    )
    actor_kind: str | None = Field(default=None, description="Pessoa ou agente delegado (D-F2-5).")
    changed_during_render: bool = Field(
        default=False, description="O estado mudou durante a montagem: o arquivo é dos insumos congelados (histórico)."
    )
    provisional_blocks: list[int] = Field(
        default_factory=list, description="D-F2-3: blocos em uso provisório (revisão audiovisual não concluída)."
    )
    checks: dict[str, Any] = Field(default_factory=dict, description="MP4 final: conferência por ffprobe.")
    loudness: dict[str, Any] | None = Field(
        default=None,
        description="Volume (F2-23): alvo (−14 LUFS, pico verdadeiro ≤ −1,0 dBTP, LRA 11), se foi aplicado (ou o "
        "motivo), modo do loudnorm (linear/dynamic), limitador usado e medidas antes (mistura) e depois (arquivo). "
        "None = saída anterior à F2-23.",
    )
    audio_cleanup: dict[str, Any] | None = Field(
        default=None, description="P30: limpeza solicitada e intervalos de fala realmente filtrados; None = saída antiga."
    )
    file_state: FileState | None = Field(
        default=None,
        description="Saída com arquivo e snapshot: ok/alterado/ilegivel (bytes relidos agora, só nas compatíveis) ou "
        "ausente (R-MF-10, MF-P3-C).",
    )


class TimelineView(BaseModel):
    project_id: str
    duration_us: int = Field(description="Duração do áudio original (a linha do tempo inteira).")
    audio_source: dict[str, object] = Field(description="Mídia de onde vem a fala (o original), sem mudança.")
    clips: list[TimelineClip]
    issues: list[TimelineIssue]
    complete: bool = Field(
        description="Todos os blocos com clip aprovado cobrindo o bloco inteiro e sem conflito."
    )
    label: str
    speech: dict[str, int] = Field(description="Falas: total e aprovadas.")
    final_blockers: list[str] = Field(description="O que impede marcar a montagem como final.")
    final_blockers_by_mode: dict[str, list[str]] = Field(
        default_factory=dict,
        description="Bloqueios do final por modo de áudio da entrega (C12): `final_blockers` sem o que não é ouvido "
        "naquele modo. Vazio (obra autoral) = vale `final_blockers`.",
    )
    timeline_sha256: str
    speech_items: list[SpeechItem] = Field(default_factory=list, description="Falas na ordem do falas.srt.")
    speech_sha256: str = Field(
        description="Identidade das falas exportadas (texto e tempos). O pacote CapCut e o final dependem dela; "
        "a prévia MP4 não (usa o áudio original)."
    )
    outputs: list[AssemblyOutputView]
    final: AssemblyOutputView | None
    origin_kind: Literal["video", "autoral"] = "video"
    script_revision: int | None = Field(default=None, description="Obra autoral: revisão aprovada do roteiro.")
    new_junctions: list[JunctionView] = Field(
        default_factory=list, description="Obra autoral: emendas novas a confirmar no “Marcar como final”."
    )
    snapshots: dict[str, str] = Field(
        default_factory=dict, description="Snapshot de agora por modo de áudio (para pedir marcação e exportação)."
    )
    default_audio_mode: PreviewAudioMode = Field(
        default="original", description="Obra autoral: adaptation (só o áudio dos clipes, sem original)."
    )
    planned_duration_us: int | None = Field(
        default=None, description="Obra autoral: soma planejada no roteiro (duration_us é a montada)."
    )


class AudioChoice(BaseModel):
    model_config = ConfigDict(extra="forbid")

    policy: AudioPolicy | Literal["default"] = Field(
        description="“default” volta ao padrão do resultado aprovado."
    )
    note: str | None = Field(default=None, max_length=500)


class FinalizeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_timeline_sha256: str = Field(min_length=64, max_length=64)
    audio_mode: PreviewAudioMode | None = Field(
        default=None, description="Modo de áudio da entrega (padrão: original; obra autoral: adaptation)."
    )
    acknowledged_junctions: list[str] = Field(
        default_factory=list, max_length=500, description="Obra autoral: as emendas novas vistas e confirmadas."
    )


class Eligibility(BaseModel):
    """MF3: o MP4 novo só sai de uma marcação nova atual, sem bloqueios e no mesmo modo de áudio."""

    ok: bool
    code: str | None = None
    message: str = ""
    blockers: list[str] = Field(default_factory=list)
    final_id: str | None = None


NORMALIZE_AUDIO_DESCRIPTION = (
    "Volume padronizado (F2-23): loudnorm em duas passadas, alvo −14 LUFS, pico verdadeiro ≤ −1,0 dBTP. "
    "false = o som sai sem mexer no volume."
)

CLEAN_VEO_DESCRIPTION = (
    "Limpar chiado nas falas VEO identificadas por recibo (modelo VEO, áudio gerado pelo modelo), "
    "nos intervalos do roteiro; não altera trilhas externas. false = sem limpeza."
)


class FinalExportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_snapshot_sha256: str = Field(min_length=64, max_length=64)
    audio_mode: PreviewAudioMode | None = None
    normalize_audio: bool = Field(default=True, description=NORMALIZE_AUDIO_DESCRIPTION)
    clean_veo_audio: bool = Field(default=True, description=CLEAN_VEO_DESCRIPTION)


class PreviewRequest(BaseModel):
    """Opções da prévia. Sem corpo: vídeo inteiro com o áudio original (o comportamento de sempre)."""

    model_config = ConfigDict(extra="forbid")

    audio_mode: PreviewAudioMode = Field(
        default="original",
        description=(
            "original: áudio original inteiro + áudio gerado só onde a pessoa liberou. adaptation: nenhum áudio "
            "original; entra o áudio de cada vídeo gerado aprovado; bloco sem esse áudio fica em silêncio."
        ),
    )
    block_ids: list[str] | None = Field(
        default=None,
        max_length=500,
        description="Trecho: blocos vizinhos, sem buraco; omitido = vídeo inteiro.",
    )
    normalize_audio: bool = Field(default=True, description=NORMALIZE_AUDIO_DESCRIPTION)


class PreviewStarted(BaseModel):
    job_id: str
    reused: bool = Field(description="Já havia uma prévia (ou tarefa) para esta mesma linha do tempo.")


class PackageCheck(BaseModel):
    format_ok: bool
    project_matches: bool
    same_timeline: bool = Field(description="IDs, revisões, tempos e resultados iguais aos de agora.")
    files_ok: bool = Field(description="Arquivos do pacote batem com os hashes do manifesto.")
    clips_checked: int
    differences: list[str]


# ------------------------------------------------------------------ final de um trecho (F2-20)


class SegmentFinalCheckRequest(BaseModel):
    """Trecho de blocos vizinhos de um projeto com vídeo e, no modo ``original``, o silêncio do original no fim."""

    model_config = ConfigDict(extra="forbid")

    block_ids: list[str] = Field(min_length=1, max_length=500, description="Blocos vizinhos, sem buraco.")
    audio_mode: PreviewAudioMode = Field(default="original", description="Modo de áudio da entrega do trecho.")
    tail_silence_from_us: int | None = Field(
        default=None,
        ge=0,
        description="Só no modo original: silencia o áudio original deste instante (tempo do vídeo original, dentro "
        "do último bloco) até o fim do trecho. Com essa marcação atual, as falas silenciadas são recuperadas em "
        "pré-rolo no trecho imediatamente seguinte, no modo original.",
    )


class SegmentFinalizeRequest(SegmentFinalCheckRequest):
    expected_timeline_sha256: str = Field(min_length=64, max_length=64)
    acknowledged_silenced_speech: list[str] = Field(
        default_factory=list, max_length=500, description="Os ids das falas que ficam fora (vistas e confirmadas)."
    )
    note: str | None = Field(
        default=None, max_length=500, description="Motivo; obrigatório quando há silêncio no fim do trecho."
    )


class SegmentFinalCheck(BaseModel):
    """Conferência do final de um trecho, sem gravar nada (REST e MCP)."""

    ok: bool = Field(description="Sem bloqueios: pode marcar o trecho como final.")
    block_ids: list[str]
    block_positions: list[int]
    start_us: int = Field(description="Início do trecho no tempo do vídeo original.")
    end_us: int
    duration_us: int
    audio_start_us: int = Field(description="Início do original, incluindo as falas recuperadas do trecho anterior.")
    pre_roll_us: int = Field(description="Áudio sobre o primeiro quadro congelado; blocos mantêm a sincronização.")
    recovery: dict[str, Any] | None = Field(description="Marcação anterior atual que autoriza o pré-rolo.")
    recovered_speech: list[SpeechItem] = Field(description="Falas silenciadas no trecho anterior e recuperadas aqui.")
    audio_mode: PreviewAudioMode
    tail_silence_from_us: int | None
    suggested_tail_silence_from_us: int | None = Field(
        description="Modo original: onde silenciar para que a fala que atravessa o fim fique inteira no trecho "
        "seguinte (None = não há fala atravessando ou não cabe no último bloco)."
    )
    speech: dict[str, int] = Field(description="Falas ouvidas no trecho: total e aprovadas.")
    silenced_speech: list[SpeechItem] = Field(description="Falas que ficam fora (silêncio no fim do trecho).")
    crossing_start: list[SpeechItem] = Field(description="Falas que começam antes do trecho e entram nele.")
    crossing_end: list[SpeechItem] = Field(description="Falas ouvidas que continuam depois do fim do trecho.")
    blockers: list[str]
    codes: list[str] = Field(description="Códigos dos bloqueios (issue, speech_not_approved, speech_cut_start…).")
    snapshot_sha256: str = Field(description="Snapshot do trecho agora (blocos, falas do trecho, modo e silêncio).")
    timeline_sha256: str
    final: AssemblyOutputView | None = Field(
        default=None, description="Marcação deste trecho: a atual com estes parâmetros ou, sem ela, a mais recente."
    )
    mp4: AssemblyOutputView | None = Field(default=None, description="MP4 mais recente deste trecho.")


class SegmentFinalExportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    final_id: str = Field(min_length=1, max_length=64, description="A marcação do trecho que libera o MP4.")
    expected_snapshot_sha256: str = Field(min_length=64, max_length=64)
    normalize_audio: bool = Field(default=True, description=NORMALIZE_AUDIO_DESCRIPTION)
    clean_veo_audio: bool = Field(default=True, description=CLEAN_VEO_DESCRIPTION)


# ---------------------------------------------------------------- bloqueio conforme o modo de áudio (C12)


def unheard_in_mode(issue: TimelineIssue, clips: list[TimelineClip], audio_mode: str) -> bool:
    """A ocorrência existe na linha do tempo (vale para todos os modos), mas o som dela NÃO toca neste modo.

    C12: ``speech_cut`` é a fala do VÍDEO GERADO passando do trecho usado. No modo original, o áudio do clipe só entra
    com a política ``generated``/``preserve`` (``exports/ffmpeg.py``); com o clipe ``mute`` a fala gerada não é ouvida,
    e a imagem já é aparada no fim do bloco. Só isso deixa de bloquear: o clipe precisa ser o vídeo aprovado e usável do
    próprio bloco (sem resultado, desatualizado ou inválido, nada muda), e em adaptação ou com o áudio liberado o
    conflito continua bloqueando."""
    if issue.kind != "speech_cut" or audio_mode != "original" or issue.block_id is None:
        return False
    clip = next((c for c in clips if c.block_id == issue.block_id), None)
    return (
        clip is not None
        and clip.result_id is not None
        and clip.media_kind == "video"
        and clip.status in USABLE_STATUSES
        and clip.audio_policy == "mute"
    )


def final_blockers_for(timeline: TimelineView, audio_mode: str) -> list[str]:
    """Bloqueios do final do projeto inteiro no modo pedido (marcar, elegibilidade do MP4 e o ``prepare``)."""
    if audio_mode in timeline.final_blockers_by_mode:
        return timeline.final_blockers_by_mode[audio_mode]
    return timeline.final_blockers
