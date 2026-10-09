"""MCP: leitura e rascunho apenas; não há decisões de pronto/postado nem números inventados."""

from typing import Annotated, Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field, ValidationError

from ..domain.errors import DomainError
from ..domain.publicacao import DraftSave, PublicationDraft
from ..publicacao import service
from ..storage.database import Database
from ..storage.media import MediaStore
from .server import DATA_NOTE, PROPOSE, READ_ONLY, _actor, _dump, _fail


def register_publication(server: MCPServer, db: Database, store: MediaStore) -> None:
    @server.tool(
        title="Ler fila de publicação e metas manuais",
        annotations=READ_ONLY,
        description="Fila por série e episódio, próximo a postar, últimas views e meta manual de seguidores/views. Nenhum envio. "
        + DATA_NOTE,
    )
    def get_publication_queue() -> dict[str, Any]:
        return _dump(service.queue(db, store))

    @server.tool(
        title="Ler ficha de publicação",
        annotations=READ_ONLY,
        description="Arquivo (Edição pro preferida), gancho, legenda, 5 tags, horário/capa, estados e histórico de leituras. "
        + DATA_NOTE,
    )
    def get_publication(project_id: str) -> dict[str, Any]:
        try:
            return _dump(service.get_publication(db, store, project_id))
        except DomainError as exc:
            raise _fail(exc) from exc

    @server.tool(
        title="Ler sugestão automática de publicação",
        annotations=READ_ONLY,
        description="Calcula sem gravar a partir de plano de edição, título e roteiro. Sem IA paga. "
        + DATA_NOTE,
    )
    def get_publication_draft(project_id: str) -> dict[str, Any]:
        try:
            return _dump(service.suggestion(db, store, project_id))
        except DomainError as exc:
            raise _fail(exc) from exc

    @server.tool(
        title="Gravar rascunho de publicação",
        annotations=PROPOSE,
        description="Grava rascunho com sua autoria (revisão esperada 0 para criar). Use draft de get_publication_draft, editado. "
        "Não aceita status, URL nem data de postagem. Não altera fichas prontas/postadas; essas decisões são exclusivamente humanas.",
    )
    def propose_publication_draft(
        project_id: str,
        agent: Annotated[str, Field(min_length=1, max_length=80)],
        expected_revision: Annotated[int, Field(ge=0)],
        draft: dict[str, Any],
    ) -> dict[str, Any]:
        try:
            body = DraftSave(
                expected_revision=expected_revision, draft=PublicationDraft.model_validate(draft)
            )
            return _dump(service.save_draft(db, store, project_id, body, _actor(agent), "agent"))
        except ValidationError as exc:
            raise ToolError(f"[invalid_publication] {exc}") from exc
        except DomainError as exc:
            raise _fail(exc) from exc
