"""Fila do Flow a partir dos pacotes de imagens — MODO DIRETO (caixa da grade), contra a extensão SIMULADA.

A “extensão” é um cliente HTTP com a origem chrome-extension:// e o token do vínculo; nada aqui fala com o Google.
Cobre: leitura prévia da caixa (configurações e custo) antes de iniciar; iniciar só com a leitura conferindo e a
confirmação de gasto; Agente ligado ou configurações diferentes pausam sem enviar; “vou enviar” exige a linha de base
da grade; só os blocos novos contam e só os que trazem no histórico o texto COMPLETO e os anexos na ordem; o arquivo
precisa ser o exibido no editor (mesmo id), com tipo e dimensões conferidos; SHA-256, editor, arquivo e tempos ficam
registrados; recusa/falha pausa sem reenviar; tempo esgotado fica incerto; item desatualizado é bloqueado.
"""

from __future__ import annotations

import hashlib
import json

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.asset_queue import AssetResultSeen, FlowSettings
from alterlife.domain.library import EntityPatch, ReferenceAttach
from alterlife.domain.models import Decision, SubjectType
from alterlife.library.service import (
    attach_reference,
    record_library_decision,
    update_entity,
    upload_reference_image,
)
from alterlife.production.asset_queue import _check_result, settings_differences
from test_biblioteca import png
from test_fila_flow import BASE, FLOW_PROJECT, FakeExtension
from test_prompts import _entidade, piloto  # noqa: F401 - fixture

ART = "Animação 3D cinematográfica."
GOOD = {"mode": "Imagem", "aspect": "9:16", "count": 1, "model": "Nano Banana Pro"}


def _approved_reference(db, store, project, entity, color) -> str:
    asset = upload_reference_image(db, store, project, png(72, 128, color)).asset
    ref = attach_reference(
        db, store, entity.id, ReferenceAttach(asset_id=asset.id, caption=f"{entity.name} frente")
    )
    record_library_decision(
        db, store, SubjectType.LIBRARY_REFERENCE, ref.id, ref.revision, Decision.APPROVED, "Coletex"
    )
    return ref.id


def _setup(settings, db, store, project):
    client = TestClient(create_app(settings), base_url=BASE)
    six = _entidade(db, store, project, "6 verde")
    support = _approved_reference(db, store, project, six, (200, 30, 30))
    export = client.post(
        f"/api/projects/{project}/asset-exports",
        json={"art_direction": ART, "items": [{"entity_id": six.id, "support_reference_ids": [support]}]},
    )
    assert export.status_code == 201, export.text
    code = client.post("/api/flow-ponte/codigo").json()["code"]
    ext = FakeExtension(client)
    assert ext.pair(code).status_code == 201
    ext.beat()
    return client, ext, export.json(), six


def _create(client, project, export):
    body = {"export_id": export["id"], "item_codes": ["R01"], "expected": GOOD}
    run = client.post(f"/api/projects/{project}/fila-pacote", json=body)
    assert run.status_code == 201, run.text
    return run.json()


def _probe(ext, run, **seen):
    answer = ext.post("pacotes/proxima").json()
    assert answer["action"] == "probe" and answer["probe_run_id"] == run["id"]
    body = {"settings_seen": GOOD, "agent_on": False, "cost_credits": 0, "cost_text": "0 créditos", **seen}
    return ext.post(f"pacotes/filas/{run['id']}/leitura", body).json()


def _start(client, run):
    return client.post(
        f"/api/filas-pacote/{run['id']}/acao",
        json={
            "action": "start",
            "expected_revision": run["revision"],
            "confirm_spend": True,
            "flow_project": FLOW_PROJECT,
        },
    )


def _final(task):
    """Leitura final dos anexos da caixa, como a extensão manda no “vou enviar” (R1): a caixa como foi preparada."""
    return [{"index": r["index"], "sha256": r["sha256"], "file_id": f"ref-{r['index']}", "position": r["index"],
             "slot": r.get("slot")} for r in task["references"]]  # fmt: skip


