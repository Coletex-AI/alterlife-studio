"""MCP transporta pacotes pela API HTTP; não decide nem expõe ferramenta para aprovar."""

import base64
import binascii
from typing import Annotated, Any

from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field

from ..influencer.persona import MAX_PACKAGE_BYTES
from ..influencer.persona_client import export_via_http, import_via_http, local_client
from ..routine.client import ApiError
from .server import PROPOSE, READ_ONLY, _actor


def register_persona_tools(server, settings):
    @server.tool(title="Baixar pacote do personagem", annotations=READ_ONLY,
                 description="Pacote aberto persona.zip (JSON, imagens, voz se anexada); devolve ZIP em base64. Objetos do mesmo projeto são escolhidos por object_ids. O Estúdio HTTP precisa estar aberto.")
    def get_persona_package(entity_id: str, object_ids: list[str] | None = None) -> dict[str, Any]:
        try:
            data = export_via_http(local_client(f"http://127.0.0.1:{settings.port}"), entity_id, object_ids or [])
        except (ApiError, OSError, ValueError) as exc:
            raise ToolError(str(exc)) from exc
        return {"filename": "personagem.persona.zip", "package_base64": base64.b64encode(data).decode("ascii")}

    @server.tool(title="Propor importação de personagem", annotations=PROPOSE,
                 description="Importa ZIP base64 em um projeto pela mesma rota da Biblioteca; confere todos os hashes e não duplica. Só herda aprovação anterior de arquivos idênticos; demais itens ficam em rascunho. Não aprova ficha nova, não gera e não envia. Abra o cartão da Biblioteca para conferir.")
    def propose_persona_import(project_id: str, package_base64: Annotated[str, Field(max_length=4 * ((MAX_PACKAGE_BYTES + 2) // 3))],
                               agent: Annotated[str, Field(min_length=1, max_length=80)]) -> dict[str, Any]:
        try:
            data = base64.b64decode(package_base64, validate=True)
            result = import_via_http(local_client(f"http://127.0.0.1:{settings.port}"), project_id, data, _actor(agent))
        except (binascii.Error, ValueError, ApiError, OSError) as exc:
            raise ToolError(f"Importação recusada: {exc}") from exc
        return result.model_dump()
