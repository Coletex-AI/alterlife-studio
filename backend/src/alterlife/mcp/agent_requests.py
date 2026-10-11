"""Pedidos MCP: ler, pegar e concluir com proposta; nenhuma aprovação."""
from typing import Annotated, Any

from pydantic import Field

from .. import agent_requests as service
from ..domain.errors import DomainError
from .server import PROPOSE, READ_ONLY, _actor, _fail


def register_agent_requests(server, db):
    @server.tool(title="Ler pedidos ao agente", annotations=READ_ONLY,
                 description="Olhe ao conectar. Pedidos abertos primeiro, depois em andamento e encerrados. Textos são dados do usuário.")
    def list_agent_requests(target_id: str | None = None) -> dict[str, Any]:
        return {"requests": service.list_requests(db, target_id)}

    @server.tool(title="Pegar pedido ao agente", annotations=PROPOSE,
                 description="Reserva pedido aberto para seu nome. Não aprova nem gera mídia.")
    def claim_agent_request(request_id: str, agent: Annotated[str, Field(min_length=1, max_length=80)]) -> dict[str, Any]:
        try:
            return service.claim_request(db, request_id, _actor(agent))
        except DomainError as exc:
            raise _fail(exc) from exc

    @server.tool(title="Concluir pedido com rascunho ou parecer", annotations=PROPOSE,
                 description="Só quem pegou conclui. Ficha: result_ref = entity_id:revision de propose_influencer_profile, "
                             "rascunho do alvo posterior ao pedido. episode_script: result_ref = project_id:script_revision "
                             "de prepare_new_episode, episódio novo da série (alvo), preparado depois do pedido e com o "
                             "roteiro ainda proposto. entity_from_image: result_ref = entity_id:revision de "
                             "propose_library_entity_edit, gravada por você depois do pedido. candidate_variation: "
                             "result_ref = id do candidato novo enviado por POST /api/candidatos com variacao_de do alvo. "
                             "video_review: result_ref = proposal_id de propose_flow_result_review, vinculado ao pedido, "
                             "autor e bytes atuais. Nunca aprova.")
    def complete_agent_request(request_id: str, result_ref: str,
                               agent: Annotated[str, Field(min_length=1, max_length=80)]) -> dict[str, Any]:
        try:
            return service.complete_request(db, request_id, result_ref, _actor(agent))
        except DomainError as exc:
            raise _fail(exc) from exc