def _event(ext, task, state, **extra):
    if state == "sending" and "attached" not in extra:
        extra["attached"] = _final(task)
    return ext.post(f"pacotes/tentativas/{task['attempt_id']}/eventos", {"state": state, **extra}).json()


def _ready(ext, task, cost=0, *, file_id_prefix="ref"):
    assert _event(ext, task, "checking")["ok"]
    assert _event(ext, task, "attaching", settings_seen=GOOD, agent_on=False, cost_credits=cost)["ok"]
    attached = []
    for ref in task["references"]:
        data = ext.client.post(ref["url"], headers=ext.headers()).content
        assert hashlib.sha256(data).hexdigest() == ref["sha256"]
        attached.append(
            {
                "index": ref["index"],
                "sha256": ref["sha256"],
                "name": ref["upload_name"],
                "file_id": f"{file_id_prefix}-{ref['index']}",
                "position": ref["index"],
                "slot": ref.get("slot"),
            }
        )
        # Cada anexo é registrado ao entrar na caixa (primeira subida desta imagem neste projeto do Flow).
        seen = ext.post(f"pacotes/tentativas/{task['attempt_id']}/midia-flow", {
            "index": ref["index"], "sha256": ref["sha256"], "file_id": f"{file_id_prefix}-{ref['index']}",
            "title": ref["upload_name"], "how": "enviada"})  # fmt: skip
        assert seen.status_code == 200, seen.text
    assert _event(ext, task, "ready_to_send", attached=attached)["ok"]
    return attached


def _running_task(client, ext, project, export):
    run = _create(client, project, export)
    run = _probe(ext, run)
    assert _start(client, run).status_code == 200
    task = ext.post("pacotes/proxima").json()["task"]
    _ready(ext, task)
    sending = {"flow_project": FLOW_PROJECT, "baseline": ["antigo-1"], "cost_credits": 0}
    assert _event(ext, task, "sending", **sending)["ok"]
    return task


def test_leitura_previa_e_inicio_so_com_a_caixa_conferindo(settings, db, store, piloto):  # noqa: F811
    client, ext, export, _ = _setup(settings, db, store, piloto)
    run = _create(client, piloto, export)
    # Sem a leitura de agora, iniciar não começa: a fila aguarda a vez, e só a leitura feita na vez decide (F2-29).
    queued = _start(client, run).json()
    assert queued["status"] == "queued" and queued["turn"]["position"] == 1
    run = client.post(f"/api/filas-pacote/{run['id']}/acao",
                      json={"action": "leave", "expected_revision": queued["revision"]}).json()  # fmt: skip
    assert run["status"] == "ready" and run["turn"]["outcome"]["code"] == "left"
    # A extensão lê a caixa (sem enviar): modelo diferente e Agente ligado aparecem antes de iniciar.
    run = _probe(ext, run, settings_seen={**GOOD, "model": "Nano Banana 2"}, cost_text="0 créditos")
    assert (
        run["flow_seen"]["settings"]["model"] == "Nano Banana 2"
        and run["flow_seen"]["cost_text"] == "0 créditos"
    )
    refused = _start(client, run).json()["detail"]
    assert refused["code"] == "flow_settings_differ" and "modelo Nano Banana 2" in refused["message"]
    assert ext.post("pacotes/proxima").json()["action"] == "wait"  # não lê de novo a cada volta
    assert settings_differences(FlowSettings(**GOOD), GOOD, agent_on=True)[0].startswith(
        "o Agente está ligado"
    )


