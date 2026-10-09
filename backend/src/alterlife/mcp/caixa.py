"""MCP: a caixa “Para aprovar”, só leitura. O operador vê o que espera Coletex ou o revisor e não insiste."""

from typing import Any

from mcp.server.mcpserver import MCPServer

from ..caixa import service
from ..config import Settings
from ..storage.database import Database
from ..storage.media import MediaStore
from .server import DATA_NOTE, READ_ONLY, _dump


def register_inbox(server: MCPServer, settings: Settings, db: Database, store: MediaStore) -> None:
    @server.tool(
        title="Ler o que espera decisão (Para aprovar)",
        annotations=READ_ONLY,
        description="Itens parados esperando decisão: paradas da Esteira, fichas em rascunho, vagas de hoje e amanhã não "
        "agendadas, post sem URL ou sem leitura, Trocar a pessoa (confirmação e conferência), Fila do Flow pausada ou "
        "não iniciada, fichas propostas do Laboratório. Cada item diz o que é, projeto/episódio, desde quando, quem "
        "pediu e quem decide (pessoa, revisor, ou pessoa ou agente só no simulado). Nada é decidido por aqui; item de "
        "“pessoa” não se insiste nem se contorna. " + DATA_NOTE,
    )
    # Nome sem “decision”/“approv”: os testes de contrato recusam ferramenta MCP com esses termos (nenhuma decide).
    def get_inbox() -> dict[str, Any]:
        return _dump(service.pending(db, store, settings))
