"""MCP: cronologia e média observadas, exclusivamente leitura."""

from typing import Any

from mcp.server.mcpserver import MCPServer

from ..domain.errors import DomainError
from ..routine.timing import episode_timing, recent_average
from ..storage.database import Database
from ..storage.media import MediaStore
from .server import DATA_NOTE, READ_ONLY, _dump, _fail


def register_timing(server: MCPServer, db: Database, store: MediaStore) -> None:
    @server.tool(
        title="Ler tempo por etapa do episódio",
        annotations=READ_ONLY,
        description="Limites observados e parcelas comprovadas de agente, Flow, recuperação/refação, "
        "espera até decisão humana e testes; lacunas/concorrência não medidas. Não mede esforço ativo "
        "nem atribui lentidão ao modelo. Nenhuma gravação. " + DATA_NOTE,
    )
    def get_episode_timing(project_id: str) -> dict[str, Any]:
        try:
            return _dump(episode_timing(db, store, project_id))
        except DomainError as exc:
            raise _fail(exc) from exc

    @server.tool(
        title="Ler média dos últimos cinco episódios postados",
        annotations=READ_ONLY,
        description="Média do tempo decorrido observado dos últimos até cinco episódios postados, "
        "apenas intervalos válidos, com tamanho da amostra e faltas explícitos. Sem dado válido retorna "
        "não medido; não estima nem prova cadência diária. " + DATA_NOTE,
    )
    def get_episode_timing_average() -> dict[str, Any]:
        return _dump(recent_average(db, store))
