"""Autonomia MCP: nunca concede permissões; usa autorização humana existente."""
from typing import Any, Literal

from mcp.server.mcpserver import MCPServer

from .. import autonomy
from ..domain.errors import DomainError
from ..storage.database import Database
from ..storage.media import MediaStore
from .server import PROPOSE, READ_ONLY, _fail


def register_autonomy(server: MCPServer, db: Database, store: MediaStore) -> None:
    @server.tool(annotations=READ_ONLY, description='Veja apenas as delegações do agente identificado; active é informativo, a validade é conferida atomicamente ao decidir. Não cria nem renova autorização.')
    def get_my_delegations(agent: str) -> dict[str, Any]:
        name = autonomy.clean_agent(agent)
        if not name:
            raise _fail(autonomy.DelegationDenied('Identifique o agente.'))
        return {'delegations': autonomy.delegations(db, name), 'types': autonomy.TYPES, 'never': autonomy.NEVER}

    @server.tool(annotations=PROPOSE, description='Revisa e aprova/recusa com delegação humana válida, por agente, escopo, tipo e prazo. Tipos fechados: ficha_textual (ficha dramática, não identidade), prompt_cena, montagem, publicacao_preenchimento (rascunho, nunca pronto/postado). Registra autoria, delegação e nota. Payload usa as revisões/hashes dos serviços da interface. Gasto, publicação TikTok, MP4 final, identidade, arquivamento e exclusão sempre recusados.')
    def decide_with_delegation(agent: str, delegation_id: str, project_id: str, decision_type: str, subject_id: str, note: str, payload: autonomy.RevisionPayload | autonomy.BlockDecisionIn | autonomy.DraftSave | None = None, action: Literal['approved', 'rejected', 'left_for_human'] = 'approved') -> dict[str, Any]:
        try:
            body = autonomy.AgentDecision(delegation_id=delegation_id, project_id=project_id, decision_type=decision_type, subject_id=subject_id, payload=payload.model_dump() if payload is not None else {}, action=action, note=note)
            result = autonomy.decide(db, store, body, agent)
            result.pop('before_json', None)
            result.pop('after_json', None)
            return result
        except DomainError as exc:
            raise _fail(exc) from exc

    @server.tool(annotations=READ_ONLY, description='Resumo diário em Brasília: aprovações, recusas do agente, tentativas bloqueadas e itens deixados para Coletex; inclui desfazer humano quando ocorreu.')
    def get_agent_daily_summary() -> dict[str, Any]:
        return autonomy.daily(db)
