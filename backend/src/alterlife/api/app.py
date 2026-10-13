"""API HTTP local do estúdio (FastAPI) e entrega da interface compilada.

Segurança local: escuta em loopback por padrão, confere Host (contra DNS rebinding) e Origin em
requisições que alteram dados, serve mídia apenas por ID e nunca lê caminhos vindos do navegador.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import math
import mimetypes
import platform
import re
import sqlite3
import sys
import tempfile
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any, Literal
from urllib.parse import unquote

from fastapi import FastAPI, Query, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from starlette.background import BackgroundTask
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .. import __version__
from ..adaptation import copy as copying
from ..adaptation import derive
from ..adaptation import service as adapting
from ..adaptation.copy import CatalogItem, CopyRequest, CopyResult, OriginView
from ..adaptation.derive import DeriveRequest, DeriveResult
from ..adaptation.service import (
    AdaptationView,
    ApplyIn,
    ApplyResult,
    GlossaryUpdate,
    RoleDecisionIn,
    RoleView,
)
from ..analysis import report as analysis_report
from ..analysis import sounds as sounds_service
from ..analysis import store as analysis_store
from ..analysis.jobs import Handlers, enqueue_analysis, enqueue_url_import
from ..config import REPO_ROOT, Settings, load_settings
from ..agents.api import register_routes as register_agent_routes
from ..publicacao.api import register_publication_routes
from ..caixa.api import register_inbox_routes
from ..autonomy_api import register_routes as register_autonomy_routes
from ..library.test_archive import register_routes as register_test_archive_routes
from ..arquivo import register_routes as register_archive_routes
from ..library import candidates as library_candidates
from ..library import gemini_web
from ..voices import routes as voice_routes
from ..timeline import lip_sync as lip_sync_routes
from ..voices.service import MAX_REFERENCE_BYTES as MAX_VOICE_REFERENCE_BYTES
from ..direction import service as direction
from ..direction.jobs import VoiceHandlers
from ..authored import script as authored_script
from ..domain.authored import AuthoredScriptDecision, AuthoredScriptPropose, AuthoredScriptView
from ..laboratory.router import router as laboratory_router
from ..laboratory.jobs import LinkAnalysisHandlers, KIND as LABORATORY_LINK_KIND, check_download_allowed
from ..domain.analysis import (
    AnalysisParams,
    AnalysisRunSummary,
    AnalysisRunView,
    AnalyzeRequest,
    FramesAdopt,
    UrlImportRequest,
)
from ..domain.assembly import (
    AssemblyOutputView,
    AudioChoice,
    BlockDecisionIn,
    ClipEditCheck,
    ClipEditIn,
    ClipEditProposal,
    FinalExportRequest,
    FinalizeRequest,
    PackageCheck,
    PreviewRequest,
    PreviewStarted,
    SegmentFinalCheck,
    SegmentFinalCheckRequest,
    SegmentFinalExportRequest,
    SegmentFinalizeRequest,
    TimelineView,
)
from ..domain.asset_prompts import (
    AssetExportCreate,
    AssetExportView,
    AssetImportResult,
    AssetPromptsView,
    ImageResultView,
)
from ..domain.asset_queue import (
    AssetBrowserDownload,
    AssetDelivered,
    AssetEvent,
    AssetEventAnswer,
    AssetItemAction,
    AssetMediaSeen,
    AssetNextAction,
    AssetProbe,
    AssetRecheck,
    AssetRecheckDecision,
    AssetResultsDecision,
    AssetResultsReport,
    AssetRunAction,
    AssetRunCreate,
    AssetRunView,
    FlowDashboard,
    FlowTurnOverview,
)
from ..domain.continuation import (
    ContinuationCreate,
    ContinuationCreated,
    ContinuationsView,
    ContinuationView,
    JoinChoice,
    SceneContinuation,
)
from ..domain.direction import (
    DirectionNoteCreate,
    DirectionNoteDecision,
    DirectionNotePatch,
    DirectionNoteView,
    VoiceNoteCreated,
)
from ..domain.errors import DomainError, ImportRejected, InvalidOperation, PayloadTooLarge, ToolUnavailable
from ..domain.flow_capabilities import CAPABILITIES as FLOW_CAPABILITIES
from ..domain.flow_media import FlowMediaPreferred, FlowMediaView
from ..domain.flow_occurrences import FlowOccurrencesView
from ..domain.story_synopsis import StorySynopsisView, SynopsisDecision, SynopsisPropose
from ..domain.dramatic_profile import CharacterProfilesView, DramaticProfileView, ProfileDecision, ProfilePropose
from ..domain.editing import (
    EditDraft,
    EditingView,
    EditPlanSave,
    EditRenderRequest,
    EditRenderView,
    EditReviewIn,
    EditTrackView,
)
from ..domain.influencer import (
    InfluencerListView,
    InfluencerProfileView,
    MotionKind,
    MotionPatch,
    MotionView,
    PostView,
    PostWrite,
    ProfileSave,
    RevisionLog,
    Rights,
)
from ..domain.influencer import ProfileDecision as InfluencerDecision
from ..domain.flow_queue import (
    AttemptEvent,
    BridgeRequestView,
    BridgeStatus,
    CandidateDecision,
    CandidateReport,
    DeliveredFile,
    EventAnswer,
    Heartbeat,
    ItemAction,
    LinkRoleUpdate,
    NextAction,
    PairAsk,
    PairCollect,
    PairCollected,
    PairingCode,
    PairPending,
    PairRequest,
    PairResult,
    PlaywrightStatus,
    PreflightItem,
    PreflightRequest,
    RunAction,
    RunCreate,
    RunView,
)
from ..domain.jobs import JobView
from ..domain.library import (
    BlockCast,
    BlockCastUpdate,
    EntityBlocksUpdate,
    EntityCreate,
    EntityView,
    LibraryView,
    PilotSuggestionsView,
    ReferenceAttach,
    ReferenceView,
    SuggestionsApplied,
    SuggestionsApply,
    UploadResult,
    VariantCreate,
    VariantView,
)
from ..domain.models import (
    BlockView,
    HistoryEntry,
    ProjectCreate,
    ProjectSummary,
    RevisionEntry,
    SegmentView,
    SubjectType,
    Workspace,
)
from ..domain.narrative import (
    LibraryApply,
    LibraryApplyResult,
    LibraryPlan,
    NarrativeAccept,
    NarrativeDiscard,
    NarrativeImportResult,
    NarrativeProposalView,
    NarrativeView,
)
from ..domain.production import (
    FlowExportCreate,
    FlowExportView,
    FlowPackageCheck,
    GenerationResultView,
    IdentitySheet,
    ResultAssign,
    ResultDecision,
    ResultImported,
)
from ..domain.prompts import (
    AdaptationOverview,
    AppearanceSupport,
    BlockAdaptation,
    DoubtDecision,
    DurationDecision,
    EssentialsUpdate,
    FlowReferencesUpdate,
    PromptCreate,
    PromptRefresh,
    PromptRevisionEntry,
    PromptsBoard,
    PromptUpdate,
    PromptView,
    ProposalAccept,
    ProposalImportResult,
    ProposalView,
    VideoReferencesDefaultApply,
    VideoReferencesUpdate,
)
from ..domain.sounds import (
    SoundAnnotationCreate,
    SoundAnnotationUpdate,
    SoundAnnotationView,
    SoundSuggestionsResult,
)
from ..exports.storyboard import (
    export_names,
    markdown_text,
    review_package_bytes,
    srt_text,
    storyboard_json_text,
)
from ..imports import media_file as media_import
from ..imports.pilot import discover_packages, import_pilot, resolve_package
from ..imports.url import validate_public_url
from ..integrations import local_tools
from ..jobs import service as jobs_service
from ..jobs.worker import Worker
from ..library import appearance_refs, asset_prompts
from ..library import service as library
from ..library.appearance_refs import AppearanceReferenceDecide
from ..library.images import MAX_REFERENCE_IMAGE_BYTES
from ..media.compat import create_compat_copy, frame_file, media_file
from ..media.ffmpeg import probe_ffmpeg
from ..narrative import analysis_package, library_plan
from ..narrative import prompt_proposals as reading_prompts
from ..narrative import service as narrative
from ..narrative import titles as narrative_titles
from ..narrative.analysis_package import AnalysisPackageCreate, AnalysisPackageView
from ..narrative import story_synopsis
from ..library import dramatic_profiles
from ..editing import service as editing
from ..editing.jobs import EditingHandlers
from ..influencer import motions as influencer_motions
from ..influencer import posts as influencer_posts
from ..influencer import profiles as influencer_profiles
from ..influencer.hub_api import register_influencer_hub_routes
from ..agent_requests import register_request_routes
from ..servicos import register_service_routes
from ..voice_conversation import MAX_AUDIO_BODY_BYTES, MAX_AUDIO_BYTES, register_voice_routes
from ..influencer.persona import MAX_PACKAGE_BYTES as MAX_PERSONA_PACKAGE_BYTES
from ..influencer.persona_api import IMPORT_PATH_SUFFIX as PERSONA_IMPORT_SUFFIX, register_persona_routes
from ..influencer.swap_api import register_swap_routes
from ..influencer.swaps import SwapHandlers
from ..narrative.prompt_proposals import ReadingPromptsRequest, ReadingPromptsResult
from ..narrative.titles import TitleProposal, TitlesApply, TitlesApplyResult
from ..pipeline import service as pipeline
from ..pipeline.service import PipelineRun, PipelineRunResult, PipelineView
from ..production import asset_queue, bridge, continuation, flow, flow_media, flow_occurrences, package_check
from ..production import identity as identity_sheets
from ..production import inspection as flow_inspection
from ..production import queue as flow_queue
from ..production.playwright_bridge import _playwright_available, find_chrome, get_flow_pages
from ..production.playwright_worker import PlaywrightManager, ensure_playwright_link
from ..production.returns import ReceiptApplied, ReceiptIn, ReviewIn, parse_document
from ..projects.service import create_project, get_workspace, list_projects, project_history, update_project
from ..prompts import proposals as proposals_service
from ..prompts import service as prompts
from ..prompts.package import prompt_package_bytes
from ..request_agent import AgentHeaderMiddleware, current_agent
from ..review import sets as review_sets
from ..review.sets import ReviewSetApprove, ReviewSetResult, ReviewSetView
from ..routine import episode_state
from ..routine.preparation import NewEpisode, prepare_episode
from ..routine.timing_api import register_timing_routes
from ..storage.database import Database
from ..storage.media import MediaStore
from ..storyboard.service import (
    block_revisions,
    create_segment,
    delete_segment,
    merge_with_next,
    record_decision,
    segment_revisions,
    split_block,
    update_block,
    update_segment,
)
from ..timeline import edit_service as clip_edit_service
from ..timeline import final_export, segment_final
from ..timeline import outputs as assembly
from ..timeline import service as timeline_service
from ..timeline.jobs import AssemblyHandlers
from .schemas import (
    BlockMerge,
    BlockSplit,
    BlockSplitResult,
    BlockUpdate,
    CompatCopyRequest,
    CompatCopyResult,
    DecisionRequest,
    DecisionResult,
    Diagnostics,
    EntityUpdate,
    ErrorResponse,
    Health,
    ImportedProjectRef,
    ImportRequest,
    ImportResultView,
    ImportRootInfo,
    PackageView,
    ProjectUpdate,
    ReferenceUpdate,
    SegmentCreate,
    SegmentUpdate,
    ToolInfo,
    VariantUpdate,
    VideoImportView,
    reason_dict,
)

MAX_JSON_BODY_BYTES = 2 * 1024 * 1024
# Imagens da biblioteca chegam como corpo bruto (sem multipart), com limite próprio.
MAX_UPLOAD_BODY_BYTES = MAX_REFERENCE_IMAGE_BYTES + 64 * 1024
_UPLOAD_PATH = re.compile(r"^/api/projects/[^/]+/library/uploads$")
_VIDEO_UPLOAD_PATH = "/api/imports/video"
_RESULT_UPLOAD_PATH = re.compile(r"^/api/projects/[^/]+/flow/results$")
_PACKAGE_CHECK_PATH = re.compile(r"^/api/projects/[^/]+/assembly/capcut/verify$")
_BRIDGE_PREFIX = "/api/ponte/"
_BRIDGE_FILE_PATH = re.compile(r"^/api/ponte/tentativas/[^/]+/arquivos$")
_BRIDGE_CAPTURE_PATH = re.compile(r"^/api/ponte/inspecoes/[^/]+/captura$")
_BRIDGE_ASSET_FILE_PATH = re.compile(r"^/api/ponte/pacotes/tentativas/[^/]+/arquivos$")
_BRIDGE_GEMINI_RESULT_PATH = re.compile(r"^/api/ponte/gemini/pedidos/[^/]+/resultado$")
_VOICE_UPLOAD_PATH = re.compile(r"^/api/projects/[^/]+/direction-notes/voice$")
_MOTION_UPLOAD_PATH = re.compile(r"^/api/projects/[^/]+/influencer-motions$")
_TRACK_UPLOAD_PATH = re.compile(r"^/api/projects/[^/]+/editing/tracks$")
LIBRARY_SUBJECTS = {SubjectType.LIBRARY_ENTITY, SubjectType.LIBRARY_VARIANT, SubjectType.LIBRARY_REFERENCE}
IMAGE_BODY = {
    "required": True,
    "description": "Bytes da imagem (PNG, JPEG ou WebP). Nome original opcional no cabeçalho X-Nome-Arquivo "
    "(URL-encoded). O tipo é reconhecido pelo conteúdo.",
    "content": {
        mime: {"schema": {"type": "string", "format": "binary"}}
        for mime in ("image/png", "image/jpeg", "image/webp")
    },
}
PROPOSAL_BODY = {
    "required": True,
    "description": "O arquivo proposta.json devolvido pelo agente, como está (formato alterlife.prompt_proposal/1). "
    "Nome original opcional no cabeçalho X-Nome-Arquivo.",
    "content": {"application/json": {"schema": {"type": "object"}}},
}
_SIMPLE_NAME = re.compile(r"^[A-Za-z0-9_-][A-Za-z0-9._-]{0,100}$")
UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
# Pexels: só a prévia (capa e vídeo) dos resultados da busca do banco de movimentos vem de fora.
CSP = (
    "default-src 'self'; img-src 'self' data: blob: https://images.pexels.com; "
    "media-src 'self' blob: https://videos.pexels.com https://player.vimeo.com; style-src 'self' 'unsafe-inline'; "
    "script-src 'self'; connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'none'; "
    "frame-ancestors 'none'; form-action 'self'"
)
ERRORS = {
    404: {"model": ErrorResponse, "description": "Não encontrado."},
    409: {"model": ErrorResponse, "description": "Conflito de revisão: nada foi gravado."},
    422: {"model": ErrorResponse, "description": "Dados ou operação inválidos."},
}

DESCRIPTION = """
API local do AlterLife Studio (etapa 1: revisar o piloto; etapa 2: biblioteca e prompts revisáveis).

* Tempos em **microssegundos** (inteiros).
* Toda edição informa a revisão esperada; se o item mudou, a resposta é **409** e nada é gravado.
* Aprovações valem para uma **revisão exata**; editar depois deixa a aprovação desatualizada.
* Um prompt guarda as versões exatas do bloco, do elenco e das imagens que usou; se algo delas muda (ou deixa
  de estar aprovado), a aprovação do prompt fica desatualizada. Prompts que não dependem da mudança não mudam.
* Propostas de agente são dados. Aprovação autônoma só em `/api/autonomia/decidir`, com delegação humana válida
  para ficha textual, prompt de cena, montagem por bloco ou preenchimento de publicação em rascunho.
* Mídia, frames e imagens são servidos por ID. O navegador nunca envia caminhos de arquivo.
* Trocar a pessoa: simulado local, Genjutsu opcional ou Flow Omni pela extensão, com confirmação humana de gasto e resultado candidato.
"""


def _register_mime_types() -> None:
    # No Windows o registro pode mapear .js para text/plain e quebrar módulos ES.
    for mime, ext in (
        ("text/javascript", ".js"),
        ("text/javascript", ".mjs"),
        ("text/css", ".css"),
        ("image/svg+xml", ".svg"),
        ("application/json", ".json"),
        ("font/woff2", ".woff2"),
        ("video/mp4", ".mp4"),
        ("video/webm", ".webm"),
    ):
        mimetypes.add_type(mime, ext)


def _attachment(filename: str) -> dict[str, str]:
    return {"Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "no-store"}


def _not_built_page(settings: Settings) -> str:
    return f"""<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>AlterLife Studio</title>
