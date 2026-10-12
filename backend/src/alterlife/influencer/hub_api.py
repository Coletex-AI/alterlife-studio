"""Rotas da área Influencers (T40). Autor vem da instância/cabeçalho, como nas rotas de troca."""

from fastapi import Query
from fastapi.concurrency import run_in_threadpool

from ..domain.influencer import (
    FenakyImportResult,
    InfluencerHub,
    InfluencerVideoCreate,
    MotionLinkImport,
    MotionReference,
    MotionView,
    PexelsImport,
    PexelsSearch,
)
from ..request_agent import current_agent
from . import hub, motion_link, referencias


def register_influencer_hub_routes(app, settings, db, store):
    @app.get(
        "/api/influencers", tags=["influencer"], response_model=InfluencerHub, operation_id="influencer_hub",
        summary="Área Influencers: fichas, personagens sem ficha e vídeos de movimento de todos os projetos (só leitura)",
    )  # fmt: skip
    def influencer_hub() -> InfluencerHub:
        return hub.hub(db, store)

    @app.post(
        "/api/projects/{project_id}/influencer-videos", tags=["influencer"], status_code=201,
        operation_id="create_influencer_video",
        summary="Novo vídeo: cria (ou reaproveita) o rascunho de movimento guiado e propõe o pedido de troca. Não envia",
    )  # fmt: skip
    def create_influencer_video(project_id: str, body: InfluencerVideoCreate) -> dict:
        agent = current_agent()
        actor, kind = (agent, "agent") if agent else (settings.reviewer_name, settings.reviewer_kind)
        return hub.create_video(db, store, settings, project_id, body, actor, kind)

    @app.post(
        "/api/projects/{project_id}/influencer-motions/link", tags=["influencer"], response_model=MotionView,
        status_code=201, operation_id="import_influencer_motion_link",
        summary="Vídeo de movimento por link: o vTower baixa (com os cookies dele); entra como referência de terceiro",
    )  # fmt: skip
    def import_influencer_motion_link(project_id: str, body: MotionLinkImport) -> MotionView:
        return motion_link.import_from_link(
            db, store, settings, project_id, body, current_agent() or settings.reviewer_name
        )

    @app.post(
        "/api/influencer-motions/{motion_id}/vertical", tags=["influencer"], response_model=MotionView,
        status_code=201, operation_id="crop_influencer_motion_vertical",
        summary="Cortar em 9:16 pelo centro: cria um movimento novo, vertical; o original continua no banco",
    )  # fmt: skip
    def crop_influencer_motion_vertical(motion_id: str, center_x: float | None = Query(default=None, ge=0, le=1)) -> MotionView:
        return motion_link.vertical_copy(
            db, store, settings, motion_id, current_agent() or settings.reviewer_name, center_x=center_x
        )

    @app.get(
        "/api/projects/{project_id}/influencer-motions/references", tags=["influencer"],
        response_model=list[MotionReference], operation_id="influencer_motion_references",
        summary="Origem e receita dos vídeos do banco que vieram de um conjunto (Fenaky) ou de uma busca (Pexels)",
    )  # fmt: skip
    def influencer_motion_references(project_id: str) -> list[MotionReference]:
        return referencias.list_references(db, store, project_id)

    @app.post(
        "/api/projects/{project_id}/influencer-motions/fenaky", tags=["influencer"],
        response_model=FenakyImportResult, operation_id="import_influencer_motions_fenaky",
        summary="Importa o conjunto Fenaky (vídeos + receitas) para o banco; rodar de novo não duplica",
    )  # fmt: skip
    async def import_influencer_motions_fenaky(project_id: str) -> FenakyImportResult:
        return await run_in_threadpool(
            referencias.import_fenaky,
            db,
            store,
            settings,
            project_id,
            current_agent() or settings.reviewer_name,
        )

    @app.get(
        "/api/influencer-motions/pexels", tags=["influencer"], response_model=PexelsSearch,
        operation_id="search_influencer_motions_pexels",
        summary="Busca vídeos verticais no Pexels (chave em segredos/pexels.key); sem chave, diz onde pôr",
    )  # fmt: skip
    def search_influencer_motions_pexels(q: str = "", page: int = 1) -> PexelsSearch:
        return referencias.search_pexels(settings, q, page)

    @app.post(
        "/api/projects/{project_id}/influencer-motions/pexels", tags=["influencer"], response_model=MotionView,
        status_code=201, operation_id="import_influencer_motion_pexels",
        summary="Baixa o vídeo do Pexels e o guarda no banco como licenciado (licença Pexels)",
    )  # fmt: skip
    async def import_influencer_motion_pexels(project_id: str, body: PexelsImport) -> MotionView:
        return await run_in_threadpool(
            referencias.import_pexels, db, store, settings, project_id, body,
            current_agent() or settings.reviewer_name,
        )  # fmt: skip
