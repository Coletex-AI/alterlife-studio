"""P36/P45: limites, validade e desfazer em banco sintético isolado."""
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from alterlife import autonomy as a
from alterlife.api.app import create_app
from alterlife.domain.dramatic_profile import ProfilePropose
from alterlife.domain.errors import InvalidOperation, RevisionConflict
from alterlife.domain.library import EntityCreate
from alterlife.domain.models import ProjectCreate
from alterlife.domain.publicacao import DraftSave
from alterlife.library import dramatic_profiles
from alterlife.library.service import create_entity
from alterlife.projects.service import create_project
from alterlife.publicacao import service as publication

DRAFT = {'series': 'Ensaio autonomia', 'episode': 1, 'hook': 'Gancho anterior', 'caption': 'Legenda anterior', 'cover': 'Capa anterior', 'tags': ['#a', '#b', '#c', '#d', '#e']}


@pytest.fixture
def scope(db, store):
    project = create_project(db, ProjectCreate(name='Projeto sintético P36/P45'))
    publication.save_draft(db, store, project.id, DraftSave(expected_revision=0, draft=DRAFT), 'Coletex', 'human')
    return project.id


def grant(db, project, **over):
    data = {'project_id': project, 'scope_kind': 'project', 'agent': 'ClaudeOMP', 'decision_types': list(a.TYPES), 'expires_at': datetime.now(UTC) + timedelta(hours=1)}
    data.update(over)
    return a.grant(db, a.Grant(**data), 'Coletex')


def request(project, delegation, **over):
    data = {'project_id': project, 'delegation_id': delegation['id'], 'decision_type': 'publicacao_preenchimento', 'subject_id': project, 'payload': {'expected_revision': 1, 'draft': {**DRAFT, 'caption': 'Legenda revisada'}}, 'note': 'Conferi o texto; sem postar.'}
    data.update(over)
    return a.AgentDecision(**data)


@pytest.mark.parametrize('kind', a.NEVER)
def test_cada_tipo_proibido_recusado_com_delegacao_completa(db, store, scope, kind):
    delegated = grant(db, scope)
    before = publication.get_publication(db, store, scope)
    with pytest.raises(a.DelegationDenied):
        a.decide(db, store, request(scope, delegated, decision_type=kind), 'ClaudeOMP')
    assert publication.get_publication(db, store, scope) == before
    entry = a.daily(db)['items'][0]
    assert entry['outcome'] == 'refused' and entry['decision_type'] == kind


@pytest.mark.parametrize('invalid', ['revoked', 'expired', 'wrong_agent', 'no_delegation', 'wrong_type'])
def test_autorizacao_invalida_nao_muda_rascunho(db, store, scope, invalid):
    delegated = grant(db, scope, decision_types=['prompt_cena'] if invalid == 'wrong_type' else list(a.TYPES))
    if invalid == 'revoked':
        a.revoke(db, delegated['id'], 'Coletex')
    if invalid == 'expired':
        with db.transaction() as conn:
            conn.execute('UPDATE agent_delegations SET expires_at = ? WHERE id = ?', ('2000-01-01T00:00:00.000Z', delegated['id']))
    if invalid == 'no_delegation':
        delegated = {'id': 'inexistente'}
    before = publication.get_publication(db, store, scope)
    with pytest.raises(a.DelegationDenied):
        a.decide(db, store, request(scope, delegated), 'GeminiOMP' if invalid == 'wrong_agent' else 'ClaudeOMP')
    assert publication.get_publication(db, store, scope) == before


def test_escopo_episodio_nao_acompanha_troca_do_episodio(db, store, scope):
    delegated = grant(db, scope, scope_kind='episode')
    publication.save_draft(db, store, scope, DraftSave(expected_revision=1, draft={**DRAFT, 'episode': 2}), 'Coletex', 'human')
    with pytest.raises(a.DelegationDenied):
        a.decide(db, store, request(scope, delegated), 'ClaudeOMP')


def test_alvo_de_outro_projeto_recusado(db, store, scope):
    other = create_project(db, ProjectCreate(name='Outro projeto'))
    with pytest.raises(a.DelegationDenied):
        a.decide(db, store, request(scope, grant(db, scope), subject_id=other.id), 'ClaudeOMP')


def test_aprovar_preenchimento_e_desfazer_restaura_ficha_inteira(db, store, scope):
    before = publication.get_publication(db, store, scope)
    delegated = grant(db, scope)
    entry = a.decide(db, store, request(scope, delegated), 'ClaudeOMP')
    after = publication.get_publication(db, store, scope)
    assert after.draft.caption == 'Legenda revisada' and after.status == 'rascunho'
    assert after.actor == 'ClaudeOMP' and after.actor_kind == 'agent'
    assert entry['approved_by_kind'] == 'agent' and entry['delegation_id'] == delegated['id']
    a.revoke(db, delegated['id'], 'Coletex')
    a.undo(db, entry['id'], 'Coletex')
    assert publication.get_publication(db, store, scope) == before
    assert a.daily(db)['items'][0]['undone_by'] == 'Coletex'


