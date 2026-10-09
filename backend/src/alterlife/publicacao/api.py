"""Rotas locais; identidade vem da instância/cabeçalho, nunca do corpo do pedido."""

from fastapi import FastAPI

from ..config import Settings
from ..domain.publicacao import (
    DraftSave,
    PostedRequest,
    PublicationQueue,
    PublicationSuggestion,
    PublicationView,
    ReadingCreate,
    ReadyRequest,
)
from ..storage.database import Database
from ..storage.media import MediaStore
from . import service
from .download import register_download_route


def register_publication_routes(app: FastAPI, settings: Settings, db: Database, store: MediaStore) -> None:
    register_download_route(app, db, store)

    @app.get(
        "/api/publicacao",
        tags=["publicação"],
        response_model=PublicationQueue,
        operation_id="get_publication_queue",
    )
    def get_queue() -> PublicationQueue:
        return service.queue(db, store)

    @app.get(
        "/api/projects/{project_id}/publicacao/draft",
        tags=["publicação"],
        response_model=PublicationSuggestion,
        operation_id="get_publication_draft",
    )
    def get_draft(project_id: str) -> PublicationSuggestion:
        return service.suggestion(db, store, project_id)

    @app.get(
        "/api/projects/{project_id}/publicacao",
        tags=["publicação"],
        response_model=PublicationView,
        operation_id="get_publication",
    )
    def get_publication(project_id: str) -> PublicationView:
        return service.get_publication(db, store, project_id)

    @app.put(
        "/api/projects/{project_id}/publicacao",
        tags=["publicação"],
        response_model=PublicationView,
        operation_id="save_publication_draft",
    )
    def save_draft(project_id: str, body: DraftSave) -> PublicationView:
        return service.save_draft(db, store, project_id, body, settings.reviewer_name, settings.reviewer_kind)

    @app.post(
        "/api/projects/{project_id}/publicacao/pronto",
        tags=["publicação"],
        response_model=PublicationView,
        operation_id="mark_publication_ready",
    )
    def ready(project_id: str, body: ReadyRequest) -> PublicationView:
        return service.mark_ready(
            db, store, project_id, body.expected_revision, settings.reviewer_name, settings.reviewer_kind
        )

    @app.post(
        "/api/projects/{project_id}/publicacao/postado",
        tags=["publicação"],
        response_model=PublicationView,
        operation_id="mark_publication_posted",
    )
    def posted(project_id: str, body: PostedRequest) -> PublicationView:
        return service.mark_posted(
            db, store, project_id, body, settings.reviewer_name, settings.reviewer_kind
        )

    @app.patch(
        "/api/projects/{project_id}/publicacao/postado",
        tags=["publicação"],
        response_model=PublicationView,
        operation_id="complete_publication_record",
    )
    def complete_record(project_id: str, body: PostedRequest) -> PublicationView:
        return service.mark_posted(
            db, store, project_id, body, settings.reviewer_name, settings.reviewer_kind, complete_record=True
        )

    @app.post(
        "/api/projects/{project_id}/publicacao/leituras",
        tags=["publicação"],
        response_model=PublicationView,
        operation_id="add_publication_reading",
        status_code=201,
    )
    def add_reading(project_id: str, body: ReadingCreate) -> PublicationView:
        return service.add_reading(
            db, store, project_id, body, settings.reviewer_name, settings.reviewer_kind
        )

    @app.post(
        "/api/projects/{project_id}/publicacao/pasta",
        tags=["publicação"],
        operation_id="open_publication_folder",
    )
    def open_folder(project_id: str) -> dict:
        return {"folder": service.open_folder(db, store, project_id, settings.reviewer_kind)}
