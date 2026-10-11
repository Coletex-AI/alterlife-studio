"""X01: fila de imagens pelo Gemini web. A “extensão” é um cliente HTTP vinculado; nada aqui fala com o Google."""

from __future__ import annotations

import base64
import hashlib
from dataclasses import replace
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.library import gemini_web
from test_biblioteca import png
from test_fila_flow import BASE, FakeExtension
from test_personagens_novos import gemini_package, send

REF = png(color=(9, 9, 9))
VIEWS = [v for v, _t, _s in gemini_web.VIEWS]


@pytest.fixture
def setup(settings, monkeypatch):
    monkeypatch.setattr(gemini_web, "PAUSE_SECONDS", 0)
    client = TestClient(create_app(settings), base_url=BASE)
    ext = FakeExtension(client)
    assert ext.pair(client.post("/api/flow-ponte/codigo").json()["code"]).status_code == 201
    return client, ext


def sheet(client, **extra):
    body = {"name": "Lontrinha", "style": "3D pastel infantil", "description": "Lontra bebê de casaco amarelo",
            "reference_base64": base64.b64encode(REF).decode(), "reference_note": "dino1.jpg", **extra}  # fmt: skip
    answer = client.post(gemini_web.SHEETS_PATH, json=body)
    assert answer.status_code == 201, answer.text
    return answer.json()


def nxt(ext):
    return ext.client.post("/api/ponte/gemini/proxima", json={}, headers=ext.headers()).json()


def deliver(ext, task, image, account=0, sha=None):
    return ext.client.post(
        f"/api/ponte/gemini/pedidos/{task['id']}/resultado", content=image,
        headers=ext.headers(**{"content-type": "application/octet-stream", "x-conta": str(account), "x-duracao-ms": "41000",
                               "x-sha256": sha or hashlib.sha256(image).hexdigest(), "x-modo": quote("Rápido")}),
    )  # fmt: skip


def fail(ext, task, kind, account=0):
    return ext.client.post(f"/api/ponte/gemini/pedidos/{task['id']}/falha",
                           json={"kind": kind, "message": "x", "account": account}, headers=ext.headers())  # fmt: skip


def test_ficha_vira_oito_pedidos_um_por_vez_frente_primeiro_e_as_outras_com_a_frente(setup):
    client, ext = setup
    made = sheet(client)
    assert [r["view"] for r in made["requests"]] == VIEWS and made["state"] == "queued"
    first = nxt(ext)
    assert first["action"] == "send" and first["task"]["view"] == "frente"
    assert base64.b64decode(first["task"]["references"][0]["data_base64"]) == REF
    assert "não pesquise na web" in first["task"]["prompt"] and "Lontra bebê" in first["task"]["prompt"]
    # Uma por vez: com a frente em envio, nada mais sai (nem de outro lote).
    sheet(client, name="Outra")
    assert nxt(ext)["action"] == "wait"
    front = png(8, 14, (200, 180, 40))
    done = deliver(ext, first["task"], front).json()
    assert (done["state"], done["width"], done["height"]) == ("done", 8, 14)
    second = nxt(ext)["task"]
    assert second["view"] == "tres-quartos" and second["sheet_id"] == made["id"]
    assert second["references"][0]["sha256"] == hashlib.sha256(front).hexdigest()
    assert "mesmo rosto" in second["prompt"]


def test_lote_completo_entra_em_personagens_novos_com_origem_gemini_web(setup):
    client, ext = setup
    made = sheet(client)
    result = None
    for i in range(len(VIEWS)):
        result = deliver(ext, nxt(ext)["task"], png(8, 8, (10 + i, 20, 30)), account=i % 2).json()
    assert result["candidate_id"]
    candidate = client.get(f"/api/candidatos/{result['candidate_id']}").json()
    assert (candidate["origin"], candidate["origin_label"], candidate["state"]) == (
        "gemini-web",
        "Gemini web",
        "pending",
    )
    assert [v["view"] for v in candidate["views"]][:5] == [
        "frente",
        "tres-quartos",
        "perfil",
        "costas",
        "close",
    ]
    assert len(candidate["views"]) == 8 and "Rápido" in candidate["model"]
    assert candidate["reference"]["sha256"] == hashlib.sha256(REF).hexdigest()
    listed = client.get(gemini_web.SHEETS_PATH).json()["sheets"][0]
    assert (
        listed["state"] == "done" and listed["candidate_id"] == candidate["id"] and listed["id"] == made["id"]
    )
    assert {r["account"] for r in listed["requests"]} == {0, 1}


