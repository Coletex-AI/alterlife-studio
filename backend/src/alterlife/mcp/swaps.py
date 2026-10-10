"""MCP F2-35: leitura e proposta; não confirma, envia nem aprova."""

from typing import Any

from mcp.server.mcpserver.exceptions import ToolError
from pydantic import ValidationError

from ..domain.errors import DomainError
from ..domain.swaps import SwapPropose
from ..influencer import swaps
from .server import PROPOSE, READ_ONLY, _actor, _fail


def register_swaps(server, settings, db, store):
    @server.tool(
        annotations=READ_ONLY,
        description="Lista pedidos de troca, estimativas USD/créditos Flow, tetos separados e motores. Não envia.",
    )
    def list_person_swaps(project_id: str) -> dict[str, Any]:
        try:
            return swaps.overview(db, project_id)
        except DomainError as exc:
            raise _fail(exc) from exc

    @server.tool(
        annotations=READ_ONLY,
        description="Consulta pedido e vídeo candidato. Identidade exige conferência humana.",
    )
    def get_person_swap(request_id: str) -> dict[str, Any]:
        try:
            return swaps.get(db, request_id)
        except DomainError as exc:
            raise _fail(exc) from exc

    @server.tool(
        annotations=PROPOSE,
        description="Propõe troca num post guiado (simulado, genjutsu ou flow_omni). Flow corta em até 10 s, continuidade e costura locais; preço não confirmado. UUID idempotente; até 3 influencers, até 8 imagens aprovadas. Nunca confirma gasto nem envia.",
    )
    def propose_person_swap(project_id: str, agent: str, request: dict[str, Any]) -> dict[str, Any]:
        actor = _actor(agent)
        try:
            data = SwapPropose.model_validate(request)
            return swaps.propose(db, store, settings, project_id, data, actor, "agent")
        except ValidationError as exc:
            raise ToolError("[swap_invalid] Pedido inválido: confira campos e limites.") from exc
        except DomainError as exc:
            raise _fail(exc) from exc
