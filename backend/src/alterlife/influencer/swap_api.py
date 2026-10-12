"""Rotas F2-35. Autor vem da instância/cabeçalho; confirmação nunca aceita agente."""

from typing import Literal

from fastapi import Request
from fastapi.responses import FileResponse

from ..domain.errors import InvalidOperation
from ..domain.swaps import FlowSwapDelivery, FlowSwapEvent, SwapConfig, SwapConfirm, SwapPropose, SwapReview
from ..production import bridge
from ..production.asset_queue import read_browser_download
from ..request_agent import current_agent
from . import flow_omni, swaps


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

    @app.get("/api/projects/{project_id}/influencer-swaps/quote", tags=["influencer"])
    def quote_swap(
        project_id: str,
        motion_id: str,
        engine: Literal["simulado", "genjutsu", "flow_omni"],
        duration: int = 5,
        resolution: Literal["480p", "720p"] = "480p",
    ):
        """Preço calculado pelo backend antes de propor (só lê); é o número que a pessoa confirma no envio. Flow Omni:
        também as emendas escolhidas (rosto de frente no vídeo-fonte), as mesmas que o pedido vai usar."""
        return swaps.quote(db, store, settings, project_id, motion_id, engine, duration, resolution)

    @app.get("/api/influencer-swaps/{request_id}", tags=["influencer"])
    def get_swap(request_id: str):
        return swaps.get(db, request_id)

    @app.post("/api/influencer-swaps/{request_id}/send", tags=["influencer"])
    def send_swap(request_id: str, body: SwapConfirm):
        actor, kind = identity()
        ceiling = body.request_ceiling
        return swaps.send(db, store, settings, request_id, actor, kind, amount=body.amount, request_ceiling=ceiling)

    @app.post("/api/influencer-swaps/{request_id}/retry", tags=["influencer"])
    def retry_swap(request_id: str, body: SwapConfirm):
        """Pedido do Flow que falhou antes do envio: volta à fila com o mesmo pacote, com um clique da pessoa."""
        retried = swaps.retry(db, store, request_id, *identity(), amount=body.amount)
        # Parado entre trechos: prepara já a continuidade do próximo (Coletex, 12/10: "Tentar de novo" e nada no Flow).
        return flow_omni.advance(db, store, settings, request_id) if retried["engine"] == "flow_omni" else retried

    @app.post("/api/influencer-swaps/{request_id}/review", tags=["influencer"])
    def review_swap(request_id: str, body: SwapReview):
        return swaps.review(db, request_id, body.decision, body.note, *identity())

    @app.get("/api/influencer-swaps/{request_id}/files/{which}", tags=["influencer"])
    def swap_file(request_id: str, which: str):
        path = swaps.result_file(db, store, request_id, which)
        return FileResponse(path, headers={"Cache-Control": "no-store"})

    def linked(request):
        return bridge.authenticate(db, authorization=request.headers.get("authorization"), origin=request.headers.get("origin"))

    @app.post("/api/ponte/trocas/proxima", tags=["ponte da extensão"])
    def next_flow_swap(request: Request):
        link = linked(request)
        flow_omni.advance_waiting(db, store, settings)  # trecho esperando com o anterior pronto não fica parado
        return flow_omni.next_action(db, store, link)

    @app.post("/api/ponte/trocas/segmentos/{segment_id}/files/{index}", tags=["ponte da extensão"])
    def flow_swap_reference(segment_id: str, index: int, request: Request):
        path, mime = flow_omni.reference_file(db, store, linked(request), segment_id, index)
        return FileResponse(path, media_type=mime, headers={"Cache-Control": "no-store"})

    @app.post("/api/ponte/trocas/segmentos/{segment_id}/eventos", tags=["ponte da extensão"])
    def flow_swap_event(segment_id: str, body: FlowSwapEvent, request: Request):
        return flow_omni.record_event(db, store, settings, linked(request), segment_id, body)

    @app.post("/api/ponte/trocas/segmentos/{segment_id}/arquivo-baixado", tags=["ponte da extensão"])
    def flow_swap_download(segment_id: str, body: FlowSwapDelivery, request: Request):
        link = linked(request)
        with db.read() as conn:
            flow_omni.linked_segment(conn, link, segment_id)
        return flow_omni.deliver(db, store, settings, link, segment_id, body, read_browser_download(body.path))
