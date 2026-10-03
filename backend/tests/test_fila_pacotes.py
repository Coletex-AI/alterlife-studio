"""Fila do Flow a partir dos pacotes de imagens (tela de conversa do Flow) — contrato com a extensão SIMULADA.

A “extensão” é um cliente HTTP com a origem chrome-extension:// e o token do vínculo; nada aqui fala com o Google.
Cobre: criar (nada enviado) e iniciar só com confirmação de gasto e projeto; projeto errado não recebe tarefa; a
tarefa leva o texto do item como está e as imagens de apoio na ordem, com nome que inclui o hash; configurações do
agente diferentes pausam sem enviar; anexos conferidos; “vou enviar” com a contagem de mensagens; as opções da bolha
de resposta viram tentativas numeradas do item (arquivo inteiro; prévia recusada); entrega repetida não duplica;
extensão que reinicia depois do envio só procura; item desatualizado é bloqueado antes do envio.
"""

from __future__ import annotations

import hashlib

from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.library import EntityPatch, ReferenceAttach
from alterlife.domain.models import Decision, SubjectType
from alterlife.library.service import (
    attach_reference,
    record_library_decision,
    update_entity,
    upload_reference_image,
)
from test_biblioteca import png
from test_fila_flow import BASE, FLOW_PROJECT, FakeExtension
from test_prompts import _entidade, piloto  # noqa: F401 - fixture

ART = "Animação 3D cinematográfica."
GOOD = {"aspect": "9:16", "count": 2, "model": "Nano Banana Pro"}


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


def _start(client, run, project=FLOW_PROJECT):
    return client.post(
        f"/api/filas-pacote/{run['id']}/acao",
        json={
            "action": "start",
            "expected_revision": run["revision"],
            "confirm_spend": True,
            "flow_project": project,
        },
    )


def _event(ext, task, state, **extra):
    return ext.post(f"pacotes/tentativas/{task['attempt_id']}/eventos", {"state": state, **extra}).json()


def _ready(ext, task):
    assert _event(ext, task, "checking")["ok"]
    assert _event(ext, task, "attaching", settings_seen=GOOD)["ok"]
    attached = []
    for ref in task["references"]:
        data = ext.client.post(ref["url"], headers=ext.headers()).content
        assert hashlib.sha256(data).hexdigest() == ref["sha256"]
        attached.append({"index": ref["index"], "sha256": ref["sha256"], "name": ref["upload_name"]})
    assert _event(ext, task, "ready_to_send", attached=attached)["ok"]