def test_fila_de_pacote_no_modo_direto_do_inicio_ao_fim(settings, db, store, piloto):  # noqa: F811
    client, ext, export, _ = _setup(settings, db, store, piloto)
    run = _create(client, piloto, export)
    # Imagem é grátis em todos os modelos: custo indicado diferente de 0 não deixa iniciar.
    run = _probe(ext, run, cost_credits=2, cost_text="2 créditos")
    refused = _start(client, run).json()["detail"]
    assert refused["code"] == "flow_settings_differ" and "imagem é grátis" in refused["message"]
    with db.transaction() as conn:  # a próxima leitura (o Flow corrigido) chega já
        conn.execute(
            "UPDATE asset_runs SET flow_seen_at = '2000-01-01T00:00:00.000Z' WHERE id = ?", (run["id"],)
        )
    run = _probe(ext, run, cost_credits=0, cost_text="0 créditos")
    run = _start(client, run).json()
    assert run["status"] == "running"
    task = ext.post("pacotes/proxima").json()
    assert task["action"] == "send"
    task = task["task"]
    assert task["mode"] == "direto" and task["text"] == export["items"][0]["text"]
    ref = task["references"][0]
    assert ref["upload_name"].startswith("alterlife-") and ref["sha256"][:10] in ref["upload_name"]

    # Agente ligado: nada é enviado e a fila pausa.
    assert _event(ext, task, "checking")["ok"]
    agent = _event(ext, task, "attaching", settings_seen=GOOD, agent_on=True)
    assert agent["abort"] and "Agente está ligado" in agent["message"]
    run = client.get(f"/api/projects/{piloto}/fila-pacote").json()
    assert run["status"] == "paused"

    run = _start(client, run).json()
    task = ext.post("pacotes/proxima").json()["task"]
    _ready(ext, task, cost=0)
    # sem linha de base: não envia
    assert _event(ext, task, "sending", flow_project=FLOW_PROJECT, cost_credits=0)["abort"]
    sending = {"flow_project": FLOW_PROJECT, "baseline": ["antigo-1", "antigo-2"], "cost_credits": 0}
    assert _event(ext, task, "sending", **sending)["ok"]
    assert ext.post("pacotes/proxima").json()["action"] == "verify"  # reiniciou: só procura
    assert _event(ext, task, "sent", message="caixa esvaziou")["ok"]

    url = f"pacotes/tentativas/{task['attempt_id']}/resultados"
    text = export["items"][0]["text"]
    good = {"key": "novo-1", "edit_id": "ed-1", "file_id": "f-1", "history_text": " ".join(text.split()),
            "history_ref_ids": ["ref-0"], "history_ref_count": 1}  # fmt: skip
    prefix = {**good, "key": "novo-2", "edit_id": "ed-2", "file_id": "f-2", "history_text": text[:200]}
    assert ext.post(url, {"results": [good], "done": False}).json()["decision"] == "wait"
    decision = ext.post(url, {"results": [good, prefix], "done": True}).json()
    assert decision["decision"] == "download" and decision["keys"] == ["novo-1"]
    assert "não é o texto completo" in decision["message"]

    files = f"/api/ponte/pacotes/tentativas/{task['attempt_id']}/arquivos"
    full = png(768, 1376, (40, 90, 160))
    other = client.post(
        files, content=full, headers=ext.headers(**{"x-opcao": "novo-1", "x-arquivo-id": "f-9"})
    )
    assert other.status_code == 422 and other.json()["detail"]["code"] == "file_id_mismatch"
    got = client.post(
        files, content=full, headers=ext.headers(**{"x-opcao": "novo-1", "x-arquivo-id": "f-1"})
    )
    assert got.status_code == 201, got.text
    delivered = got.json()
    assert delivered["sha256"] == hashlib.sha256(full).hexdigest() and (
        delivered["width"],
        delivered["height"],
    ) == (768, 1376)
    assert delivered["file_name"] == f"AL-{export['code']}-R01_tentativa1.png"
    assert ext.post(f"pacotes/tentativas/{task['attempt_id']}/concluir").json()["state"] == "done"

    run = client.get(f"/api/projects/{piloto}/fila-pacote").json()
    attempt = run["items"][0]["attempts"][-1]
    result = attempt["results"][0]
    assert (result["edit_id"], result["file_id"], result["history_check"]) == ("ed-1", "f-1", "confere")
    assert result["sha256"] == delivered["sha256"] and result["mime"] == "image/png"
    assert all(
        attempt["timings"][k] for k in ("clique", "aceitacao", "primeiro_resultado", "fim", "download")
    )
    review = [
        r for r in client.get(f"/api/projects/{piloto}/asset-results").json() if r["item_code"] == "R01"
    ]
    assert [r["stages"]["review"]["status"] for r in review] == ["pendente"]  # nada aprovado sozinho


