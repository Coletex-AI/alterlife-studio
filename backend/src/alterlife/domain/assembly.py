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
]
Severity = Literal["conflict", "warning", "info"]
OutputKind = Literal["preview", "capcut", "final", "final_mp4"]
DecisionKind = Literal["fill_freeze", "fill_black", "not_speech_after", "speech_checked"]
DECISION_LABELS: dict[str, str] = {
    "fill_freeze": "congelar o último quadro",
    "fill_black": "deixar preto",
    "not_speech_after": "o som depois de X não é fala",
    "speech_checked": "conferido: a fala cabe",
}
AUTHORED_AUDIO_LABEL = "Áudio dos vídeos gerados (obra autoral, sem vídeo original)"
X_STEP_US = 10_000  # “o som depois de X”: X em µs relativos ao início do clipe, arredondado para 10 ms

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


class FinalExportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_snapshot_sha256: str = Field(min_length=64, max_length=64)
    audio_mode: PreviewAudioMode | None = None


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