def test_fila_de_pacote_do_inicio_ao_fim(settings, db, store, piloto):  # noqa: F811
    client, ext, export, _ = _setup(settings, db, store, piloto)
    run = client.post(f"/api/projects/{piloto}/fila-pacote", json={"export_id": export["id"], "item_codes": ["R01"],
                                                                   "expected": GOOD})  # fmt: skip
    assert run.status_code == 201, run.text
    run = run.json()
    assert run["status"] == "ready" and run["items"][0]["status_label"] == "na fila (nada enviado)"
    # Uma fila por vez; nada anda sem iniciar; iniciar pede confirmação de gasto e o projeto do Flow.
    assert client.post(f"/api/projects/{piloto}/fila-pacote", json={"export_id": export["id"], "item_codes": ["R01"]}
                       ).json()["detail"]["code"] == "run_active"  # fmt: skip
    assert ext.post("pacotes/proxima").json()["action"] == "wait"
    refused = client.post(
        f"/api/filas-pacote/{run['id']}/acao",
        json={"action": "start", "expected_revision": run["revision"], "flow_project": FLOW_PROJECT},
    )
    assert refused.json()["detail"]["code"] == "confirm_spend"
    run = _start(client, run).json()
    assert run["status"] == "running"

    # Outro projeto do Flow aberto: espera, nada é entregue.
    other = FakeExtension(client, ext.token, flow_project="outro-projeto")
    other.beat()
    assert "Abra o projeto do Flow" in other.post("pacotes/proxima").json()["reason"]
    ext.beat()

    task = ext.post("pacotes/proxima").json()
    assert task["action"] == "send"
    task = task["task"]
    assert task["source"] == "asset_item" and task["file_prefix"] == f"AL-{export['code']}-R01"
    assert task["text"] == export["items"][0]["text"]  # o texto do item, como está
    ref = task["references"][0]
    assert ref["upload_name"].startswith("alterlife-") and ref["sha256"][:10] in ref["upload_name"]
    assert task["expected"] == GOOD

    # Configurações diferentes: nada é enviado e a fila pausa.
    assert _event(ext, task, "checking")["ok"]
    wrong = _event(
        ext, task, "attaching", settings_seen={"aspect": "9:16", "count": 2, "model": "Nano Banana 2"}
    )
    assert wrong["abort"] and "modelo Nano Banana 2" in wrong["message"]
    run = client.get(f"/api/projects/{piloto}/fila-pacote").json()
    assert run["status"] == "paused" and "Configurações do agente" in run["pause_reason"]
    assert run["items"][0]["attempts"][0]["state"] == "abandoned"

    # De novo, com as configurações certas.
    run = _start(client, run).json()
    task = ext.post("pacotes/proxima").json()["task"]
    _ready(ext, task)
    assert _event(ext, task, "sending", flow_project=FLOW_PROJECT)["abort"]  # falta a contagem de mensagens
    assert (
        _event(ext, task, "sending", flow_project=FLOW_PROJECT, user_messages_before=3)["state"] == "sending"
    )
    # Depois do envio: as imagens de apoio não são mais entregues; a extensão que reinicia só procura.
    assert (
        client.post(
            ref["url"].replace(ref["url"].split("/")[-3], task["attempt_id"]), headers=ext.headers()
        ).status_code
        == 422
    )
    again = ext.post("pacotes/proxima").json()
    assert again["action"] == "verify" and again["task"]["user_messages_before"] == 3
    assert _event(ext, task, "sent")["ok"]  # clicar em enviar já gera (sem confirmação depois)

    # Opções: espera o agente terminar; depois baixa todas (pertencem à resposta logo depois da nossa mensagem).
    options = [{"key": "https://flow.google.com/asb/opcao-1=s512-rw", "alt": "Option 1", "history": "confere"},
               {"key": "https://flow.google.com/asb/opcao-2=s512-rw", "alt": "Option 2"}]  # fmt: skip
    url = f"pacotes/tentativas/{task['attempt_id']}/opcoes"
    assert ext.post(url, {"options": options[:1], "agent_done": False}).json()["decision"] == "wait"
    decision = ext.post(url, {"options": options, "agent_done": True, "agent_text": "Gerado: …"}).json()
    assert decision["decision"] == "download" and decision["keys"] == [o["key"] for o in options]
    assert "1 confere(m), 1 indisponível(is)" in decision["message"]

    files = f"/api/ponte/pacotes/tentativas/{task['attempt_id']}/arquivos"
    preview = client.post(
        files, content=png(286, 512, (1, 2, 3)), headers=ext.headers(**{"x-opcao": options[0]["key"]})
    )
    assert preview.status_code == 422 and preview.json()["detail"]["code"] == "preview_not_full"
    # A prévia derrubou a tentativa (erro com motivo); a pessoa pede “procurar de novo” e a extensão baixa o inteiro.
    run = client.get(f"/api/projects/{piloto}/fila-pacote").json()
    item = run["items"][0]
    assert item["attempts"][-1]["state"] == "error" and "verify" in item["actions"]
    run = client.post(f"/api/filas-pacote/{run['id']}/itens/{item['id']}/acao",
                      json={"action": "verify", "expected_revision": run["revision"]}).json()  # fmt: skip
    run = _start(client, run).json() if run["status"] == "paused" else run
    assert ext.post("pacotes/proxima").json()["action"] == "verify"
    assert ext.post(url, {"options": options, "agent_done": True}).json()["keys"] == [
        o["key"] for o in options
    ]
    names = []
    for n, option in enumerate(options):
        got = client.post(
            files,
            content=png(768, 1376, (n * 50, 90, 160)),
            headers=ext.headers(**{"x-opcao": option["key"]}),
        )
        assert got.status_code == 201, got.text
        names.append(got.json()["file_name"])
    assert names == [f"AL-{export['code']}-R01_tentativa1.png", f"AL-{export['code']}-R01_tentativa2.png"]
    repeat = client.post(
        files, content=png(768, 1376, (0, 90, 160)), headers=ext.headers(**{"x-opcao": options[0]["key"]})
    )
    assert repeat.status_code == 200 and repeat.json()["created"] is False
    assert ext.post(f"pacotes/tentativas/{task['attempt_id']}/concluir").json()["state"] == "done"

    run = client.get(f"/api/projects/{piloto}/fila-pacote").json()
    assert run["items"][0]["attempts"][-1]["files"] == names
    attempts = [
        r for r in client.get(f"/api/projects/{piloto}/asset-results").json() if r["item_code"] == "R01"
    ]
    assert sorted(r["attempt"] for r in attempts) == [1, 2]
    assert all(r["stages"]["review"]["status"] == "pendente" for r in attempts)  # nada aprovado sozinho
    assert ext.post("pacotes/proxima").json()["action"] == "wait"
    assert client.get(f"/api/projects/{piloto}/fila-pacote").json()["status"] == "done"