def test_custo_diferente_do_mostrado_ao_iniciar_pausa_sem_enviar(settings, db, store, piloto):  # noqa: F811
    client, ext, export, _ = _setup(settings, db, store, piloto)
    run = _probe(ext, _create(client, piloto, export))  # o Flow indicava 0 créditos
    refused = client.post(
        f"/api/filas-pacote/{run['id']}/acao",
        json={"action": "start", "expected_revision": run["revision"], "confirm_spend": True,
              "flow_project": "outro-projeto"},
    ).json()["detail"]  # fmt: skip
    assert refused["code"] == "flow_project_differs"
    assert _start(client, run).status_code == 200
    task = ext.post("pacotes/proxima").json()["task"]
    _ready(ext, task, cost=0)
    answer = _event(ext, task, "sending", flow_project=FLOW_PROJECT, baseline=["a"], cost_credits=1)
    assert answer["abort"] and "1 crédito(s)" in answer["message"] and "Nada foi enviado" in answer["message"]
    run = client.get(f"/api/projects/{piloto}/fila-pacote").json()
    assert run["status"] == "paused" and run["items"][0]["attempts"][-1]["state"] == "abandoned"
    assert not run["items"][0]["attempts"][-1]["may_have_spent"]


def test_erro_antes_do_envio_volta_sozinho_uma_vez_e_depois_pausa(settings, db, store, piloto):  # noqa: F811
    client, ext, export, _ = _setup(settings, db, store, piloto)
    run = _probe(ext, _create(client, piloto, export))
    assert _start(client, run).status_code == 200
    task = ext.post("pacotes/proxima").json()["task"]
    assert _event(ext, task, "checking")["ok"]
    assert _event(ext, task, "attaching", settings_seen=GOOD, agent_on=False, cost_credits=0)["ok"]
    _event(ext, task, "error", message="não consegui subir a imagem de apoio (soltar, colar, Enviar mídia)")
    # 1º erro antes do envio (nada gasto): a fila NÃO trava; o item volta sozinho (a extensão esvazia a caixa antes).
    run = client.get(f"/api/projects/{piloto}/fila-pacote").json()
    item = run["items"][0]
    first = item["attempts"][-1]
    assert run["status"] == "running" and item["status_label"] == "nova tentativa pedida"
    assert (
        first["state"] == "error"
        and not first["may_have_spent"]
        and "Voltou à fila sozinho" in first["message"]
    )
    second = ext.post("pacotes/proxima").json()
    assert second["action"] == "send" and second["task"]["attempt_number"] == 2
    assert _event(ext, second["task"], "checking")["ok"]
    _event(ext, second["task"], "error", message="não consegui subir a imagem de apoio (de novo)")
    # 2º erro seguido: pausa com o motivo por extenso; nada gasto, então “Tentar de novo” continua valendo.
    run = client.get(f"/api/projects/{piloto}/fila-pacote").json()
    item = run["items"][0]
    attempt = item["attempts"][-1]
    assert run["status"] == "paused" and run["pause_reason"].startswith(
        "Erro na extensão no item R01: não consegui subir"
    )
    assert (
        attempt["state"] == "error"
        and not attempt["may_have_spent"]
        and "Nada foi enviado" in attempt["message"]
    )
    assert "retry" in item["actions"]
    again = client.post(
        f"/api/filas-pacote/{run['id']}/itens/{item['id']}/acao",
        json={"action": "retry", "expected_revision": run["revision"]},
    ).json()
    assert again["items"][0]["status_label"] == "nova tentativa pedida"
    assert _start(client, again).status_code == 200  # a leitura de há pouco ainda vale (até 2 min)
    third = ext.post("pacotes/proxima").json()
    assert third["action"] == "send" and third["task"]["attempt_number"] == 3
    # Anexos conferidos ficam no item, com o método de subida.
    _ready(ext, third["task"])
    view = client.get(f"/api/projects/{piloto}/fila-pacote").json()["items"][0]["attempts"][-1]
    assert view["attached"][0]["file_id"] == "ref-0"


