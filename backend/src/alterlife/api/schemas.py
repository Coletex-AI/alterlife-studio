"""Corpos de requisição e resposta da API (os modelos de domínio são reutilizados nas respostas)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from ..domain.jobs import JobView
from ..domain.library import EntityPatch, ReferencePatch, VariantPatch
from ..domain.models import (
    AggregateReview,
    BlockPatch,
    BlockView,
    Decision,
    DecisionInfo,
    Diagnostic,
    MediaInfo,
    Microseconds,
    ProjectPatch,
    ReviewInfo,
    SegmentPatch,
    SubjectType,
)


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    detail: ErrorDetail


class Health(BaseModel):
    status: Literal["ok"] = "ok"
    app: str = "AlterLife Studio"
    version: str


class ToolInfo(BaseModel):
    name: str
    available: bool
    path: str | None = None
    version: str | None = None
    origin: str
    problem: str | None = None
    encoders: dict[str, bool] = Field(default_factory=dict)


class ImportRootInfo(BaseModel):
    path: str
    exists: bool


class Diagnostics(BaseModel):
    version: str
    python: str
    platform: str
    sqlite: str
    schema_version: int
    data_dir: str
    db_path: str
    config_file: str | None
    host: str
    port: int
    loopback: bool
    reviewer_name: str
    import_roots: list[ImportRootInfo]
    max_import_file_mb: float
    frontend_built: bool
    ffmpeg: ToolInfo


class ImportedProjectRef(BaseModel):
    id: str
    name: str


class PackageView(BaseModel):
    package_id: str
    name: str
    suggested_name: str
    display_path: str
    readable: bool
    problem: str | None = None
    source_url: str | None = None
    duration_us: int | None = None
    scene_count: int | None = None
    segment_count: int | None = None
    frame_count: int | None = None
    imported_projects: list[ImportedProjectRef] = Field(default_factory=list)


class ImportRequest(_Strict):
    package_id: str = Field(
        description="ID devolvido por GET /api/packages. O navegador nunca envia caminhos."
    )
    mode: Literal["copy", "link"] = Field(
        default="copy",
        description="copy: copia para o diretório de dados; link: lê o pacote, somente leitura.",
    )
    name: str | None = Field(default=None, max_length=120)
    allow_duplicate: bool = Field(
        default=False, description="Criar outro projeto mesmo se o pacote já foi importado."
    )
    target_project_id: str | None = Field(
        default=None, description="Projeto vazio que receberá a importação."
    )


class ImportResultView(BaseModel):
    project_id: str
    created: bool
    import_id: str | None
    diagnostics: list[Diagnostic]


class ProjectUpdate(_Strict):
    expected_revision: int = Field(ge=1)
    patch: ProjectPatch


class BlockUpdate(_Strict):
    expected_revision: int = Field(ge=1, description="Revisão que o editor tinha; outra revisão gera 409.")
    patch: BlockPatch


class BlockSplit(_Strict):
    expected_revision: int = Field(ge=1)
    at_us: Microseconds = Field(description="Instante da divisão, em microssegundos.")


class BlockSplitResult(BaseModel):
    first: BlockView
    second: BlockView


class BlockMerge(_Strict):
    expected_revision: int = Field(ge=1)
    next_block_id: str
    next_expected_revision: int = Field(ge=1)


class SegmentUpdate(_Strict):
    expected_revision: int = Field(ge=1)
    patch: SegmentPatch


class SegmentCreate(_Strict):
    expected_transcript_revision: int = Field(ge=0)
    start_us: Microseconds
    end_us: Microseconds
    text: str = Field(min_length=1, max_length=5_000)
    speaker_label: str | None = Field(default=None, max_length=80)


class DecisionRequest(_Strict):
    subject_type: SubjectType
    subject_id: str
    subject_revision: int = Field(ge=1, description="Revisão exata vista pelo revisor.")
    decision: Decision = Decision.APPROVED
    note: str | None = Field(default=None, max_length=500)


class DecisionResult(BaseModel):
    recorded: bool = Field(description="Falso quando a mesma decisão já era a última (clique repetido).")
    decision: DecisionInfo
    review: ReviewInfo | None = None
    aggregate: AggregateReview | None = None


class CompatReason(_Strict):
    user_agent: str | None = Field(default=None, max_length=400)
    can_play: dict[str, str] = Field(default_factory=dict, max_length=12)
    error: str | None = Field(default=None, max_length=400)


class CompatCopyRequest(_Strict):
    format: Literal["h264_aac_mp4", "vp9_opus_webm"]
    reason: CompatReason = Field(default_factory=CompatReason)


class CompatCopyResult(BaseModel):
    media: MediaInfo
    created: bool


def reason_dict(reason: CompatReason) -> dict[str, Any]:
    return reason.model_dump(exclude_none=True)


# ---------------------------------------------------------------- etapa 2: biblioteca e prompts


class EntityUpdate(_Strict):
    expected_revision: int = Field(ge=1)
    patch: EntityPatch


class VariantUpdate(_Strict):
    expected_revision: int = Field(ge=1)
    patch: VariantPatch


class ReferenceUpdate(_Strict):
    expected_revision: int = Field(ge=1)
    patch: ReferencePatch


class VideoImportView(BaseModel):
    """Resultado do envio de um vídeo: projeto criado (ou já existente) e a análise posta na fila."""

    project_id: str
    created: bool
    diagnostics: list[Diagnostic]
    job: JobView | None = None