def test_item_desatualizado_e_bloqueado_antes_do_envio(settings, db, store, piloto):  # noqa: F811
    client, ext, export, six = _setup(settings, db, store, piloto)
    run = client.post(
        f"/api/projects/{piloto}/fila-pacote", json={"export_id": export["id"], "item_codes": ["R01"]}
    ).json()
    run = _start(client, run).json()
    update_entity(
        db, store, six.id, six.revision, EntityPatch(identity_spec="Outra descrição da cabeça."), "Coletex"
    )
    answer = ext.post("pacotes/proxima").json()
    assert answer["action"] == "wait" and "bloqueado" in answer["reason"]
    run = client.get(f"/api/projects/{piloto}/fila-pacote").json()
    assert run["items"][0]["state"] == "blocked" and "pacote novo" in run["items"][0]["blocked_reason"]


def test_opcao_com_historico_diferente_nao_entra(settings, db, store, piloto):  # noqa: F811
    client, ext, export, _ = _setup(settings, db, store, piloto)
    body = {"export_id": export["id"], "item_codes": ["R01"], "expected": GOOD}
    _start(client, client.post(f"/api/projects/{piloto}/fila-pacote", json=body).json())
    task = ext.post("pacotes/proxima").json()["task"]
    _ready(ext, task)
    assert _event(ext, task, "sending", flow_project=FLOW_PROJECT, user_messages_before=0)["ok"]
    url = f"pacotes/tentativas/{task['attempt_id']}/opcoes"
    decision = ext.post(url, {"options": [{"key": "k1", "history": "difere"}, {"key": "k2", "history": "confere"}],
                              "agent_done": True}).json()  # fmt: skip
    assert decision["keys"] == ["k2"] and "1 com texto diferente ficaram de fora" in decision["message"]


def test_todas_as_opcoes_com_historico_diferente_ficam_incertas(settings, db, store, piloto):  # noqa: F811
    client, ext, export, _ = _setup(settings, db, store, piloto)
    body = {"export_id": export["id"], "item_codes": ["R01"], "expected": GOOD}
    _start(client, client.post(f"/api/projects/{piloto}/fila-pacote", json=body).json())
    task = ext.post("pacotes/proxima").json()["task"]
    _ready(ext, task)
    assert _event(ext, task, "sending", flow_project=FLOW_PROJECT, user_messages_before=0)["ok"]
    url = f"pacotes/tentativas/{task['attempt_id']}/opcoes"
    decision = ext.post(url, {"options": [{"key": "k1", "history": "difere"}], "agent_done": True}).json()
    assert decision["decision"] == "uncertain"
    run = client.get(f"/api/projects/{piloto}/fila-pacote").json()
    assert run["status"] == "paused" and run["items"][0]["attempts"][-1]["state"] == "uncertain"
    assert [
        r for r in client.get(f"/api/projects/{piloto}/asset-results").json() if r["item_code"] == "R01"
    ] == []