def test_iniciar_de_novo_sem_tentar_de_novo_devolve_o_item_sem_gasto(settings, db, store, piloto):  # noqa: F811
    # O caso do envio real: erro antes do envio e, em vez de “Tentar de novo”, “Iniciar”. Antes a fila se dava por
    # concluída sem enviar nada; agora o item volta à fila. (O 1º erro já volta sozinho; este é o 2º, que pausa.)
    client, ext, export, _ = _setup(settings, db, store, piloto)
    run = _probe(ext, _create(client, piloto, export))
    assert _start(client, run).status_code == 200
    for _ in range(2):
        task = ext.post("pacotes/proxima").json()["task"]
        assert _event(ext, task, "checking")["ok"]
        _event(ext, task, "error", message="não achei a entrada de arquivo do seletor de recursos")
    run = client.get(f"/api/projects/{piloto}/fila-pacote").json()
    assert run["status"] == "paused"
    run = _start(client, run).json()
    assert run["status"] == "running" and run["items"][0]["status_label"] == "nova tentativa pedida"
    again = ext.post("pacotes/proxima").json()
    assert again["action"] == "send" and again["task"]["attempt_number"] == 3


def test_envio_nao_aceito_pelo_flow_nao_conta_e_libera_tentar_de_novo(settings, db, store, piloto):  # noqa: F811
    client, ext, export, _ = _setup(settings, db, store, piloto)
    task = _running_task(client, ext, piloto, export)  # já avisou “vou enviar” (pode ter gastado)
    assert ext.post("pacotes/proxima").json()["task"]["accepted"] is False
    answer = _event(ext, task, "not_accepted", message="o Flow não aceitou o envio; nada foi enviado")
    assert answer["ok"] and answer["state"] == "not_accepted"
    run = client.get(f"/api/projects/{piloto}/fila-pacote").json()
    attempt = run["items"][0]["attempts"][-1]
    assert run["status"] == "paused" and "não aceitou o envio" in run["pause_reason"]
    assert attempt["state_label"] == "não aceito pelo Flow (nada enviado)" and not attempt["may_have_spent"]
    assert "retry" in run["items"][0]["actions"]
    # Iniciar de novo já devolve o item (sem precisar de outra fila).
    run = _start(client, run).json()
    second = ext.post("pacotes/proxima").json()
    assert second["action"] == "send" and second["task"]["attempt_number"] == 2
    # Antes de enviar de novo, a grade desde o pedido anterior tem de ser conferida (envio feito à mão?).
    assert second["task"]["previous_unsent"]["baseline"] == ["antigo-1"]
    refused = _event(ext, second["task"], "checking")
    assert refused["abort"] and "pedido anterior" in refused["message"]
    recheck = f"pacotes/tentativas/{second['task']['attempt_id']}/conferencia-anterior"
    assert ext.post(recheck, {"pending": 1, "new_tiles": 1}).json()["decision"] == "wait"
    other = {
        "key": "outro",
        "edit_id": "e",
        "file_id": "f",
        "history_text": "outra coisa",
        "history_ref_count": 0,
    }
    assert ext.post(recheck, {"results": [other], "new_tiles": 1}).json()["decision"] == "send"
    assert ext.post("pacotes/proxima").json()["task"]["previous_unsent"] is None  # conferido uma vez
    # Depois de aceito (a caixa esvaziou), “não aceito” é recusado.
    _ready(ext, second["task"])
    sending = {"flow_project": FLOW_PROJECT, "baseline": ["antigo-1"], "cost_credits": 0}
    assert _event(ext, second["task"], "sending", **sending)["ok"]
    assert _event(ext, second["task"], "sent", message="caixa esvaziou")["ok"]
    refused = _event(ext, second["task"], "not_accepted", message="x")
    assert refused["abort"] and refused["state"] == "sent"


