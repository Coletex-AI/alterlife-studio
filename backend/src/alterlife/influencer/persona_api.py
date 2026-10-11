"""Uma rota de importação para tela, CLI e MCP; exportação somente leitura."""

from typing import Annotated

from fastapi import Query, Request, Response
from starlette.concurrency import run_in_threadpool

from ..domain.errors import PayloadTooLarge
from ..domain.persona import PersonaImportResult
from ..request_agent import current_agent
from . import persona

IMPORT_PATH_SUFFIX = "/library/persona-imports"


def register_persona_routes(app, settings, db, store):
    @app.get("/api/library/entities/{entity_id}/persona", tags=["biblioteca"],
             operation_id="export_persona_package", summary="Baixar pacote portátil do personagem e objetos escolhidos")
    def export_persona_package(entity_id: str, object_id: Annotated[list[str] | None, Query()] = None):
        data, name = persona.export_package(db, store, entity_id, object_id)
        # Nome ASCII no cabeçalho; nome humano permanece no persona.json.
        from urllib.parse import quote  # noqa: PLC0415
        return Response(data, media_type="application/zip", headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})

    @app.post("/api/projects/{project_id}/library/persona-imports", tags=["biblioteca"],
              operation_id="import_persona_package", response_model=PersonaImportResult,
              summary="Importar pacote; herança exige assinatura local válida e instância humana, sem agente")
    async def import_persona_package(project_id: str, request: Request):
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > persona.MAX_PACKAGE_BYTES:
                raise PayloadTooLarge("O pacote passa de 100 MB. Baixe um pacote menor e clique em Importar pacote de personagem.")
            body.extend(chunk)
        agent = current_agent()
        return await run_in_threadpool(persona.import_package, db, store, settings, project_id, bytes(body),
                                       agent or settings.reviewer_name, "agent" if agent else settings.reviewer_kind)
