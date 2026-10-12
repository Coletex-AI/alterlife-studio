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
VIEWS = list(gemini_web.DEFAULT_VIEWS)


def folha_png(seed: int = 0) -> bytes:
    """Folha 16:9 sintética: 4 figuras de textura própria (não se parecem entre si) separadas por fundo branco."""
    import cv2
    import numpy as np

    rng = np.random.default_rng(seed)
    img = np.full((180, 320, 3), 255, np.uint8)
    for n, x in enumerate((20, 100, 180, 260)):
        img[20:170, x:x + 40] = rng.integers(0, 200, (150, 40, 3), dtype=np.uint8)
        img[20 + n * 10:40 + n * 10, x:x + 40] = 0
    return cv2.imencode(".png", img)[1].tobytes()


def image_for(task, i: int = 0) -> bytes:
    """Imagem no formato pedido no botão Proporção (o Estúdio confere a proporção recebida)."""
    color = (10 + i, 20, 30 + (i * 7) % 200)
    return {"9:16": png(9, 16, color), "1:1": png(8, 8, color)}.get(task["aspect"]) or folha_png(i)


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


def deliver(ext, task, image, account=0, sha=None, conversation=None):
    return ext.client.post(
        f"/api/ponte/gemini/pedidos/{task['id']}/resultado", content=image,
        headers=ext.headers(**{"content-type": "application/octet-stream", "x-conta": str(account), "x-duracao-ms": "41000",
                               "x-sha256": sha or hashlib.sha256(image).hexdigest(), "x-modo": quote("Rápido"),
                               "x-conversa": conversation or f"https://gemini.google.com/u/{account}/app/{task['sheet_id']}"}),
    )  # fmt: skip


def fail(ext, task, kind, account=0):
    return ext.client.post(f"/api/ponte/gemini/pedidos/{task['id']}/falha",
                           json={"kind": kind, "message": "x", "account": account}, headers=ext.headers())  # fmt: skip


def test_ficha_oito_vistas_serializadas_na_mesma_conversa_sem_reanexar(setup):
    client, ext = setup
    made = sheet(client)
    assert [r["view"] for r in made["requests"]] == VIEWS and made["state"] == "queued"
    first = nxt(ext)
    assert first["action"] == "send" and first["task"]["view"] == "frente"
    assert base64.b64decode(first["task"]["references"][0]["data_base64"]) == REF
    # Uma por vez: com a frente em envio, nada mais sai (nem de outro lote).
    sheet(client, name="Outra")
    assert nxt(ext)["action"] == "wait"
    front = png(8, 14, (200, 180, 40))
    done = deliver(ext, first["task"], front).json()
    assert (done["state"], done["width"], done["height"]) == ("done", 8, 14)
    second = nxt(ext)["task"]
    assert second["view"] == "folha" and second["aspect"] == "16:9" and second["sheet_id"] == made["id"]
    assert second["references"] == []
    assert second["conversation_url"] == f"https://gemini.google.com/u/0/app/{made['id']}"


def test_lote_completo_entra_em_personagens_novos_com_origem_gemini_web(setup):
    client, ext = setup
    made = sheet(client)
    result = None
    for i in range(len(VIEWS)):
        task = nxt(ext)["task"]
        result = deliver(ext, task, image_for(task, i), account=i % 2).json()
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
    # 6 pedidos (frente, folha, close, 3 expressões) + 3 vistas de corpo recortadas da folha.
    assert len(candidate["views"]) == 9 and "Rápido" in candidate["model"]
    assert {"folha", "tres-quartos", "perfil", "costas"} <= {v["view"] for v in candidate["views"]}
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
    image = png(9, 16, (1, 2, 3))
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
    deliver(ext, nxt(ext)["task"], png(9, 16, (5, 5, 5)))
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
    result = deliver(ext, task, png(9, 16, (90, 1, 1))).json()
    new = client.get(f"/api/candidatos/{result['candidate_id']}").json()
    assert new["variation_of"] == cid and new["origin"] == "gemini-web"