def test_pedido_nao_aceito_enviado_a_mao_e_achado_sem_reenvio(settings, db, store, piloto):  # noqa: F811
    # O caso da fila 8f2009fd: “não aceito” e depois a pessoa apertou Enter à mão; a geração aconteceu.
    client, ext, export, _ = _setup(settings, db, store, piloto)
    task = _running_task(client, ext, piloto, export)
    assert _event(ext, task, "not_accepted", message="nada mudou")["ok"]
    run = _start(client, client.get(f"/api/projects/{piloto}/fila-pacote").json()).json()
    second = ext.post("pacotes/proxima").json()["task"]
    text = export["items"][0]["text"]
    by_hand = {"key": "novo-a-mao", "edit_id": "ed-m", "file_id": "f-m", "history_text": text,
               "history_ref_ids": ["ref-0"], "history_ref_count": 1}  # fmt: skip
    recheck = f"pacotes/tentativas/{second['attempt_id']}/conferencia-anterior"
    decision = ext.post(recheck, {"results": [by_hand], "new_tiles": 1}).json()
    assert decision["decision"] == "found"
    run = client.get(f"/api/projects/{piloto}/fila-pacote").json()
    item = run["items"][0]
    assert [a["number"] for a in item["attempts"]] == [1]  # a tentativa 2 (só reservada) saiu
    assert item["attempts"][0]["state"] == "sent" and item["attempts"][0]["may_have_spent"]
    assert "retry" not in item["actions"] and "verify" in item["actions"]
    # A fila procura o resultado do envio feito à mão e importa, sem novo envio.
    verify = ext.post("pacotes/proxima").json()
    assert verify["action"] == "verify" and verify["task"]["accepted"] is True
    url = f"pacotes/tentativas/{task['attempt_id']}/resultados"
    assert ext.post(url, {"results": [by_hand], "done": True}).json()["keys"] == ["novo-a-mao"]


def test_registro_corrigido_para_enviado_a_mao_sem_tentar_de_novo(settings, db, store, piloto):  # noqa: F811
    client, ext, export, _ = _setup(settings, db, store, piloto)
    task = _running_task(client, ext, piloto, export)
    assert _event(ext, task, "not_accepted", message="nada mudou")["ok"]
    run = client.get(f"/api/projects/{piloto}/fila-pacote").json()
    item = run["items"][0]
    assert "sent_by_hand" in item["actions"]
    run = client.post(
        f"/api/filas-pacote/{run['id']}/itens/{item['id']}/acao",
        json={"action": "sent_by_hand", "expected_revision": run["revision"]},
    ).json()
    attempt = run["items"][0]["attempts"][-1]
    assert attempt["state"] == "sent" and attempt["may_have_spent"] and "Enviado à mão" in attempt["message"]
    assert (
        "retry" not in run["items"][0]["actions"] and "procurando o resultado" in run["pause_reason"].lower()
    )
    assert ext.post("pacotes/proxima").json()["action"] == "verify"


def test_pessoa_confirma_que_nada_foi_enviado_numa_tentativa_presa_em_gerando(settings, db, store, piloto):  # noqa: F811
    # O caso da fila 8adf3516: clique registrado, caixa não esvaziou, nenhum bloco novo; a tentativa ficou “gerando”.
    client, ext, export, _ = _setup(settings, db, store, piloto)
    task = _running_task(client, ext, piloto, export)
    url = f"pacotes/tentativas/{task['attempt_id']}/resultados"
    assert ext.post(url, {"results": [], "done": False}).json()["state"] == "generating"
    run = client.get(f"/api/projects/{piloto}/fila-pacote").json()
    item = run["items"][0]
    assert "not_sent" in item["actions"] and item["attempts"][-1]["may_have_spent"]
    run = client.post(
        f"/api/filas-pacote/{run['id']}/itens/{item['id']}/acao",
        json={"action": "not_sent", "expected_revision": run["revision"]},
    ).json()
    attempt = run["items"][0]["attempts"][-1]
    assert attempt["state"] == "not_accepted" and not attempt["may_have_spent"]
    assert "confirmado por" in attempt["message"] and run["status"] == "paused"
    assert "retry" in run["items"][0]["actions"] and "not_sent" not in run["items"][0]["actions"]


