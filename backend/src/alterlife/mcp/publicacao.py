"""MCP: leitura, rascunho e vagas planejadas apenas; não há decisões de pronto/agendado/postado nem números inventados."""

from typing import Annotated, Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field, ValidationError

from ..domain.errors import DomainError
from ..domain.publicacao import AgendaFill, DraftSave, PublicationDraft, SlotPlan
from ..publicacao import agenda, service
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
        draft: PublicationDraft,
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

    @server.tool(
        title="Ler a agenda da semana",
        annotations=READ_ONLY,
        description="Próximos 7 dias (Brasília): vagas por dia (planejado/agendado), posts feitos, dias seguidos com post, "
        "até quando a agenda cobre e avisos (vaga vencida, ficha em rascunho, episódios que faltam). Nada é enviado. "
        + DATA_NOTE,
    )
    def get_publication_agenda() -> dict[str, Any]:
        return _dump(agenda.agenda(db, store))

    @server.tool(
        title="Propor a vaga de uma ficha",
        annotations=PROPOSE,
        description="Planeja a data e a hora (Brasília, AAAA-MM-DD e HH:MM) da ficha, com sua autoria. Revisão 0 cria; "
        "use slot.revision de get_publication para replanejar. Uma vaga por dia. Vaga AGENDADA (a pessoa agendou no "
        "TikTok Studio) é recusada: agendar, replanejar agendada, cancelar agendada e postado são só da pessoa.",
    )
    def propose_publication_slot(
        project_id: str,
        agent: Annotated[str, Field(min_length=1, max_length=80)],
        expected_revision: Annotated[int, Field(ge=0)],
        planned_date: str,
        planned_time: str,
    ) -> dict[str, Any]:
        try:
            body = SlotPlan(
                expected_revision=expected_revision, planned_date=planned_date, planned_time=planned_time
            )
            return _dump(agenda.plan_slot(db, store, project_id, body, _actor(agent), "agent"))
        except ValidationError as exc:
            raise ToolError(f"[invalid_slot] {exc}") from exc
        except DomainError as exc:
            raise _fail(exc) from exc

    @server.tool(
        title="Preencher a semana com vagas planejadas",
        annotations=PROPOSE,
        description="Fichas PRONTAS sem vaga ganham, na ordem série/episódio, os dias livres a partir de start_date "
        "(padrão hoje), 1 por dia, na hora sugerida da ficha. Cria só vagas planejadas; nada é agendado nem enviado.",
    )
    def fill_publication_agenda(
        agent: Annotated[str, Field(min_length=1, max_length=80)],
        start_date: str | None = None,
        days: Annotated[int, Field(ge=1, le=31)] = 7,
    ) -> dict[str, Any]:
        try:
            body = AgendaFill(start_date=start_date, days=days)
            return _dump(agenda.fill_week(db, store, body, _actor(agent), "agent"))
        except ValidationError as exc:
            raise ToolError(f"[invalid_slot] {exc}") from exc
        except DomainError as exc:
            raise _fail(exc) from exc

    @server.tool(
        title="Ler o preenchimento do TikTok Studio de uma vaga",
        annotations=READ_ONLY,
        description="Arquivo congelado (caminho e SHA-256), descrição (legenda + 5 tags), rótulo de IA, data e hora da "
        "vaga e capa: o que se preenche no TikTok Studio. Só ficha pronta com vaga ativa. Nada é enviado. "
        + DATA_NOTE,
    )
    def get_tiktok_studio_fill(project_id: str) -> dict[str, Any]:
        try:
            return _dump(agenda.tiktok_studio_fill(db, store, project_id))
        except DomainError as exc:
            raise _fail(exc) from exc