def test_modelo_nivel_proporcao_e_passos_preservados_no_resultado(setup):
    client, ext = setup
    made = sheet(client, views=["frente", "close", "folha"], model="3.1 Pro", level="medio")
    task = nxt(ext)["task"]
    assert (task["model"], task["level_label"], task["aspect"]) == ("3.1 Pro", "Médio", "9:16")
    step = {"t": "2026-10-11T20:00:00Z", "passo": "seletor lido", "ok": True, "account": 2}
    assert ext.post(f"gemini/pedidos/{task['id']}/passos", step).status_code == 204
    image = png(8, 14, (100, 20, 30))
    response = ext.client.post(
        f"/api/ponte/gemini/pedidos/{task['id']}/resultado", content=image,
        headers=ext.headers(**{"x-conta": "2", "x-modo": quote("3.1 Pro"), "x-nivel": quote("Médio"),
                               "x-proporcao": "9:16", "x-sha256": hashlib.sha256(image).hexdigest(),
                               "x-conversa": f"https://gemini.google.com/u/2/app/{made['id']}"}),
    )
    assert response.status_code == 200, response.text
    result = client.get(f"{gemini_web.SHEETS_PATH}/{made['id']}").json()["requests"][0]
    assert result["seen"] == {"model": "3.1 Pro", "level": "Médio", "aspect": "9:16"}
    assert result["steps"][0]["attempt"] == 1 and result["steps"][0]["passo"] == "seletor lido"
    assert client.get(result["image_url"]).content == image
    panorama = nxt(ext)["task"]
    assert panorama["view"] == "folha" and panorama["aspect"] == "16:9"
    assert client.get(f"{gemini_web.SHEETS_PATH}/{made['id']}/imagens/{panorama['id']}").status_code == 404
    deliver(ext, panorama, folha_png(3))
    close = nxt(ext)["task"]
    assert close["view"] == "close" and close["aspect"] == "1:1"


def test_passo_so_do_dono_preserva_erros_entre_tentativas(setup):
    client, ext = setup
    other = FakeExtension(client, origin="chrome-extension://" + "b" * 32)
    assert other.pair(client.post("/api/flow-ponte/codigo").json()["code"]).status_code == 201
    made = sheet(client, views=["frente"])
    task = nxt(ext)["task"]
    step = {"t": "2026-10-11T20:00:00Z", "passo": "falhou: seletor", "ok": False, "detalhe": "Máx. não marcou"}
    assert other.post(f"gemini/pedidos/{task['id']}/passos", step).status_code == 422
    assert ext.post(f"gemini/pedidos/{task['id']}/passos", step).status_code == 204
    fail(ext, task, "erro")
    again = nxt(ext)["task"]
    assert again["id"] == task["id"] and again["attempt"] == 2
    assert ext.post(f"gemini/pedidos/{again['id']}/passos", {**step, "ok": True}).status_code == 204
    saved = client.get(f"{gemini_web.SHEETS_PATH}/{made['id']}").json()["requests"][0]["steps"]
    assert [(s["attempt"], s["ok"]) for s in saved] == [(1, False), (2, True)]


def test_ficha_fica_no_navegador_que_comecou_ate_ele_sumir(setup, db):
    # 12/10: Edge e Chrome escutando; as vistas do Maracujá pularam de navegador e perderam a conversa do personagem.
    client, edge = setup
    chrome = FakeExtension(client, origin="chrome-extension://" + "c" * 32)
    chrome_id = chrome.pair(client.post("/api/flow-ponte/codigo").json()["code"]).json()["link_id"]
    made = sheet(client, views=["frente", "close"])
    front = nxt(edge)["task"]
    assert deliver(edge, front, png(9, 16, (10, 20, 30))).status_code == 200
    edge.beat()
    chrome.beat()
    waiting = nxt(chrome)
    assert waiting["action"] == "wait" and "para este navegador" in waiting["reason"]
    close = nxt(edge)
    assert close["action"] == "send" and close["task"]["view"] == "close"
    fail(edge, close["task"], "erro")
    # O Edge some (sem batimento há mais de OWNER_GONE_MINUTES): o Chrome assume para a ficha não parar.
    with db.transaction() as conn:
        conn.execute("UPDATE bridge_links SET last_seen_at = '2026-01-01T00:00:00.000Z' WHERE id != ?", (chrome_id,))
    taken = nxt(chrome)
    assert taken["action"] == "send" and taken["task"]["sheet_id"] == made["id"]