def test_incerto_sem_aceite_nem_bloco_novo_vira_nada_enviado(settings, db, store, piloto):  # noqa: F811
    # Como ficou a fila 8adf3516 depois dos 6 min de observação: “incerto”, 0 bloco novo, sem aceite.
    client, ext, export, _ = _setup(settings, db, store, piloto)
    task = _running_task(client, ext, piloto, export)
    url = f"pacotes/tentativas/{task['attempt_id']}/resultados"
    assert ext.post(url, {"results": [], "done": False, "final": True}).json()["decision"] == "uncertain"
    run = client.get(f"/api/projects/{piloto}/fila-pacote").json()
    item = run["items"][0]
    assert item["attempts"][-1]["state"] == "uncertain" and "not_sent" in item["actions"]
    run = client.post(
        f"/api/filas-pacote/{run['id']}/itens/{item['id']}/acao",
        json={"action": "not_sent", "expected_revision": run["revision"]},
    ).json()
    assert run["items"][0]["attempts"][-1]["state"] == "not_accepted"
    assert run["pause_reason"].startswith("O Flow não aceitou o envio")
    # Iniciar (a leitura de há pouco ainda vale) devolve o item à fila, sem outra fila.
    assert _start(client, run).json()["items"][0]["status_label"] == "nova tentativa pedida"


def test_recusa_ou_falha_pausa_sem_reenviar(settings, db, store, piloto):  # noqa: F811
    client, ext, export, _ = _setup(settings, db, store, piloto)
    task = _running_task(client, ext, piloto, export)
    url = f"pacotes/tentativas/{task['attempt_id']}/resultados"
    decision = ext.post(
        url, {"results": [], "done": False, "failure": "Não foi possível gerar. Tentar novamente"}
    ).json()
    assert decision["decision"] == "failed" and "sem “Tentar novamente”" in decision["message"]
    run = client.get(f"/api/projects/{piloto}/fila-pacote").json()
    assert run["status"] == "paused" and run["items"][0]["attempts"][-1]["state"] == "failed"
    assert ext.post("pacotes/proxima").json()["action"] in ("wait", "probe")  # nada é reenviado


def test_tempo_esgotado_fica_incerto_e_nada_conferido_nao_importa(settings, db, store, piloto):  # noqa: F811
    client, ext, export, _ = _setup(settings, db, store, piloto)
    task = _running_task(client, ext, piloto, export)
    url = f"pacotes/tentativas/{task['attempt_id']}/resultados"
    decision = ext.post(
        url, {"results": [{"key": "n", "loaded": False}], "done": False, "final": True}
    ).json()
    assert decision["decision"] == "uncertain"
    run = client.get(f"/api/projects/{piloto}/fila-pacote").json()
    assert run["status"] == "paused" and run["items"][0]["attempts"][-1]["state"] == "uncertain"
    assert [
        r for r in client.get(f"/api/projects/{piloto}/asset-results").json() if r["item_code"] == "R01"
    ] == []


def test_conferencia_do_historico_e_pura():
    seen = AssetResultSeen(key="k", history_text="a  b\nc", history_ref_ids=["x", "y"], history_ref_count=2)
    assert _check_result(seen, "a b c", 2, ["x", "y"]) == "confere"
    assert "texto completo" in _check_result(seen, "a b c d", 2, ["x", "y"])
    assert "outra ordem" in _check_result(seen, "a b c", 2, ["y", "x"])
    assert "esperado" in _check_result(
        seen.model_copy(update={"history_ref_count": 1, "history_ref_ids": None}), "a b c", 2, None
    )


