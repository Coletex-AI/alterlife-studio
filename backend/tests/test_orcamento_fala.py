from __future__ import annotations

import asyncio
from copy import deepcopy

import pytest
from fastapi.testclient import TestClient
from mcp import Client
from pydantic import ValidationError

from alterlife.api.app import create_app
from alterlife.domain.authored import AuthoredScriptPropose
from alterlife.domain.dramatic_profile import ProfilePropose
from alterlife.domain.influencer import ProfileSave
from alterlife.domain.models import Decision
from alterlife.domain.speech_budget import count_words, production_lines, speech_budget
from alterlife.mcp.server import build_server
from alterlife.projects.service import project_history
from alterlife.prompts.service import record_prompt_decision
from quadro_aprovado import aprovar_quadro
from test_flow import _export
from test_prompts import piloto  # noqa: F401
from test_qualidade_pacote import _pacote_elementos

WORDS = " ".join(f"palavra{i}" for i in range(24))


def test_conta_falas_sem_locutores_tempos_ou_instrucoes():
    dialogue = 'Narrador: “Olá, João! Guarda-chuva d’água.” (0,2–2,0 s nesta cena)\nFalas em português do Brasil.\nSem fala gerada nesta cena: “fica na próxima”\nOutro: Uma fala sem aspas (2–3 s nesta cena)'
    assert sum(count_words(line) for line in production_lines(dialogue)) == 8
    assert count_words("  ... —  ") == 0


@pytest.mark.parametrize("duration,rate,maximum", [(8_000_000, 2.5, 20), (8_000_000, 3, 24), (1_999_999, 2.5, 4), (2_000_000, 2.55, 5), (0, 2.5, 0)])
def test_orcamento_piso_e_fronteira(duration, rate, maximum):
    fits = speech_budget([" ".join(["a"] * maximum)], duration, rate, 4)
    over = speech_budget([" ".join(["a"] * (maximum + 1))], duration, rate, 4)
    assert fits.max_words == maximum and fits.excess_words == 0 and fits.message is None
    assert over.excess_words == 1 and over.words == maximum + 1 and over.scene == 4


def _draft():
    return {"expected_revision": 0, "story": {"title": "Ensaio sem mídia"}, "scenes": [{"title": "Cena", "planned_duration_us": 8_000_000, "camera": "Plano médio.", "lines": [{"speaker_label": "Narrador", "text": WORDS, "start_us": 0, "end_us": 7_000_000}]}], "sources_read": []}


def test_aviso_nao_bloqueia_aprovacao_e_taxa_nao_reescreve_roteiro(settings, db):
    client = TestClient(create_app(settings), base_url="http://127.0.0.1:8817")
    project = client.post("/api/projects", json={"name": "Estimativa"}).json()
    pid = project["id"]
    proposed = client.post(f"/api/projects/{pid}/authored-script", json=_draft())
    assert proposed.status_code == 201, proposed.text
    budget = proposed.json()["speech_budgets"][0]
    assert (budget["words"], budget["max_words"], budget["excess_words"]) == (24, 20, 4)
    approved = client.post(f"/api/projects/{pid}/authored-script/decision", json={"expected_revision": 1, "decision": "approved"})
    assert approved.status_code == 200, approved.text
    revision = approved.json()["current"]
    project = client.get(f"/api/projects/{pid}").json()["project"]
    updated = client.patch(f"/api/projects/{pid}", json={"expected_revision": project["revision"], "patch": {"speech_rate": 3}})
    assert updated.status_code == 200, updated.text
    after = client.get(f"/api/projects/{pid}/authored-script").json()
    assert after["speech_budgets"][0]["excess_words"] == 0
    assert after["current"] == revision
    conflict = client.patch(f"/api/projects/{pid}", json={"expected_revision": project["revision"], "patch": {"speech_rate": 2}})
    assert conflict.status_code == 409


