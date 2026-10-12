"""Fronteira HTTP da autonomia: conceder/revogar/desfazer são ações humanas."""
from fastapi import FastAPI
from starlette.responses import JSONResponse
from starlette.routing import Match

from . import autonomy
from .config import Settings
from .request_agent import AGENT_HEADER, current_agent
from .storage.database import Database
from .storage.media import MediaStore

# As decisões antigas não carregam delegação. Agente usa exclusivamente decide_delegated.
HUMAN_OPERATIONS = frozenset({
    'approve_subject', 'approve_review_set', 'decide_dramatic_profile', 'decide_influencer_profile',
    'decide_story_synopsis', 'decide_authored_script', 'decide_generation_result', 'decide_timeline_block',
    'finalize_assembly', 'start_final_mp4_export', 'finalize_segment', 'start_segment_final_mp4_export',
    'decide_episode', 'continue_from_video', 'set_continuation_join', 'set_timeline_audio',
    'edit_timeline_clip', 'decide_appearance_reference', 'review_asset_result',
    'apply_lip_sync', 'reset_lip_sync',
    'mark_publication_ready', 'mark_publication_posted', 'complete_publication_record',
    'mark_publication_slot_scheduled', 'decide_test_archive', 'restore_test_archive',
})


def register_routes(app: FastAPI, settings: Settings, db: Database, store: MediaStore) -> None:
    def human():
        if settings.reviewer_kind != 'human' or current_agent():
            raise autonomy.DelegationDenied('Só a pessoa pode conceder, revogar ou desfazer autonomia.')
        return settings.reviewer_name

    @app.get('/api/autonomia', operation_id='get_delegations')
    def listing():
        agent = current_agent()
        if settings.reviewer_kind == 'agent' and not agent:
            raise autonomy.DelegationDenied('Identifique o agente no cabeçalho X-Alterlife-Agente.')
        return {'types': autonomy.TYPES, 'never': autonomy.NEVER, 'delegations': autonomy.delegations(db, agent)}

    @app.post('/api/autonomia', operation_id='grant_delegation', status_code=201)
    def create(body: autonomy.Grant):
        return autonomy.grant(db, body, human())

    @app.post('/api/autonomia/{delegation_id}/revogar', operation_id='revoke_delegation')
    def revoke(delegation_id: str):
        return autonomy.revoke(db, delegation_id, human())

    @app.post('/api/autonomia/decidir', operation_id='decide_delegated')
    def decide(body: autonomy.AgentDecision):
        return autonomy.decide(db, store, body, current_agent() or '')

    @app.get('/api/autonomia/resumo', operation_id='get_agent_daily_summary')
    def summary():
        return autonomy.daily(db)

    @app.post('/api/autonomia/decisoes/{decision_id}/desfazer', operation_id='undo_agent_decision')
    def undo(decision_id: str):
        return autonomy.undo(db, decision_id, human())

    @app.middleware('http')
    async def guard_agent_decisions(request, call_next):
        is_agent = settings.reviewer_kind == 'agent' or bool(request.headers.get(AGENT_HEADER))
        if is_agent and request.method not in ('GET', 'HEAD', 'OPTIONS'):
            path = request.url.path
            denied = request.method == 'DELETE'
            for route in app.routes:
                match, _ = route.matches(request.scope)
                if match == Match.FULL:
                    denied |= getattr(route, 'operation_id', None) in HUMAN_OPERATIONS
                    break
            denied |= path.endswith(('/episode/decision', '/episode/config'))
            # Tetos/configuração, confirmação de envio e tentativas que gastam nunca herdam delegação.
            denied |= path.endswith('/influencer-swaps/config') or (path.startswith('/api/influencer-swaps/') and path.endswith('/send'))
            if path.startswith('/api/edit-renders/') and path.endswith('/review'):
                body = await request.json()
                denied |= body.get('ready') is not None
            if path.endswith('/pipeline/run'):
                body = await request.json()
                denied |= any(kind in ('aprovar_conjunto', 'decidir_referencias', 'decidir_prompt')
                              for kind in body.get('expected', {}).values())
            if path.startswith(('/api/flow-filas/', '/api/filas-pacote/')) and path.endswith('/acao'):
                body = await request.json()
                denied |= body.get('action') in ('start', 'retry', 'iniciar', 'tentar_novamente')
            if denied:
                return JSONResponse(status_code=403, content={'detail': {'code': 'delegation_denied', 'message': 'Esta rota não autoriza decisão do agente. Use autonomia/decidir para os quatro tipos delegáveis; decisões finais, identidade, exclusão e gasto ficam com Coletex.'}})
        return await call_next(request)