def test_item_desatualizado_e_bloqueado_antes_do_envio(settings, db, store, piloto):  # noqa: F811
    client, ext, export, six = _setup(settings, db, store, piloto)
    run = _probe(ext, _create(client, piloto, export))
    _start(client, run)
    update_entity(
        db, store, six.id, six.revision, EntityPatch(identity_spec="Outra descrição da cabeça."), "Coletex"
    )
    answer = ext.post("pacotes/proxima").json()
    assert answer["action"] == "wait" and "bloqueado" in answer["reason"]
    run = client.get(f"/api/projects/{piloto}/fila-pacote").json()
    assert run["items"][0]["state"] == "blocked" and "pacote novo" in run["items"][0]["blocked_reason"]


def test_nota_no_item_de_fila_encerrada_nao_envia_e_fica_no_historico(settings, db, store, piloto):  # noqa: F811
    # O caso da fila 8f2009fd: item “incerto”, pulado, fila concluída; só a nota de que o resultado não foi localizado.
    client, ext, export, six = _setup(settings, db, store, piloto)
    task = _running_task(client, ext, piloto, export)
    url = f"pacotes/tentativas/{task['attempt_id']}/resultados"
    ext.post(url, {"results": [], "done": False, "final": True})
    run = client.get(f"/api/projects/{piloto}/fila-pacote").json()
    item = run["items"][0]
    assert item["entity_id"] == six.id and item["variant_id"] is None  # liga o item da fila ao elenco da cena
    run = client.post(
        f"/api/filas-pacote/{run['id']}/itens/{item['id']}/acao",
        json={"action": "skip", "expected_revision": run["revision"]},
    ).json()
    run = client.post(
        f"/api/filas-pacote/{run['id']}/acao", json={"action": "stop", "expected_revision": run["revision"]}
    ).json()
    note = "Resultado do envio feito à mão não localizado pela fila; nada foi reenviado."
    empty = client.post(
        f"/api/filas-pacote/{run['id']}/itens/{item['id']}/acao",
        json={"action": "note", "expected_revision": run["revision"]},
    )
    assert empty.json()["detail"]["code"] == "note_required"
    run = client.post(
        f"/api/filas-pacote/{run['id']}/itens/{item['id']}/acao",
        json={"action": "note", "expected_revision": run["revision"], "note": note},
    ).json()
    attempt = run["items"][0]["attempts"][-1]
    assert (
        run["items"][0]["state"] == "skipped"
        and attempt["state"] == "uncertain"
        and note in attempt["message"]
    )
    assert ext.post("pacotes/proxima").json()["action"] in ("wait", "probe")  # nada é reenviado
    history = client.get(f"/api/projects/{piloto}/history").json()
    assert any(
        note in (h.get("summary") or "")
        for h in (history if isinstance(history, list) else history.get("items", []))
    )


@pytest.mark.parametrize("source", ["asset", "scene_image"])
@pytest.mark.parametrize("count", [2, 3, 4])
def test_imagens_multiplas_nao_criam_fila(settings, db, store, piloto, source, count):  # noqa: F811
    client, ext, export, _ = _setup(settings, db, store, piloto)
    r = client.post(f"/api/projects/{piloto}/fila-pacote", json={"export_id": export["id"], "item_codes": ["R01"], "source": source, "expected": {**GOOD, "count": count}})
    assert r.status_code == 422
    assert client.get(f"/api/projects/{piloto}/fila-pacote").json() is None


def test_fila_antiga_x2_nao_pode_ser_confirmada(settings, db, store, piloto):  # noqa: F811
    client, ext, export, _ = _setup(settings, db, store, piloto)
    run = _create(client, piloto, export)
    old = {**GOOD, "count": 2}
    with db.transaction() as conn:
        conn.execute("UPDATE asset_runs SET expected_settings_json = ? WHERE id = ?", (json.dumps(old), run["id"]))
    run = _probe(ext, run, settings_seen=old)
    assert _start(client, run).status_code == 422
    assert client.get(f"/api/projects/{piloto}/fila-pacote").json()["status"] == "ready"