def test_dono_mudado_para_flow_nao_prende_ficha_com_batimento_ativo(setup):
    client, edge = setup
    edge_id = client.get("/api/flow-ponte").json()["links"][0]["id"]
    chrome = FakeExtension(client, origin="chrome-extension://" + "c" * 32)
    chrome.pair(client.post("/api/flow-ponte/codigo").json()["code"])
    made = sheet(client, views=["frente", "close"])
    front = nxt(edge)["task"]
    assert deliver(edge, front, image_for(front)).status_code == 200
    assert client.put(f"/api/flow-ponte/vinculos/{edge_id}/papel", json={"role": "flow"}).status_code == 204
    edge.beat()
    assert nxt(edge)["action"] == "wait"
    taken = nxt(chrome)
    assert taken["action"] == "send"
    assert taken["task"]["sheet_id"] == made["id"]
    assert taken["task"]["view"] == "close"


def test_dono_que_assumiu_ficha_permanece_dono_quando_primeiro_volta(setup, db):
    client, edge = setup
    edge_id = client.get("/api/flow-ponte").json()["links"][0]["id"]
    chrome = FakeExtension(client, origin="chrome-extension://" + "c" * 32)
    chrome.pair(client.post("/api/flow-ponte/codigo").json()["code"])
    made = sheet(client, views=["frente", "close", "expressao-alegria"])
    front = nxt(edge)["task"]
    assert deliver(edge, front, image_for(front)).status_code == 200
    with db.transaction() as conn:
        conn.execute("UPDATE bridge_links SET last_seen_at = '2026-01-01T00:00:00.000Z' WHERE id = ?", (edge_id,))
    close = nxt(chrome)["task"]
    assert deliver(chrome, close, image_for(close)).status_code == 200
    chrome.beat()
    edge.beat()
    assert nxt(edge)["action"] == "wait"
    taken = nxt(chrome)
    assert taken["action"] == "send"
    assert taken["task"]["sheet_id"] == made["id"]
    assert taken["task"]["view"] == "expressao-alegria"


def test_papeis_filas_independentes_e_vez_global_entre_navegadores(settings, db, store, monkeypatch):
    from test_vez_global_flow import _mundo, _running

    monkeypatch.setattr(gemini_web, "PAUSE_SECONDS", 0)
    client, edge, packs = _mundo(settings, db, store, names=("X01",))
    edge_id = client.get("/api/flow-ponte").json()["links"][0]["id"]
    chrome = FakeExtension(client, origin="chrome-extension://" + "b" * 32)
    paired = chrome.pair(client.post("/api/flow-ponte/codigo").json()["code"]).json()
    chrome_id = paired["link_id"]
    assert client.put(f"/api/flow-ponte/vinculos/{edge_id}/papel", json={"role": "flow", "label": "Edge do Coletex"}).status_code == 204
    assert client.put(f"/api/flow-ponte/vinculos/{chrome_id}/papel", json={"role": "gemini", "label": "Chrome do Coletex"}).status_code == 204
    sheet(client, views=["frente"])
    refused = nxt(edge)
    assert refused["action"] == "wait" and "não está marcado para Gemini" in refused["reason"]
    run = _running(client, edge, packs["X01"])
    # Flow fica em voo no Edge enquanto Gemini recebe trabalho no Chrome.
    video = edge.next()
    assert video["action"] == "send" and video["task"]["run_id"] == run["id"]
    image = nxt(chrome)
    assert image["action"] == "send"
    for path in ("proxima", "pacotes/proxima", "trocas/proxima"):
        refused = chrome.post(path).json()
        assert refused["action"] == "wait" and "não está marcado para Flow" in refused["reason"]
    step = {"t": "2026-10-11T20:00:00Z", "passo": "gerando imagem", "account": 3}
    assert chrome.post(f"gemini/pedidos/{image['task']['id']}/passos", step).status_code == 204
    chrome.post("batimento", {"flow_open": False, "extension_version": "teste", "navegador": "Chrome"})
    edge.post("batimento", {"flow_open": True, "extension_version": "teste", "navegador": "Edge", "conta_flow": {"indice": 1}, "flow_project": edge.flow_project})
    links = {link["id"]: link for link in client.get("/api/flow-ponte").json()["links"]}
    assert links[chrome_id]["browser"] == "Chrome" and links[chrome_id]["conta_gemini"] == 3
    assert "Gemini: gerando" in links[chrome_id]["activity"] and "Flow:" in links[edge_id]["activity"]
    assert client.put(f"/api/flow-ponte/vinculos/{chrome_id}/papel", json={"role": "both"}).status_code == 204
    chrome.beat()  # agora atende também o Flow, com o projeto escolhido aberto no cenário simulado
    # “Os dois” não pega uma segunda imagem nem duplica o Flow já reservado ao Edge.
    assert nxt(chrome)["action"] == "wait"
    refused = chrome.post("pacotes/proxima").json()
    assert refused["action"] == "wait"
    deliver(chrome, image["task"], png(8, 14, (77, 88, 99)))
    # Um vínculo “os dois” pode receber cada fila quando livre.
    client.put(f"/api/flow-ponte/vinculos/{edge_id}/papel", json={"role": "both"})
    sheet(client, views=["frente"])
    assert nxt(edge)["action"] == "send"
    assert edge.next()["task"]["attempt_id"] == video["task"]["attempt_id"]


