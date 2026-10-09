"""Rotas F2-35. Autor vem da instância/cabeçalho; confirmação nunca aceita agente."""

from fastapi.responses import FileResponse

from ..domain.errors import InvalidOperation
from ..domain.swaps import SwapConfig, SwapConfirm, SwapPropose, SwapReview
from ..request_agent import current_agent
from . import swaps


def register_swap_routes(app, settings, db, store):
    def identity():
        agent = current_agent()
        return (agent or settings.reviewer_name, "agent" if agent else settings.reviewer_kind)

    def human():
        actor, kind = identity()
        if kind != "human":
            raise InvalidOperation("Esta ação exige pessoa humana.", code="swap_human_only")
        return actor

    @app.get("/api/projects/{project_id}/influencer-swaps", tags=["influencer"])
    def list_swaps(project_id: str):
        return swaps.overview(db, project_id)

    @app.put("/api/projects/{project_id}/influencer-swaps/config", tags=["influencer"])
    def configure_swaps(project_id: str, body: SwapConfig):
        swaps.configure(db, project_id, body, human())
        return swaps.overview(db, project_id)

    @app.post("/api/projects/{project_id}/influencer-swaps", tags=["influencer"])
    def propose_swap(project_id: str, body: SwapPropose):
        return swaps.propose(db, store, settings, project_id, body, *identity())

    @app.get("/api/influencer-swaps/{request_id}", tags=["influencer"])
    def get_swap(request_id: str):
        return swaps.get(db, request_id)

    @app.post("/api/influencer-swaps/{request_id}/send", tags=["influencer"])
    def send_swap(request_id: str, body: SwapConfirm):
        return swaps.send(db, store, settings, request_id, *identity(), amount=body.amount)

    @app.post("/api/influencer-swaps/{request_id}/review", tags=["influencer"])
    def review_swap(request_id: str, body: SwapReview):
        return swaps.review(db, request_id, body.decision, body.note, *identity())

    @app.get("/api/influencer-swaps/{request_id}/files/{which}", tags=["influencer"])
    def swap_file(request_id: str, which: str):
        path = swaps.result_file(db, store, request_id, which)
        return FileResponse(path, headers={"Cache-Control": "no-store"})