<body style="font-family:system-ui;max-width:40rem;margin:3rem auto;line-height:1.5">
<h1>AlterLife Studio</h1>
<p>O servidor está rodando, mas a interface ainda não foi compilada em
<code>{settings.frontend_dist}</code>.</p>
<p>No Windows, rode <code>scripts\\start.ps1</code> (ele compila a interface). Manualmente:
<code>cd frontend</code>, <code>npm ci</code>, <code>npm run build</code> e reinicie.</p>
<p>A API está em <a href="/docs">/docs</a>.</p></body></html>"""


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or load_settings()
    _register_mime_types()
    db = Database(settings.db_path)
    migration = db.migrate(settings.backups_dir)
    store = MediaStore(settings.projects_dir)
    actor = settings.reviewer_name
    handlers = Handlers(db, store, settings, actor)
    voice = VoiceHandlers(db, store, settings)
    montage = AssemblyHandlers(db, store, settings)
    editing_jobs = EditingHandlers(db, store, settings)
    swap_jobs = SwapHandlers(db, store, settings)
    laboratory_jobs = LinkAnalysisHandlers(db, settings, actor)
    worker = Worker(
        db,
        {**handlers.as_dict(), **voice.as_dict(), **montage.as_dict(), **editing_jobs.as_dict(), **swap_jobs.as_dict(),
         **laboratory_jobs.as_dict()},
        lease_s=60,
        poll_s=1.0,
        housekeeping=montage.housekeeping,
    )
    playwright_manager = PlaywrightManager(db, store, settings, actor)
    _playwright_task: asyncio.Task | None = None  # type: ignore[type-arg]

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        nonlocal _playwright_task
        # Worker único em segundo plano: jobs da fila e reconciliação de interrompidos (etapa 3).
        worker.start()
        # O worker do Flow por CDP não liga aqui: só pelo botão "Iniciar worker" (/api/flow-playwright/start).
        try:
            yield
        finally:
            worker.stop()
            if _playwright_task is not None:
                _playwright_task.cancel()
                try:
                    await _playwright_task
                except asyncio.CancelledError:
                    pass

    app = FastAPI(
        lifespan=lifespan,
        title="AlterLife Studio",
        version=__version__,
        description=DESCRIPTION,
        openapi_tags=[
            {"name": "projetos", "description": "Criar, listar e abrir projetos."},
            {"name": "importação", "description": "Pacotes descobertos nas pastas configuradas."},
            {"name": "storyboard", "description": "Blocos editoriais: editar, dividir, unir, histórico."},
            {"name": "transcrição", "description": "Falas únicas: editar, acrescentar, excluir, histórico."},
            {
                "name": "biblioteca",
                "description": "Personagens, cenários e objetos; variantes; imagens; elenco.",
            },
            {
                "name": "prompts",
                "description": "Prompts por bloco: rascunho, versões exatas, propostas de agente.",
            },
            {"name": "aprovação", "description": "Decisões humanas por revisão exata."},
            {"name": "mídia", "description": "Vídeo e frames por ID; cópia de compatibilidade."},
            {"name": "exportação", "description": "JSON, Markdown, SRT e pacote de revisão."},
            {"name": "sistema", "description": "Saúde e diagnóstico sem segredos."},
            {
                "name": "tarefas",
                "description": "Jobs duráveis: progresso, cancelamento e retomada (etapa 3).",
            },
            {
                "name": "análise",
                "description": "Vídeo novo por arquivo ou link e análise revisável (etapa 3).",
            },
            {
                "name": "produção",
                "description": "Flow assistido: pacote de prompts aprovados (nada é gerado) e resultados importados para revisão.",
            },
            {
                "name": "direção",
                "description": "Notas de direção por voz (transcrição local editável) ou digitadas; só valem após confirmação.",
            },
            {
                "name": "sons",
                "description": "Anotações de sons (riso, música...) separadas das falas; sugestões com origem e incerteza.",
            },
            {
                "name": "laboratório",
                "description": "Acervo narrativo, evidências de referência, fichas e oficina de ideias autorais.",
            },
            {
                "name": "influencer",
                "description": "Fichas, movimentos, posts e troca plugável de pessoa; gasto pago e identidade exigem pessoa humana.",
            },
            {
                "name": "edição",
                "description": "Edição profissional (F2-27): plano de edição, MP4 editado para o TikTok a partir do "
                "MP4 final e revisão de 7 itens. Nada é publicado.",
            },
            {
                "name": "publicação",
                "description": "Fila de episódios, ficha e números manuais; pronto/postado só pelo humano. Sem envio.",
            },
        ],
    )
    app.include_router(laboratory_router)
    app.state.settings = settings
    app.state.db = db
    app.state.migration = migration
    app.state.worker = worker
    register_publication_routes(app, settings, db, store)
    register_timing_routes(app, db, store)
    register_swap_routes(app, settings, db, store)
    register_influencer_hub_routes(app, settings, db, store)
    register_persona_routes(app, settings, db, store)
    register_inbox_routes(app, settings, db, store)
    register_autonomy_routes(app, settings, db, store)
    register_request_routes(app, settings, db, store)
    register_test_archive_routes(app, settings, db)
    register_archive_routes(app, settings, db)
    library_candidates.register_routes(app, settings, db, store)
    voice_routes.register_routes(app, settings, db)
    lip_sync_routes.register_routes(app, settings, db, store)
    register_service_routes(app, settings, db)
    register_voice_routes(app, settings, db)
    register_agent_routes(app, settings, db)

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts)
    app.add_middleware(AgentHeaderMiddleware)  # F2-24: o agente de cada pedido (X-Alterlife-Agente)

    @app.middleware("http")
    async def local_guard(request: Request, call_next):
        origin = request.headers.get("origin")
        bridge_path = request.url.path.startswith(_BRIDGE_PREFIX)
        # A extensão vinculada só fala com /api/ponte/ (e lá o token é conferido); o resto da API continua só para
        # a própria interface. Página qualquer não entra em /api/ponte/.
        if bridge_path and not bridge.is_extension_origin(origin):
            return JSONResponse(
                status_code=403,
                content={
                    "detail": {"code": "bridge_origin", "message": "Só a extensão vinculada usa esta rota."}
                },
            )
        if not bridge_path and bridge.is_extension_origin(origin):
            return JSONResponse(
                status_code=403,
                content={"detail": {"code": "origin_not_allowed", "message": "Origem não autorizada."}},
            )
        if request.method in UNSAFE_METHODS:
            allowed = set(settings.allowed_origins)
            host_hdr = request.headers.get("host")
            if host_hdr:
                allowed.add(f"http://{host_hdr}")
                allowed.add(f"https://{host_hdr}")
            if not bridge_path and origin is not None and origin not in allowed:
                return JSONResponse(
                    status_code=403,
                    content={"detail": {"code": "origin_not_allowed", "message": "Origem não autorizada."}},
                )
            length = request.headers.get("content-length")
            if _BRIDGE_FILE_PATH.match(request.url.path) or _BRIDGE_ASSET_FILE_PATH.match(request.url.path):
                limit = flow.MAX_RESULT_BYTES + 64 * 1024
            elif _BRIDGE_CAPTURE_PATH.match(request.url.path):
                limit = flow_inspection.MAX_CAPTURE_BYTES + 64 * 1024
            elif request.url.path == _VIDEO_UPLOAD_PATH:
                limit = settings.max_video_upload_bytes
            elif _UPLOAD_PATH.match(request.url.path):
                limit = MAX_UPLOAD_BODY_BYTES
            elif _RESULT_UPLOAD_PATH.match(request.url.path):
                limit = flow.MAX_RESULT_BYTES + 64 * 1024
            elif _PACKAGE_CHECK_PATH.match(request.url.path):
                limit = assembly.MAX_PACKAGE_BYTES + 64 * 1024
            elif _VOICE_UPLOAD_PATH.match(request.url.path):
                limit = direction.MAX_VOICE_BYTES + 64 * 1024
            elif _MOTION_UPLOAD_PATH.match(request.url.path):
                limit = influencer_motions.MAX_MOTION_BYTES
            elif request.url.path == voice_routes.UPLOAD_PATH:
                limit = MAX_VOICE_REFERENCE_BYTES + 64 * 1024
            elif _TRACK_UPLOAD_PATH.match(request.url.path):
                limit = editing.MAX_TRACK_BYTES
            elif request.url.path.endswith(PERSONA_IMPORT_SUFFIX):
                limit = MAX_PERSONA_PACKAGE_BYTES
            elif request.url.path == "/api/voice-conversation":
                limit = MAX_AUDIO_BODY_BYTES
            elif request.url.path.endswith("/voice-conversation"):
                limit = MAX_AUDIO_BYTES
            elif request.url.path == gemini_web.SHEETS_PATH:
                limit = gemini_web.MAX_SHEET_BODY_BYTES
            elif _BRIDGE_GEMINI_RESULT_PATH.match(request.url.path):
                limit = gemini_web.MAX_IMAGE_BYTES + 64 * 1024
            elif request.url.path == library_candidates.PATH:
                limit = library_candidates.MAX_PACKAGE_BYTES
            else:
                limit = MAX_JSON_BODY_BYTES
            if length is not None and length.isdigit() and int(length) > limit:
                return JSONResponse(
                    status_code=413,
                    content={"detail": {"code": "body_too_large", "message": "Requisição grande demais."}},
                )
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        if request.url.path.startswith("/api/") and "cache-control" not in response.headers:
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(DomainError)
    async def domain_error(_: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(status_code=exc.http_status, content={"detail": jsonable_encoder(exc.to_dict())})

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        # MF-I4: o valor recebido pode ser NaN/infinito (JSON aceita), e o JSON da resposta não: vira texto.
        errors = jsonable_encoder(
            exc.errors(), custom_encoder={Exception: str, float: lambda v: v if math.isfinite(v) else str(v)}
        )
        first = errors[0] if errors else {}
        where = ".".join(str(p) for p in first.get("loc", [])[1:])
        message = str(first.get("msg", "Dados inválidos.")).removeprefix("Value error, ")
        if request.url.path == "/api/episodes/new":
            message = "Confira a série, o número, o episódio anterior e o roteiro.json. O arquivo precisa ter a história e as cenas com seus tempos e personagens. Clique em Escolher roteiro.json para enviar o arquivo corrigido."
            where = ""
        return JSONResponse(
            status_code=422,
            content={
                "detail": {
                    "code": "validation_error",
                    "message": f"{where}: {message}" if where else message,
                    "errors": errors,
                }
            },
        )

    # ------------------------------------------------------------ sistema

    @app.get("/api/health", tags=["sistema"], response_model=Health, operation_id="health")
    def health() -> Health:
        return Health(version=__version__)

    @app.get("/api/diagnostics", tags=["sistema"], response_model=Diagnostics, operation_id="get_diagnostics")
    def diagnostics() -> Diagnostics:
        tool = probe_ffmpeg(settings.ffmpeg_path)
        return Diagnostics(
            version=__version__,
            python=sys.version.split()[0],
            platform=platform.platform(),
            sqlite=sqlite3.sqlite_version,
            schema_version=db.schema_version(),
            data_dir=str(settings.data_dir),
            db_path=str(settings.db_path),
            config_file=str(settings.config_file) if settings.config_file else None,
            host=settings.host,
            port=settings.port,
            loopback=settings.is_loopback,
            reviewer_name=settings.reviewer_name,
            import_roots=[ImportRootInfo(path=str(p), exists=p.is_dir()) for p in settings.import_roots],
            max_import_file_mb=round(settings.max_import_file_bytes / (1024 * 1024), 1),
            frontend_built=(settings.frontend_dist / "index.html").is_file(),
            ffmpeg=ToolInfo(**tool.__dict__),
        )

    # ------------------------------------------------------------ projetos

    @app.get(
        "/api/projects", tags=["projetos"], response_model=list[ProjectSummary], operation_id="list_projects"
    )
    def projects() -> list[ProjectSummary]:
        return list_projects(db)

    @app.post(
        "/api/projects",
        tags=["projetos"],
        response_model=ProjectSummary,
        status_code=201,
        operation_id="create_project",
        responses=ERRORS,
    )
    def new_project(data: ProjectCreate) -> ProjectSummary:
        return create_project(db, data, actor)

    @app.get(
        "/api/projects/{project_id}",
        tags=["projetos"],
        response_model=Workspace,
        operation_id="get_project",
        responses=ERRORS,
        summary="get_project: revisão, mídia, frames, blocos, falas e estados de revisão",
    )
    def project(project_id: str) -> Workspace:
        return get_workspace(db, store, project_id)

    @app.patch(
        "/api/projects/{project_id}",
        tags=["projetos"],
        response_model=ProjectSummary,
        operation_id="update_project",
        responses=ERRORS,
    )
    def edit_project(project_id: str, body: ProjectUpdate) -> ProjectSummary:
        return update_project(db, project_id, body.expected_revision, body.patch, actor)

    @app.get(
        "/api/projects/{project_id}/history",
        tags=["projetos"],
        response_model=list[HistoryEntry],
        operation_id="get_project_history",
        responses=ERRORS,
    )
    def history(project_id: str, limit: Annotated[int, Query(ge=1, le=1000)] = 200) -> list[HistoryEntry]:
        return project_history(db, project_id, limit)

    # ------------------------------------------------------------ importação

    @app.get(
        "/api/packages", tags=["importação"], response_model=list[PackageView], operation_id="list_packages"
    )
    def packages() -> list[PackageView]:
        found = discover_packages(settings.import_roots, settings.max_import_file_bytes)
        with db.read() as conn:
            imported: dict[str, list[ImportedProjectRef]] = {}
            for row in conn.execute(
                "SELECT DISTINCT i.fingerprint, p.id, p.name FROM imports i JOIN projects p ON p.id = i.project_id"
            ):
                imported.setdefault(row["fingerprint"], []).append(
                    ImportedProjectRef(id=row["id"], name=row["name"])
                )
        return [
            PackageView(
                package_id=c.package_id,
                name=c.name,
                suggested_name=c.suggested_name,
                display_path=c.display_path,
                readable=c.readable,
                problem=c.problem,
                source_url=c.source_url,
                duration_us=c.duration_us,
                scene_count=c.scene_count,
                segment_count=c.segment_count,
                frame_count=c.frame_count,
                imported_projects=imported.get(c.fingerprint or "", []),
            )
            for c in found
        ]

    @app.post(
        "/api/imports/pilot",
        tags=["importação"],
        response_model=ImportResultView,
        operation_id="import_pilot",
        responses=ERRORS,
        summary="import_pilot: importa um pacote do piloto e devolve project_id e diagnóstico",
    )
    def import_package(body: ImportRequest, response: Response) -> ImportResultView:
        root = resolve_package(settings.import_roots, body.package_id)
        result = import_pilot(
            db,
            store,
            root,
            mode=body.mode,
            name=body.name,
            allow_duplicate=body.allow_duplicate,
            max_file_bytes=settings.max_import_file_bytes,
            actor=actor,
            target_project_id=body.target_project_id,
        )
        response.status_code = 201 if result.created else 200
        return ImportResultView(**result.__dict__)

    # ------------------------------------------------------------ storyboard

    @app.patch(
        "/api/blocks/{block_id}",
        tags=["storyboard"],
        response_model=BlockView,
        operation_id="update_block",
        responses=ERRORS,
        summary="update_block: aplica um patch sobre a revisão esperada e produz nova revisão",
    )
    def edit_block(block_id: str, body: BlockUpdate) -> BlockView:
        return update_block(db, block_id, body.expected_revision, body.patch, actor)

    @app.post(
        "/api/blocks/{block_id}/split",
        tags=["storyboard"],
        response_model=BlockSplitResult,
        operation_id="split_block",
        responses=ERRORS,
    )
    def split(block_id: str, body: BlockSplit) -> BlockSplitResult:
        first, second = split_block(db, block_id, body.expected_revision, body.at_us, actor)
        return BlockSplitResult(first=first, second=second)

    @app.post(
        "/api/blocks/{block_id}/merge-next",
        tags=["storyboard"],
        response_model=BlockView,
        operation_id="merge_block_with_next",
        responses=ERRORS,
    )
    def merge(block_id: str, body: BlockMerge) -> BlockView:
        return merge_with_next(
            db, block_id, body.expected_revision, body.next_block_id, body.next_expected_revision, actor
        )

    @app.get(
        "/api/blocks/{block_id}/revisions",
        tags=["storyboard"],
        response_model=list[RevisionEntry],
        operation_id="list_block_revisions",
        responses=ERRORS,
    )
    def block_history(block_id: str) -> list[RevisionEntry]:
        return block_revisions(db, block_id)

    # ------------------------------------------------------------ transcrição

    @app.patch(
        "/api/segments/{segment_id}",
        tags=["transcrição"],
        response_model=SegmentView,
        operation_id="update_segment",
        responses=ERRORS,
    )
    def edit_segment(segment_id: str, body: SegmentUpdate) -> SegmentView:
        return update_segment(db, segment_id, body.expected_revision, body.patch, actor)

    @app.post(
        "/api/projects/{project_id}/segments",
        tags=["transcrição"],
        response_model=SegmentView,
        status_code=201,
        operation_id="create_segment",
        responses=ERRORS,
    )
    def add_segment(project_id: str, body: SegmentCreate) -> SegmentView:
        return create_segment(
            db,
            project_id,
            body.expected_transcript_revision,
            body.start_us,
            body.end_us,
            body.text,
            body.speaker_label,
            actor,
        )

    @app.delete(
        "/api/segments/{segment_id}",
        tags=["transcrição"],
        status_code=204,
        operation_id="delete_segment",
        responses=ERRORS,
    )
    def remove_segment(segment_id: str, expected_revision: Annotated[int, Query(ge=1)]) -> Response:
        delete_segment(db, segment_id, expected_revision, actor)
        return Response(status_code=204)

    @app.get(
        "/api/segments/{segment_id}/revisions",
        tags=["transcrição"],
        response_model=list[RevisionEntry],
        operation_id="list_segment_revisions",
        responses=ERRORS,
    )
    def segment_history(segment_id: str) -> list[RevisionEntry]:
        return segment_revisions(db, segment_id)

    # ------------------------------------------------------------ aprovação

    @app.post(
        "/api/approvals",
        tags=["aprovação"],
        response_model=DecisionResult,
        operation_id="approve_subject",
        responses=ERRORS,
        summary="approve_subject: decisão humana (aprovar, rejeitar, retirar) sobre uma revisão exata",
    )
    def decide(body: DecisionRequest) -> DecisionResult:
        result = _decide(body)
        if result.recorded:
            # Toda decisão nova registra quem decidiu (pessoa ou agente); as antigas ficam "não registrado".
            kind = "agent" if settings.reviewer_kind == "agent" else "human"
            with db.transaction() as conn:
                conn.execute(
                    "INSERT OR REPLACE INTO decision_actor_kinds (decision_id, actor_kind) VALUES (?, ?)",
                    (result.decision.id, kind),
                )
            result.decision.actor_kind = kind
        return result

    def _decide(body: DecisionRequest) -> DecisionResult:
        if body.subject_type in LIBRARY_SUBJECTS:
            item = library.record_library_decision(
                db,
                store,
                body.subject_type,
                body.subject_id,
                body.subject_revision,
                body.decision,
                actor,
                body.note,
            )
            return DecisionResult(recorded=item.recorded, decision=item.decision, review=item.review)
        if body.subject_type == SubjectType.PROMPT:
            prompt = prompts.record_prompt_decision(
                db, body.subject_id, body.subject_revision, body.decision, actor, body.note
            )
            return DecisionResult(recorded=prompt.recorded, decision=prompt.decision, review=prompt.review)
        outcome = record_decision(
            db, body.subject_type, body.subject_id, body.subject_revision, body.decision, actor, body.note
        )
        return DecisionResult(
            recorded=outcome.recorded,
            decision=outcome.decision,
            review=outcome.review,
            aggregate=outcome.aggregate,
        )

    # ------------------------------------------------------------ mídia

    @app.head("/api/media/{media_id}/content", include_in_schema=False)
    @app.get(
        "/api/media/{media_id}/content", tags=["mídia"], operation_id="get_media_content", responses=ERRORS
    )
    def media_content(media_id: str) -> FileResponse:
        path, mime = media_file(db, store, media_id)
        return FileResponse(
            path, media_type=mime, headers={"Cache-Control": "private, max-age=0, must-revalidate"}
        )

    @app.post(
        "/api/media/{media_id}/compat-copy",
        tags=["mídia"],
        response_model=CompatCopyResult,
        operation_id="create_compat_copy",
        responses={**ERRORS, 502: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
        summary="Gera cópia de compatibilidade (só quando o navegador não reproduz o original)",
    )
    def compat_copy(media_id: str, body: CompatCopyRequest) -> CompatCopyResult:
        info, created = create_compat_copy(
            db,
            store,
            media_id=media_id,
            format_id=body.format,
            ffmpeg_path=settings.ffmpeg_path,
            timeout_s=settings.ffmpeg_timeout_s,
            reason=reason_dict(body.reason),
            actor=actor,
        )
        return CompatCopyResult(media=info, created=created)

    @app.head("/api/assets/{asset_id}/content", include_in_schema=False)
    @app.get(
        "/api/assets/{asset_id}/content", tags=["mídia"], operation_id="get_asset_content", responses=ERRORS
    )
    def asset_content(asset_id: str) -> FileResponse:
        path, mime = frame_file(db, store, asset_id)
        return FileResponse(path, media_type=mime, headers={"Cache-Control": "private, max-age=86400"})

    # ------------------------------------------------------------ exportação

    @app.get(
        "/api/projects/{project_id}/exports/storyboard.json",
        tags=["exportação"],
        operation_id="export_storyboard_json",
        responses=ERRORS,
    )
    def export_json(project_id: str) -> Response:
        ws = get_workspace(db, store, project_id)
        return Response(
            storyboard_json_text(ws, sounds_service.list_annotations(db, project_id)),
            media_type="application/json; charset=utf-8",
            headers=_attachment(export_names(ws)["json"]),
        )

    @app.get(
        "/api/projects/{project_id}/exports/storyboard.md",
        tags=["exportação"],
        operation_id="export_storyboard_markdown",
        responses=ERRORS,
    )
    def export_md(project_id: str) -> Response:
        ws = get_workspace(db, store, project_id)
        return Response(
            markdown_text(ws, sounds_service.list_annotations(db, project_id)),
            media_type="text/markdown; charset=utf-8",
            headers=_attachment(export_names(ws)["md"]),
        )

    @app.get(
        "/api/projects/{project_id}/exports/transcript.srt",
        tags=["exportação"],
        operation_id="export_transcript_srt",
        responses=ERRORS,
    )
    def export_srt(
        project_id: str,
        include_sounds: Annotated[
            bool,
            Query(description="Incluir os sons conferidos como legendas à parte (ex.: [riso]). Padrão: não."),
        ] = False,
    ) -> Response:
        ws = get_workspace(db, store, project_id)
        sounds = sounds_service.list_annotations(db, project_id) if include_sounds else None
        return Response(
            srt_text(ws, sounds).encode("utf-8"),
            media_type="application/x-subrip; charset=utf-8",
            headers=_attachment(export_names(ws)["srt"]),
        )

    @app.get(
        "/api/projects/{project_id}/exports/review-package.zip",
        tags=["exportação"],
        operation_id="export_review_package",
        responses=ERRORS,
    )
    def export_zip(project_id: str, include_media: bool = True) -> Response:
        ws = get_workspace(db, store, project_id)
        data = review_package_bytes(db, store, project_id, include_media=include_media)
        return Response(data, media_type="application/zip", headers=_attachment(export_names(ws)["zip"]))

    # ------------------------------------------------------------ biblioteca

    @app.get(
        "/api/projects/{project_id}/library",
        tags=["biblioteca"],
        response_model=LibraryView,
        operation_id="get_library",
        responses=ERRORS,
    )
    def get_library(project_id: str) -> LibraryView:
        return library.library_view(db, store, project_id)

    @app.post(
        "/api/projects/{project_id}/library/entities",
        tags=["biblioteca"],
        response_model=EntityView,
        status_code=201,
        operation_id="create_entity",
        responses=ERRORS,
        summary="create_entity: personagem, cenário ou objeto em rascunho (revisão 1)",
    )
    def new_entity(project_id: str, body: EntityCreate) -> EntityView:
        return library.create_entity(db, store, project_id, body, actor)

    @app.get(
        "/api/library/entities/{entity_id}",
        tags=["biblioteca"],
        response_model=EntityView,
        operation_id="get_entity",
        responses=ERRORS,
    )
    def entity(entity_id: str) -> EntityView:
        return library.get_entity(db, store, entity_id)

    @app.patch(
        "/api/library/entities/{entity_id}",
        tags=["biblioteca"],
        response_model=EntityView,
        operation_id="update_entity",
        responses=ERRORS,
    )
    def edit_entity(entity_id: str, body: EntityUpdate) -> EntityView:
        return library.update_entity(db, store, entity_id, body.expected_revision, body.patch, actor)

    @app.delete(
        "/api/library/entities/{entity_id}",
        tags=["biblioteca"],
        status_code=204,
        operation_id="delete_entity",
        responses=ERRORS,
    )
    def remove_entity(entity_id: str, expected_revision: Annotated[int, Query(ge=1)]) -> Response:
        library.delete_entity(db, entity_id, expected_revision, actor)
        return Response(status_code=204)

    @app.get(
        "/api/library/entities/{entity_id}/revisions",
        tags=["biblioteca"],
        response_model=list[RevisionEntry],
        operation_id="list_entity_revisions",
        responses=ERRORS,
    )
    def entity_history(entity_id: str) -> list[RevisionEntry]:
        return library.entity_revisions(db, entity_id)

    @app.get(
        "/api/library/entities/{entity_id}/dramatic-profile", tags=["biblioteca"],
        response_model=DramaticProfileView, operation_id="get_dramatic_profile", responses=ERRORS,
        summary="Ficha dramática do personagem: revisões, a mostrada, as fontes de agora e o que mudou",
    )  # fmt: skip
    def get_dramatic_profile(entity_id: str) -> DramaticProfileView:
        return dramatic_profiles.profile_view(db, entity_id)

    @app.post(
        "/api/library/entities/{entity_id}/dramatic-profile", tags=["biblioteca"],
        response_model=DramaticProfileView, status_code=201, operation_id="propose_dramatic_profile",
        responses=ERRORS,
        summary="Propõe uma revisão nova da ficha; recusa se as fontes lidas (sources_read) já mudaram",
    )  # fmt: skip
    def propose_dramatic_profile(entity_id: str, body: ProfilePropose) -> DramaticProfileView:
        return dramatic_profiles.propose_profile(db, entity_id, body, actor, settings.reviewer_kind)

    @app.post(
        "/api/library/entities/{entity_id}/dramatic-profile/decision", tags=["biblioteca"],
        response_model=DramaticProfileView, operation_id="decide_dramatic_profile", responses=ERRORS,
        summary="Aprova ou recusa a revisão mais nova da ficha (aprovar confere as fontes de novo)",
    )  # fmt: skip
    def decide_dramatic_profile(entity_id: str, body: ProfileDecision) -> DramaticProfileView:
        return dramatic_profiles.decide_profile(db, entity_id, body, actor, settings.reviewer_kind)

    @app.get(
        "/api/projects/{project_id}/dramatic-profiles", tags=["biblioteca"],
        response_model=CharacterProfilesView, operation_id="list_dramatic_profiles", responses=ERRORS,
        summary="Fichas dramáticas de todos os personagens ativos do projeto (com ou sem ficha)",
    )  # fmt: skip
    def list_dramatic_profiles(project_id: str) -> CharacterProfilesView:
        return dramatic_profiles.project_profiles(db, project_id)

    # ------------------------------------------------------------ influencer (F2-26, MVP1: sem envio nem fila)

    @app.get(
        "/api/projects/{project_id}/influencers", tags=["influencer"], response_model=InfluencerListView,
        operation_id="list_influencers", responses=ERRORS,
        summary="Influencers do projeto (personagens com ficha) e os personagens que ainda podem ganhar ficha",
    )  # fmt: skip
    def list_influencers(project_id: str) -> InfluencerListView:
        return influencer_posts.list_influencers(db, store, project_id)

    @app.get(
        "/api/library/entities/{entity_id}/influencer", tags=["influencer"], response_model=InfluencerProfileView,
        operation_id="get_influencer_profile", responses=ERRORS,
        summary="Ficha de influencer do personagem: revisões, a que vale, opções da Biblioteca e o que mudou",
    )  # fmt: skip
    def get_influencer_profile(entity_id: str) -> InfluencerProfileView:
        return influencer_profiles.profile_view(db, store, entity_id)

    @app.post(
        "/api/library/entities/{entity_id}/influencer", tags=["influencer"], response_model=InfluencerProfileView,
        status_code=201, operation_id="save_influencer_profile", responses=ERRORS,
        summary="Grava uma revisão nova da ficha em rascunho; recusa se a Biblioteca lida (sources_read) mudou",
    )  # fmt: skip
    def save_influencer_profile(entity_id: str, body: ProfileSave) -> InfluencerProfileView:
        return influencer_profiles.save_profile(db, store, entity_id, body, actor, settings.reviewer_kind)

    @app.post(
        "/api/library/entities/{entity_id}/influencer/decision", tags=["influencer"],
        response_model=InfluencerProfileView, operation_id="decide_influencer_profile", responses=ERRORS,
        summary="Aprova ou recusa a revisão mais nova (aprovar exige fontes iguais e aprovadas e os campos essenciais)",
    )  # fmt: skip
    def decide_influencer_profile(entity_id: str, body: InfluencerDecision) -> InfluencerProfileView:
        return influencer_profiles.decide_profile(db, store, entity_id, body, actor, settings.reviewer_kind)

    @app.get(
        "/api/projects/{project_id}/influencer-motions", tags=["influencer"], response_model=list[MotionView],
        operation_id="list_influencer_motions", responses=ERRORS, summary="Banco de movimentos (drivers) do projeto",
    )  # fmt: skip
    def list_influencer_motions(project_id: str) -> list[MotionView]:
        return influencer_motions.list_motions(db, project_id)

    @app.post(
        "/api/projects/{project_id}/influencer-motions", tags=["influencer"], response_model=MotionView,
        status_code=201, operation_id="import_influencer_motion",
        responses={**ERRORS, 413: {"model": ErrorResponse}, 502: {"model": ErrorResponse},
                   503: {"model": ErrorResponse}},
        summary="Importa um vídeo curto local de dança ou gesto, com origem e direitos; prepara trecho, miniatura e "
        "folha (FFmpeg)",
        openapi_extra={"requestBody": {
            "required": True, "description": "Bytes do vídeo, como estão. O navegador nunca envia um caminho.",
            "content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}},
        }},
    )  # fmt: skip
    async def import_influencer_motion(
        project_id: str,
        request: Request,
        titulo: Annotated[str, Query(min_length=1, max_length=120)],
        tipo: MotionKind,
        direitos: Rights,
        arquivo: Annotated[str, Query(max_length=255)] = "movimento.mp4",
        origem: Annotated[str, Query(max_length=1000)] = "",
        quem: Annotated[str, Query(max_length=300)] = "",
        licenca: Annotated[str, Query(max_length=1000)] = "",
    ) -> MotionView:
        tmp = settings.data_dir / "tmp"
        tmp.mkdir(parents=True, exist_ok=True)
        part = tmp / f"movimento-{uuid.uuid4()}.part"
        size = 0
        try:
            with part.open("wb") as out:
                async for chunk in request.stream():
                    size += len(chunk)
                    if size > influencer_motions.MAX_MOTION_BYTES:
                        raise PayloadTooLarge("O vídeo passa do limite de 300 MB do banco de movimentos.")
                    out.write(chunk)
            if size == 0:
                raise ImportRejected("O arquivo enviado está vazio.")
            return await run_in_threadpool(
                influencer_motions.import_motion, db, store, settings, project_id, part, original_name=arquivo,
                title=titulo, kind=tipo, rights=direitos, origin=origem, performer=quem, rights_note=licenca,
                actor=actor,
            )  # fmt: skip
        finally:
            part.unlink(missing_ok=True)

    @app.get(
        "/api/influencer-motions/{motion_id}", tags=["influencer"], response_model=MotionView,
        operation_id="get_influencer_motion", responses=ERRORS,
    )  # fmt: skip
    def get_influencer_motion(motion_id: str) -> MotionView:
        return influencer_motions.get_motion(db, motion_id)

    @app.patch(
        "/api/influencer-motions/{motion_id}", tags=["influencer"], response_model=MotionView,
        operation_id="update_influencer_motion", responses={**ERRORS, 502: {"model": ErrorResponse}},
        summary="Revisão nova do movimento (trecho, direitos, conferência); trecho ou áudio novos refazem os derivados",
    )  # fmt: skip
    async def update_influencer_motion(motion_id: str, body: MotionPatch) -> MotionView:
        return await run_in_threadpool(
            influencer_motions.update_motion, db, store, settings, motion_id, body, actor
        )

    @app.get(
        "/api/influencer-motions/{motion_id}/revisions", tags=["influencer"], response_model=list[RevisionLog],
        operation_id="list_influencer_motion_revisions", responses=ERRORS,
    )  # fmt: skip
    def influencer_motion_revisions(motion_id: str) -> list[RevisionLog]:
        return influencer_motions.motion_revisions(db, motion_id)

    @app.head("/api/influencer-motions/{motion_id}/files/{which}", include_in_schema=False)
    @app.get(
        "/api/influencer-motions/{motion_id}/files/{which}", tags=["influencer"],
        operation_id="get_influencer_motion_file", responses=ERRORS,
        summary="Original, trecho, miniatura ou folha (os derivados são os da revisão atual)",
    )  # fmt: skip
    def influencer_motion_file(motion_id: str, which: str) -> FileResponse:
        path, mime = influencer_motions.motion_file(db, store, motion_id, which)
        return FileResponse(path, media_type=mime, headers={"Cache-Control": "private, max-age=0, must-revalidate"})

    @app.get(
        "/api/projects/{project_id}/influencer-posts", tags=["influencer"], response_model=list[PostView],
        operation_id="list_influencer_posts", responses=ERRORS,
        summary="Rascunhos de post (sem envio): cada um com as pendências das entradas",
    )  # fmt: skip
    def list_influencer_posts(project_id: str) -> list[PostView]:
        return influencer_posts.list_posts(db, store, project_id)

    @app.post(
        "/api/projects/{project_id}/influencer-posts", tags=["influencer"], response_model=PostView,
        status_code=201, operation_id="create_influencer_post", responses=ERRORS,
        summary="Cria um rascunho de post (ficha aprovada; movimento usável, nunca “só pesquisa”). Não envia",
    )  # fmt: skip
    def create_influencer_post(project_id: str, body: PostWrite) -> PostView:
        return influencer_posts.save_post(db, store, project_id, None, body, actor)

    @app.put(
        "/api/projects/{project_id}/influencer-posts/{post_id}", tags=["influencer"], response_model=PostView,
        operation_id="update_influencer_post", responses=ERRORS,
        summary="Grava uma revisão nova do rascunho de post. Não envia",
    )  # fmt: skip
    def update_influencer_post(project_id: str, post_id: str, body: PostWrite) -> PostView:
        return influencer_posts.save_post(db, store, project_id, post_id, body, actor)

    @app.get(
        "/api/influencer-posts/{post_id}/revisions", tags=["influencer"], response_model=list[RevisionLog],
        operation_id="list_influencer_post_revisions", responses=ERRORS,
    )  # fmt: skip
    def influencer_post_revisions(post_id: str) -> list[RevisionLog]:
        return influencer_posts.post_revisions(db, post_id)

    @app.get(
        "/api/influencer-posts/{post_id}/package.zip", tags=["influencer"],
        operation_id="download_influencer_post_package", responses=ERRORS,
        summary="Pacote de entrada rastreável (manifesto, imagens, trecho, roteiro) para uso manual; só de post pronto",
    )  # fmt: skip
    def influencer_post_package(post_id: str) -> FileResponse:
        path, name = influencer_posts.build_package(db, store, post_id, settings.data_dir / "tmp", actor)
        return FileResponse(
            path, media_type="application/zip", filename=name, background=BackgroundTask(path.unlink, missing_ok=True)
        )

    # ------------------------------------------------------------ edição profissional (F2-27: nada é publicado)

    @app.get(
        "/api/projects/{project_id}/editing", tags=["edição"], response_model=EditingView,
        operation_id="get_editing", responses=ERRORS,
        summary="Plano de edição (revisões), MP4 finais de origem, trilhas, MP4 editados com a revisão e o que falta",
    )  # fmt: skip
    def get_editing(project_id: str) -> EditingView:
        return editing.editing_view(db, store, project_id)

    @app.get(
        "/api/projects/{project_id}/editing/draft", tags=["edição"], response_model=EditDraft,
        operation_id="draft_edit_plan", responses=ERRORS,
        summary="Rascunho automático do plano (falas, clarões nas trocas de cenário, etiquetas, gancho, batidas e "
        "revelação). Não grava: ajuste e salve com save_edit_plan",
    )  # fmt: skip
    def draft_edit_plan(project_id: str, fonte: Annotated[str | None, Query(max_length=80)] = None) -> EditDraft:
        return editing.draft_plan(db, store, project_id, fonte)

    @app.put(
        "/api/projects/{project_id}/editing/plan", tags=["edição"], response_model=EditingView,
        operation_id="save_edit_plan", responses=ERRORS,
        summary="Grava uma revisão nova do plano (os mesmos campos do PLANO do editor_pro.py; fonte_id e "
        "musica.trilha_id no lugar de caminhos). Recusa se a revisão vista não é a mais nova",
    )  # fmt: skip
    def save_edit_plan(project_id: str, body: EditPlanSave) -> EditingView:
        return editing.save_plan(db, store, project_id, body, actor, settings.reviewer_kind)

    @app.post(
        "/api/projects/{project_id}/editing/tracks", tags=["edição"], response_model=EditTrackView,
        status_code=201, operation_id="import_edit_track",
        responses={**ERRORS, 413: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
        summary="Envia uma trilha local (áudio), com a origem; a marcada como original da série é a padrão do rascunho",
        openapi_extra={"requestBody": {
            "required": True, "description": "Bytes do áudio, como estão. O navegador nunca envia um caminho.",
            "content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}},
        }},
    )  # fmt: skip
    async def import_edit_track(
        project_id: str,
        request: Request,
        nome: Annotated[str, Query(min_length=1, max_length=120)],
        origem: Annotated[str, Query(min_length=1, max_length=500)],
        serie: bool = False,
        arquivo: Annotated[str, Query(max_length=255)] = "trilha.wav",
    ) -> EditTrackView:
        tmp = settings.data_dir / "tmp"
        tmp.mkdir(parents=True, exist_ok=True)
        part = tmp / f"trilha-{uuid.uuid4()}.part"
        size = 0
        try:
            with part.open("wb") as out:
                async for chunk in request.stream():
                    size += len(chunk)
                    if size > editing.MAX_TRACK_BYTES:
                        raise PayloadTooLarge("A trilha passa do limite de 200 MB.")
                    out.write(chunk)
            if size == 0:
                raise ImportRejected("O arquivo enviado está vazio.")
            return await run_in_threadpool(
                editing.import_track, db, store, settings, project_id, part, original_name=arquivo, name=nome,
                origin_note=origem, series_original=serie, actor=actor,
            )  # fmt: skip
        finally:
            part.unlink(missing_ok=True)

    @app.head("/api/edit-tracks/{track_id}/file", include_in_schema=False)
    @app.get("/api/edit-tracks/{track_id}/file", tags=["edição"], operation_id="get_edit_track_file", responses=ERRORS)
    def edit_track_file(track_id: str) -> FileResponse:
        path = editing.track_file(db, store, track_id)
        return FileResponse(path, media_type=mimetypes.guess_type(path.name)[0] or "application/octet-stream")

    @app.post(
        "/api/projects/{project_id}/editing/renders", tags=["edição"], response_model=PreviewStarted,
        status_code=202, operation_id="start_edit_render", responses=ERRORS,
        summary="Gera o MP4 editado da revisão do plano vista (tarefa render_edicao). Nada é publicado",
    )  # fmt: skip
    def start_edit_render(project_id: str, body: EditRenderRequest) -> PreviewStarted:
        return editing.start_render(db, store, project_id, body, actor, settings.reviewer_kind)

    @app.get(
        "/api/edit-renders/{render_id}", tags=["edição"], response_model=EditRenderView,
        operation_id="get_edit_render", responses=ERRORS,
    )  # fmt: skip
    def get_edit_render(render_id: str) -> EditRenderView:
        return editing.get_render(db, store, render_id)

    @app.post(
        "/api/edit-renders/{render_id}/review", tags=["edição"], response_model=EditRenderView,
        operation_id="review_edit_render", responses=ERRORS,
        summary="Grava os ✔/✘ dos 7 itens (skill, seção 6); ready=true marca “pronto para postar” (só com os 7 ✔)",
    )  # fmt: skip
    def review_edit_render(render_id: str, body: EditReviewIn) -> EditRenderView:
        return editing.review_render(db, store, render_id, body, actor, settings.reviewer_kind)

    @app.head("/api/edit-renders/{render_id}/files/{which}", include_in_schema=False)
    @app.get(
        "/api/edit-renders/{render_id}/files/{which}", tags=["edição"], operation_id="get_edit_render_file",
        responses=ERRORS, summary="video (MP4 editado), folha (1 quadro/s), folha-inicio (0–3 s) ou legendas (ASS)",
    )  # fmt: skip
    def edit_render_file(render_id: str, which: str, download: bool = False) -> FileResponse:
        path, mime, name = editing.render_file(db, store, render_id, which)
        if download:
            return FileResponse(path, media_type=mime, filename=name)
        return FileResponse(path, media_type=mime, headers={"Cache-Control": "private, max-age=0, must-revalidate"})

    @app.post(
        "/api/library/entities/{entity_id}/variants",
        tags=["biblioteca"],
        response_model=VariantView,
        status_code=201,
        operation_id="add_entity_variant",
        responses=ERRORS,
        summary="add_entity_variant: o mesmo item ganha uma variante (ex.: outro figurino), em rascunho",
    )
    def new_variant(entity_id: str, body: VariantCreate) -> VariantView:
        return library.add_entity_variant(db, store, entity_id, body, actor)

    @app.patch(
        "/api/library/variants/{variant_id}",
        tags=["biblioteca"],
        response_model=VariantView,
        operation_id="update_variant",
        responses=ERRORS,
    )
    def edit_variant(variant_id: str, body: VariantUpdate) -> VariantView:
        return library.update_variant(db, store, variant_id, body.expected_revision, body.patch, actor)

    @app.delete(
        "/api/library/variants/{variant_id}",
        tags=["biblioteca"],
        status_code=204,
        operation_id="delete_variant",
        responses=ERRORS,
    )
    def remove_variant(variant_id: str, expected_revision: Annotated[int, Query(ge=1)]) -> Response:
        library.delete_variant(db, variant_id, expected_revision, actor)
        return Response(status_code=204)

    @app.get(
        "/api/library/variants/{variant_id}/revisions",
        tags=["biblioteca"],
        response_model=list[RevisionEntry],
        operation_id="list_variant_revisions",
        responses=ERRORS,
    )
    def variant_history(variant_id: str) -> list[RevisionEntry]:
        return library.variant_revisions(db, variant_id)

    @app.post(
        "/api/projects/{project_id}/library/uploads",
        tags=["biblioteca"],
        response_model=UploadResult,
        status_code=201,
        operation_id="upload_reference_image",
        responses={**ERRORS, 413: {"model": ErrorResponse, "description": "Imagem grande demais."}},
        summary="Carrega uma imagem da adaptação (PNG, JPEG ou WebP), guardada pelo conteúdo",
        openapi_extra={"requestBody": IMAGE_BODY},
    )
    async def upload_image(project_id: str, request: Request, response: Response) -> UploadResult:
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > MAX_REFERENCE_IMAGE_BYTES:
                limit = MAX_REFERENCE_IMAGE_BYTES // (1024 * 1024)
                return JSONResponse(  # type: ignore[return-value]
                    status_code=413,
                    content={
                        "detail": {
                            "code": "image_too_large",
                            "message": f"A imagem tem mais de {limit} MB. Reduza o tamanho e envie de novo.",
                        }
                    },
                )
        name = unquote(request.headers.get("x-nome-arquivo", "")) or None
        result = await run_in_threadpool(
            library.upload_reference_image, db, store, project_id, bytes(body), name, actor
        )
        response.status_code = 201 if result.created else 200
        return result

    @app.post(
        "/api/library/entities/{entity_id}/references",
        tags=["biblioteca"],
        response_model=ReferenceView,
        status_code=201,
        operation_id="attach_reference",
        responses=ERRORS,
        summary="attach_reference: liga uma imagem carregada ao item ou a uma variante, em rascunho",
    )
    def new_reference(entity_id: str, body: ReferenceAttach) -> ReferenceView:
        return library.attach_reference(db, store, entity_id, body, actor)

    @app.patch(
        "/api/library/references/{reference_id}",
        tags=["biblioteca"],
        response_model=ReferenceView,
        operation_id="update_reference",
        responses=ERRORS,
    )
    def edit_reference(reference_id: str, body: ReferenceUpdate) -> ReferenceView:
        return library.update_reference(db, store, reference_id, body.expected_revision, body.patch, actor)

    @app.delete(
        "/api/library/references/{reference_id}",
        tags=["biblioteca"],
        status_code=204,
        operation_id="detach_reference",
        responses=ERRORS,
    )
    def remove_reference(reference_id: str, expected_revision: Annotated[int, Query(ge=1)]) -> Response:
        library.detach_reference(db, reference_id, expected_revision, actor)
        return Response(status_code=204)

    @app.get(
        "/api/library/references/{reference_id}/revisions",
        tags=["biblioteca"],
        response_model=list[RevisionEntry],
        operation_id="list_reference_revisions",
        responses=ERRORS,
    )
    def reference_history(reference_id: str) -> list[RevisionEntry]:
        return library.reference_revisions(db, reference_id)

    @app.put(
        "/api/blocks/{block_id}/cast",
        tags=["biblioteca"],
        response_model=BlockCast,
        operation_id="set_block_cast",
        responses=ERRORS,
        summary="Elenco do bloco (substitui o anterior); não muda a revisão do bloco",
    )
    def cast(block_id: str, body: BlockCastUpdate) -> BlockCast:
        return library.set_block_cast(db, block_id, body, actor)

    @app.put(
        "/api/library/entities/{entity_id}/blocks",
        tags=["biblioteca"],
        response_model=EntityView,
        operation_id="set_entity_blocks",
        responses=ERRORS,
        summary="Blocos em que o item aparece (e com qual variante)",
    )
    def entity_blocks(entity_id: str, body: EntityBlocksUpdate) -> EntityView:
        return library.set_entity_blocks(db, store, entity_id, body, actor)

    # ------------------------------------------------------------ leitura narrativa (história)

    @app.get(
        "/api/projects/{project_id}/narrative",
        tags=["história"],
        response_model=NarrativeView,
        operation_id="narrative_view",
        responses=ERRORS,
        summary="Contexto da história, leitura aceita por bloco, cobertura e propostas do agente",
    )
    def get_narrative(project_id: str) -> NarrativeView:
        return narrative.narrative_view(db, project_id)

    @app.post(
        "/api/projects/{project_id}/narrative/proposals",
        tags=["história"],
        response_model=NarrativeImportResult,
        operation_id="import_narrative_reading",
        responses=ERRORS,
        summary="Importa o arquivo JSON da leitura narrativa feita pelo agente (caminho sem MCP); fica pendente",
        openapi_extra={
            "requestBody": {
                "required": True,
                "content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}},
            }
        },
    )
    async def post_narrative(project_id: str, request: Request, response: Response) -> NarrativeImportResult:
        body = await request.body()
        if len(body) > 5 * 1024 * 1024:
            return JSONResponse(  # type: ignore[return-value]
                status_code=413,
                content={
                    "detail": {"code": "file_too_large", "message": "Arquivo grande demais (máximo 5 MB)."}
                },
            )
        doc = narrative.parse_document(body)
        result = narrative.import_reading(db, project_id, doc, "arquivo", actor, store=store)
        response.status_code = 201 if result.created else 200
        return result

    @app.post(
        "/api/projects/{project_id}/analysis-packages",
        tags=["história"],
        response_model=AnalysisPackageView,
        status_code=201,
        operation_id="create_analysis_package",
        responses=ERRORS,
        summary="Monta o pacote de análise das cenas escolhidas (para o Claude sem MCP); grava a foto das versões",
    )
    def post_analysis_package(project_id: str, body: AnalysisPackageCreate) -> AnalysisPackageView:
        return analysis_package.create_package(db, store, project_id, body, actor, settings.reviewer_kind)

    @app.get(
        "/api/projects/{project_id}/analysis-packages",
        tags=["história"],
        response_model=list[AnalysisPackageView],
        operation_id="list_analysis_packages",
        responses=ERRORS,
        summary="Pacotes de análise exportados, com respostas importadas e o que mudou desde cada um",
    )
    def get_analysis_packages(project_id: str) -> list[AnalysisPackageView]:
        return analysis_package.list_packages(db, store, project_id)

    @app.get(
        "/api/analysis-packages/{package_id}/package.zip",
        tags=["história"],
        operation_id="download_analysis_package",
        responses=ERRORS,
        summary="O zip do pacote de análise (refeito da foto gravada, sempre igual)",
    )
    def download_analysis_package(package_id: str) -> Response:
        name, data = analysis_package.package_zip(db, store, package_id)
        return Response(data, media_type="application/zip", headers=_attachment(name))

    @app.post(
        "/api/narrative-proposals/{proposal_id}/accept",
        tags=["história"],
        response_model=NarrativeProposalView,
        operation_id="accept_narrative_reading",
        responses=ERRORS,
        summary="Aceita a leitura (toda ou os blocos escolhidos); registra quem decidiu e se foi usuário ou agente",
    )
    def accept_narrative(proposal_id: str, body: NarrativeAccept) -> NarrativeProposalView:
        return narrative.accept_reading(db, proposal_id, body, actor, settings.reviewer_kind)

    @app.post(
        "/api/narrative-proposals/{proposal_id}/discard",
        tags=["história"],
        response_model=NarrativeProposalView,
        operation_id="discard_narrative_reading",
        responses=ERRORS,
    )
    def discard_narrative(proposal_id: str, body: NarrativeDiscard | None = None) -> NarrativeProposalView:
        return narrative.discard_reading(
            db, proposal_id, actor, settings.reviewer_kind, reason=body.reason if body else None
        )

    @app.get(
        "/api/projects/{project_id}/narrative/library-plan",
        tags=["história"],
        response_model=LibraryPlan,
        operation_id="narrative_library_plan",
        responses=ERRORS,
        summary="Prévia: o que a leitura aceita cria, reaproveita e vincula na Biblioteca (nada é gravado)",
    )
    def get_library_plan(project_id: str) -> LibraryPlan:
        return library_plan.build_plan(db, store, project_id)

    @app.post(
        "/api/projects/{project_id}/narrative/library-apply",
        tags=["história"],
        response_model=LibraryApplyResult,
        operation_id="narrative_library_apply",
        responses=ERRORS,
        summary="Aplica a prévia em lote: rascunhos novos, aparências e vínculos; registra quem decidiu",
    )
    def post_library_apply(project_id: str, body: LibraryApply) -> LibraryApplyResult:
        return library_plan.apply_plan(db, store, project_id, body, actor, settings.reviewer_kind)

    @app.post(
        "/api/projects/{project_id}/narrative/prompt-proposals",
        tags=["história"],
        response_model=ReadingPromptsResult,
        operation_id="propose_prompts_from_reading",
        responses=ERRORS,
        summary="Propostas de prompt pela leitura aceita e pelas fichas (só blocos com leitura; nada é aceito)",
    )
    def post_reading_prompts(project_id: str, body: ReadingPromptsRequest) -> ReadingPromptsResult:
        return reading_prompts.propose_from_reading(db, project_id, actor, body.block_ids)

    @app.get(
        "/api/projects/{project_id}/review-set",
        tags=["aprovação"],
        response_model=ReviewSetView,
        operation_id="review_set",
        responses=ERRORS,
        summary="Revisão em conjunto: o que falta aprovar nas cenas (bloco, elenco, imagens, prompt)",
    )
    def get_review_set(project_id: str, blocks: Annotated[str, Query(min_length=1)]) -> ReviewSetView:
        return review_sets.build_review_set(db, store, project_id, [b for b in blocks.split(",") if b])

    @app.post(
        "/api/projects/{project_id}/review-set/approve",
        tags=["aprovação"],
        response_model=ReviewSetResult,
        operation_id="approve_review_set",
        responses=ERRORS,
        summary="Aprova o conjunto com as revisões exatas vistas (se algo mudou, nada é aprovado)",
    )
    def post_review_set(project_id: str, body: ReviewSetApprove) -> ReviewSetResult:
        return review_sets.approve_review_set(db, store, project_id, body, actor, settings.reviewer_kind)

    @app.post(
        "/api/projects/{project_id}/derive",
        tags=["adaptação"],
        response_model=DeriveResult,
        status_code=201,
        operation_id="derive_project",
        responses=ERRORS,
        summary="Cria um projeto derivado para a adaptação (mídia por vínculo; cenas, falas e leitura copiadas; origem intacta)",
    )
    def post_derive(project_id: str, body: DeriveRequest) -> DeriveResult:
        return derive.derive_project(db, store, project_id, body, actor, settings.reviewer_kind)

    @app.get(
        "/api/projects/{project_id}/adaptation/roles",
        tags=["adaptação"],
        response_model=AdaptationView,
        operation_id="adaptation",
        responses=ERRORS,
        summary="Papéis da leitura e as decisões da adaptação (aparências, traços essenciais), e o glossário",
    )
    def get_adaptation(project_id: str) -> AdaptationView:
        return adapting.adaptation_view(db, store, project_id)

    @app.post(
        "/api/projects/{project_id}/adaptation/roles",
        tags=["adaptação"],
        response_model=RoleView,
        operation_id="decide_adaptation_role",
        responses=ERRORS,
        summary="Decide um papel: manter, item deste projeto, de outro projeto (cópia), ficha nova ou tirar da cena",
    )
    def post_role(project_id: str, body: RoleDecisionIn) -> RoleView:
        return adapting.decide_role(db, store, project_id, body, actor, settings.reviewer_kind)

    @app.put(
        "/api/projects/{project_id}/adaptation/glossary",
        tags=["adaptação"],
        operation_id="set_adaptation_glossary",
        responses=ERRORS,
        summary="Grava o glossário da adaptação (termo do original → equivalente; vazio = só vigiar)",
    )
    def put_glossary(project_id: str, body: GlossaryUpdate) -> list[dict]:
        return adapting.set_glossary(db, project_id, body, actor, settings.reviewer_kind)

    @app.post(
        "/api/projects/{project_id}/adaptation/apply",
        tags=["adaptação"],
        response_model=ApplyResult,
        operation_id="apply_adaptation",
        responses=ERRORS,
        summary="Leva as decisões às cenas: elenco com a aparência mapeada e nomes no texto (a leitura não muda)",
    )
    def post_apply(project_id: str, body: ApplyIn) -> ApplyResult:
        return adapting.apply_adaptation(db, store, project_id, body, actor, settings.reviewer_kind)

    @app.post(
        "/api/projects/{project_id}/appearance-references",
        tags=["adaptação"],
        response_model=AppearanceSupport,
        operation_id="decide_appearance_reference",
        responses=ERRORS,
        summary="Aparência sem imagem própria: o que fazer com a imagem principal (apoio, retirar, preparar a certa)",
    )
    def post_appearance_reference(project_id: str, body: AppearanceReferenceDecide) -> AppearanceSupport:
        return appearance_refs.decide(db, project_id, body, actor, settings.reviewer_kind)

    @app.get(
        "/api/library/catalog",
        tags=["adaptação"],
        response_model=list[CatalogItem],
        operation_id="library_catalog",
        responses=ERRORS,
        summary="Itens das Bibliotecas de todos os projetos (para copiar com origem)",
    )
    def get_catalog(exclude: str | None = None) -> list[CatalogItem]:
        return copying.library_catalog(db, store, exclude)

    @app.post(
        "/api/projects/{project_id}/library/copy",
        tags=["adaptação"],
        response_model=CopyResult,
        status_code=201,
        operation_id="copy_library_entity",
        responses=ERRORS,
        summary="Copia um item de outro projeto, com origem e versão (a cópia é independente)",
    )
    def post_copy(project_id: str, body: CopyRequest) -> CopyResult:
        return copying.copy_entity(db, store, project_id, body, actor, settings.reviewer_kind)

    @app.get(
        "/api/projects/{project_id}/library/origins",
        tags=["adaptação"],
        response_model=list[OriginView],
        operation_id="library_origins",
        responses=ERRORS,
        summary="Itens copiados de outros projetos, com a origem e as versões",
    )
    def get_origins(project_id: str) -> list[OriginView]:
        return copying.origins(db, project_id)

    @app.post("/api/episodes/new", tags=["esteira"], operation_id="prepare_new_episode", responses=ERRORS)
    def new_episode(body: NewEpisode) -> dict:
        agent = current_agent()
        return prepare_episode(db, store, body, agent or actor, "agent" if agent else settings.reviewer_kind)

    @app.get("/api/projects/{project_id}/episode", tags=["esteira"])
    def get_episode(project_id: str) -> dict:
        return episode_state.view(db, store, project_id)

    @app.put("/api/projects/{project_id}/episode/config", tags=["esteira"])
    def configure_episode(project_id: str, body: episode_state.EpisodeConfig) -> dict:
        return episode_state.configure(db, store, project_id, body, actor, settings.reviewer_kind)

    @app.post("/api/projects/{project_id}/episode/checkpoint", tags=["esteira"])
    def checkpoint_episode(project_id: str, body: episode_state.Checkpoint) -> dict:
        return episode_state.checkpoint(db, store, project_id, body, actor)

    @app.post("/api/projects/{project_id}/episode/decision", tags=["esteira"])
    def decide_episode(project_id: str, body: episode_state.EpisodeDecision) -> dict:
        return episode_state.decide(db, store, project_id, body, actor, settings.reviewer_kind)

    @app.post("/api/projects/{project_id}/episode/redo", tags=["esteira"])
    def redo_episode(project_id: str, body: episode_state.EpisodeRedo) -> dict:
        return episode_state.redo(db, store, project_id, body, actor)

    @app.get(
        "/api/projects/{project_id}/pipeline",
        tags=["esteira"],
        response_model=PipelineView,
        operation_id="pipeline",
        responses=ERRORS,
        summary="Esteira por cena: estado de cada etapa (História → Biblioteca → Prompts → Produção), bloqueio e próxima ação",
    )
    def get_pipeline(project_id: str) -> PipelineView:
        return pipeline.build_pipeline(db, store, project_id)

    @app.post(
        "/api/projects/{project_id}/pipeline/run",
        tags=["esteira"],
        response_model=PipelineRunResult,
        operation_id="run_pipeline",
        responses=ERRORS,
        summary="Executa a próxima ação das cenas escolhidas (a mesma do resumo), com as escolhas feitas no percurso",
    )
    def post_pipeline_run(project_id: str, body: PipelineRun) -> PipelineRunResult:
        return pipeline.run_pipeline(db, store, project_id, body, actor, settings.reviewer_kind)

    @app.get(
        "/api/projects/{project_id}/pipeline/runs",
        tags=["esteira"],
        operation_id="pipeline_runs",
        responses=ERRORS,
        summary="Execuções recentes da esteira (quem executou, passos e cenas de fora)",
    )
    def get_pipeline_runs(project_id: str) -> list[dict]:
        return pipeline.pipeline_runs(db, project_id)

    @app.get(
        "/api/projects/{project_id}/narrative/titles",
        tags=["história"],
        response_model=list[TitleProposal],
        operation_id="narrative_titles",
        responses=ERRORS,
        summary="Títulos propostos pela leitura aceita (atual × proposto); nada muda",
    )
    def get_titles(project_id: str) -> list[TitleProposal]:
        return narrative_titles.title_proposals(db, project_id)

    @app.post(
        "/api/projects/{project_id}/narrative/titles/apply",
        tags=["história"],
        response_model=TitlesApplyResult,
        operation_id="apply_narrative_titles",
        responses=ERRORS,
        summary="Troca só os títulos marcados (nova revisão de cada cena, para aprovar de novo)",
    )
    def post_titles(project_id: str, body: TitlesApply) -> TitlesApplyResult:
        return narrative_titles.apply_titles(db, project_id, body, actor, settings.reviewer_kind)

    @app.get(
        "/api/reviewer",
        tags=["ambiente"],
        operation_id="reviewer",
        summary="Quem decide nesta instância do estúdio (nome e se é usuário ou agente)",
    )
    def reviewer() -> dict:
        return {"name": actor, "kind": settings.reviewer_kind}

    # ------------------------------------------------------------ imagens de referência (pacote para o Flow)

    @app.get(
        "/api/projects/{project_id}/asset-prompts",
        tags=["biblioteca"],
        response_model=AssetPromptsView,
        operation_id="asset_prompts",
        responses=ERRORS,
        summary="Prompts de imagem de cada item/aparência da Biblioteca (da ficha aprovada), com pendências",
    )
    def get_asset_prompts(project_id: str) -> AssetPromptsView:
        return asset_prompts.asset_prompts(db, store, project_id)

    @app.get(
        "/api/projects/{project_id}/asset-exports",
        tags=["biblioteca"],
        response_model=list[AssetExportView],
        operation_id="list_asset_exports",
        responses=ERRORS,
    )
    def get_asset_exports(project_id: str) -> list[AssetExportView]:
        return asset_prompts.list_asset_exports(db, store, project_id)

    @app.post(
        "/api/projects/{project_id}/asset-exports",
        tags=["biblioteca"],
        response_model=AssetExportView,
        status_code=201,
        operation_id="create_asset_export",
        responses=ERRORS,
        summary="Monta o pacote de imagens de referência para gerar no Flow (não gera nada)",
    )
    def post_asset_export(project_id: str, body: AssetExportCreate) -> AssetExportView:
        return asset_prompts.create_asset_export(db, store, project_id, body, actor)

    @app.get(
        "/api/asset-exports/{export_id}/package.zip",
        tags=["biblioteca"],
        operation_id="download_asset_export",
        responses=ERRORS,
    )
    def download_asset_export(export_id: str) -> FileResponse:
        path, name = asset_prompts.asset_export_file(db, store, export_id)
        return FileResponse(path, media_type="application/zip", filename=name)

    @app.post(
        "/api/projects/{project_id}/asset-results",
        tags=["biblioteca"],
        response_model=AssetImportResult,
        operation_id="import_asset_result",
        responses={**ERRORS, 413: {"description": "Arquivo grande demais."}},
        summary="Importa uma imagem gerada; liga ao item/aparência pelo prefixo AL-<código>-R<nn>, em rascunho",
        openapi_extra={
            "requestBody": {
                "required": True,
                "description": (
                    "Bytes da imagem. Nome original no cabeçalho X-Nome-Arquivo e, opcional, o modelo usado no "
                    "Flow em X-Modelo-Geracao (ambos URL-encoded)."
                ),
                "content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}},
            }
        },
    )
    async def post_asset_result(project_id: str, request: Request) -> AssetImportResult:
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > asset_prompts.MAX_IMAGE_BYTES:
                return JSONResponse(  # type: ignore[return-value]
                    status_code=413,
                    content={
                        "detail": {
                            "code": "file_too_large",
                            "message": "Imagem grande demais (máximo 40 MB).",
                        }
                    },
                )
        name = unquote(request.headers.get("x-nome-arquivo", "")) or None
        model = unquote(request.headers.get("x-modelo-geracao", "")) or None
        # Sem prefixo no nome: o item escolhido na importação (código do pacote e item, ex.: f27150 / R02).
        chosen = request.headers.get("x-pacote") or None
        chosen_item = request.headers.get("x-item") or None
        return await run_in_threadpool(
            lambda: asset_prompts.import_asset_result(
                db,
                store,
                project_id,
                bytes(body),
                name,
                actor,
                model,
                chosen,
                chosen_item,
                settings.reviewer_kind,
            )
        )

    # ------------------------------------------------------------ retorno da geração externa (recibo e revisão)

    @app.get(
        "/api/projects/{project_id}/asset-results",
        tags=["biblioteca"],
        response_model=list[ImageResultView],
        operation_id="list_asset_results",
        responses=ERRORS,
        summary="Tentativas de imagem gerada fora: recebido, verificação técnica e revisão audiovisual",
    )
    def get_asset_results(project_id: str) -> list[ImageResultView]:
        return asset_prompts.list_asset_results(db, store, project_id)

    @app.put(
        "/api/asset-results/{result_id}/receipt",
        tags=["biblioteca"],
        response_model=ImageResultView,
        operation_id="set_asset_result_receipt",
        responses=ERRORS,
        summary="Recibo da execução real de uma imagem (desconhecido é aceito); não aprova",
    )
    def put_asset_receipt(result_id: str, body: ReceiptIn) -> ImageResultView:
        return asset_prompts.set_asset_receipt(db, store, result_id, body, actor, settings.reviewer_kind)

    @app.post(
        "/api/asset-results/{result_id}/review",
        tags=["biblioteca"],
        response_model=ImageResultView,
        operation_id="review_asset_result",
        responses=ERRORS,
        summary="Revisão audiovisual da imagem: critérios e decisão (registra nome e tipo do ator)",
    )
    def post_asset_review(result_id: str, body: ReviewIn) -> ImageResultView:
        return asset_prompts.review_asset_result(db, store, result_id, body, actor, settings.reviewer_kind)

    @app.put(
        "/api/flow-results/{result_id}/receipt",
        tags=["produção"],
        response_model=GenerationResultView,
        operation_id="set_generation_result_receipt",
        responses=ERRORS,
        summary="Recibo da execução real de um vídeo (desconhecido é aceito); não aprova",
    )
    def put_result_receipt(result_id: str, body: ReceiptIn) -> GenerationResultView:
        return flow.set_result_receipt(db, result_id, body, actor, settings.reviewer_kind)

    @app.post(
        "/api/projects/{project_id}/receipts",
        tags=["produção"],
        response_model=ReceiptApplied,
        operation_id="apply_receipt_document",
        responses=ERRORS,
        summary="Recibo em JSON (alterlife.recibo-execucao/1): confere projeto, pacote, item, revisão e SHA-256",
    )
    async def post_receipt_document(project_id: str, request: Request) -> ReceiptApplied:
        doc = parse_document(await request.body())
        if doc.item.upper().startswith("R"):
            image = await run_in_threadpool(
                asset_prompts.apply_asset_receipt_document,
                db,
                store,
                project_id,
                doc,
                actor,
                settings.reviewer_kind,
            )
            return ReceiptApplied(
                media_kind="image", result_id=image.id, message=f"Recibo aplicado a {image.label}."
            )
        video = await run_in_threadpool(
            flow.apply_receipt_document, db, project_id, doc, actor, settings.reviewer_kind
        )
        return ReceiptApplied(
            media_kind="video", result_id=video.id,
            message=f"Recibo aplicado ao bloco {video.block_position:02d} ({video.export_code} {video.item_code})."
            if video.block_position else "Recibo aplicado.",
        )  # fmt: skip

    @app.get(
        "/api/projects/{project_id}/library/suggestions",
        tags=["biblioteca"],
        response_model=PilotSuggestionsView,
        operation_id="list_pilot_suggestions",
        responses=ERRORS,
    )
    def suggestions(project_id: str) -> PilotSuggestionsView:
        return library.pilot_suggestions(db, project_id, store)

    @app.post(
        "/api/projects/{project_id}/library/suggestions",
        tags=["biblioteca"],
        response_model=SuggestionsApplied,
        status_code=201,
        operation_id="apply_pilot_suggestions",
        responses=ERRORS,
        summary="Acrescenta as sugestões escolhidas do piloto como rascunho editável",
    )
    def apply_suggestions(project_id: str, body: SuggestionsApply) -> SuggestionsApplied:
        return library.apply_pilot_suggestions(db, store, project_id, body.keys, body.link_blocks, actor)

    # ------------------------------------------------------------ prompts

    @app.get(
        "/api/projects/{project_id}/prompts",
        tags=["prompts"],
        response_model=PromptsBoard,
        operation_id="list_prompts",
        responses=ERRORS,
    )
    def board(project_id: str) -> PromptsBoard:
        return prompts.prompts_board(db, project_id)

    @app.get(
        "/api/projects/{project_id}/adaptation",
        tags=["prompts"],
        response_model=list[BlockAdaptation],
        operation_id="list_block_adaptation",
        responses=ERRORS,
        summary="Elenco e estado do prompt de cada bloco (resumo para o estúdio)",
    )
    def adaptation(project_id: str) -> list[BlockAdaptation]:
        with db.read() as conn:
            return prompts.adaptation_summaries(conn, project_id)

    @app.get(
        "/api/projects/{project_id}/adaptation/overview",
        tags=["prompts"],
        response_model=AdaptationOverview,
        operation_id="get_adaptation_overview",
        responses=ERRORS,
        summary="Contagens da biblioteca e dos prompts (pendências, desatualizados, propostas)",
    )
    def adaptation_overview(project_id: str) -> AdaptationOverview:
        with db.read() as conn:
            return prompts.adaptation_overview(
                conn, project_id, library.suggestions_available(conn, project_id)
            )

    @app.post(
        "/api/blocks/{block_id}/prompt",
        tags=["prompts"],
        response_model=PromptView,
        status_code=201,
        operation_id="create_prompt",
        responses=ERRORS,
        summary="create_prompt: rascunho determinístico do bloco com as versões exatas do elenco",
    )
    def new_prompt(block_id: str, body: PromptCreate) -> PromptView:
        return prompts.create_prompt(db, block_id, body, actor)

    @app.get(
        "/api/prompts/{prompt_id}",
        tags=["prompts"],
        response_model=PromptView,
        operation_id="get_prompt",
        responses=ERRORS,
    )
    def prompt(prompt_id: str) -> PromptView:
        return prompts.get_prompt(db, prompt_id)

    @app.patch(
        "/api/prompts/{prompt_id}",
        tags=["prompts"],
        response_model=PromptView,
        operation_id="update_prompt",
        responses=ERRORS,
    )
    def edit_prompt(prompt_id: str, body: PromptUpdate) -> PromptView:
        return prompts.update_prompt(db, prompt_id, body.expected_revision, body.patch, actor)

    @app.put(
        "/api/prompts/{prompt_id}/essentials",
        tags=["prompts"],
        response_model=PromptView,
        operation_id="set_prompt_essentials",
        responses=ERRORS,
        summary="Marca os itens que não podem faltar na cena (entram no texto exportado e na frente das imagens)",
    )
    def prompt_essentials(prompt_id: str, body: EssentialsUpdate) -> PromptView:
        return prompts.set_essentials(db, prompt_id, body, actor)

    @app.get(
        "/api/flow/capabilities",
        tags=["produção"],
        operation_id="flow_capabilities",
        summary="Quantas imagens cada operação/modelo do Flow aceita (confirmado × não confirmado)",
    )
    def flow_capabilities() -> list[dict]:
        return [
            {"key": c.key, "operation": c.operation, "label": c.label, "max_references": c.max_references,
             "confirmed_references": c.confirmed_references, "note": c.note, "confirmed_clip_us": c.confirmed_clip_us,
             "max_clip_us": c.max_clip_us,
             "clip_note": c.clip_note, "flow_label": c.flow_label or None, "durations_s": list(c.durations_s),
             "costs_720p": {str(d): n for d, n in c.costs_720p}}
            for c in FLOW_CAPABILITIES
        ]  # fmt: skip

    @app.put(
        "/api/prompts/{prompt_id}/flow-references",
        tags=["prompts"],
        response_model=PromptView,
        operation_id="set_prompt_flow_references",
        responses=ERRORS,
        summary="Escolhe as imagens do elenco para o Flow, na ordem (o limite vale por operação/modelo na exportação); nova revisão",
    )
    def prompt_flow_references(prompt_id: str, body: FlowReferencesUpdate) -> PromptView:
        return prompts.set_flow_references(db, prompt_id, body, actor)

    @app.put(
        "/api/prompts/{prompt_id}/video-references", tags=["prompts"], response_model=PromptView,
        operation_id="set_prompt_video_references", responses=ERRORS,
        summary="Vídeo em Elementos: imagens do elenco que vão junto do quadro inicial (vazio = só o quadro); nova revisão",
    )  # fmt: skip
    def prompt_video_references(prompt_id: str, body: VideoReferencesUpdate) -> PromptView:
        return prompts.set_video_references(db, prompt_id, body, actor)

    @app.post(
        "/api/prompts/{prompt_id}/video-references/default", tags=["prompts"], response_model=PromptView,
        operation_id="apply_default_video_references", responses=ERRORS,
        summary="Cena sem escolha: aplica a escolha padrão das imagens do vídeo (regra do agente; essenciais até o "
        "limite do modelo); nova revisão em rascunho; nunca troca escolha existente",
    )  # fmt: skip
    def prompt_video_references_default(prompt_id: str, body: VideoReferencesDefaultApply) -> PromptView:
        return prompts.apply_default_video_references(db, prompt_id, body, actor, settings.reviewer_kind)

    @app.post(
        "/api/prompts/{prompt_id}/refresh",
        tags=["prompts"],
        response_model=PromptView,
        operation_id="refresh_prompt",
        responses=ERRORS,
        summary="Passa a usar as versões atuais do bloco e do elenco (mantém o texto ou refaz pelo modelo)",
    )
    def refresh(prompt_id: str, body: PromptRefresh) -> PromptView:
        return prompts.refresh_prompt(db, prompt_id, body, actor)

    @app.post(
        "/api/prompts/{prompt_id}/doubts",
        tags=["prompts"],
        response_model=PromptView,
        operation_id="decide_prompt_doubt",
        responses=ERRORS,
        summary="Dúvida da leitura resolvida no texto ou assumida explicitamente (registra quem decidiu)",
    )
    def decide_doubt(prompt_id: str, body: DoubtDecision) -> PromptView:
        return prompts.decide_doubt(db, prompt_id, body, actor, settings.reviewer_kind)

    @app.post(
        "/api/prompts/{prompt_id}/duration-decision",
        tags=["prompts"],
        response_model=PromptView,
        operation_id="decide_prompt_duration",
        responses=ERRORS,
        summary="Estratégia para duração planejada diferente da cena (adaptar o ritmo ou dividir); nada é cortado",
    )
    def decide_duration(prompt_id: str, body: DurationDecision) -> PromptView:
        return prompts.decide_duration(db, prompt_id, body, actor, settings.reviewer_kind)

    @app.get(
        "/api/prompts/{prompt_id}/revisions",
        tags=["prompts"],
        response_model=list[PromptRevisionEntry],
        operation_id="list_prompt_revisions",
        responses=ERRORS,
    )
    def prompt_history(prompt_id: str) -> list[PromptRevisionEntry]:
        return prompts.prompt_revisions(db, prompt_id)

    @app.post(
        "/api/projects/{project_id}/prompt-proposals",
        tags=["prompts"],
        response_model=ProposalImportResult,
        status_code=201,
        operation_id="import_prompt_proposal",
        responses=ERRORS,
        summary="import_prompt_proposal: guarda a proposta do agente como pendente (não aplica nem aprova)",
        openapi_extra={"requestBody": PROPOSAL_BODY},
    )
    async def import_proposal(project_id: str, request: Request, response: Response) -> ProposalImportResult:
        raw = await request.body()
        if not raw:
            raise InvalidOperation(
                "Envie o arquivo proposta.json.", code="invalid_proposal", errors=["arquivo: vazio"]
            )
        name = unquote(request.headers.get("x-nome-arquivo", "")) or None
        result = await run_in_threadpool(
            proposals_service.import_prompt_proposal, db, project_id, raw, name, actor
        )
        response.status_code = 201 if result.created else 200
        return result

    @app.get(
        "/api/projects/{project_id}/prompt-proposals",
        tags=["prompts"],
        response_model=list[ProposalView],
        operation_id="list_prompt_proposals",
        responses=ERRORS,
    )
    def proposals(
        project_id: str,
        status: Annotated[str | None, Query(pattern="^(pending|accepted|discarded|superseded)$")] = None,
    ) -> list[ProposalView]:
        return proposals_service.list_proposals(db, project_id, status)

    @app.post(
        "/api/prompt-proposals/{proposal_id}/accept",
        tags=["prompts"],
        response_model=PromptView,
        operation_id="accept_prompt_proposal",
        responses=ERRORS,
        summary="Aceita os campos escolhidos: nova revisão do prompt em rascunho (nunca aprovada)",
    )
    def accept(proposal_id: str, body: ProposalAccept) -> PromptView:
        return proposals_service.accept_proposal(db, proposal_id, body, actor)

    @app.post(
        "/api/prompt-proposals/{proposal_id}/discard",
        tags=["prompts"],
        response_model=ProposalView,
        operation_id="discard_prompt_proposal",
        responses=ERRORS,
    )
    def discard(proposal_id: str) -> ProposalView:
        return proposals_service.discard_proposal(db, proposal_id, actor)

    @app.get(
        "/api/projects/{project_id}/exports/prompt-package.zip",
        tags=["exportação"],
        operation_id="export_prompt_package",
        responses=ERRORS,
        summary="Pacote para um agente aprimorar os prompts (dados, imagens e modelo da proposta)",
    )
    def export_prompt_package(project_id: str) -> Response:
        data, filename = prompt_package_bytes(db, store, project_id)
        return Response(data, media_type="application/zip", headers=_attachment(filename))

    # ------------------------------------------------------------ etapa 3: tarefas, ferramentas e vídeo novo

    @app.get(
        "/api/tools",
        tags=["sistema"],
        response_model=local_tools.LocalToolsReport,
        operation_id="probe_local_tools",
        summary="Diagnóstico do vTower e do TVideo (pasta, Python, função, versões, modelos)",
    )
    def tools_report(atualizar: bool = False) -> local_tools.LocalToolsReport:
        return local_tools.probe_local_tools(settings, max_age_s=0 if atualizar else 300)

    @app.get("/api/jobs", tags=["tarefas"], response_model=list[JobView], operation_id="list_jobs")
    def list_jobs(
        project_id: str | None = None,
        tipo: Annotated[list[str] | None, Query()] = None,
        limite: Annotated[int, Query(ge=1, le=200)] = 50,
    ) -> list[JobView]:
        return jobs_service.list_jobs(
            db, project_id=project_id, kinds=tuple(tipo) if tipo else None, limit=limite
        )

    @app.get(
        "/api/jobs/{job_id}",
        tags=["tarefas"],
        response_model=JobView,
        operation_id="get_job",
        responses=ERRORS,
    )
    def get_job(job_id: str) -> JobView:
        return jobs_service.get_job(db, job_id)

    @app.post(
        "/api/jobs/{job_id}/cancel",
        tags=["tarefas"],
        response_model=JobView,
        operation_id="cancel_job",
        responses=ERRORS,
    )
    def cancel_job(job_id: str) -> JobView:
        return jobs_service.cancel_job(db, job_id)

    @app.post(
        "/api/jobs/{job_id}/retry",
        tags=["tarefas"],
        response_model=JobView,
        operation_id="retry_job",
        responses=ERRORS,
    )
    def retry_job(job_id: str) -> JobView:
        job = jobs_service.get_job(db, job_id)
        if job.kind == LABORATORY_LINK_KIND:
            check_download_allowed(settings, job.params["url"])
        return jobs_service.retry_job(db, job_id)

    @app.post(
        "/api/imports/video",
        tags=["análise"],
        response_model=VideoImportView,
        status_code=201,
        operation_id="import_local_video",
        responses={**ERRORS, 413: {"description": "Arquivo maior que o limite configurado."}},
        summary="Envia um vídeo do computador (corpo bruto) e põe a análise na fila",
        openapi_extra={
            "requestBody": {
                "required": True,
                "description": "Bytes do vídeo, como estão. O navegador nunca envia um caminho de arquivo.",
                "content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}},
            }
        },
    )
    async def import_video(
        request: Request,
        response: Response,
        arquivo: Annotated[str, Query(max_length=255)] = "video.mp4",
        nome: Annotated[str | None, Query(max_length=200)] = None,
        idioma: Annotated[str | None, Query(max_length=20)] = None,
        perfil: Annotated[str, Query(pattern="^(basico|preciso|nenhum)$")] = "basico",
        idioma_fala: Annotated[str | None, Query(max_length=20)] = None,
        trilha: Annotated[int, Query(ge=0, le=31)] = 0,
        duplicar: bool = False,
    ) -> VideoImportView:
        analysis = AnalysisParams(
            transcription={"basico": "basic", "preciso": "precise", "nenhum": "none"}[perfil],
            speech_language=idioma_fala,
            audio_track=trilha,
        )
        tmp = settings.data_dir / "tmp"
        tmp.mkdir(parents=True, exist_ok=True)
        part = tmp / f"envio-{uuid.uuid4()}.part"
        digest = hashlib.sha256()
        size = 0
        try:
            with part.open("wb") as out:
                async for chunk in request.stream():
                    size += len(chunk)
                    if size > settings.max_video_upload_bytes:
                        limit_mb = settings.max_video_upload_bytes / (1024 * 1024)
                        raise PayloadTooLarge(
                            f"O vídeo passa do limite de {limit_mb:.0f} MB ([importacao] tamanho_maximo_video_mb)."
                        )
                    digest.update(chunk)
                    out.write(chunk)
            if size == 0:
                raise ImportRejected("O arquivo enviado está vazio.")
            result = await run_in_threadpool(
                media_import.register_media_project,
                db,
                store,
                settings,
                file=part,
                original_name=arquivo,
                project_name=nome,
                language=idioma,
                origin=media_import.KIND_LOCAL,
                actor=actor,
                allow_duplicate=duplicar,
                sha256=digest.hexdigest(),
            )
        finally:
            part.unlink(missing_ok=True)
        job = None
        if result.created and result.media_id is not None:
            job, _ = enqueue_analysis(
                db,
                project_id=result.project_id,
                media_id=result.media_id,
                media_sha256=digest.hexdigest(),
                mode="initial",
                analysis=analysis,
                input_revision=1,
            )
        else:
            response.status_code = 200
        return VideoImportView(
            project_id=result.project_id, created=result.created, diagnostics=result.diagnostics, job=job
        )

    @app.post(
        "/api/imports/url",
        tags=["análise"],
        response_model=JobView,
        status_code=202,
        operation_id="import_public_url",
        responses={**ERRORS, 503: {"description": "vTower indisponível ou não configurado."}},
        summary="Baixa um link público pelo vTower e analisa (job)",
    )
    def import_url(data: UrlImportRequest) -> JobView:
        url = validate_public_url(data.url)
        location = local_tools.locate(settings, "vtower")
        if location.folder is None or location.problem:
            code = "not_configured" if location.folder is None else "not_usable"
            raise ToolUnavailable(
                f"Para baixar links o estúdio usa o vTower, que está indisponível: {location.problem} "
                f"{location.next_action or ''}".strip(),
                code=code,
            )
        job, _ = enqueue_url_import(
            db,
            url=url,
            name=data.name,
            language=data.language,
            analysis=data.analysis,
            allow_duplicate=data.allow_duplicate,
        )
        return job

    @app.post(
        "/api/projects/{project_id}/analyses",
        tags=["análise"],
        response_model=JobView,
        status_code=202,
        operation_id="analyze_project_media",
        responses=ERRORS,
        summary="Analisa o vídeo original do projeto (rascunho se o projeto é novo; proposta se já tem conteúdo)",
    )
    def analyze_project(project_id: str, data: AnalyzeRequest) -> JobView:
        workspace = get_workspace(db, store, project_id)
        original = next((m for m in workspace.media if m.role == "original"), None)
        if original is None:
            raise InvalidOperation("O projeto não tem vídeo para analisar.", code="no_media")
        if original.availability != "available":
            raise InvalidOperation(
                "O vídeo original não está disponível no local registrado.", code="file_missing"
            )
        mode = "proposal" if workspace.blocks or workspace.segments else "initial"
        job, _ = enqueue_analysis(
            db,
            project_id=project_id,
            media_id=original.id,
            media_sha256=original.sha256,
            mode=mode,
            analysis=data.analysis,
            input_revision=workspace.project.storyboard_revision,
            force=data.force,
        )
        return job

    @app.get(
        "/api/projects/{project_id}/analyses",
        tags=["análise"],
        response_model=list[AnalysisRunSummary],
        operation_id="list_project_analyses",
        responses=ERRORS,
    )
    def project_analyses(project_id: str) -> list[AnalysisRunSummary]:
        get_workspace(db, store, project_id)
        return analysis_store.list_runs(db, project_id)

    @app.get(
        "/api/analyses/{run_id}",
        tags=["análise"],
        response_model=AnalysisRunView,
        operation_id="get_analysis",
        responses=ERRORS,
    )
    def get_analysis(run_id: str) -> AnalysisRunView:
        return analysis_store.get_run(db, run_id)

    @app.get(
        "/api/analysis-frames/{frame_id}/content",
        tags=["análise"],
        operation_id="get_analysis_frame",
        responses=ERRORS,
        summary="Imagem de um frame candidato da análise (observação do vídeo)",
    )
    def analysis_frame(frame_id: str) -> FileResponse:
        path = analysis_store.frame_file(db, store, frame_id)
        return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})

    @app.post(
        "/api/analyses/{run_id}/frames/adopt",
        tags=["análise"],
        response_model=AnalysisRunView,
        operation_id="adopt_analysis_frames",
        responses=ERRORS,
        summary="Acrescenta frames de uma análise aos frames observados do projeto (não muda blocos)",
    )
    def adopt_frames(run_id: str, data: FramesAdopt) -> AnalysisRunView:
        analysis_store.adopt_frames(db, run_id, data.frame_ids, actor)
        return analysis_store.get_run(db, run_id)

    @app.get(
        "/api/projects/{project_id}/analysis-report",
        tags=["análise"],
        operation_id="get_analysis_report",
        responses=ERRORS,
        summary="Relatório comparativo do vídeo: método, cobertura, tempo, concordância × precisão conferida, "
        "ajustes humanos e falhas (calculado na hora, nada é gravado)",
    )
    def get_analysis_report(project_id: str) -> dict:
        return analysis_report.project_report(db, store, project_id)

    @app.get(
        "/api/projects/{project_id}/exports/relatorio-comparativo.md",
        tags=["exportação"],
        operation_id="export_analysis_report_markdown",
        responses=ERRORS,
    )
    def export_report_md(project_id: str) -> Response:
        data = analysis_report.project_report(db, store, project_id)
        ws = get_workspace(db, store, project_id)
        stem = export_names(ws)["md"].removesuffix(".storyboard.md")
        return Response(
            analysis_report.report_markdown(data),
            media_type="text/markdown; charset=utf-8",
            headers=_attachment(f"{stem}.relatorio-comparativo.md"),
        )

    # ------------------------------------------------------------ anotações de sons

    @app.get(
        "/api/projects/{project_id}/sounds",
        tags=["sons"],
        response_model=list[SoundAnnotationView],
        operation_id="list_sound_annotations",
        responses=ERRORS,
    )
    def list_sounds(project_id: str) -> list[SoundAnnotationView]:
        return sounds_service.list_annotations(db, project_id)

    @app.post(
        "/api/projects/{project_id}/sounds",
        tags=["sons"],
        response_model=SoundAnnotationView,
        status_code=201,
        operation_id="create_sound_annotation",
        responses=ERRORS,
        summary="Marca um som (riso, música...) à mão, fora das falas; entra conferido",
    )
    def add_sound(project_id: str, body: SoundAnnotationCreate) -> SoundAnnotationView:
        return sounds_service.create_annotation(db, project_id, body, actor)

    @app.patch(
        "/api/sounds/{annotation_id}",
        tags=["sons"],
        response_model=SoundAnnotationView,
        operation_id="update_sound_annotation",
        responses=ERRORS,
        summary="Edita, confirma ou descarta uma anotação de som",
    )
    def edit_sound(annotation_id: str, body: SoundAnnotationUpdate) -> SoundAnnotationView:
        return sounds_service.update_annotation(db, annotation_id, body.expected_revision, body.patch, actor)

    @app.delete(
        "/api/sounds/{annotation_id}",
        tags=["sons"],
        status_code=204,
        operation_id="delete_sound_annotation",
        responses=ERRORS,
    )
    def remove_sound(annotation_id: str, expected_revision: Annotated[int, Query(ge=1)]) -> Response:
        sounds_service.delete_annotation(db, annotation_id, expected_revision, actor)
        return Response(status_code=204)

    @app.get(
        "/api/sounds/{annotation_id}/revisions",
        tags=["sons"],
        response_model=list[RevisionEntry],
        operation_id="list_sound_annotation_revisions",
        responses=ERRORS,
    )
    def sound_history(annotation_id: str) -> list[RevisionEntry]:
        return [RevisionEntry(**r) for r in sounds_service.annotation_revisions(db, annotation_id)]

    @app.post(
        "/api/analyses/{run_id}/sounds/suggest",
        tags=["sons"],
        response_model=SoundSuggestionsResult,
        operation_id="suggest_sound_annotations",
        responses=ERRORS,
        summary="Traz as pistas de som de uma análise como sugestões a conferir (com origem e incerteza)",
    )
    def suggest_sounds(run_id: str) -> SoundSuggestionsResult:
        return sounds_service.suggest_from_run(db, run_id, actor)

    # ------------------------------------------------------------ produção: Flow assistido (etapa 5)

    @app.get(
        "/api/projects/{project_id}/flow/exports",
        tags=["produção"],
        response_model=list[FlowExportView],
        operation_id="list_flow_exports",
        responses=ERRORS,
    )
    def list_flow_exports(project_id: str) -> list[FlowExportView]:
        return flow.list_flow_exports(db, project_id)

    @app.post(
        "/api/projects/{project_id}/flow/exports",
        tags=["produção"],
        response_model=FlowExportView,
        status_code=201,
        operation_id="create_flow_export",
        responses=ERRORS,
        summary="Monta o pacote com os prompts aprovados e o manifesto (não gera nada, não gasta créditos)",
    )
    def create_flow_export(project_id: str, body: FlowExportCreate) -> FlowExportView:
        return flow.create_flow_export(db, store, project_id, body, actor, settings.reviewer_kind)

    @app.get(
        "/api/flow-exports/{export_id}/package.zip",
        tags=["produção"],
        operation_id="download_flow_export",
        responses=ERRORS,
    )
    def download_flow_export(export_id: str) -> FileResponse:
        path, name = flow.flow_export_file(db, store, export_id)
        return FileResponse(path, media_type="application/zip", filename=name)

    @app.get(
        "/api/flow-exports/{export_id}/check", tags=["produção"], response_model=FlowPackageCheck,
        operation_id="check_flow_export", responses=ERRORS,
        summary="Confere o pacote (vídeo, imagem ou quadro) contra o roteiro aprovado, pelo texto exato do zip: linhas "
        "de direção, linha INPUTS × anexos, base × variante, modo, imagens (ids e SHA), duração e escolha das imagens "
        "(ok/falta/diverge). Só leitura",
    )  # fmt: skip
    def check_flow_export(
        export_id: str, item_code: str | None = None, video_mode: Literal["Elementos", "Frames"] | None = None
    ) -> FlowPackageCheck:
        return package_check.check_flow_export(db, store, export_id, item_code, video_mode)

    @app.get(
        "/api/projects/{project_id}/flow-media", tags=["produção"], response_model=list[FlowMediaView],
        operation_id="list_flow_media", responses=ERRORS,
        summary="Mídias já no Flow (original e cópias) por versão da imagem; a preferida primeiro",
    )  # fmt: skip
    def list_flow_media(project_id: str, sha256: str | None = None) -> list[FlowMediaView]:
        return flow_media.list_media(db, project_id, sha256)

    @app.get(
        "/api/projects/{project_id}/story-synopsis", tags=["história"], response_model=StorySynopsisView,
        operation_id="get_story_synopsis", responses=ERRORS,
        summary="Sinopse da adaptação: revisões, a aprovada e se os roteiros usados mudaram (precisa de revisão)",
    )  # fmt: skip
    def get_story_synopsis(project_id: str) -> StorySynopsisView:
        return story_synopsis.synopsis_view(db, project_id)

    @app.post(
        "/api/projects/{project_id}/story-synopsis", tags=["história"], response_model=StorySynopsisView,
        status_code=201, operation_id="propose_story_synopsis", responses=ERRORS,
        summary="Propõe uma revisão nova da sinopse, gravando as versões exatas dos roteiros de produção atuais",
    )  # fmt: skip
    def propose_story_synopsis(project_id: str, body: SynopsisPropose) -> StorySynopsisView:
        return story_synopsis.propose_synopsis(db, project_id, body, actor, settings.reviewer_kind)

    @app.post(
        "/api/projects/{project_id}/story-synopsis/decision", tags=["história"], response_model=StorySynopsisView,
        operation_id="decide_story_synopsis", responses=ERRORS,
        summary="Aprova ou recusa a revisão mais nova da sinopse (aprovar exige os roteiros usados ainda atuais)",
    )  # fmt: skip
    def decide_story_synopsis(project_id: str, body: SynopsisDecision) -> StorySynopsisView:
        return story_synopsis.decide_synopsis(db, project_id, body, actor, settings.reviewer_kind)

    @app.get(
        "/api/projects/{project_id}/authored-script", tags=["história"], response_model=AuthoredScriptView,
        operation_id="get_authored_script", responses=ERRORS,
        summary="Roteiro autoral (obra sem vídeo): revisões, a aprovada, fontes de agora e o que mudou nelas",
    )  # fmt: skip
    def get_authored_script(project_id: str) -> AuthoredScriptView:
        return authored_script.script_view(db, project_id)

    @app.post(
        "/api/projects/{project_id}/authored-script", tags=["história"], response_model=AuthoredScriptView,
        status_code=201, operation_id="propose_authored_script", responses=ERRORS,
        summary="Propõe uma revisão nova do roteiro autoral (confere as fontes lidas; nada é materializado ainda)",
    )  # fmt: skip
    def propose_authored_script(project_id: str, body: AuthoredScriptPropose) -> AuthoredScriptView:
        return authored_script.propose_script(db, project_id, body, actor, settings.reviewer_kind)

    @app.post(
        "/api/projects/{project_id}/authored-script/decision", tags=["história"], response_model=AuthoredScriptView,
        operation_id="decide_authored_script", responses=ERRORS,
        summary="Aprova (materializa cenas, falas, itens e roteiros de produção em rascunho) ou recusa a revisão mais nova",
    )  # fmt: skip
    def decide_authored_script(project_id: str, body: AuthoredScriptDecision) -> AuthoredScriptView:
        return authored_script.decide_script(db, project_id, body, actor, settings.reviewer_kind)

    @app.get(
        "/api/projects/{project_id}/flow-occurrences", tags=["produção"], response_model=FlowOccurrencesView,
        operation_id="list_flow_occurrences", responses=ERRORS,
        summary="Só leitura: a última tentativa de cada operação (quadro A, quadro B, vídeo) por cena e as ocorrências "
        "históricas do Flow (falha, incerto, Enter incerto, não aceito, não localizada)",
    )  # fmt: skip
    def list_flow_occurrences(project_id: str) -> FlowOccurrencesView:
        return flow_occurrences.flow_occurrences(db, project_id)

    @app.post(
        "/api/flow-media/{media_id}/preferida", tags=["produção"], response_model=FlowMediaView,
        operation_id="set_flow_media_preferred", responses=ERRORS,
        summary="Torna esta mídia a preferida do grupo (mesmo conteúdo); registra quem trocou",
    )  # fmt: skip
    def flow_media_preferred(media_id: str, body: FlowMediaPreferred) -> FlowMediaView:
        return flow_media.set_preferred(db, media_id, actor, body.note)

    @app.get(
        "/api/projects/{project_id}/flow/results",
        tags=["produção"],
        response_model=list[GenerationResultView],
        operation_id="list_generation_results",
        responses=ERRORS,
    )
    def list_generation_results(project_id: str) -> list[GenerationResultView]:
        return flow.list_results(db, project_id)

    @app.post(
        "/api/projects/{project_id}/flow/results",
        tags=["produção"],
        response_model=ResultImported,
        operation_id="import_generation_result",
        responses={**ERRORS, 413: {"description": "Arquivo grande demais."}},
        summary="Importa um arquivo gerado fora (vídeo ou imagem); liga ao item pelo prefixo AL-<código>-B<nn>",
        openapi_extra={
            "requestBody": {
                "required": True,
                "description": "Bytes do arquivo. Nome original no cabeçalho X-Nome-Arquivo (URL-encoded).",
                "content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}},
            }
        },
    )
    async def import_generation_result(
        project_id: str, request: Request, response: Response
    ) -> ResultImported:
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > flow.MAX_RESULT_BYTES:
                return JSONResponse(  # type: ignore[return-value]
                    status_code=413,
                    content={
                        "detail": {
                            "code": "file_too_large",
                            "message": "Arquivo grande demais (máximo 500 MB).",
                        }
                    },
                )
        name = unquote(request.headers.get("x-nome-arquivo", "")) or None
        # Sem prefixo no nome: o item escolhido na importação (id do pacote de vídeo e item, ex.: B07).
        chosen = request.headers.get("x-pacote-id") or None
        chosen_item = request.headers.get("x-item") or None
        result = await run_in_threadpool(
            lambda: flow.import_result(
                db, store, settings, project_id, bytes(body), name, actor,
                chosen_export_id=chosen, chosen_item=chosen_item,
            )
        )  # fmt: skip
        response.status_code = 201 if result.created else 200
        return result

    @app.post(
        "/api/flow-results/{result_id}/assign",
        tags=["produção"],
        response_model=GenerationResultView,
        operation_id="assign_generation_result",
        responses=ERRORS,
        summary="Escolhe a qual item (bloco) o arquivo pertence",
    )
    def assign_generation_result(result_id: str, body: ResultAssign) -> GenerationResultView:
        return flow.assign_result(db, result_id, body, actor)

    @app.post(
        "/api/flow-results/{result_id}/decision",
        tags=["produção"],
        response_model=GenerationResultView,
        operation_id="decide_generation_result",
        responses=ERRORS,
        summary="Aprova ou rejeita um resultado (rejeitado continua na lista e no histórico)",
    )
    def decide_generation_result(result_id: str, body: ResultDecision) -> GenerationResultView:
        return flow.decide_result(
            db, result_id, body, actor, store=store, settings=settings, actor_kind=settings.reviewer_kind,
            agent=current_agent(),
        )  # fmt: skip

    @app.post(
        "/api/flow-results/{result_id}/measure-sound",
        tags=["produção"],
        response_model=dict[str, Any],
        operation_id="remeasure_generation_result_sound",
        responses=ERRORS,
        summary="Mede o som do vídeo de novo (energia; não reconhece fala); não reescreve a medição antiga da fala",
    )
    async def remeasure_generation_result_sound(result_id: str) -> dict[str, Any]:
        measure = await run_in_threadpool(
            flow.remeasure_sound, db, store, settings, result_id, actor, settings.reviewer_kind
        )
        return {**measure.model_dump(mode="json"), "label": flow.sound_label(measure)}

    # ------------------------------------------------------------ continuar deste vídeo (F2-34)

    @app.post(
        "/api/flow-results/{result_id}/continuation", tags=["produção"], response_model=ContinuationCreated,
        status_code=201, operation_id="continue_from_video", responses=ERRORS,
        summary="Continuar deste vídeo: o último quadro nítido vira o quadro inicial aprovado da cena seguinte (criada "
        "no roteiro autoral ou indicada), com a proveniência. Nada é gerado",
    )  # fmt: skip
    async def continue_from_video(result_id: str, body: ContinuationCreate) -> ContinuationCreated:
        return await run_in_threadpool(
            continuation.create_continuation, db, store, settings, result_id, body, actor, settings.reviewer_kind,
            current_agent(),
        )  # fmt: skip

    @app.get(
        "/api/projects/{project_id}/continuations", tags=["produção"], response_model=ContinuationsView,
        operation_id="list_continuations", responses=ERRORS,
        summary="Continuações do projeto, as correntes (C01 → C02 → C03) e as emendas na montagem, com o salto medido",
    )  # fmt: skip
    async def list_continuations(project_id: str) -> ContinuationsView:
        return await run_in_threadpool(continuation.list_continuations, db, store, project_id, settings)

    @app.get(
        "/api/projects/{project_id}/continuations/{block_id}", tags=["produção"], response_model=SceneContinuation,
        operation_id="get_scene_continuation", responses=ERRORS,
        summary="Tela da cena: de onde ela continua, quem continua dela e a corrente",
    )  # fmt: skip
    def get_scene_continuation(project_id: str, block_id: str) -> SceneContinuation:
        return continuation.scene_continuation(db, store, project_id, block_id)

    @app.put(
        "/api/continuations/{continuation_id}/join", tags=["montagem"], response_model=ContinuationView,
        operation_id="set_continuation_join", responses=ERRORS,
        summary="Emenda da continuação na montagem: corte seco ou fusão de 2 a 4 quadros",
    )  # fmt: skip
    def set_continuation_join(continuation_id: str, body: JoinChoice) -> ContinuationView:
        return continuation.set_join(db, store, continuation_id, body, actor, settings.reviewer_kind)

    # ------------------------------------------------------------ fila do Flow pela extensão (complemento etapa 5)

    @app.get(
        "/api/flow-ponte", tags=["fila do flow"], response_model=BridgeStatus, operation_id="bridge_status",
        summary="Extensão vinculada: disponível agora e Flow aberto?",
    )  # fmt: skip
    def get_bridge_status() -> BridgeStatus:
        return bridge.status(db)

    @app.post(
        "/api/flow-ponte/codigo", tags=["fila do flow"], response_model=PairingCode, status_code=201,
        operation_id="bridge_pairing_code", summary="Código de uso único para vincular a extensão",
    )  # fmt: skip
    def bridge_pairing_code() -> PairingCode:
        return bridge.create_pairing_code(db)

    @app.post(
        "/api/flow-ponte/pedidos/{request_id}/autorizar", tags=["fila do flow"], response_model=BridgeRequestView,
        operation_id="bridge_request_approve", responses=ERRORS,
        summary="Autoriza o pedido de vínculo desta extensão (confira o ID e o código de conferência)",
    )  # fmt: skip
    def bridge_request_approve(request_id: str) -> BridgeRequestView:
        return bridge.approve_request(db, request_id)

    @app.post(
        "/api/flow-ponte/pedidos/{request_id}/recusar", tags=["fila do flow"], status_code=204,
        operation_id="bridge_request_deny", responses=ERRORS, summary="Recusa o pedido de vínculo",
    )  # fmt: skip
    def bridge_request_deny(request_id: str) -> Response:
        bridge.deny_request(db, request_id)
        return Response(status_code=204)

    @app.delete(
        "/api/flow-ponte/vinculos/{link_id}", tags=["fila do flow"], status_code=204, operation_id="bridge_revoke",
        responses=ERRORS, summary="Desfaz o vínculo de uma extensão",
    )  # fmt: skip
    def bridge_revoke(link_id: str) -> Response:
        bridge.revoke(db, link_id)
        return Response(status_code=204)

    @app.put(
        "/api/flow-ponte/vinculos/{link_id}/papel", tags=["fila do flow"], status_code=204,
        operation_id="bridge_link_role", responses=ERRORS,
        summary="Papel do navegador: Flow (vídeos), Gemini (imagens) ou os dois; e o nome amigável",
    )  # fmt: skip
    def bridge_link_role(link_id: str, body: LinkRoleUpdate) -> Response:
        bridge.set_role(db, link_id, body)
        return Response(status_code=204)

    @app.post(
        "/api/projects/{project_id}/flow-fila/conferencia", tags=["fila do flow"],
        response_model=list[PreflightItem], operation_id="flow_queue_preflight", responses=ERRORS,
        summary="O que cada cena vai enviar ao Flow (prompt e referências) e o que impede. Não grava nada",
    )  # fmt: skip
    def flow_queue_preflight(project_id: str, body: PreflightRequest) -> list[PreflightItem]:
        return flow_queue.preflight(db, store, project_id, body.block_ids)

    # Fila a partir dos PACOTES DE IMAGENS (tela de conversa do Flow, agente), pela extensão.
    @app.post(
        "/api/projects/{project_id}/fila-pacote", tags=["fila de pacotes"], response_model=AssetRunView,
        status_code=201, operation_id="asset_queue_create", responses=ERRORS,
        summary="Cria a fila de um pacote de imagens (pronta, nada enviado)",
    )  # fmt: skip
    def asset_queue_create(project_id: str, body: AssetRunCreate) -> AssetRunView:
        return asset_queue.create_run(db, store, project_id, body, actor)

    @app.get(
        "/api/projects/{project_id}/fila-pacote", tags=["fila de pacotes"], response_model=AssetRunView | None,
        operation_id="asset_queue_current", responses=ERRORS, summary="A fila de pacote mais recente do projeto",
    )  # fmt: skip
    def asset_queue_current(project_id: str) -> AssetRunView | None:
        return asset_queue.current_run(db, project_id)

    @app.get(
        "/api/projects/{project_id}/filas-pacote", tags=["fila de pacotes"], response_model=list[AssetRunView],
        operation_id="asset_queue_list", responses=ERRORS, summary="Filas de pacote do projeto (mais novas primeiro)",
    )  # fmt: skip
    def asset_queue_list(project_id: str) -> list[AssetRunView]:
        return asset_queue.list_runs(db, project_id)

    @app.get(
        "/api/filas-pacote/{run_id}", tags=["fila de pacotes"], response_model=AssetRunView,
        operation_id="asset_queue_get", responses=ERRORS, summary="Uma fila de pacote",
    )  # fmt: skip
    def asset_queue_get(run_id: str) -> AssetRunView:
        return asset_queue.get_run(db, run_id)

    @app.get(
        "/api/flow-vez", tags=["fila de pacotes"], response_model=FlowTurnOverview, operation_id="flow_turn",
        responses=ERRORS,
        summary="Vez global do Flow: a fila ativa agora (de qualquer projeto) e as que aguardam, com posição e quem pediu",
    )  # fmt: skip
    def flow_turn() -> FlowTurnOverview:
        return asset_queue.turn_overview(db)

    @app.get(
        "/api/flow-painel", tags=["fila de pacotes"], response_model=FlowDashboard, operation_id="flow_dashboard",
        summary="Todas as filas abertas e contas conhecidas do Flow, somente leitura",
    )  # fmt: skip
    def flow_dashboard() -> FlowDashboard:
        return asset_queue.flow_dashboard(db)

    @app.post(
        "/api/filas-pacote/{run_id}/acao", tags=["fila de pacotes"], response_model=AssetRunView,
        operation_id="asset_queue_action", responses=ERRORS,
        summary="Iniciar (com confirmação de gasto e projeto do Flow; com outra fila ativa, aguarda a vez), pausar, "
        "parar ou sair da espera",
    )  # fmt: skip
    def asset_queue_action(run_id: str, body: AssetRunAction) -> AssetRunView:
        return asset_queue.run_action(db, store, run_id, body, actor, settings.reviewer_kind)

    @app.post(
        "/api/filas-pacote/{run_id}/itens/{item_id}/acao", tags=["fila de pacotes"], response_model=AssetRunView,
        operation_id="asset_queue_item_action", responses=ERRORS,
        summary="Por item: nova tentativa (gasta crédito), procurar de novo (não gasta) ou pular",
    )  # fmt: skip
    def asset_queue_item_action(run_id: str, item_id: str, body: AssetItemAction) -> AssetRunView:
        return asset_queue.item_action(db, run_id, item_id, body, actor)

    @app.post(
        "/api/projects/{project_id}/flow-fila", tags=["fila do flow"], response_model=RunView, status_code=201,
        operation_id="flow_queue_create", responses=ERRORS,
        summary="Cria a fila (pronta, nada enviado): exportação de imagens da etapa 5 com as cenas escolhidas",
    )  # fmt: skip
    def flow_queue_create(project_id: str, body: RunCreate) -> RunView:
        return flow_queue.create_run(db, store, project_id, body, actor)

    @app.get(
        "/api/projects/{project_id}/flow-fila", tags=["fila do flow"], response_model=RunView | None,
        operation_id="flow_queue_current", responses=ERRORS, summary="A fila mais recente do projeto",
    )  # fmt: skip
    def flow_queue_current(project_id: str) -> RunView | None:
        return flow_queue.current_run(db, project_id)

    @app.post(
        "/api/flow-filas/{run_id}/acao", tags=["fila do flow"], response_model=RunView, operation_id="flow_queue_action",
        responses=ERRORS, summary="Iniciar (com confirmação de gasto), pausar ou parar a fila",
    )  # fmt: skip
    def flow_queue_action(run_id: str, body: RunAction) -> RunView:
        return flow_queue.run_action(db, run_id, body, actor)

    @app.post(
        "/api/flow-filas/{run_id}/itens/{item_id}/acao", tags=["fila do flow"], response_model=RunView,
        operation_id="flow_queue_item_action", responses=ERRORS,
        summary="Por item: nova tentativa (gasta crédito), procurar de novo (não gasta) ou pular",
    )  # fmt: skip
    def flow_queue_item_action(run_id: str, item_id: str, body: ItemAction) -> RunView:
        return flow_queue.item_action(db, run_id, item_id, body, actor)

    # Rotas da extensão: origem chrome-extension:// (middleware) + token do vínculo (aqui).
    def linked(request: Request) -> str:
        return bridge.authenticate(
            db, authorization=request.headers.get("authorization"), origin=request.headers.get("origin")
        )

    # POST como o restante da ponte: Chrome não envia Origin neste GET de extensão com host_permission.
    # A operação continua estritamente de leitura; linked() não toca o vínculo nem o batimento.
    @app.post(
        "/api/ponte/extensao/versao", tags=["ponte da extensão"], operation_id="bridge_extension_version",
        responses=ERRORS, summary="Versão da extensão em disco e trava de fila, sem alterar dados",
    )  # fmt: skip
    def bridge_extension_version(request: Request) -> JSONResponse:
        linked(request)
        manifest = REPO_ROOT / "extensao" / "alterlife-flow" / "manifest.json"
        version = json.loads(manifest.read_text(encoding="utf-8"))["version"]
        # A escuta ociosa não é trabalho. Uma fila em curso continua ativa entre dois itens,
        # e um envio sem resultado confirmado continua ativo mesmo após pausar a fila.
        with db.read() as conn:
            active = conn.execute(
                "SELECT 1 FROM asset_runs WHERE status IN ('turn', 'running') "
                "UNION ALL SELECT 1 FROM flow_runs WHERE status = 'running' "
                "UNION ALL SELECT 1 FROM gemini_web_requests WHERE state = 'sending' "
                "UNION ALL SELECT 1 FROM asset_attempts WHERE state IN "
                "('sending', 'sent', 'generating', 'retrieving', 'importing') "
                "UNION ALL SELECT 1 FROM flow_attempts WHERE state IN "
                "('sending', 'sent', 'generating', 'retrieving', 'importing') LIMIT 1"
            ).fetchone()
        return JSONResponse(
            {"version": version, "fila_ativa": active is not None}, headers={"Cache-Control": "no-store"}
        )

    gemini_web.register_routes(app, settings, db, linked)

    @app.post(
        "/api/ponte/vincular", tags=["ponte da extensão"], response_model=PairResult, status_code=201,
        operation_id="bridge_pair", responses=ERRORS, summary="A extensão troca o código do estúdio por um token",
    )  # fmt: skip
    def bridge_pair(body: PairRequest, request: Request) -> PairResult:
        return bridge.pair(db, code=body.code, origin=request.headers.get("origin"), label=body.label)

    @app.post(
        "/api/ponte/pedidos", tags=["ponte da extensão"], response_model=PairPending, status_code=202,
        operation_id="bridge_pair_request", responses=ERRORS,
        summary="A extensão pede vínculo sem código; só vale depois de a pessoa autorizar no estúdio",
    )  # fmt: skip
    def bridge_pair_request(body: PairAsk, request: Request) -> PairPending:
        return bridge.request_pairing(db, origin=request.headers.get("origin"), label=body.label)

    @app.post(
        "/api/ponte/pedidos/{request_id}/token", tags=["ponte da extensão"], response_model=PairCollected,
        operation_id="bridge_pair_collect", responses=ERRORS,
        summary="Busca o token do pedido autorizado (uma vez, mesma origem e segredo); antes disso: pendente",
    )  # fmt: skip
    def bridge_pair_collect(request_id: str, body: PairCollect, request: Request) -> PairCollected:
        return bridge.collect_pairing(
            db, request_id, secret=body.secret, origin=request.headers.get("origin")
        )

    @app.post(
        "/api/ponte/batimento", tags=["ponte da extensão"], status_code=204, operation_id="bridge_heartbeat",
        responses=ERRORS, summary="Sinal da extensão: está aberta e vê (ou não) um projeto do Flow",
    )  # fmt: skip
    def bridge_heartbeat(body: Heartbeat, request: Request) -> Response:
        bridge.heartbeat(db, linked(request), body)
        return Response(status_code=204)

    @app.post(
        "/api/ponte/proxima", tags=["ponte da extensão"], response_model=NextAction, operation_id="bridge_next",
        responses=ERRORS, summary="Próxima tarefa: esperar, enviar (nada enviado ainda) ou verificar (já enviado)",
    )  # fmt: skip
    def bridge_next(request: Request) -> NextAction:
        link = linked(request)
        bridge.touch(db, link)
        return flow_queue.next_action(db, store, link)

    # Fila de pacotes: o protocolo da extensão (a mesma ponte; rotas próprias).
    @app.post(
        "/api/ponte/pacotes/proxima", tags=["ponte da extensão"], response_model=AssetNextAction,
        operation_id="bridge_asset_next", responses=ERRORS,
        summary="Fila de pacotes: esperar, enviar (nada enviado ainda) ou verificar (já enviado)",
    )  # fmt: skip
    def bridge_asset_next(request: Request) -> AssetNextAction:
        link = linked(request)
        bridge.touch(db, link)
        return asset_queue.next_action(db, store, link)

    @app.post(
        "/api/ponte/pacotes/tentativas/{attempt_id}/referencias/{index}", tags=["ponte da extensão"],
        operation_id="bridge_asset_reference", responses=ERRORS, summary="Imagem de apoio desta tentativa",
    )  # fmt: skip
    def bridge_asset_reference(attempt_id: str, index: int, request: Request) -> Response:
        data, mime = asset_queue.reference_file(db, store, linked(request), attempt_id, index)
        return Response(content=data, media_type=mime)

    @app.post(
        "/api/ponte/pacotes/tentativas/{attempt_id}/eventos", tags=["ponte da extensão"],
        response_model=AssetEventAnswer, operation_id="bridge_asset_event", responses=ERRORS,
        summary="Andamento: configurações lidas, anexos conferidos, vou enviar, confirmado…",
    )  # fmt: skip
    def bridge_asset_event(attempt_id: str, body: AssetEvent, request: Request) -> AssetEventAnswer:
        return asset_queue.record_event(db, store, linked(request), attempt_id, body)

    @app.post(
        "/api/ponte/pacotes/tentativas/{attempt_id}/midia-flow", tags=["ponte da extensão"],
        response_model=FlowMediaView, operation_id="bridge_asset_flow_media", responses=ERRORS,
        summary="Anexo confirmado na caixa: a mídia do Flow (id do anexo) — subida agora ou reusada (conferida)",
    )  # fmt: skip
    def bridge_asset_flow_media(attempt_id: str, body: AssetMediaSeen, request: Request) -> FlowMediaView:
        return asset_queue.record_flow_media(db, linked(request), attempt_id, body)

    @app.post(
        "/api/ponte/pacotes/filas/{run_id}/leitura", tags=["ponte da extensão"], response_model=AssetRunView,
        operation_id="bridge_asset_probe", responses=ERRORS,
        summary="Leitura da caixa da grade, sem enviar: configurações e custo indicado (antes de iniciar)",
    )  # fmt: skip
    def bridge_asset_probe(run_id: str, body: AssetProbe, request: Request) -> AssetRunView:
        return asset_queue.record_probe(db, linked(request), run_id, body)

    @app.post(
        "/api/ponte/pacotes/tentativas/{attempt_id}/resultados", tags=["ponte da extensão"],
        response_model=AssetResultsDecision, operation_id="bridge_asset_results", responses=ERRORS,
        summary="Blocos novos da grade, conferidos no histórico do editor; o estúdio decide o que baixar",
    )  # fmt: skip
    def bridge_asset_results(
        attempt_id: str, body: AssetResultsReport, request: Request
    ) -> AssetResultsDecision:
        return asset_queue.report_results(db, linked(request), attempt_id, body)

    @app.post(
        "/api/ponte/pacotes/tentativas/{attempt_id}/conferencia-anterior", tags=["ponte da extensão"],
        response_model=AssetRecheckDecision, operation_id="bridge_asset_recheck", responses=ERRORS,
        summary="Antes de enviar de novo: o pedido anterior (“não aceito”) apareceu na grade? (envio feito à mão)",
    )  # fmt: skip
    def bridge_asset_recheck(attempt_id: str, body: AssetRecheck, request: Request) -> AssetRecheckDecision:
        return asset_queue.recheck_previous(db, linked(request), attempt_id, body)

    @app.post(
        "/api/ponte/pacotes/tentativas/{attempt_id}/arquivos", tags=["ponte da extensão"],
        response_model=AssetDelivered, operation_id="bridge_asset_file", responses=ERRORS,
        summary="Arquivo exibido no editor (cabeçalhos X-Opcao e X-Arquivo-Id); importado como tentativa do item",
    )  # fmt: skip
    async def bridge_asset_file(attempt_id: str, request: Request, response: Response) -> AssetDelivered:
        link = linked(request)
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > flow.MAX_RESULT_BYTES:
                return JSONResponse(  # type: ignore[return-value]
                    status_code=413,
                    content={"detail": {"code": "file_too_large", "message": "Arquivo grande demais."}},
                )
        option = unquote(request.headers.get("x-opcao", ""))
        file_id = unquote(request.headers.get("x-arquivo-id", "")) or None
        delivered = await run_in_threadpool(
            asset_queue.deliver_option, db, store, link, attempt_id, option, bytes(body), file_id, settings
        )
        response.status_code = 201 if delivered.created else 200
        return delivered

    @app.post(
        "/api/ponte/pacotes/tentativas/{attempt_id}/arquivo-baixado", tags=["ponte da extensão"],
        response_model=AssetDelivered, operation_id="bridge_asset_downloaded", responses=ERRORS,
        summary="Vídeo baixado pelo navegador (menu Baixar mídia do Flow): o estúdio lê o arquivo do disco",
    )  # fmt: skip
    def bridge_asset_downloaded(
        attempt_id: str, body: AssetBrowserDownload, request: Request, response: Response
    ) -> AssetDelivered:
        link = linked(request)
        raw = asset_queue.read_browser_download(body.path)
        delivered = asset_queue.deliver_option(
            db, store, link, attempt_id, body.option, raw, body.file_id, settings
        )
        response.status_code = 201 if delivered.created else 200
        return delivered

    @app.post(
        "/api/ponte/pacotes/tentativas/{attempt_id}/concluir", tags=["ponte da extensão"],
        response_model=AssetEventAnswer, operation_id="bridge_asset_finish", responses=ERRORS,
        summary="A extensão terminou a tentativa; só conclui se todas as opções chegaram",
    )  # fmt: skip
    def bridge_asset_finish(attempt_id: str, request: Request) -> AssetEventAnswer:
        return asset_queue.finish_attempt(db, linked(request), attempt_id)

    # Inspeção da tela do Flow (só leitura): relatório e captura vindos da extensão vinculada; gravados em arquivos.
    @app.post(
        "/api/ponte/inspecoes", tags=["ponte da extensão"], response_model=flow_inspection.InspectionSaved,
        status_code=201, operation_id="bridge_inspection", responses=ERRORS,
        summary="Relatório da inspeção só de leitura da tela do Flow (o estúdio limpa e grava em arquivo)",
    )  # fmt: skip
    def bridge_inspection(body: dict, request: Request) -> flow_inspection.InspectionSaved:
        link = linked(request)
        bridge.touch(db, link)
        return flow_inspection.save_report(settings.inspection_dir, link, body)

    @app.post(
        "/api/ponte/inspecoes/{inspection_id}/captura", tags=["ponte da extensão"], status_code=201,
        operation_id="bridge_inspection_capture", responses=ERRORS,
        summary="Captura da aba (PNG) da inspeção; corpo bruto",
    )  # fmt: skip
    async def bridge_inspection_capture(inspection_id: str, request: Request) -> dict[str, str]:
        linked(request)
        data = await request.body()
        return {"file": flow_inspection.save_capture(settings.inspection_dir, inspection_id, data)}

    @app.get(
        "/api/flow-inspecoes", tags=["fila do flow"], response_model=list[flow_inspection.InspectionEntry],
        operation_id="flow_inspections", summary="Inspeções da tela do Flow recebidas (as mais novas primeiro)",
    )  # fmt: skip
    def flow_inspections() -> list[flow_inspection.InspectionEntry]:
        return flow_inspection.list_inspections(settings.inspection_dir)

    # POST (e não GET): o navegador sempre manda Origin em POST, então a origem da extensão é conferida aqui também.
    @app.post(
        "/api/ponte/tentativas/{attempt_id}/referencias/{index}", tags=["ponte da extensão"],
        operation_id="bridge_reference", responses=ERRORS, summary="Imagem de referência desta tentativa",
    )  # fmt: skip
    def bridge_reference(attempt_id: str, index: int, request: Request) -> Response:
        data, mime = flow_queue.reference_file(db, store, linked(request), attempt_id, index)
        return Response(content=data, media_type=mime)

    @app.post(
        "/api/ponte/tentativas/{attempt_id}/eventos", tags=["ponte da extensão"], response_model=EventAnswer,
        operation_id="bridge_event", responses=ERRORS, summary="Andamento da tentativa (anexos conferidos, envio...)",
    )  # fmt: skip
    def bridge_event(attempt_id: str, body: AttemptEvent, request: Request) -> EventAnswer:
        return flow_queue.record_event(db, store, linked(request), attempt_id, body)

    @app.post(
        "/api/ponte/tentativas/{attempt_id}/candidatos", tags=["ponte da extensão"],
        response_model=CandidateDecision, operation_id="bridge_candidates", responses=ERRORS,
        summary="Mídias vistas no projeto do Flow; o estúdio decide quais são desta tentativa",
    )  # fmt: skip
    def bridge_candidates(attempt_id: str, body: CandidateReport, request: Request) -> CandidateDecision:
        return flow_queue.report_candidates(db, linked(request), attempt_id, body)

    @app.post(
        "/api/ponte/tentativas/{attempt_id}/arquivos", tags=["ponte da extensão"], response_model=DeliveredFile,
        operation_id="bridge_file", responses=ERRORS,
        summary="Imagem recuperada do Flow (cabeçalho X-Midia-Flow); importada como resultado a revisar",
    )  # fmt: skip
    async def bridge_file(attempt_id: str, request: Request, response: Response) -> DeliveredFile:
        link = linked(request)
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > flow.MAX_RESULT_BYTES:
                return JSONResponse(  # type: ignore[return-value]
                    status_code=413,
                    content={"detail": {"code": "file_too_large", "message": "Arquivo grande demais."}},
                )
        media = unquote(request.headers.get("x-midia-flow", ""))
        delivered = await run_in_threadpool(
            flow_queue.deliver_file, db, store, settings, link, attempt_id, media, bytes(body)
        )
        response.status_code = 201 if delivered.created else 200
        return delivered

    @app.post(
        "/api/ponte/tentativas/{attempt_id}/concluir", tags=["ponte da extensão"], response_model=EventAnswer,
        operation_id="bridge_finish", responses=ERRORS,
        summary="Fim da recuperação: só conclui se todas as imagens atribuídas chegaram ao estúdio",
    )  # fmt: skip
    def bridge_finish(attempt_id: str, request: Request) -> EventAnswer:
        return flow_queue.finish_attempt(db, linked(request), attempt_id)

    # ------------------------------------------------------------ Flow via Playwright CDP (sem extensão)

    @app.get(
        "/api/flow-playwright/status",
        tags=["fila do flow"],
        response_model=PlaywrightStatus,
        operation_id="playwright_status",
        summary="Verifica se o Chrome está rodando com --remote-debugging-port=9222",
    )
    async def playwright_status_route() -> PlaywrightStatus:
        if not _playwright_available:
            return PlaywrightStatus(
                chrome_available=False,
                flow_open=False,
                worker_running=False,
                error="Playwright não instalado. Rode scripts\\start.ps1 -ComCDP para instalar o modo CDP.",
            )
        chrome = await find_chrome()
        pages = await get_flow_pages() if chrome else []
        projects = sorted({p["project_id"] for p in pages if p.get("project_id")})
        return PlaywrightStatus(
            chrome_available=chrome,
            flow_open=bool(projects),
            project_id=projects[0] if len(projects) == 1 else None,
            open_projects=projects,
            worker_running=_playwright_task is not None and not _playwright_task.done(),
        )

    @app.post(
        "/api/flow-playwright/start",
        tags=["fila do flow"],
        response_model=PlaywrightStatus,
        status_code=202,
        operation_id="playwright_start",
        summary="Inicia o worker Playwright para executar a fila atual",
    )
    async def playwright_start_route() -> PlaywrightStatus:
        nonlocal _playwright_task
        if not _playwright_available:
            return PlaywrightStatus(
                chrome_available=False,
                flow_open=False,
                worker_running=False,
                error="playwright não instalado.",
            )
        if _playwright_task is not None and not _playwright_task.done():
            return PlaywrightStatus(
                chrome_available=True,
                flow_open=True,
                worker_running=True,
                error="O worker já está rodando.",
            )
        ensure_playwright_link(db)
        _playwright_task = asyncio.create_task(playwright_manager.run_forever())
        return PlaywrightStatus(
            chrome_available=await find_chrome(),
            flow_open=bool(await get_flow_pages()),
            worker_running=True,
        )

    @app.post(
        "/api/flow-playwright/stop",
        tags=["fila do flow"],
        status_code=204,
        operation_id="playwright_stop",
    )
    async def playwright_stop_route() -> Response:
        nonlocal _playwright_task
        if _playwright_task is not None and not _playwright_task.done():
            _playwright_task.cancel()
            try:
                await _playwright_task
            except asyncio.CancelledError:
                pass
            _playwright_task = None
        return Response(status_code=204)

    @app.head("/api/flow-results/{result_id}/content", include_in_schema=False)
    @app.get(
        "/api/flow-results/{result_id}/content",
        tags=["produção"],
        operation_id="get_generation_result_content",
        responses=ERRORS,
    )
    def generation_result_content(result_id: str) -> FileResponse:
        path, mime = flow.result_file(db, store, result_id)
        return FileResponse(path, media_type=mime)

    @app.get(
        "/api/flow-results/{result_id}/identity",
        tags=["produção"],
        response_model=IdentitySheet,
        operation_id="get_generation_result_identity",
        responses=ERRORS,
        summary="Folha de identidade do quadro: a referência aprovada de cada personagem lado a lado (URLs) e a "
        "conferência registrada; se está aprovado agora",
    )
    def generation_result_identity(result_id: str) -> IdentitySheet:
        return identity_sheets.identity_sheet(db, result_id)

    @app.get(
        "/api/flow-results/{result_id}/identity-sheet.jpg",
        tags=["produção"],
        operation_id="get_generation_result_identity_sheet",
        responses={**ERRORS, 502: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
        summary="A folha de identidade montada (JPEG): o quadro à esquerda e as referências, na ordem do elenco",
    )
    async def generation_result_identity_sheet(result_id: str) -> Response:
        data = await run_in_threadpool(identity_sheets.identity_sheet_image, db, store, settings, result_id)
        return Response(data, media_type="image/jpeg")

    # ------------------------------------------------------------ montagem: linha do tempo, prévia e CapCut (etapa 6)

    @app.get(
        "/api/projects/{project_id}/timeline",
        tags=["montagem"],
        response_model=TimelineView,
        operation_id="get_timeline",
        responses=ERRORS,
        summary="Linha do tempo canônica: áudio original inteiro, clips aprovados, lacunas e conflitos",
    )
    def get_timeline(project_id: str) -> TimelineView:
        return timeline_service.get_timeline(db, store, project_id)

    @app.put(
        "/api/projects/{project_id}/timeline/blocks/{block_id}/audio",
        tags=["montagem"],
        response_model=TimelineView,
        operation_id="set_timeline_audio",
        responses=ERRORS,
        summary="Decide o áudio do vídeo gerado num bloco (mudo é o padrão)",
    )
    def set_timeline_audio(project_id: str, block_id: str, body: AudioChoice) -> TimelineView:
        return timeline_service.set_audio_choice(db, store, project_id, block_id, body, actor)

    @app.post(
        "/api/projects/{project_id}/timeline/blocks/{block_id}/decisions",
        tags=["montagem"],
        response_model=TimelineView,
        operation_id="decide_timeline_block",
        responses=ERRORS,
        summary="Obra autoral: decisão por cena (congelar ou preto; “o som depois de X não é fala”; “conferido”)",
    )
    def decide_timeline_block(project_id: str, block_id: str, body: BlockDecisionIn) -> TimelineView:
        return timeline_service.decide_block(
            db, store, project_id, block_id, body, actor, settings.reviewer_kind
        )

    @app.post(
        "/api/projects/{project_id}/timeline/blocks/{block_id}/edit/check",
        tags=["montagem"],
        response_model=ClipEditCheck,
        operation_id="check_timeline_clip_edit",
        responses=ERRORS,
        summary="Obra autoral: confere um corte/volume proposto (mede o trecho; riscos e impressão). Não grava nada",
    )
    async def check_timeline_clip_edit(project_id: str, block_id: str, body: ClipEditProposal) -> ClipEditCheck:
        return await run_in_threadpool(
            clip_edit_service.check_clip_edit, db, store, settings, project_id, block_id, body
        )

    @app.post(
        "/api/projects/{project_id}/timeline/blocks/{block_id}/edit",
        tags=["montagem"],
        response_model=TimelineView,
        operation_id="edit_timeline_clip",
        responses=ERRORS,
        summary="Obra autoral: grava o corte/volume conferido (set) ou volta ao padrão (restore), com autoria",
    )
    async def edit_timeline_clip(project_id: str, block_id: str, body: ClipEditIn) -> TimelineView:
        return await run_in_threadpool(
            clip_edit_service.edit_clip, db, store, settings, project_id, block_id, body, actor,
            settings.reviewer_kind,
        )

    @app.post(
        "/api/projects/{project_id}/assembly/preview",
        tags=["montagem"],
        response_model=PreviewStarted,
        status_code=202,
        operation_id="start_assembly_preview",
        responses=ERRORS,
        summary="Põe na fila a prévia MP4 (FFmpeg) da linha do tempo atual",
    )
    def start_assembly_preview(project_id: str, body: PreviewRequest | None = None) -> PreviewStarted:
        return assembly.start_preview(db, store, project_id, actor, body)

    @app.post(
        "/api/projects/{project_id}/assembly/capcut",
        tags=["montagem"],
        response_model=AssemblyOutputView,
        status_code=201,
        operation_id="create_capcut_package",
        responses=ERRORS,
        summary="Monta o pacote para o CapCut (mídia ordenada, áudio original, SRT, manifesto); não é draft nativo",
    )
    async def create_capcut_package(project_id: str) -> AssemblyOutputView:
        return await run_in_threadpool(assembly.build_capcut_package, db, store, settings, project_id, actor)

    @app.post(
        "/api/projects/{project_id}/assembly/capcut/verify",
        tags=["montagem"],
        response_model=PackageCheck,
        operation_id="verify_capcut_package",
        responses={**ERRORS, 413: {"description": "Arquivo grande demais."}},
        summary="Confere um pacote CapCut trazido de volta contra o projeto (IDs, revisões, tempos, arquivos)",
        openapi_extra={
            "requestBody": {
                "required": True,
                "content": {"application/zip": {"schema": {"type": "string", "format": "binary"}}},
            }
        },
    )
    async def verify_capcut_package(project_id: str, request: Request) -> PackageCheck:
        with tempfile.TemporaryDirectory(dir=settings.data_dir) as folder:
            target = Path(folder) / "pacote.zip"
            size = 0
            with target.open("wb") as handle:
                async for chunk in request.stream():
                    size += len(chunk)
                    if size > assembly.MAX_PACKAGE_BYTES:
                        return JSONResponse(  # type: ignore[return-value]
                            status_code=413,
                            content={
                                "detail": {"code": "file_too_large", "message": "Arquivo grande demais."}
                            },
                        )
                    handle.write(chunk)
            return await run_in_threadpool(assembly.verify_capcut_package, db, store, project_id, target)

    @app.post(
        "/api/projects/{project_id}/assembly/final",
        tags=["montagem"],
        response_model=AssemblyOutputView,
        status_code=201,
        operation_id="finalize_assembly",
        responses=ERRORS,
        summary="Marca a montagem como final (só com todos os blocos cobertos, sem conflito e falas aprovadas)",
    )
    def finalize_assembly(project_id: str, body: FinalizeRequest) -> AssemblyOutputView:
        return assembly.finalize(db, store, project_id, body, actor, settings.reviewer_kind)

    @app.post(
        "/api/projects/{project_id}/assembly/final-mp4",
        tags=["montagem"],
        response_model=PreviewStarted,
        status_code=202,
        operation_id="start_final_mp4_export",
        responses=ERRORS,
        summary="Põe na fila o MP4 final (720p) da marcação de final atual; recusa marcação antiga ou desatualizada",
    )
    def start_final_mp4_export(project_id: str, body: FinalExportRequest) -> PreviewStarted:
        return final_export.start_final_export(db, store, project_id, actor, settings.reviewer_kind, body)

    @app.post(
        "/api/projects/{project_id}/assembly/segment-final/check",
        tags=["montagem"],
        response_model=SegmentFinalCheck,
        operation_id="check_segment_final",
        responses=ERRORS,
        summary="Confere o final de um trecho de blocos vizinhos (bloqueios só do trecho, falas na borda, silêncio "
        "no fim e snapshot do trecho). Não grava nada",
    )
    def check_segment_final(project_id: str, body: SegmentFinalCheckRequest) -> SegmentFinalCheck:
        return segment_final.check_segment_final(db, store, project_id, body)

    @app.post(
        "/api/projects/{project_id}/assembly/segment-final",
        tags=["montagem"],
        response_model=AssemblyOutputView,
        status_code=201,
        operation_id="finalize_segment",
        responses=ERRORS,
        summary="Marca um trecho de blocos como final (projeto com vídeo); o silêncio no fim exige confirmar as falas "
        "que ficam fora e o motivo. O final do projeto inteiro não muda",
    )
    def finalize_segment(project_id: str, body: SegmentFinalizeRequest) -> AssemblyOutputView:
        return segment_final.finalize_segment(db, store, project_id, body, actor, settings.reviewer_kind)

    @app.post(
        "/api/projects/{project_id}/assembly/segment-final-mp4",
        tags=["montagem"],
        response_model=PreviewStarted,
        status_code=202,
        operation_id="start_segment_final_mp4_export",
        responses=ERRORS,
        summary="Põe na fila o MP4 final (720p) de um trecho marcado como final; recusa marcação desatualizada",
    )
    def start_segment_final_mp4_export(project_id: str, body: SegmentFinalExportRequest) -> PreviewStarted:
        return segment_final.start_segment_final_export(
            db, store, project_id, actor, settings.reviewer_kind, body
        )

    @app.head("/api/assembly-outputs/{output_id}/file", include_in_schema=False)
    @app.get(
        "/api/assembly-outputs/{output_id}/file",
        tags=["montagem"],
        operation_id="get_assembly_output_file",
        responses=ERRORS,
    )
    def assembly_output_file(output_id: str, download: bool = False) -> FileResponse:
        # MF-P3-C: saída com snapshot sai de uma cópia privada conferida pelo SHA-256 (apagada depois da resposta).
        path, mime, name, temporary = assembly.output_delivery(db, store, settings, output_id)
        cleanup = BackgroundTask(path.unlink, missing_ok=True) if temporary else None
        if download or mime == "application/zip":
            return FileResponse(path, media_type=mime, filename=name, background=cleanup)
        return FileResponse(path, media_type=mime, background=cleanup)

    # ------------------------------------------------------------ notas de direção (voz)

    @app.get(
        "/api/projects/{project_id}/direction-notes",
        tags=["direção"],
        response_model=list[DirectionNoteView],
        operation_id="list_direction_notes",
        responses=ERRORS,
    )
    def list_direction_notes(project_id: str) -> list[DirectionNoteView]:
        return direction.list_notes(db, project_id)

    @app.post(
        "/api/projects/{project_id}/direction-notes",
        tags=["direção"],
        response_model=DirectionNoteView,
        status_code=201,
        operation_id="create_direction_note",
        responses=ERRORS,
        summary="Escreve uma nota de direção (rascunho até a confirmação)",
    )
    def add_direction_note(project_id: str, body: DirectionNoteCreate) -> DirectionNoteView:
        return direction.create_typed_note(db, project_id, body, actor)

    @app.post(
        "/api/projects/{project_id}/direction-notes/voice",
        tags=["direção"],
        response_model=VoiceNoteCreated,
        status_code=201,
        operation_id="record_direction_note",
        responses={**ERRORS, 413: {"description": "Gravação grande demais."}},
        summary="Envia uma gravação curta; a transcrição local preenche um rascunho editável",
        openapi_extra={
            "requestBody": {
                "required": True,
                "description": "Bytes da gravação (WebM/Ogg do navegador, WAV, M4A ou MP3), com o Content-Type do áudio.",
                "content": {
                    mime: {"schema": {"type": "string", "format": "binary"}} for mime in direction.AUDIO_TYPES
                },
            }
        },
    )
    async def record_direction_note(
        project_id: str, request: Request, block_id: Annotated[str | None, Query()] = None
    ) -> VoiceNoteCreated:
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > direction.MAX_VOICE_BYTES:
                return JSONResponse(  # type: ignore[return-value]
                    status_code=413,
                    content={"detail": {"code": "audio_too_large", "message": "Gravação grande demais."}},
                )
        note, job_id = await run_in_threadpool(
            direction.create_voice_note,
            db,
            store,
            project_id,
            bytes(body),
            request.headers.get("content-type"),
            actor,
            block_id or None,
        )
        return VoiceNoteCreated(note=note, job_id=job_id)

    @app.patch(
        "/api/direction-notes/{note_id}",
        tags=["direção"],
        response_model=DirectionNoteView,
        operation_id="update_direction_note",
        responses=ERRORS,
        summary="Edita o texto ou o bloco; uma instrução confirmada volta para rascunho",
    )
    def edit_direction_note(note_id: str, body: DirectionNotePatch) -> DirectionNoteView:
        return direction.update_note(db, note_id, body, actor)

    @app.post(
        "/api/direction-notes/{note_id}/confirm",
        tags=["direção"],
        response_model=DirectionNoteView,
        operation_id="confirm_direction_note",
        responses=ERRORS,
        summary="Confirma o texto conferido como instrução (nada é gerado nem executado)",
    )
    def confirm_direction_note(note_id: str, body: DirectionNoteDecision) -> DirectionNoteView:
        return direction.confirm_note(db, note_id, body, actor)

    @app.post(
        "/api/direction-notes/{note_id}/discard",
        tags=["direção"],
        response_model=DirectionNoteView,
        operation_id="discard_direction_note",
        responses=ERRORS,
    )
    def discard_direction_note(note_id: str, body: DirectionNoteDecision) -> DirectionNoteView:
        return direction.set_discarded(db, note_id, body, actor, discarded=True)

    @app.post(
        "/api/direction-notes/{note_id}/reopen",
        tags=["direção"],
        response_model=DirectionNoteView,
        operation_id="reopen_direction_note",
        responses=ERRORS,
    )
    def reopen_direction_note(note_id: str, body: DirectionNoteDecision) -> DirectionNoteView:
        return direction.set_discarded(db, note_id, body, actor, discarded=False)

    @app.get(
        "/api/direction-notes/{note_id}/revisions",
        tags=["direção"],
        response_model=list[RevisionEntry],
        operation_id="list_direction_note_revisions",
        responses=ERRORS,
    )
    def direction_note_history(note_id: str) -> list[RevisionEntry]:
        return [RevisionEntry(**r) for r in direction.note_revisions(db, note_id)]

    @app.get(
        "/api/direction-notes/{note_id}/audio",
        tags=["direção"],
        operation_id="get_direction_note_audio",
        responses=ERRORS,
    )
    def direction_note_audio(note_id: str) -> FileResponse:
        path, mime = direction.audio_file(db, store, note_id)
        return FileResponse(path, media_type=mime or "application/octet-stream")

    # ------------------------------------------------------------ interface

    index = settings.frontend_dist / "index.html"
    assets_dir = settings.frontend_dist / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/", include_in_schema=False)
    def root() -> Response:
        if index.is_file():
            return FileResponse(
                index,
                media_type="text/html",
                headers={"Content-Security-Policy": CSP, "Cache-Control": "no-cache"},
            )
        return HTMLResponse(_not_built_page(settings), headers={"Content-Security-Policy": CSP})

    @app.get("/{name}", include_in_schema=False)
    def root_file(name: str) -> Response:
        # Arquivos soltos da raiz do build (ex.: favicon.svg). Só nomes simples, sem subpastas.
        candidate = settings.frontend_dist / name
        if _SIMPLE_NAME.match(name) and candidate.is_file():
            return FileResponse(candidate)
        return JSONResponse(
            status_code=404, content={"detail": {"code": "not_found", "message": "Não encontrado."}}
        )

    return app


def app_factory() -> FastAPI:
    """Ponto de entrada para `uvicorn --factory alterlife.api.app:app_factory`."""
    return create_app()