def test_mcp_pede_e_le_resultado_real_da_fila(settings, db, store, monkeypatch):
    import asyncio

    from mcp import Client

    from alterlife.mcp.server import build_server

    monkeypatch.setattr(gemini_web, "PAUSE_SECONDS", 0)
    client = TestClient(create_app(settings), base_url=BASE)
    ext = FakeExtension(client)
    assert ext.pair(client.post("/api/flow-ponte/codigo").json()["code"]).status_code == 201

    async def scenario():
        async with Client(build_server(settings, db=db, store=store)) as mcp:
            result = await mcp.call_tool("request_gemini_image", {
                "name": "MCP", "style": "3D", "description": "Lontra", "reference_base64": base64.b64encode(REF).decode(),
                "agent": "Antigravity", "views": ["frente"], "model": "3.5 Flash Lite", "level": "min",
            })
            assert not result.is_error, result.content
            made = result.structured_content
            assert "Antigravity" in made["requested_by"] and made["requested_by"] != settings.reviewer_name
            task = nxt(ext)["task"]
            assert task["model"] == "3.5 Flash Lite" and task["level_label"] == "Mín."
            done = deliver(ext, task, png(8, 14, (41, 42, 43))).json()
            result = await mcp.call_tool("get_gemini_image_result", {"sheet_id": made["id"]})
            assert not result.is_error, result.content
            assert result.structured_content["candidate_id"] == done["candidate_id"]
            assert result.structured_content["state"] == "done"
            assert client.get(result.structured_content["requests"][0]["image_url"]).status_code == 200

    asyncio.run(scenario())


def test_prompts_visuais_sem_notas_e_sem_contradizer_identidade(setup):
    client, ext = setup
    style = "fruta viva 3D (vinil fosco) / massinha (elenco 02/10) [lote interno]"
    made = sheet(client, style=style, description="Maracujá")
    front = nxt(ext)["task"]
    assert "elenco" not in front["prompt"] and "lote interno" not in front["prompt"]
    assert "(vinil fosco)" in front["prompt"] and "ESTILO visual" in front["prompt"]
    assert "o personagem é outro" in front["prompt"] and "sem copiar" not in front["prompt"]
    deliver(ext, front, png(8, 14, (1, 30, 40)))
    prompts = [front["prompt"]]
    for i, view in enumerate(VIEWS[1:], 2):
        task = nxt(ext)["task"]
        assert task["view"] == view and task["references"] == []
        assert task["conversation_url"] == f"https://gemini.google.com/u/0/app/{made['id']}"
        assert "mesmo personagem" in task["prompt"] and task["prompt"].startswith("Agora")
        assert "exatamente" not in task["prompt"] and "Maracujá" not in task["prompt"]
        assert "ESTILO visual" not in task["prompt"] and "aprovad" not in task["prompt"]
        assert "original" not in task["prompt"] and "personagem é outro" not in task["prompt"]
        prompts.append(task["prompt"])
        result = deliver(ext, task, image_for(task, i)).json()
    candidate = client.get(f"/api/candidatos/{result['candidate_id']}").json()
    asked = [v["prompt"] for v in candidate["views"] if not v["prompt"].startswith("recorte da folha")]
    assert sorted(asked) == sorted(prompts)
    assert candidate["prompt"] == front["prompt"]
    no_ref = sheet(client, reference_base64=None, views=["frente"])
    task = nxt(ext)["task"]
    assert task["sheet_id"] == no_ref["id"] and task["references"] == []
    assert "anexada" not in task["prompt"] and "ESTILO visual" not in task["prompt"]
    result = deliver(ext, task, png(8, 14, (50, 60, 70))).json()
    candidate = client.get(f"/api/candidatos/{result['candidate_id']}").json()
    assert candidate["reference"]["url"] is None


