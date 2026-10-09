"""Vez global do Flow (F2-29): uma fila ativa por vez, em ordem de chegada, entre projetos — contra a extensão SIMULADA.

Duas (ou três) obras importadas do mesmo pacote, cada uma com o seu pacote de imagens; uma extensão só. Cobre: a
segunda fila espera a vez e começa sozinha quando a primeira conclui; parada e falha da primeira passam a vez; envio
sem resultado confirmado segura a vez; a leitura de antes da espera não vale e só a feita na vez decide (projeto do
Flow trocado → pausa com o motivo, ou segue no projeto aberto com allow_copy); sair da espera; MCP e REST da vez.
"""

from __future__ import annotations

import asyncio

from fastapi.testclient import TestClient
from mcp import Client

from alterlife.api.app import create_app
from alterlife.imports.pilot import import_pilot
from alterlife.library.service import apply_pilot_suggestions
from alterlife.mcp.server import build_server
from conftest import PILOT
from test_fila_flow import BASE, FLOW_PROJECT, FakeExtension
from test_fila_pacotes import GOOD, _approved_reference, _event, _ready
from test_prompts import _aprovar_biblioteca, _entidade

ART = "Animação 3D cinematográfica."
AGENT = {"X-Alterlife-Agente": "Claude"}


class PackExtension(FakeExtension):
    """A extensão simulada na fila de pacotes: batimento (com o projeto aberto) e a próxima tarefa de pacote."""

    def next(self) -> dict:
        self.beat()
        response = self.post("pacotes/proxima")
        assert response.status_code == 200, response.text
        return response.json()


def _obra(db, store, name: str) -> str:
    project_id = import_pilot(db, store, PILOT, mode="link", name=name, allow_duplicate=True).project_id
    apply_pilot_suggestions(db, store, project_id, ["6-verde"], link_blocks=True)
    _aprovar_biblioteca(db, store, project_id)
    return project_id


def _mundo(settings, db, store, names=("Episódio 5", "Episódio 6")):
    """Uma obra por nome, cada uma com um pacote de imagens; uma extensão vinculada, no projeto do Flow escolhido."""
    client = TestClient(create_app(settings), base_url=BASE)
    packs = {}
    for name in names:
        project = _obra(db, store, name)
        six = _entidade(db, store, project, "6 verde")
        support = _approved_reference(db, store, project, six, (200, 30, 30))
        export = client.post(
            f"/api/projects/{project}/asset-exports",
            json={"art_direction": ART, "items": [{"entity_id": six.id, "support_reference_ids": [support]}]},
        )
        assert export.status_code == 201, export.text
        packs[name] = (project, export.json())
    ext = PackExtension(client)
    assert ext.pair(client.post("/api/flow-ponte/codigo").json()["code"]).status_code == 201
    ext.beat()
    return client, ext, packs


def _create(client, pack) -> dict:
    project, export = pack
    run = client.post(f"/api/projects/{project}/fila-pacote",
                      json={"export_id": export["id"], "item_codes": ["R01"], "expected": GOOD})  # fmt: skip
    assert run.status_code == 201, run.text
    return run.json()


def _get(client, run) -> dict:
    return client.get(f"/api/filas-pacote/{run['id']}").json()


def _act(client, run, action, headers=None, **extra) -> dict:
    run = _get(client, run)
    body = {"action": action, "expected_revision": run["revision"], **extra}
    if action == "start":
        body = {"confirm_spend": True, "flow_project": FLOW_PROJECT, **body}
    response = client.post(f"/api/filas-pacote/{run['id']}/acao", json=body, headers=headers or {})
    assert response.status_code == 200, response.text
    return response.json()


def _probe(ext, run_id, **seen):
    body = {"settings_seen": GOOD, "agent_on": False, "cost_credits": 0, "cost_text": "0 créditos", **seen}
    response = ext.post(f"pacotes/filas/{run_id}/leitura", body)
    assert response.status_code == 200, response.text
    return response.json()


def _running(client, ext, pack) -> dict:
    """A primeira fila: lida agora (sem enviar) e iniciada — começa na hora (ninguém ativo)."""
    run = _create(client, pack)
    answer = ext.next()
    assert answer["action"] == "probe" and answer["probe_run_id"] == run["id"], answer
    _probe(ext, run["id"])
    run = _act(client, run, "start")
    assert run["status"] == "running" and run["turn"]["outcome"]["code"] == "started"
    return run


def _turn(client) -> dict:
    return client.get("/api/flow-vez").json()