@pytest.mark.parametrize("where", ["root", "story", "scene", "line", "source"])
def test_proposta_mcp_recusa_desconhecido_sem_gravar(settings, db, store, where):
    client = TestClient(create_app(settings), base_url="http://127.0.0.1:8817")
    pid = client.post("/api/projects", json={"name": "Contrato"}).json()["id"]
    args = {"project_id": pid, "agent": "Teste", **_draft()}
    if where == "root":
        target = args
    elif where == "story":
        target = args["story"]
    elif where == "scene":
        target = args["scenes"][0]
    elif where == "line":
        target = args["scenes"][0]["lines"][0]
    else:
        args["sources_read"] = [{"kind": "identidade", "ref_id": "x", "revision": 1}]
        target = args["sources_read"][0]
    target["campo_inventado"] = True
    before = project_history(db, pid)
    async def go():
        async with Client(build_server(settings, db, store)) as mcp:
            return await mcp.call_tool("propose_authored_script", args)
    result = asyncio.run(go())
    assert result.is_error and "campo_inventado" in result.content[0].text
    assert project_history(db, pid) == before
    assert client.get(f"/api/projects/{pid}/authored-script").json()["current"] is None


@pytest.mark.parametrize("model,body", [
    (AuthoredScriptPropose, {**_draft(), "sources_read": [{"kind": "identidade", "ref_id": "x", "revision": 1, "label": "X", "state_label": "aprovado"}]}),
    (ProfilePropose, {"expected_revision": 0, "fields": {"role": "Narrador"}, "sources_read": [{"kind": "identidade", "ref_id": "x", "revision": 1, "label": "X", "position": 1, "state_label": "aprovado"}]}),
    (ProfileSave, {"expected_revision": 0, "fields": {"handle": "@teste", "persona": "Adulto", "adult_age": "40 anos"}, "look": {}, "sources_read": [{"kind": "identidade", "ref_id": "x", "revision": 1, "label": "X", "state_label": "aprovado"}]}),
])
def test_fontes_aceitam_metadados_conhecidos_mas_nao_desconhecidos(model, body):
    valid = model.model_validate(body)
    assert valid.sources_read[0].label == "X"
    bad = deepcopy(body)
    bad["sources_read"][0]["campo_inventado"] = 1
    with pytest.raises(ValidationError) as error:
        model.model_validate(bad)
    assert error.value.errors()[0]["loc"] == ("sources_read", 0, "campo_inventado")


def test_conferencia_api_mcp_bloqueia_estouro_e_recalcula_taxa(settings, db, store, piloto):  # noqa: F811
    client, old_export = _pacote_elementos(settings, db, store, piloto)
    prompt = client.get(f"/api/prompts/{old_export['items'][0]['prompt_id']}").json()
    words = " ".join(WORDS.split()[:15])
    changed = client.patch(f"/api/prompts/{prompt['id']}", json={"expected_revision": prompt["revision"], "patch": {"dialogue": f'Narrador: “{words}” (0–5 s nesta cena)', "negatives": "Sem legendas."}})
    assert changed.status_code == 200, changed.text
    record_prompt_decision(db, prompt['id'], changed.json()['revision'], Decision.APPROVED, "Teste")
    aprovar_quadro(client, piloto, prompt['block_id'])
    export = _export(client, piloto, media_kind="video", model="video-omni", block_ids=[prompt['block_id']])
    path = f"/api/flow-exports/{export['id']}/check"
    rest = client.get(path).json()
    async def go():
        async with Client(build_server(settings, db, store)) as mcp:
            return await mcp.call_tool("check_flow_export", {"export_id": export['id']})
    result = asyncio.run(go())
    assert not result.is_error, result.content
    mcp_check = result.structured_content
    # A ferramenta acrescenta note/result, mas conserva o contrato de conferência.
    check = mcp_check.get("check", mcp_check)
    assert check['status'] == rest['status'] == 'impedimento'
    budget = next(e for e in rest['items'][0]['entries'] if e['key'] == 'orcamento_fala')
    assert budget['status'] == 'impedimento'
    assert budget == next(e for e in check['items'][0]['entries'] if e['key'] == 'orcamento_fala')
    p = client.get(f"/api/projects/{piloto}").json()['project']
    changed_rate = client.patch(f"/api/projects/{piloto}", json={"expected_revision": p['revision'], "patch": {"speech_rate": 3}})
    assert changed_rate.status_code == 200, changed_rate.text
    after = client.get(path).json()
    assert next(e for e in after['items'][0]['entries'] if e['key']=='orcamento_fala')['status'] == 'ok'