def test_desfazer_nao_sobrescreve_edicao_humana_posterior(db, store, scope):
    entry = a.decide(db, store, request(scope, grant(db, scope)), 'ClaudeOMP')
    publication.save_draft(db, store, scope, DraftSave(expected_revision=2, draft={**DRAFT, 'caption': 'Mudança humana'}), 'Coletex', 'human')
    with pytest.raises(RevisionConflict):
        a.undo(db, entry['id'], 'Coletex')
    assert publication.get_publication(db, store, scope).draft.caption == 'Mudança humana'


@pytest.mark.parametrize('decision', ['approved', 'rejected'])
def test_ficha_textual_usa_servico_de_fontes_e_desfazer_restaura_proposta(db, store, scope, decision):
    entity = create_entity(db, store, scope, EntityCreate(kind='character', name='Personagem do ensaio'), 'Coletex')
    sources = dramatic_profiles.profile_view(db, entity.id).current_sources
    dramatic_profiles.propose_profile(db, entity.id, ProfilePropose(expected_revision=0, fields={'role': 'Rival'}, sources_read=[s.model_dump() for s in sources]), 'ClaudeOMP', 'agent')
    before = dramatic_profiles.profile_view(db, entity.id)
    body = request(scope, grant(db, scope), decision_type='ficha_textual', subject_id=entity.id, action=decision, payload={'expected_revision': 1})
    entry = a.decide(db, store, body, 'ClaudeOMP')
    assert dramatic_profiles.profile_view(db, entity.id).current.status == decision
    a.undo(db, entry['id'], 'Coletex')
    assert dramatic_profiles.profile_view(db, entity.id) == before


def test_payload_invalido_recusado_e_auditado_sem_escrita_parcial(db, store, scope):
    before = publication.get_publication(db, store, scope)
    with pytest.raises(InvalidOperation):
        a.decide(db, store, request(scope, grant(db, scope), payload={'expected_revision': 1, 'draft': {**DRAFT, 'posted': True}}), 'ClaudeOMP')
    assert publication.get_publication(db, store, scope) == before
    assert a.daily(db)['counts']['refused'] == 1


def test_deixar_proibido_para_coletex_nao_aprova(db, store, scope):
    body = request(scope, {'id': 'nenhuma'}, action='left_for_human', decision_type='mp4_final', payload={})
    entry = a.decide(db, store, body, 'ClaudeOMP')
    assert entry['outcome'] == 'left_for_human' and entry['approved_by_kind'] is None


@pytest.mark.parametrize('path,method', [
    ('/api/approvals', 'post'),
    ('/api/projects/target/assembly/final', 'post'),
    ('/api/projects/target/assembly/final-mp4', 'post'),
    ('/api/library/entities/target', 'delete'),
    ('/api/projects/target/library/test-archive', 'delete'),
    ('/api/influencer-swaps/target/send', 'post'),
    ('/api/projects/target/influencer-swaps/config', 'put'),
])
def test_rotas_antigas_nao_contornam_delegacao(settings, db, store, scope, path, method):
    grant(db, scope)
    with TestClient(create_app(settings), base_url='http://127.0.0.1:8896') as client:
        response = client.request(method.upper(), path, headers={'X-Alterlife-Agente': 'ClaudeOMP'}, json={})
    assert response.status_code == 403
    assert response.json()['detail']['code'] == 'delegation_denied'


def test_so_humano_concede_revoga_e_desfaz(settings, db, store, scope):
    delegated = grant(db, scope)
    with TestClient(create_app(settings), base_url='http://127.0.0.1:8896') as client:
        for path in ['/api/autonomia', f'/api/autonomia/{delegated["id"]}/revogar', '/api/autonomia/decisoes/any/desfazer']:
            response = client.post(path, headers={'X-Alterlife-Agente': 'ClaudeOMP'}, json={'project_id': scope, 'scope_kind': 'project', 'agent': 'ClaudeOMP', 'decision_types': ['prompt_cena'], 'expires_at': (datetime.now(UTC) + timedelta(hours=1)).isoformat()})
            assert response.status_code == 403


def test_prompt_aprovado_pelo_servico_e_desfazer_restaura_estado_de_revisao(db, store):
    from alterlife.prompts import service as prompts
    from obra_autoral_apoio import cena, decidir, elenco, projeto_vazio, propor
    e = elenco(db, store, projeto_vazio(db))
    propor(db, e, [cena(e, 'Cena sintética', 4)])
    decidir(db, e.project_id)
    prompt = prompts.prompts_board(db, e.project_id).entries[0].prompt
    before = prompts.get_prompt(db, prompt.id)
    delegated = grant(db, e.project_id)
    body = request(e.project_id, delegated, decision_type='prompt_cena', subject_id=prompt.id, payload={'expected_revision': prompt.revision})
    entry = a.decide(db, store, body, 'ClaudeOMP')
    after = prompts.get_prompt(db, prompt.id)
    assert after.review.state == 'approved' and after.review.last_decision.actor_kind == 'agent'
    with db.read() as conn:
        row = conn.execute('SELECT approved_by_kind, delegation_id FROM approvals WHERE id = ?', (after.review.last_decision.id,)).fetchone()
        assert tuple(row) == ('agent', delegated['id'])
    a.undo(db, entry['id'], 'Coletex')
    assert prompts.get_prompt(db, prompt.id).review == before.review