def test_recusa_para_fila_preserva_resposta_e_so_reenvia_texto_revisado(setup):
    client, ext = setup
    made = sheet(client, views=["frente", "costas", "close"])
    front = nxt(ext)["task"]
    deliver(ext, front, png(8, 14, (21, 22, 23)))
    task = nxt(ext)["task"]
    refusal = "Não consigo gerar a imagem: políticas de fornecedores de conteúdo terceirizados. " + "Detalhe. " * 120
    answer = ext.post(f"gemini/pedidos/{task['id']}/falha", {
        "kind": "recusa", "message": refusal, "account": 0, "conversation_url": task["conversation_url"],
    })
    assert answer.json()["state"] == "refused"
    assert nxt(ext)["action"] == "wait"
    saved = client.get(f"{gemini_web.SHEETS_PATH}/{made['id']}").json()
    assert saved["requests"][1]["refusal_text"] == refusal
    assert saved["requests"][1]["prompt"] == task["prompt"]
    path = f"/api/gemini-web/pedidos/{task['id']}/prompt"
    assert client.put(path, json={"prompt": " \n " + task["prompt"]}).status_code == 422
    revised = "Mostre o mesmo Maracujá de costas, com roupa, proporções, cores, fundo e luz idênticos."
    assert client.put(path, json={"prompt": revised}).status_code == 200
    resumed = nxt(ext)["task"]
    assert resumed["id"] == task["id"] and resumed["prompt"] == revised
    assert resumed["conversation_url"] == task["conversation_url"] and resumed["references"] == []
    deliver(ext, resumed, png(8, 14, (24, 25, 26)))
    last = nxt(ext)["task"]
    assert last["view"] == "close"
    result = deliver(ext, last, png(8, 8, (27, 28, 29))).json()
    candidate = client.get(f"/api/candidatos/{result['candidate_id']}").json()
    assert candidate["views"][1]["prompt"] == revised
    saved = client.get(f"{gemini_web.SHEETS_PATH}/{made['id']}").json()
    assert saved["requests"][0]["attempts"] == 1
    assert saved["requests"][1]["prompt_history"][-1]["refusal_text"] == refusal


def test_variacao_continua_conversa_e_referencia_identifica_original_antigo(setup):
    client, ext = setup
    made = sheet(client, views=["frente"])
    result = deliver(ext, nxt(ext)["task"], png(8, 14, (70, 10, 10))).json()
    original = result["candidate_id"]
    url = f"https://gemini.google.com/u/0/app/{made['id']}"
    for index in range(2):
        answer = client.post(gemini_web.VARIATION_PATH, json={"candidate_id": original, "comment": "deixe o nariz ainda maior"})
        assert answer.status_code == 201
        task = nxt(ext)["task"]
        assert task["conversation_url"] == url
        assert "deixe o nariz ainda maior" in task["prompt"] and "Crie um" not in task["prompt"]
        if index == 0:
            assert task["references"] == []
        else:
            assert task["references"][0]["sha256"] == hashlib.sha256(png(8, 14, (70, 10, 10))).hexdigest()
        result = deliver(ext, task, png(8, 14, (71 + index, 10, 10)), conversation=url).json()
        candidate = client.get(f"/api/candidatos/{result['candidate_id']}").json()
        assert candidate["variation_of"] == original and candidate["state"] == "pending"
        assert candidate["prompt"] == task["prompt"] and len(candidate["views"]) == 1
    saved = client.get(f"{gemini_web.SHEETS_PATH}/{made['id']}").json()
    assert saved["conversation_images"] == 3


def test_conversa_renova_depois_de_doze_imagens_com_frente_do_candidato(setup):
    client, ext = setup
    made = sheet(client, views=["frente"])
    url = f"https://gemini.google.com/u/0/app/{made['id']}"
    result = deliver(ext, nxt(ext)["task"], png(8, 14, (90, 10, 10))).json()
    candidate_id = result["candidate_id"]
    for index in range(1, 13):
        assert client.post(gemini_web.VARIATION_PATH, json={"candidate_id": candidate_id, "comment": f"nariz {index}"}).status_code == 201
        task = nxt(ext)["task"]
        if index < 12:
            assert task["conversation_url"] == url and task["references"] == []
        else:
            assert task["conversation_url"] is None and len(task["references"]) == 1
            url = "https://gemini.google.com/u/0/app/renovada"
        result = deliver(ext, task, png(8, 14, (90 + index, 10, 10)), conversation=url).json()
        candidate_id = result["candidate_id"]
    saved = client.get(f"{gemini_web.SHEETS_PATH}/{made['id']}").json()
    assert saved["conversation_url"] == url and saved["conversation_images"] == 1