def test_segunda_fila_aguarda_a_vez_e_comeca_sozinha_quando_a_primeira_conclui(settings, db, store):
    client, ext, packs = _mundo(settings, db, store)
    a = _running(client, ext, packs["Episódio 5"])
    # No mesmo projeto, uma fila aberta por vez; em outro projeto, criar não falha.
    project_a, export_a = packs["Episódio 5"]
    again = client.post(f"/api/projects/{project_a}/fila-pacote",
                        json={"export_id": export_a["id"], "item_codes": ["R01"], "expected": GOOD})  # fmt: skip
    assert again.status_code == 422 and again.json()["detail"]["code"] == "run_active"
    b = _create(client, packs["Episódio 6"])
    # Leitura de B feita antes da espera (com a caixa conferindo): não vale para a vez.
    _probe(ext, b["id"])
    b = _act(client, b, "start", headers=AGENT)
    assert b["status"] == "queued" and b["status_label"].startswith("aguardando a vez")
    assert b["turn"]["position"] == 1 and b["turn"]["requested_by"] == "Claude"
    assert b["turn"]["requested_kind"] == "agent" and b["turn"]["flow_project"] == FLOW_PROJECT

    turn = _turn(client)
    assert turn["active"]["run_id"] == a["id"] and turn["active"]["project_name"] == "Episódio 5"
    assert [(w["run_id"], w["position"], w["project_name"], w["requested_by"], w["requested_kind"])
            for w in turn["waiting"]] == [(b["id"], 1, "Episódio 6", "Claude", "agent")]  # fmt: skip

    # A extensão só recebe a fila ativa: o item de A.
    task = ext.next()
    assert task["action"] == "send" and task["task"]["run_id"] == a["id"]
    # A conclui (o item é pulado antes do envio: nada gasto) → na volta seguinte, B recebe a vez.
    item = _get(client, a)["items"][0]
    skipped = client.post(f"/api/filas-pacote/{a['id']}/itens/{item['id']}/acao",
                          json={"action": "skip", "expected_revision": _get(client, a)["revision"]})  # fmt: skip
    assert skipped.status_code == 200, skipped.text
    assert ext.next()["action"] == "wait" and _get(client, a)["status"] == "done"
    answer = ext.next()
    assert answer["action"] == "probe" and answer["probe_run_id"] == b["id"]  # a leitura de antes não valeu
    assert _get(client, b)["status"] == "turn" and _turn(client)["active"]["run_id"] == b["id"]
    b = _probe(ext, b["id"])
    assert b["status"] == "running" and b["turn"]["outcome"]["code"] == "started"
    assert b["flow_project"] == FLOW_PROJECT and _turn(client)["waiting"] == []
    task = ext.next()
    assert task["action"] == "send" and task["task"]["run_id"] == b["id"]
    history = client.get(f"/api/projects/{packs['Episódio 6'][0]}/history").json()
    texts = " | ".join(h["summary"] for h in history if h.get("subject_id") == b["id"])
    assert "aguardando a vez (posição 1; pedida por Claude (agente))" in texts
    assert "Chegou a vez" in texts and "Confirmação de gasto dada por Claude (agente)" in texts


def test_parada_da_primeira_passa_a_vez(settings, db, store):
    client, ext, packs = _mundo(settings, db, store)
    a = _running(client, ext, packs["Episódio 5"])
    b = _act(client, _create(client, packs["Episódio 6"]), "start")
    assert b["status"] == "queued" and b["turn"]["requested_kind"] == "human"
    assert _act(client, a, "stop")["status"] == "stopped"
    answer = ext.next()
    assert answer["action"] == "probe" and answer["probe_run_id"] == b["id"]
    assert _probe(ext, b["id"])["status"] == "running"


def test_envio_sem_resultado_segura_a_vez_e_a_falha_da_primeira_passa(settings, db, store):
    client, ext, packs = _mundo(settings, db, store)
    a = _running(client, ext, packs["Episódio 5"])
    task = ext.next()["task"]
    _ready(ext, task)
    assert _event(ext, task, "sending", flow_project=FLOW_PROJECT, baseline=["antigo-1"], cost_credits=0)[
        "ok"
    ]
    b = _act(client, _create(client, packs["Episódio 6"]), "start")
    assert b["status"] == "queued"
    # Pausar A não passa a vez enquanto o envio não tem resultado confirmado: a extensão procura antes.
    assert _act(client, a, "pause")["status"] == "paused"
    turn = _turn(client)
    assert turn["active"]["run_id"] == a["id"] and turn["active"]["in_flight"] is True
    assert "sem resultado confirmado" in turn["active_note"]
    answer = ext.next()
    assert answer["action"] == "verify" and answer["task"]["run_id"] == a["id"]
    assert _get(client, b)["status"] == "queued"
    # O Flow recusa: o envio de A termina em falha (sem reenviar) → nada mais em voo → B recebe a vez.
    _event(ext, task, "failed", message="O Flow recusou o pedido.")
    assert _get(client, a)["items"][0]["attempts"][-1]["state"] == "failed"
    answer = ext.next()
    assert answer["action"] == "probe" and answer["probe_run_id"] == b["id"]
    assert _probe(ext, b["id"])["status"] == "running"