def test_montagem_desfazer_reativa_decisao_anterior(settings, db, store, tmp_path):
    from midia_sintetica import FFMPEG
    from montagem_autoral_apoio import blocos, clip_de, clipe, decidir_bloco, importar, linha, obra
    from obra_autoral_apoio import cena
    if not FFMPEG:
        pytest.skip('FFmpeg ausente')
    e = obra(db, store, lambda cast: [cena(cast, 'Cena sintética', 4)])
    block = blocos(db, e.project_id)['c01']['id']
    with TestClient(create_app(settings), base_url='http://127.0.0.1:8896') as client:
        importar(client, e.project_id, block, clipe(tmp_path, 'sintetico', 3, []))
        before = decidir_bloco(client, e.project_id, block, 'fill_black')
        body = request(e.project_id, grant(db, e.project_id), decision_type='montagem', subject_id=block, payload={'kind': 'fill_freeze', 'expected_timeline_sha256': before['timeline_sha256']})
        entry = a.decide(db, store, body, 'ClaudeOMP')
        assert clip_de(linha(client, e.project_id), block)['fill_mode'] == 'freeze'
        a.undo(db, entry['id'], 'Coletex')
        restored = linha(client, e.project_id)
        assert clip_de(restored, block)['fill_mode'] == 'black'
        assert restored['timeline_sha256'] == before['timeline_sha256']


def test_mcp_decide_preenchimento_e_recusa_apos_revogacao(settings, db, store, scope):
    import asyncio

    from mcp import Client

    from alterlife.mcp.server import build_server
    delegated = grant(db, scope)
    async def scenario():
        async with Client(build_server(settings, db=db, store=store)) as client:
            mine = await client.call_tool('get_my_delegations', {'agent': 'GeminiOMP'})
            assert mine.structured_content['delegations'] == []
            args = request(scope, delegated).model_dump()
            approved = await client.call_tool('decide_with_delegation', {'agent': 'ClaudeOMP', **args})
            assert not approved.is_error, approved.content
            assert approved.structured_content['approved_by_kind'] == 'agent'
            a.revoke(db, delegated['id'], 'Coletex')
            refused = await client.call_tool('decide_with_delegation', {'agent': 'ClaudeOMP', **args})
            assert refused.is_error
            summary = await client.call_tool('get_agent_daily_summary')
            assert summary.structured_content['counts'] == {'approved': 1, 'rejected': 0, 'refused': 1, 'left_for_human': 0}
    asyncio.run(scenario())


def test_agente_nao_troca_episodio_ao_preencher_delegacao_de_episodio(db, store, scope):
    delegated = grant(db, scope, scope_kind='episode')
    before = publication.get_publication(db, store, scope)
    body = request(scope, delegated, payload={'expected_revision': 1, 'draft': {**DRAFT, 'episode': 2}})
    with pytest.raises(a.DelegationDenied):
        a.decide(db, store, body, 'ClaudeOMP')
    assert publication.get_publication(db, store, scope) == before


@pytest.mark.parametrize('path,body', [
    ('/api/flow-filas/target/acao', {'action': 'start', 'expected_revision': 1, 'confirm_spend': True}),
    ('/api/filas-pacote/target/acao', {'action': 'start', 'expected_revision': 1, 'confirm_spend': True}),
    ('/api/flow-filas/target/itens/item/acao', {'action': 'retry', 'expected_revision': 1}),
    ('/api/filas-pacote/target/itens/item/acao', {'action': 'retry', 'expected_revision': 1}),
    ('/api/projects/target/episode/config', {'expected_revision': 0, 'ceiling': 100, 'flow_project': 'ensaio'}),
    ('/api/projects/target/publicacao/postado', {'expected_revision': 1}),
    ('/api/projects/target/publicacao/pronto', {'expected_revision': 1}),
    ('/api/library/test-archive/target/decision', {'expected_revision': 1, 'decision': 'approved'}),
    ('/api/asset-results/target/review', {'expected_revision': 1, 'decision': 'approved'}),
    ('/api/flow-results/target/decision', {'expected_revision': 1, 'decision': 'approved'}),
    ('/api/edit-renders/target/review', {'ready': True}),
    ('/api/edit-renders/target/review', {'ready': False}),
    ('/api/projects/target/pipeline/run', {'expected': {'block': 'aprovar_conjunto'}}),
    ('/api/projects/target/pipeline/run', {'expected': {'block': 'decidir_referencias'}}),
    ('/api/projects/target/pipeline/run', {'expected': {'block': 'decidir_prompt'}}),
])
def test_gasto_publicacao_e_arquivo_nao_recebem_autoridade_da_delegacao(settings, db, scope, path, body):
    grant(db, scope)
    with TestClient(create_app(settings), base_url='http://127.0.0.1:8896') as client:
        response = client.post(path, json=body, headers={'X-Alterlife-Agente': 'ClaudeOMP'})
    assert response.status_code == 403