def test_recuperacao_de_identidade_e_falha_preservam_prompt_efetivo(setup):
    client, ext = setup
    made = sheet(client, views=["frente", "costas"])
    image = png(8, 14, (101, 20, 30))
    deliver(ext, nxt(ext)["task"], image)
    task = nxt(ext)["task"]
    prepared = ext.post(f"gemini/pedidos/{task['id']}/preparar", {"recover_identity": True}).json()
    assert prepared["references"][0]["sha256"] == hashlib.sha256(image).hexdigest()
    assert "só para manter a identidade" in prepared["prompt"] and "idêntic" not in prepared["prompt"]
    saved = client.get(f"{gemini_web.SHEETS_PATH}/{made['id']}").json()
    assert saved["requests"][1]["prompt"] == prepared["prompt"]
    fail(ext, task, "erro")
    repeated = nxt(ext)["task"]
    assert repeated["conversation_url"] is None
    assert repeated["references"][0]["sha256"] == hashlib.sha256(image).hexdigest()
    assert repeated["prompt"] == prepared["prompt"]


def test_preview_coincide_com_pedido_e_url_invalida_nao_vincula_resultado(setup):
    client, ext = setup
    body = {"kind": "character", "style": "3D (elenco 02/10)", "description": "Maracujá", "has_reference": False}
    preview = client.post(gemini_web.SHEETS_PATH + "/preview", json=body).json()
    made = sheet(client, style=body["style"], description=body["description"], reference_base64=None)
    assert [r["prompt"] for r in made["requests"]] == [r["prompt"] for r in preview["requests"]]
    task = nxt(ext)["task"]
    image = png(8, 14, (102, 30, 40))
    assert deliver(ext, task, image, conversation="https://example.org/app/abc").status_code == 422
    assert client.get(f"{gemini_web.SHEETS_PATH}/{made['id']}").json()["requests"][0]["state"] == "sending"
    assert deliver(ext, task, image, conversation="https://gemini.google.com/app/abc").status_code == 200
    assert client.get(f"{gemini_web.SHEETS_PATH}/{made['id']}").json()["conversation_url"] == "https://gemini.google.com/u/0/app/abc"


def test_variacoes_de_candidato_importado_reusam_conversa_criada_na_primeira_edicao(setup):
    client, ext = setup
    original = send(client, gemini_package()).json()["results"][0]["candidate"]["id"]
    url = "https://gemini.google.com/u/0/app/importado"
    for index in range(2):
        made = client.post(gemini_web.VARIATION_PATH, json={"candidate_id": original, "comment": f"ajuste {index}"}).json()
        task = nxt(ext)["task"]
        assert task["sheet_id"] == made["id"]
        assert task["conversation_url"] == (None if index == 0 else url)
        assert len(task["references"]) == 1
        result = deliver(ext, task, png(8, 14, (200 + index, 30, 30)), conversation=url).json()
        assert client.get(f"/api/candidatos/{result['candidate_id']}").json()["variation_of"] == original


def test_reanexar_frente_por_revisao_explicita_sem_abandonar_conversa(setup):
    client, ext = setup
    made = sheet(client, views=["frente", "costas"])
    front_image = png(8, 14, (210, 30, 30))
    deliver(ext, nxt(ext)["task"], front_image)
    back = made["requests"][1]
    answer = client.put(f"/api/gemini-web/pedidos/{back['id']}/prompt",
                        json={"prompt": back["prompt"], "recover_identity": True})
    assert answer.status_code == 200
    task = nxt(ext)["task"]
    assert task["conversation_url"] == f"https://gemini.google.com/u/0/app/{made['id']}"
    assert task["references"][0]["sha256"] == hashlib.sha256(front_image).hexdigest()
    assert task["prompt"].startswith("A imagem anexada é a frente deste personagem, só para manter a identidade")
