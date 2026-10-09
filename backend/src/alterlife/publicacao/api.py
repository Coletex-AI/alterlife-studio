"""Rotas locais; identidade vem da instância/cabeçalho, nunca do corpo do pedido."""

from fastapi import FastAPI

from ..config import Settings
from ..domain.publicacao import (
    AgendaFill,
    AgendaView,
    DraftSave,
    PostedRequest,
    PublicationQueue,
    PublicationSuggestion,
    PublicationView,
    ReadingCreate,
    ReadyRequest,
    SlotDecision,
    SlotPlan,
    SlotView,
    TikTokStudioFill,
)
from ..storage.database import Database
from ..storage.media import MediaStore
from . import agenda, service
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

    # ---------------------------------------------------------------- agenda da semana (T36-R1)
    @app.get(
        "/api/publicacao/agenda",
        tags=["publicação"],
        response_model=AgendaView,
        operation_id="get_publication_agenda",
        summary="Próximos 7 dias, dias seguidos com post e avisos de cobertura (Brasília)",
    )
    def get_agenda() -> AgendaView:
        return agenda.agenda(db, store)

    @app.post(
        "/api/publicacao/agenda/preencher",
        tags=["publicação"],
        response_model=AgendaView,
        operation_id="fill_publication_agenda",
        summary="Fichas prontas sem vaga ganham os dias livres, 1 por dia (vagas planejadas; nada é agendado)",
    )
    def fill_agenda(body: AgendaFill) -> AgendaView:
        return agenda.fill_week(db, store, body, settings.reviewer_name, settings.reviewer_kind)

    @app.put(
        "/api/projects/{project_id}/publicacao/vaga",
        tags=["publicação"],
        response_model=SlotView,
        operation_id="plan_publication_slot",
        summary="Planeja ou replaneja a vaga da ficha (replanejar uma agendada é só da pessoa)",
    )
    def plan_slot(project_id: str, body: SlotPlan) -> SlotView:
        return agenda.plan_slot(db, store, project_id, body, settings.reviewer_name, settings.reviewer_kind)

    @app.post(
        "/api/projects/{project_id}/publicacao/vaga/agendado",
        tags=["publicação"],
        response_model=SlotView,
        operation_id="mark_publication_slot_scheduled",
        summary="A pessoa agendou no TikTok Studio (decisão humana; nada é enviado)",
    )
    def schedule_slot(project_id: str, body: SlotDecision) -> SlotView:
        return agenda.schedule_slot(
            db, store, project_id, body, settings.reviewer_name, settings.reviewer_kind
        )

    @app.post(
        "/api/projects/{project_id}/publicacao/vaga/cancelar",
        tags=["publicação"],
        response_model=SlotView,
        operation_id="cancel_publication_slot",
        summary="Tira a ficha da agenda (vaga agendada: só a pessoa)",
    )
    def cancel_slot(project_id: str, body: SlotDecision) -> SlotView:
        return agenda.cancel_slot(db, store, project_id, body, settings.reviewer_name, settings.reviewer_kind)

    @app.get(
        "/api/projects/{project_id}/publicacao/vaga/tiktok-studio",
        tags=["publicação"],
        response_model=TikTokStudioFill,
        operation_id="get_tiktok_studio_fill",
        summary="Arquivo, descrição, rótulo de IA, data e hora da vaga para preencher o TikTok Studio (só leitura)",
    )
    def tiktok_studio_fill(project_id: str) -> TikTokStudioFill:
        return agenda.tiktok_studio_fill(db, store, project_id)