def test_na_vez_projeto_do_flow_trocado_pausa_com_o_motivo(settings, db, store):
    client, ext, packs = _mundo(settings, db, store)
    a = _running(client, ext, packs["Episódio 5"])
    b = _act(client, _create(client, packs["Episódio 6"]), "start")
    _act(client, a, "stop")
    ext.flow_project = "projeto-de-outra-conta"  # a extensão trocou de conta/projeto enquanto B esperava
    answer = ext.next()
    assert answer["action"] == "probe" and answer["probe_run_id"] == b["id"]
    b = _probe(ext, b["id"])
    assert b["status"] == "paused" and b["turn"]["outcome"]["code"] == "flow_project_changed"
    assert "projeto-de-outra-conta" in b["pause_reason"] and FLOW_PROJECT in b["pause_reason"]
    assert "Nada foi enviado" in b["pause_reason"] and b["items"][0]["attempts"] == []
    assert b["flow_project"] == FLOW_PROJECT and _turn(client)["active"] is None
    assert ext.next()["action"] in ("probe", "wait")  # nada é enviado
    assert all(i["attempts"] == [] for i in _get(client, b)["items"])


def test_na_vez_com_allow_copy_segue_no_projeto_aberto_e_sobe_as_imagens(settings, db, store):
    client, ext, packs = _mundo(settings, db, store)
    a = _running(client, ext, packs["Episódio 5"])
    b = _act(client, _create(client, packs["Episódio 6"]), "start", allow_copy=True)
    assert b["status"] == "queued" and b["turn"]["allow_copy"] is True
    _act(client, a, "stop")
    ext.flow_project = "projeto-de-outra-conta"
    assert ext.next()["probe_run_id"] == b["id"]
    b = _probe(ext, b["id"])
    assert b["status"] == "running" and b["flow_project"] == "projeto-de-outra-conta"
    assert b["turn"]["outcome"]["code"] == "followed_open_project"
    task = ext.next()["task"]
    # No projeto aberto a imagem ainda não existe: a extensão sobe de novo (primeira subida neste projeto).
    assert task["required_flow_project"] == "projeto-de-outra-conta"
    assert [r["known_media"] for r in task["references"]] == [[]]
    _ready(ext, task)


def test_sair_da_espera_e_a_ordem_de_chegada(settings, db, store):
    client, ext, packs = _mundo(settings, db, store, ("Episódio 5", "Episódio 6", "Influencer"))
    a = _running(client, ext, packs["Episódio 5"])
    b = _act(client, _create(client, packs["Episódio 6"]), "start")
    c = _act(client, _create(client, packs["Influencer"]), "start", headers=AGENT)
    assert (b["turn"]["position"], c["turn"]["position"]) == (1, 2)
    assert [w["run_id"] for w in _turn(client)["waiting"]] == [b["id"], c["id"]]
    # Pausar/iniciar de novo não vale na espera; sair da espera não envia nada.
    refused = client.post(
        f"/api/filas-pacote/{b['id']}/acao", json={"action": "pause", "expected_revision": b["revision"]}
    )
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "run_state"
    b = _act(client, b, "leave")
    assert b["status"] == "ready" and b["turn"]["waiting"] is False and b["turn"]["outcome"]["code"] == "left"
    assert _get(client, c)["turn"]["position"] == 1
    # MCP: a vez global e a posição de uma fila.
    server = build_server(settings, db=db, store=store)

    async def call():
        async with Client(server) as mcp:
            return await mcp.call_tool("get_flow_turn", {"run_id": c["id"]})

    result = asyncio.run(call())
    assert not result.is_error, result.content
    seen = result.structured_content
    assert seen["turn"]["active"]["run_id"] == a["id"]
    assert [(w["run_id"], w["position"], w["project_name"]) for w in seen["turn"]["waiting"]] == [
        (c["id"], 1, "Influencer")
    ]
    assert seen["run"]["status"] == "queued" and seen["run"]["turn"]["position"] == 1
    # A vez vai para C (B saiu); B entra no fim ao iniciar de novo.
    b = _act(client, b, "start")
    assert b["turn"]["position"] == 2
    _act(client, a, "stop")
    assert ext.next()["probe_run_id"] == c["id"]