def test_limite_nao_gasta_tentativa_e_erro_tres_vezes_encerra_o_lote(setup):
    client, ext = setup
    sheet(client)
    for _ in range(5):  # limite de uso em várias contas: o pedido volta sem consumir tentativa
        assert fail(ext, nxt(ext)["task"], "limite").json()["state"] == "queued"
    for attempt in range(1, 4):
        task = nxt(ext)["task"]
        assert task["attempt"] == attempt
        state = fail(ext, task, "erro").json()["state"]
    assert state == "failed"
    listed = client.get(gemini_web.SHEETS_PATH).json()["sheets"][0]
    assert listed["state"] == "failed" and "3 tentativas" in listed["message"]
    assert {r["state"] for r in listed["requests"][1:]} == {"cancelled"}
    assert nxt(ext)["action"] == "wait"


def test_hash_divergente_ou_imagem_repetida_nao_entra(setup):
    client, ext = setup
    sheet(client)
    task = nxt(ext)["task"]
    image = png(8, 8, (1, 2, 3))
    assert deliver(ext, task, image, sha="0" * 64).status_code == 422
    assert deliver(ext, task, image).status_code == 200
    again = nxt(ext)["task"]
    repeated = deliver(ext, again, image)
    assert repeated.json()["detail"]["code"] == "gemini_web_duplicate"
    retry = nxt(ext)["task"]
    assert retry["id"] == again["id"] and retry["attempt"] == 2


def test_so_a_frente_vira_um_pedido_e_um_candidato_de_uma_vista(setup):
    client, ext = setup
    no_front = client.post(gemini_web.SHEETS_PATH, json={"name": "X", "style": "s", "description": "d",
                                                          "reference_base64": base64.b64encode(REF).decode(),
                                                          "views": ["perfil"]})  # fmt: skip
    assert no_front.status_code == 422 and client.get(gemini_web.SHEETS_PATH).json()["sheets"] == []
    made = sheet(client, views=["frente"])
    assert [r["view"] for r in made["requests"]] == ["frente"]
    result = deliver(ext, nxt(ext)["task"], png(8, 14, (3, 4, 5))).json()
    candidate = client.get(f"/api/candidatos/{result['candidate_id']}").json()
    assert [v["view"] for v in candidate["views"]] == ["frente"] and candidate["origin"] == "gemini-web"


def test_pausa_entre_pedidos_e_so_a_extensao_vinculada(setup, monkeypatch):
    client, ext = setup
    sheet(client)
    assert client.post("/api/ponte/gemini/proxima", json={}).status_code in (401, 403)
    deliver(ext, nxt(ext)["task"], png(8, 8, (5, 5, 5)))
    monkeypatch.setattr(gemini_web, "PAUSE_SECONDS", 40)
    waiting = nxt(ext)
    assert (
        waiting["action"] == "wait"
        and "ritmo humano" in waiting["reason"]
        and 30 < waiting["retry_after_s"] <= 41
    )


def test_variacao_pela_fila_usa_a_frente_do_candidato_e_so_a_pessoa_pede(setup, settings):
    client, ext = setup
    cid = send(client, gemini_package()).json()["results"][0]["candidate"]["id"]
    front = client.get(f"/api/candidatos/{cid}").json()["views"][0]
    agent_app = TestClient(create_app(replace(settings, reviewer_kind="agent")), base_url=BASE)
    refused = agent_app.post(gemini_web.VARIATION_PATH, json={"candidate_id": cid, "comment": "mais redondo"})
    assert refused.json()["detail"]["code"] == "candidate_human_required"
    made = client.post(gemini_web.VARIATION_PATH, json={"candidate_id": cid, "comment": "mais redondo"})
    assert made.status_code == 201 and made.json()["variation_of"] == cid
    assert client.get(f"/api/candidatos/{cid}").json()["state"] == "variation"
    task = nxt(ext)["task"]
    assert task["references"][0]["sha256"] == front["sha256"] and "mais redondo" in task["prompt"]
    for i in range(len(VIEWS)):
        result = deliver(ext, task, png(8, 8, (90 + i, 1, 1))).json()
        task = nxt(ext).get("task")
    new = client.get(f"/api/candidatos/{result['candidate_id']}").json()
    assert new["variation_of"] == cid and new["origin"] == "gemini-web"
