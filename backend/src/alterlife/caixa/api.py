"""Rota da caixa “Para aprovar”: só leitura; cada decisão continua na tela e na rota que já existem."""

from fastapi import FastAPI

from ..config import Settings
from ..domain.caixa import PendingDecisions
from ..storage.database import Database
from ..storage.media import MediaStore
from . import service


def register_inbox_routes(app: FastAPI, settings: Settings, db: Database, store: MediaStore) -> None:
    @app.get(
        "/api/para-aprovar",
        tags=["para aprovar"],
        response_model=PendingDecisions,
        operation_id="get_inbox",
        summary="O que espera decisão (fichas de influencer e fontes, Esteira, Publicação, agenda, Trocar a pessoa, Fila do Flow, Laboratório) e as decisões de hoje; só leitura",
    )
    def get_pending() -> PendingDecisions:
        return service.pending(db, store, settings)
