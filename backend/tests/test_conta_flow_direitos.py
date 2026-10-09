"""F2-33: conta independente do projeto e espera legal preservam fila, vez e tentativa."""

import pytest

from test_fila_flow import FLOW_PROJECT
from test_fila_pacotes import _event, _ready
from test_vez_global_flow import _act, _create, _get, _mundo, _probe, _running, _turn

ACCOUNT = {"indice": 0, "email_mascarado": "n***@gmail.com"}
OTHER = {"indice": 3, "email_mascarado": "c***@gmail.com"}


def _beat(ext, account=ACCOUNT, rights=False):
    response = ext.post("batimento", {"flow_open": True, "flow_project": FLOW_PROJECT,
                                       "extension_version": "1.5.3-alterlife.32",
                                       "conta_flow": account, "direitos_imagem": rights})
    assert response.status_code == 204, response.text


@pytest.mark.parametrize("allow_copy", [False, True])
def test_conta_trocada_na_vez_mesmo_projeto(settings, db, store, allow_copy):
    client, ext, packs = _mundo(settings, db, store)
    a = _create(client, packs["Episódio 5"])
    ext.next()
    _probe(ext, a["id"], conta_flow=ACCOUNT)
    a = _act(client, a, "start")
    old_task = ext.next()["task"]
    _event(ext, old_task, "checking", conta_flow=ACCOUNT)
    _ready(ext, old_task)  # a mesma imagem já está registrada na conta 0 deste projeto
    b = _create(client, packs["Episódio 6"])
    _probe(ext, b["id"], conta_flow=ACCOUNT)
    b = _act(client, b, "start", allow_copy=allow_copy)
    assert b["conta_flow"] == ACCOUNT and b["status"] == "queued"
    _act(client, a, "stop")
    assert ext.next()["probe_run_id"] == b["id"]
    b = _probe(ext, b["id"], conta_flow=OTHER)
    if not allow_copy:
        assert b["status"] == "paused"
        assert b["turn"]["outcome"]["code"] == "flow_project_changed"
        assert "conta 3" in b["pause_reason"] and "conta 0" in b["pause_reason"]
        assert b["items"][0]["attempts"] == []
    else:
        assert b["status"] == "running" and b["conta_flow"] == OTHER
        assert b["flow_project"] == FLOW_PROJECT
        assert b["turn"]["outcome"]["code"] == "followed_open_project"
        task = ext.next()["task"]
        assert task["conta_flow"] == OTHER
        assert all(r["known_media"] == [] for r in task["references"])
        _event(ext, task, "checking", conta_flow=OTHER)
        attached = _ready(ext, task, file_id_prefix="conta-3-subida")
        assert _event(ext, task, "sending", conta_flow=OTHER, flow_project=FLOW_PROJECT,
                      baseline=[], cost_credits=0, attached=attached)["ok"]
        response = ext.post(f"pacotes/tentativas/{task['attempt_id']}/resultados",
                            {"results": [], "conta_flow": OTHER})
        assert response.status_code == 200
        item = _get(client, b)["items"][0]
        assert item["conta_flow"] == OTHER and item["attempts"][0]["conta_flow"] == OTHER


def test_direitos_segura_vez_e_retoma_sem_nova_tentativa(settings, db, store):
    client, ext, packs = _mundo(settings, db, store)
    a = _create(client, packs["Episódio 5"])
    ext.next()
    _probe(ext, a["id"], conta_flow=ACCOUNT)
    a = _act(client, a, "start")
    task = ext.next()["task"]
    _event(ext, task, "checking", conta_flow=ACCOUNT)
    _ready(ext, task)
    b = _act(client, _create(client, packs["Episódio 6"]), "start")
    _beat(ext, rights=True)
    waiting = _get(client, a)
    assert waiting["human_wait"] == "espera humano: aceite de direitos de imagem na conta 0"
    assert waiting["status_label"] == waiting["pause_reason"] == waiting["human_wait"]
    assert _turn(client)["active"]["run_id"] == a["id"]
    next_action = ext.post("pacotes/proxima").json()
    assert next_action["action"] == "wait" and "aceite de direitos" in next_action["reason"]
    refused = _event(ext, task, "sending", conta_flow=ACCOUNT, flow_project=FLOW_PROJECT,
                     baseline=[], cost_credits=0)
    assert refused["abort"] and not refused["ok"]
    assert _get(client, a)["items"][0]["attempts"][0]["may_have_spent"] is False
    _beat(ext, rights=False)
    resumed = _get(client, a)
    assert resumed["human_wait"] is None and resumed["status"] == "running"
    assert _event(ext, task, "sending", conta_flow=ACCOUNT, flow_project=FLOW_PROJECT,
                  baseline=[], cost_credits=0)["ok"]
    # Repetir o relatório de envio não cria nem invalida uma tentativa já autorizada.
    assert _event(ext, task, "sending", conta_flow=ACCOUNT, flow_project=FLOW_PROJECT,
                  baseline=[], cost_credits=0)["ok"]
    assert len(_get(client, a)["items"][0]["attempts"]) == 1
    assert _get(client, b)["status"] == "queued"


def test_sumir_aviso_nao_desfaz_pausa_manual(settings, db, store):
    client, ext, packs = _mundo(settings, db, store)
    a = _running(client, ext, packs["Episódio 5"])
    _beat(ext, rights=True)
    a = _act(client, a, "pause")
    _beat(ext, rights=False)
    paused = _get(client, a)
    assert paused["status"] == "paused" and paused["human_wait"] is None
    assert paused["pause_reason"] != "espera humano: aceite de direitos de imagem na conta 0"
