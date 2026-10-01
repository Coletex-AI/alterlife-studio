"""API HTTP local do estúdio (FastAPI) e entrega da interface compilada.

Segurança local: escuta em loopback por padrão, confere Host (contra DNS rebinding) e Origin em
requisições que alteram dados, serve mídia apenas por ID e nunca lê caminhos vindos do navegador.
"""

from __future__ import annotations

import mimetypes
import platform
import re
import sqlite3
import sys
from typing import Annotated

from fastapi import FastAPI, Query, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .. import __version__
from ..config import Settings, load_settings
from ..domain.errors import DomainError
from ..domain.models import (
    BlockView,
    HistoryEntry,
    ProjectCreate,
    ProjectSummary,
    RevisionEntry,
    SegmentView,
    Workspace,
)
from ..exports.storyboard import (
    export_names,
    markdown_text,
    review_package_bytes,
    srt_text,
    storyboard_json_text,
)
from ..imports.pilot import discover_packages, import_pilot, resolve_package
from ..media.compat import create_compat_copy, frame_file, media_file
from ..media.ffmpeg import probe_ffmpeg
from ..projects.service import create_project, get_workspace, list_projects, project_history, update_project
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
    ErrorResponse,
    Health,
    ImportedProjectRef,
    ImportRequest,
    ImportResultView,
    ImportRootInfo,
    PackageView,
    ProjectUpdate,
    SegmentCreate,
    SegmentUpdate,
    ToolInfo,
    reason_dict,
)

MAX_JSON_BODY_BYTES = 2 * 1024 * 1024
_SIMPLE_NAME = re.compile(r"^[A-Za-z0-9_-][A-Za-z0-9._-]{0,100}$")
UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
CSP = (
    "default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; "
    "script-src 'self'; connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'none'; "
    "frame-ancestors 'none'; form-action 'self'"
)
ERRORS = {
    404: {"model": ErrorResponse, "description": "Não encontrado."},
    409: {"model": ErrorResponse, "description": "Conflito de revisão: nada foi gravado."},
    422: {"model": ErrorResponse, "description": "Dados ou operação inválidos."},
}

DESCRIPTION = """
API local do AlterLife Studio (etapa 1: revisar o piloto).

* Tempos em **microssegundos** (inteiros).
* Toda edição informa a revisão esperada; se o item mudou, a resposta é **409** e nada é gravado.
* Aprovações são decisões humanas sobre uma **revisão exata**; editar depois deixa a aprovação desatualizada.
* Mídia e frames são servidos por ID. O navegador nunca envia caminhos de arquivo.
* Não há geração de mídia, APIs pagas nem integração com Flow/CapCut nesta etapa.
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

    app = FastAPI(
        title="AlterLife Studio",
        version=__version__,
        description=DESCRIPTION,
        openapi_tags=[
            {"name": "projetos", "description": "Criar, listar e abrir projetos."},
            {"name": "importação", "description": "Pacotes descobertos nas pastas configuradas."},
            {"name": "storyboard", "description": "Blocos editoriais: editar, dividir, unir, histórico."},
            {"name": "transcrição", "description": "Falas únicas: editar, acrescentar, excluir, histórico."},
            {"name": "aprovação", "description": "Decisões humanas por revisão exata."},
            {"name": "mídia", "description": "Vídeo e frames por ID; cópia de compatibilidade."},
            {"name": "exportação", "description": "JSON, Markdown, SRT e pacote de revisão."},
            {"name": "sistema", "description": "Saúde e diagnóstico sem segredos."},
        ],
    )
    app.state.settings = settings
    app.state.db = db
    app.state.migration = migration

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts)

    @app.middleware("http")
    async def local_guard(request: Request, call_next):
        if request.method in UNSAFE_METHODS:
            origin = request.headers.get("origin")
            if origin is not None and origin not in settings.allowed_origins:
                return JSONResponse(
                    status_code=403,
                    content={"detail": {"code": "origin_not_allowed", "message": "Origem não autorizada."}},
                )
            length = request.headers.get("content-length")
            if length is not None and length.isdigit() and int(length) > MAX_JSON_BODY_BYTES:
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
    async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        errors = jsonable_encoder(exc.errors(), custom_encoder={Exception: str})
        first = errors[0] if errors else {}
        where = ".".join(str(p) for p in first.get("loc", [])[1:])
        message = str(first.get("msg", "Dados inválidos.")).removeprefix("Value error, ")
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
            storyboard_json_text(ws),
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
            markdown_text(ws),
            media_type="text/markdown; charset=utf-8",
            headers=_attachment(export_names(ws)["md"]),
        )

    @app.get(
        "/api/projects/{project_id}/exports/transcript.srt",
        tags=["exportação"],
        operation_id="export_transcript_srt",
        responses=ERRORS,
    )
    def export_srt(project_id: str) -> Response:
        ws = get_workspace(db, store, project_id)
        return Response(
            srt_text(ws).encode("utf-8"),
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
