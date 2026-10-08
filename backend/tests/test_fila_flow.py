"""Fila de imagens no Flow pela extensão adaptada — contrato com extensão e Flow SIMULADOS (sem conta nem crédito).

A "extensão" aqui é um cliente HTTP com a origem chrome-extension:// e o token do vínculo; o "Flow" é uma lista de
mídias em memória. Nada aqui fala com o Google. Cobre: vínculo e origem; conferência de referências (miniaturas,
ausência de arquivo, várias referências, frame só como enquadramento); prompt multilinha como um item; revisões
desatualizadas antes e durante; mídia concorrente; download/importação recusados; parar, reiniciar e entrega
duplicada sem reenvio nem importação dupla; nomes e IDs; aprovação sempre humana.
"""

from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.flow_queue import FlowCandidate
from alterlife.domain.library import ReferenceAttach
from alterlife.domain.models import Decision, SubjectType
from alterlife.domain.prompts import PromptFieldsPatch
from alterlife.library.service import attach_reference, record_library_decision, upload_reference_image
from alterlife.production.queue import classify_candidates, prompt_key
from alterlife.prompts.package_text import INPUTS_PREFIX
from alterlife.prompts.service import get_prompt, update_prompt
from test_biblioteca import png
from test_prompts import _criar_aprovado, _entidade, piloto  # noqa: F401 - fixture

BASE = "http://127.0.0.1:8742"
EXT = "chrome-extension://" + "a" * 32
OTHER_EXT = "chrome-extension://" + "b" * 32
PAGE = "http://127.0.0.1:8742"
# Projeto do Flow escolhido ao iniciar a fila e aberto no Flow simulado.
FLOW_PROJECT = "11111111-2222-3333-4444-555555555555"


def _ref(db, store, project, entity_name, color):
    entity = _entidade(db, store, project, entity_name)
    asset = upload_reference_image(db, store, project, png(16, 16, color)).asset
    ref = attach_reference(
        db, store, entity.id, ReferenceAttach(asset_id=asset.id, caption=f"{entity_name} frente")
    )
    record_library_decision(
        db, store, SubjectType.LIBRARY_REFERENCE, ref.id, ref.revision, Decision.APPROVED, "Coletex"
    )
    return asset


@pytest.fixture
def cena(settings, db, store, piloto):  # noqa: F811
    """Bloco 01: 6 verde + 7 dourado (2 referências). Bloco 02: 7 dourado (1 referência). Prompts aprovados."""
    six = _ref(db, store, piloto, "6 verde", (200, 30, 30))
    seven = _ref(db, store, piloto, "7 dourado", (30, 30, 200))
    p1 = _criar_aprovado(db, store, piloto, 1)
    p2 = _criar_aprovado(db, store, piloto, 2)
    client = TestClient(create_app(settings), base_url=BASE)
    return client, piloto, {"six": six, "seven": seven}, (p1, p2)


class FakeFlow:
    """Projeto do Flow em memória: cada envio gera ``per_request`` imagens de um pedido (workflow)."""

    def __init__(self, project: str = FLOW_PROJECT) -> None:
        self.project = project
        self.media: list[dict] = []
        self.sent: list[dict] = []

    def submit(self, text: str, attached: list[str], *, per_request: int = 2, delay_s: int = 3) -> str:
        workflow = str(uuid.uuid4())
        self.sent.append({"text": text, "attached": attached, "workflow": workflow})
        when = (datetime.now(UTC) + timedelta(seconds=delay_s)).isoformat()
        for _ in range(per_request):
            self.media.append(
                {"name": str(uuid.uuid4()), "kind": "image", "prompt": text, "create_time": when,
                 "workflow_id": workflow, "bytes": png(32, 18, (len(self.media) * 20 % 255, 90, 160))}
            )  # fmt: skip
        return workflow

    def names(self) -> list[str]:
        return [m["name"] for m in self.media]

    def candidates(self) -> list[dict]:
        return [
            {k: m[k] for k in ("name", "kind", "prompt", "create_time", "workflow_id")} for m in self.media
        ]

    def file(self, name: str) -> bytes:
        return next(m["bytes"] for m in self.media if m["name"] == name)


class FakeExtension:
    def __init__(
        self,
        client: TestClient,
        token: str | None = None,
        origin: str = EXT,
        flow_project: str | None = FLOW_PROJECT,
    ) -> None:
        self.client = client
        self.origin = origin
        self.token = token
        self.flow_project = flow_project  # o projeto aberto na aba do Flow (vai no batimento)

    def headers(self, **extra) -> dict:
        h = {"origin": self.origin, **extra}
        if self.token:
            h["authorization"] = f"Bearer {self.token}"
        return h

    def pair(self, code: str):
        response = self.client.post("/api/ponte/vincular", json={"code": code}, headers=self.headers())
        if response.status_code == 201:
            self.token = response.json()["token"]
        return response

    def post(self, path: str, body=None, **kw):
        return self.client.post(
            f"/api/ponte/{path}", json=body, headers=self.headers(**kw.pop("headers", {})), **kw
        )

    def beat(self) -> None:
        body = {"flow_open": self.flow_project is not None, "flow_project": self.flow_project,
                "extension_version": "1.5.3-alterlife.1"}  # fmt: skip
        assert self.post("batimento", body).status_code == 204

    def next(self) -> dict:
        self.beat()  # como o painel: batimento antes de pedir a próxima tarefa
        response = self.post("proxima")
        assert response.status_code == 200, response.text
        return response.json()

    def event(self, attempt: str, state: str, **data) -> dict:
        response = self.post(f"tentativas/{attempt}/eventos", {"state": state, **data})
        assert response.status_code == 200, response.text
        return response.json()

    def reference(self, url: str):
        return self.client.post(url, headers=self.headers())

    def attach_all(self, task: dict) -> list[dict]:
        attached = []
        for ref in task["references"]:
            data = self.reference(ref["url"])
            assert data.status_code == 200, data.text
            attached.append({"index": ref["index"], "sha256": hashlib.sha256(data.content).hexdigest()})
        return attached

    def send(self, task: dict, flow: FakeFlow, **submit) -> str:
        """Caminho normal: anexa, confirma, avisa o envio (com a linha de base) e envia no Flow simulado."""
        attempt = task["attempt_id"]
        assert self.event(attempt, "attaching")["ok"]
        ready = self.event(attempt, "ready_to_send", attached=self.attach_all(task))
        assert ready["ok"], ready
        sending = self.event(attempt, "sending", flow_project=flow.project, baseline=flow.names())
        assert sending["ok"], sending
        flow.submit(task["text"], [r["sha256"] for r in task["references"]], **submit)
        assert self.event(attempt, "sent")["ok"]
        return attempt

    def candidates(self, attempt: str, flow: FakeFlow, final: bool = False) -> dict:
        response = self.post(
            f"tentativas/{attempt}/candidatos", {"candidates": flow.candidates(), "final": final}
        )
        assert response.status_code == 200, response.text
        return response.json()

    def deliver(self, attempt: str, name: str, data: bytes):
        return self.client.post(
            f"/api/ponte/tentativas/{attempt}/arquivos", content=data,
            headers=self.headers(**{"x-midia-flow": name, "content-type": "application/octet-stream"}),
        )  # fmt: skip

    def finish(self, attempt: str) -> dict:
        response = self.post(f"tentativas/{attempt}/concluir")
        assert response.status_code == 200, response.text
        return response.json()


def _linked(client) -> FakeExtension:
    code = client.post("/api/flow-ponte/codigo", headers={"origin": PAGE}).json()["code"]
    ext = FakeExtension(client)
    assert ext.pair(code).status_code == 201
    return ext


def _run(client, project, blocks, **extra) -> dict:
    created = client.post(f"/api/projects/{project}/flow-fila", json={"block_ids": blocks, **extra})
    assert created.status_code == 201, created.text
    return created.json()


def _start(client, run, transport="extension", flow_project=FLOW_PROJECT) -> dict:
    started = client.post(
        f"/api/flow-filas/{run['id']}/acao",
        json={"action": "start", "expected_revision": run["revision"], "confirm_spend": True,
              "transport": transport, "flow_project": flow_project},
    )  # fmt: skip
    assert started.status_code == 200, started.text
    return started.json()


def _current(client, project) -> dict:
    return client.get(f"/api/projects/{project}/flow-fila").json()


def _blocks(prompts) -> list[str]:
    return [p.block_id for p in prompts]


# ------------------------------------------------------------------ vínculo e origem


def test_vinculo_por_codigo_e_origem_limitada(cena):
    client, project, _, _ = cena
    assert (
        client.post("/api/ponte/vincular", json={"code": "ABCD-EFGH"}, headers={"origin": PAGE}).status_code
        == 403
    )
    assert client.post("/api/ponte/proxima", headers={"origin": "https://evil.example"}).status_code == 403
    code = client.post("/api/flow-ponte/codigo").json()["code"]
    assert len(code) == 9 and code[4] == "-"
    page_try = client.post("/api/ponte/vincular", json={"code": code}, headers={"origin": PAGE})
    assert page_try.status_code == 403  # página não vira extensão
    ext = FakeExtension(client)
    assert ext.pair(code.lower().replace("-", "")).status_code == 201
    assert FakeExtension(client).pair(code).json()["detail"]["code"] == "pairing_invalid"  # uso único

    # Token certo, origem de outra extensão: recusado. Sem token: recusado.
    assert FakeExtension(client, ext.token, OTHER_EXT).post("proxima").status_code == 401
    assert FakeExtension(client).post("proxima").status_code == 401
    # A extensão não alcança o resto da API, nem para ler.
    assert client.get(f"/api/projects/{project}", headers={"origin": EXT}).status_code == 403
    assert (
        client.post(
            f"/api/projects/{project}/flow-fila", json={"block_ids": []}, headers={"origin": EXT}
        ).status_code
        == 403
    )

    status = client.get("/api/flow-ponte").json()
    assert status["available"] is False and status["links"][0]["last_seen_at"] is None
    beat = ext.post(
        "batimento", {"flow_open": True, "flow_project": "x", "extension_version": "1.5.3-alterlife.1"}
    )
    assert beat.status_code == 204
    status = client.get("/api/flow-ponte").json()
    assert status["available"] is True and status["flow_open"] is True
    assert status["links"][0]["extension_version"] == "1.5.3-alterlife.1"
    assert client.delete(f"/api/flow-ponte/vinculos/{status['links'][0]['id']}").status_code == 204
    assert ext.post("proxima").status_code == 401


def test_codigo_vencido_nao_vincula(cena, db):
    from alterlife.production import bridge

    client, *_ = cena
    old = bridge.create_pairing_code(db, now=datetime.now(UTC) - timedelta(minutes=30))
    assert FakeExtension(client).pair(old.code).json()["detail"]["code"] == "pairing_invalid"


BATIDA = {"flow_open": True, "flow_project": "proj-abc", "extension_version": "1.5.3-alterlife.1"}


def _pedir(client, origin=EXT):
    response = client.post("/api/ponte/pedidos", json={"label": "AlterLife Flow"}, headers={"origin": origin})
    assert response.status_code == 202, response.text
    return response.json()


def _buscar(client, pedido, origin=EXT, secret=None):
    return client.post(
        f"/api/ponte/pedidos/{pedido['request_id']}/token",
        json={"secret": secret or pedido["secret"]},
        headers={"origin": origin},
    )


def test_outra_extensao_nao_se_vincula_sem_autorizacao(cena):
    """Inverte a sonda da revisão de bf35a4a: só o rótulo, sem código, não rende token nem batimento."""
    client, *_ = cena
    sem_codigo = client.post(
        "/api/ponte/vincular", json={"label": "Extensão independente"}, headers={"origin": OTHER_EXT}
    )
    assert sem_codigo.status_code == 422
    assert "token" not in sem_codigo.text
    pedido = _pedir(client, OTHER_EXT)
    assert "token" not in pedido
    assert _buscar(client, pedido, OTHER_EXT).json() == {"state": "pending", "link_id": None, "token": None}
    batida = client.post("/api/ponte/batimento", json=BATIDA, headers={"origin": OTHER_EXT})
    assert batida.status_code == 401
    assert client.get("/api/flow-ponte").json()["links"] == []


def test_pedido_autorizado_no_estudio_vincula_a_extensao_exata_uma_vez(cena):
    client, *_ = cena
    pedido = _pedir(client)
    status = client.get("/api/flow-ponte").json()
    assert [(r["id"], r["extension_id"], r["check_code"]) for r in status["requests"]] == [
        (pedido["request_id"], "a" * 32, pedido["check_code"])
    ]
    assert client.post(f"/api/flow-ponte/pedidos/{pedido['request_id']}/autorizar").status_code == 200
    # Outra extensão com o segredo certo, ou a mesma com segredo errado: nada.
    assert _buscar(client, pedido, OTHER_EXT).json()["detail"]["code"] == "pairing_invalid"
    assert _buscar(client, pedido, secret="x" * 43).json()["detail"]["code"] == "pairing_invalid"
    entregue = _buscar(client, pedido)
    assert entregue.status_code == 200 and entregue.json()["state"] == "approved"
    ext = FakeExtension(client, entregue.json()["token"], EXT)
    assert ext.post("batimento", BATIDA).status_code == 204
    # Repetir o desafio não gera outro token.
    assert _buscar(client, pedido).json()["detail"]["code"] == "pairing_invalid"
    status = client.get("/api/flow-ponte").json()
    assert status["requests"] == [] and [link["origin"] for link in status["links"]] == [EXT]
    # O token dessa extensão não serve para outra origem.
    assert (
        FakeExtension(client, entregue.json()["token"], OTHER_EXT).post("batimento", BATIDA).status_code
        == 401
    )


def test_pedido_recusado_ou_vencido_nao_vincula(cena, db):
    from alterlife.production import bridge

    client, *_ = cena
    recusado = _pedir(client)
    assert client.post(f"/api/flow-ponte/pedidos/{recusado['request_id']}/recusar").status_code == 204
    assert _buscar(client, recusado).json()["detail"]["code"] == "pairing_invalid"
    assert client.post(f"/api/flow-ponte/pedidos/{recusado['request_id']}/autorizar").status_code == 404

    velho = bridge.request_pairing(db, origin=EXT, now=datetime.now(UTC) - timedelta(minutes=30))
    assert client.post(f"/api/flow-ponte/pedidos/{velho.request_id}/autorizar").status_code == 404
    assert _buscar(client, velho.model_dump()).json()["detail"]["code"] == "pairing_invalid"
    assert client.get("/api/flow-ponte").json()["requests"] == []


def test_extensao_ou_pagina_nao_autoriza_o_proprio_pedido(cena):
    client, *_ = cena
    pedido = _pedir(client, OTHER_EXT)
    rota = f"/api/flow-ponte/pedidos/{pedido['request_id']}/autorizar"
    assert client.post(rota, headers={"origin": OTHER_EXT}).status_code == 403
    assert client.post(rota, headers={"origin": "https://exemplo.com"}).status_code == 403
    assert _buscar(client, pedido, OTHER_EXT).json()["state"] == "pending"
    # Página comum não pede vínculo nem busca token.
    assert client.post("/api/ponte/pedidos", json={}, headers={"origin": PAGE}).status_code == 403


def test_pedidos_em_aberto_sao_limitados(cena):
    from alterlife.production.bridge import MAX_OPEN_REQUESTS

    client, *_ = cena
    for i in range(MAX_OPEN_REQUESTS + 3):
        _pedir(client, "chrome-extension://" + "abcdefghijklmnop"[i] * 32)
    _pedir(client)
    _pedir(client)  # a mesma extensão pedindo de novo substitui o pedido anterior
    requests = client.get("/api/flow-ponte").json()["requests"]
    assert len(requests) == MAX_OPEN_REQUESTS
    assert [r["origin"] for r in requests].count(EXT) == 1


# ------------------------------------------------------------------ conferência


def test_conferencia_mostra_referencias_e_bloqueia_o_que_falta(cena, db, store):
    client, project, assets, (p1, p2) = cena
    checked = client.post(
        f"/api/projects/{project}/flow-fila/conferencia", json={"block_ids": _blocks((p2, p1))}
    )
    assert checked.status_code == 200, checked.text
    one, two = checked.json()
    assert one["block_position"] == 1 and one["ok"] is True and two["ok"] is True
    assert [(r["entity_name"], r["role"], r["variant_name"], r["file_ok"]) for r in one["references"]] == [
        ("6 verde", "character", "Antes da transformação", True),
        ("7 dourado", "character", "Roupas rústicas", True),
    ]
    assert (
        one["references"][0]["asset_id"] == assets["six"].id
        and one["references"][0]["sha256"] == assets["six"].sha256
    )
    assert one["composition_frame_asset_id"] is not None
    assert any("enquadramento" in w and "não vai ao Flow" in w for w in one["warnings"])
    assert any("Cartaz WANTED" in w and "só pela descrição" in w for w in one["warnings"])

    # Arquivo da referência some → bloqueado, com o caminho para resolver; criar a fila é recusado.
    with db.read() as conn:
        relative = conn.execute(
            "SELECT relative_path FROM assets WHERE id = ?", (assets["seven"].id,)
        ).fetchone()[0]
    (store.project_dir(project) / relative).unlink()
    checked = client.post(
        f"/api/projects/{project}/flow-fila/conferencia", json={"block_ids": _blocks((p1, p2))}
    ).json()
    assert all(not c["ok"] for c in checked)
    assert any("sumiu da pasta do projeto" in p for p in checked[1]["problems"])
    refused = client.post(f"/api/projects/{project}/flow-fila", json={"block_ids": _blocks((p1, p2))})
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "items_blocked"
    assert client.get(f"/api/projects/{project}/flow/exports").json() == []  # nada exportado


def test_personagem_sem_imagem_e_limite_de_referencias(settings, db, store, piloto):  # noqa: F811
    _ref(db, store, piloto, "6 verde", (1, 2, 3))
    p3 = _criar_aprovado(db, store, piloto, 3)  # 6 verde (com imagem) + 7 dourado (sem imagem)
    client = TestClient(create_app(settings), base_url=BASE)
    item = client.post(
        f"/api/projects/{piloto}/flow-fila/conferencia", json={"block_ids": [p3.block_id]}
    ).json()[0]
    assert item["ok"] is False
    assert any("“7 dourado”" in p and "não tem imagem de referência aprovada" in p for p in item["problems"])

    for color in ((4, 5, 6), (7, 8, 9)):
        _ref(db, store, piloto, "6 verde", color)
    _ref(db, store, piloto, "7 dourado", (9, 9, 9))
    p4 = _criar_aprovado(db, store, piloto, 4)
    # 4 imagens no elenco: a escolha automática leva 4 (o maior número confirmado em vídeo), uma de cada personagem
    # primeiro. A fila envia IMAGENS (6 confirmadas em 03/10/2026, sem máximo conhecido): as 4 vão, nada fica de fora.
    assert len(p4.flow_references) == 4 and p4.flow_references_auto is True
    assert [r.entity_name for r in p4.flow_references][:2] == ["6 verde", "7 dourado"]
    # Na cena 04 o 7 usa “Roupas rústicas”, sem imagem própria: a imagem principal vai só como apoio de identidade.
    assert p4.flow_references[1].role_label.startswith("Apoio de identidade: 7 dourado")
    item = client.post(
        f"/api/projects/{piloto}/flow-fila/conferencia", json={"block_ids": [p4.block_id]}
    ).json()[0]
    assert not any("Ficaram fora deste pedido de imagem" in w for w in item["warnings"]), item["warnings"]
    assert len(item["references"]) == 4 and item["ok"] is True, item["problems"]


def test_escolher_ate_tres_imagens_para_o_flow_com_funcao(settings, db, store, piloto):  # noqa: F811
    for color in ((1, 2, 3), (4, 5, 6)):
        _ref(db, store, piloto, "6 verde", color)
    _ref(db, store, piloto, "7 dourado", (9, 9, 9))
    prompt = _criar_aprovado(db, store, piloto, 4)
    ids = {(r.entity_name, r.sha256): r.reference_id for r in prompt.flow_references}
    seven = next(i for (name, _), i in ids.items() if name == "7 dourado")
    client = TestClient(create_app(settings), base_url=BASE)
    url = f"/api/prompts/{prompt.id}/flow-references"
    too_many = client.put(
        url, json={"expected_revision": prompt.revision, "reference_ids": list(ids.values()) + ["x"]}
    )
    assert too_many.status_code == 422
    unknown = client.put(url, json={"expected_revision": prompt.revision, "reference_ids": ["nao-existe"]})
    assert unknown.status_code == 422 and unknown.json()["detail"]["code"] == "flow_reference_unknown"
    chosen = client.put(url, json={"expected_revision": prompt.revision, "reference_ids": [seven]})
    assert chosen.status_code == 200, chosen.text
    view = chosen.json()
    # Revisão nova: a aprovação anterior fica desatualizada; é preciso aprovar de novo.
    assert view["revision"] == prompt.revision + 1 and view["review"]["state"] == "stale"
    assert view["flow_references_auto"] is False
    assert [(r["entity_name"], r["role_label"]) for r in view["flow_references"]] == [
        (
            "7 dourado",
            "Apoio de identidade: 7 dourado — imagem da aparência principal, não da aparência “Roupas rústicas” "
            "(use só rosto, cores e acabamento)",
        )
    ]
    # As outras imagens continuam na Biblioteca e no elenco.
    cast = client.get(f"/api/projects/{piloto}/prompts").json()["entries"][3]["cast"]
    assert sum(len(c["references"]) for c in cast) >= 3
    back = client.put(url, json={"expected_revision": view["revision"], "reference_ids": None})
    assert back.json()["flow_references_auto"] is True and len(back.json()["flow_references"]) == 3
    history = client.get(f"/api/projects/{piloto}/history").json()
    assert history[0]["event_kind"] == "prompt_flow_references"


# ------------------------------------------------------------------ caminho completo


def test_fila_completa_com_referencias_certas_nomes_e_aprovacao_humana(cena, db):
    client, project, assets, (p1, p2) = cena
    ext = _linked(client)
    flow = FakeFlow()
    run = _run(client, project, _blocks((p1, p2)))
    assert run["status"] == "ready" and [i["item_code"] for i in run["items"]] == ["B01", "B02"]
    assert ext.next()["action"] == "wait"  # criada não anda sozinha
    refused = client.post(
        f"/api/flow-filas/{run['id']}/acao", json={"action": "start", "expected_revision": run["revision"]}
    )
    assert refused.json()["detail"]["code"] == "confirm_spend"
    run = _start(client, run)
    assert run["status"] == "running"

    task = ext.next()
    assert task["action"] == "send"
    t1 = task["task"]
    prompt = get_prompt(db, p1.id)
    # Fila de imagens: o texto para imagem do prompt (sem câmera nem falas), com a linha INPUTS do pacote pela ordem dos
    # anexos (F2-25) logo depois do título; multilinha = um item só, texto exato.
    lines = t1["text"].split("\n")
    assert lines[1].startswith(INPUTS_PREFIX + " Imagem 1: apoio de identidade de 6 verde") and "Imagem 2:" in lines[1]
    assert "\n".join([lines[0], *lines[2:]]) == prompt.image_text
    assert "Câmera" not in t1["text"] and "Falas (pt-BR)" not in t1["text"]
    assert "AL-" not in t1["text"] and t1["export_code"] not in t1["text"]  # identificador fica fora do texto
    assert t1["file_stem"] == f"AL-{run['export_code']}-B01_tentativa1"
    assert (t1["item_code"], t1["prompt_id"], t1["prompt_revision"], t1["attempt_number"]) == (
        "B01",
        p1.id,
        p1.revision,
        1,
    )
    assert [r["sha256"] for r in t1["references"]] == [assets["six"].sha256, assets["seven"].sha256]
    assert (
        ext.next()["task"]["attempt_id"] == t1["attempt_id"]
    )  # pedir de novo antes de enviar: a mesma tentativa

    ext.send(t1, flow)
    decision = ext.candidates(t1["attempt_id"], flow)
    assert decision["decision"] == "download" and len(decision["names"]) == 2
    files = []
    for name in decision["names"]:
        delivered = ext.deliver(t1["attempt_id"], name, flow.file(name))
        assert delivered.status_code == 201, delivered.text
        files.append(delivered.json()["file_name"])
    assert files == [f"{t1['file_stem']}_1.png", f"{t1['file_stem']}_2.png"]
    assert ext.finish(t1["attempt_id"])["state"] == "done"

    t2 = ext.next()["task"]
    assert t2["item_code"] == "B02" and [r["sha256"] for r in t2["references"]] == [assets["seven"].sha256]
    ext.send(t2, flow, per_request=1)
    names = ext.candidates(t2["attempt_id"], flow)["names"]
    assert len(names) == 1  # as mídias da cena anterior estão na linha de base: não contaminam esta
    assert (
        ext.deliver(t2["attempt_id"], names[0], flow.file(names[0])).json()["file_name"]
        == f"{t2['file_stem']}.png"
    )
    assert ext.finish(t2["attempt_id"])["state"] == "done"
    assert ext.next() == {"action": "wait", "reason": "Nada mais para enviar.", "task": None}
    assert _current(client, project)["status"] == "done"
    assert [s["attached"] for s in flow.sent] == [
        [assets["six"].sha256, assets["seven"].sha256],
        [assets["seven"].sha256],
    ]

    results = client.get(f"/api/projects/{project}/flow/results").json()
    assert len(results) == 3
    assert {(r["item_code"], r["association"], r["status"]) for r in results} == {
        ("B01", "matched", "needs_review"), ("B02", "matched", "needs_review"),
    }  # fmt: skip
    assert all("Recuperado pela extensão" in r["association_note"] for r in results)
    # A automação não aprova nada: prompt continua na mesma revisão aprovada; resultados a revisar.
    assert get_prompt(db, p1.id).revision == p1.revision
    view = _current(client, project)
    assert [i["label"] for i in view["items"]] == ["concluído (a revisar)", "concluído (a revisar)"]
    assert view["items"][0]["attempts"][0]["result_ids"] == [
        r["id"] for r in results if r["item_code"] == "B01"
    ]


# ------------------------------------------------------------------ anexos e contaminação


def test_anexo_nao_confirmado_ou_sobrando_nao_envia(cena):
    client, project, assets, (p1, p2) = cena
    ext = _linked(client)
    _start(client, _run(client, project, _blocks((p1, p2))))
    task = ext.next()["task"]
    ext.event(task["attempt_id"], "attaching")
    attached = ext.attach_all(task)
    leftover = attached + [{"index": 9, "sha256": "f" * 64}]  # anexo da cena anterior ainda no editor
    answer = ext.event(task["attempt_id"], "ready_to_send", attached=leftover)
    assert answer["abort"] is True and answer["state"] == "error" and "Nada foi enviado" in answer["message"]
    sending = ext.event(task["attempt_id"], "sending", flow_project="p", baseline=[])
    assert sending["ok"] is False and sending["abort"] is True
    view = _current(client, project)
    assert view["status"] == "paused" and view["items"][0]["attempts"][0]["may_have_spent"] is False
    assert ext.next()["action"] == "wait"


def test_so_uma_referencia_quando_a_cena_pede_duas_nao_envia(cena):
    client, project, _, (p1, _p2) = cena
    ext = _linked(client)
    _start(client, _run(client, project, [p1.block_id]))
    task = ext.next()["task"]
    one = ext.attach_all(task)[:1]
    answer = ext.event(task["attempt_id"], "ready_to_send", attached=one)
    assert answer["abort"] is True and "esperadas 2, confirmadas 1" in answer["message"]


# ------------------------------------------------------------------ revisões desatualizadas


def test_prompt_mudou_antes_do_envio_bloqueia_e_segue(cena, db):
    client, project, _, (p1, p2) = cena
    ext = _linked(client)
    _start(client, _run(client, project, _blocks((p1, p2))))
    update_prompt(db, p1.id, p1.revision, PromptFieldsPatch(camera="Outra câmera."), "Coletex")
    task = ext.next()["task"]
    assert task["item_code"] == "B02"  # B01 ficou bloqueado, sem adaptar o pedido
    b01 = _current(client, project)["items"][0]
    assert b01["state"] == "blocked" and "não é adaptado" in b01["blocked_reason"] and b01["attempts"] == []


def test_prompt_mudou_durante_a_fila(cena, db):
    client, project, _, (p1, p2) = cena
    ext = _linked(client)
    _start(client, _run(client, project, _blocks((p1, p2))))
    task = ext.next()["task"]
    attached = ext.attach_all(task)
    update_prompt(db, p1.id, p1.revision, PromptFieldsPatch(camera="Outra câmera."), "Coletex")
    answer = ext.event(task["attempt_id"], "ready_to_send", attached=attached)
    assert answer["abort"] is True and answer["state"] == "abandoned"
    item = _current(client, project)["items"][0]
    assert item["state"] == "blocked" and item["attempts"][0]["may_have_spent"] is False


def test_prompt_mudou_depois_do_envio_resultado_fica_desatualizado(cena, db):
    client, project, _, (p1, _p2) = cena
    ext = _linked(client)
    flow = FakeFlow()
    _start(client, _run(client, project, [p1.block_id]))
    task = ext.next()["task"]
    ext.send(task, flow, per_request=1)
    update_prompt(db, p1.id, p1.revision, PromptFieldsPatch(camera="Outra câmera."), "Coletex")
    name = ext.candidates(task["attempt_id"], flow)["names"][0]
    ext.deliver(task["attempt_id"], name, flow.file(name))
    ext.finish(task["attempt_id"])
    result = client.get(f"/api/projects/{project}/flow/results").json()[0]
    assert result["stale"] is True and result["status"] == "needs_review"


# ------------------------------------------------------------------ associação


def test_midia_concorrente_nao_vai_para_o_item_errado(cena):
    client, project, _, (p1, _p2) = cena
    ext = _linked(client)
    flow = FakeFlow()
    flow.submit("pedido manual de outra pessoa", [], per_request=1)  # já existia: linha de base
    _start(client, _run(client, project, [p1.block_id]))
    task = ext.next()["task"]
    ext.send(task, flow, per_request=1)
    flow.submit("outro texto gerado ao mesmo tempo", [], per_request=2)  # concorrente, outro texto
    decision = ext.candidates(task["attempt_id"], flow)
    assert decision["decision"] == "download" and len(decision["names"]) == 1
    assert "2 mídia(s) nova(s) de outro pedido foram ignoradas" in decision["message"]
    mine = decision["names"][0]
    assert next(m for m in flow.media if m["name"] == mine)["prompt"] == task["text"]
    other = next(m["name"] for m in flow.media if m["prompt"] == "outro texto gerado ao mesmo tempo")
    refused = ext.deliver(task["attempt_id"], other, flow.file(other))
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "media_not_assigned"


def test_mesmo_texto_em_dois_pedidos_vira_escolha(cena):
    client, project, _, (p1, _p2) = cena
    ext = _linked(client)
    flow = FakeFlow()
    _start(client, _run(client, project, [p1.block_id]))
    task = ext.next()["task"]
    ext.send(task, flow, per_request=1)
    flow.submit(task["text"], [], per_request=1)  # o mesmo texto enviado de novo por fora
    decision = ext.candidates(task["attempt_id"], flow)
    assert decision["decision"] == "ambiguous" and len(decision["names"]) == 2
    for name in decision["names"]:
        delivered = ext.deliver(task["attempt_id"], name, flow.file(name)).json()
        assert not delivered["file_name"].startswith("AL-")
    assert ext.finish(task["attempt_id"])["state"] == "needs_choice"
    results = client.get(f"/api/projects/{project}/flow/results").json()
    assert all(
        r["association"] == "unassigned" and "escolha o item" in r["association_note"] for r in results
    )
    assert _current(client, project)["status"] == "paused"


def test_classificacao_pura():
    sent = datetime.now(UTC)
    key = prompt_key("Bloco 01\nIdentidade: x")
    mk = lambda name, prompt, wf, dt=1: FlowCandidate(  # noqa: E731
        name=name,
        kind="image",
        prompt=prompt,
        workflow_id=wf,
        create_time=(sent + timedelta(seconds=dt)).isoformat(),
    )
    base = {"baseline": {"old"}, "taken": {"taken"}, "prompt_key_sent": key, "submitted_at": sent.isoformat()}
    # Espaços/linhas diferentes no Flow ainda contam como o mesmo texto.
    verdict, chosen, _ = classify_candidates(candidates=[mk("a", "Bloco 01 Identidade:  x", "w1")], **base)
    assert verdict == "proven" and [c.name for c in chosen] == ["a"]
    assert classify_candidates(candidates=[mk("old", "Bloco 01\nIdentidade: x", "w1")], **base)[0] == "none"
    assert classify_candidates(candidates=[mk("taken", "Bloco 01\nIdentidade: x", "w1")], **base)[0] == "none"
    # Relógio do computador até 2 min adiantado em relação ao Flow: ainda conta; bem antes do envio, não.
    assert (
        classify_candidates(candidates=[mk("r", "Bloco 01\nIdentidade: x", "w1", dt=-60)], **base)[0]
        == "proven"
    )
    assert (
        classify_candidates(candidates=[mk("e", "Bloco 01\nIdentidade: x", "w1", dt=-600)], **base)[0]
        == "none"
    )
    assert (
        classify_candidates(candidates=[mk("n", "Bloco 01\nIdentidade: x", None)], **base)[0] == "ambiguous"
    )
    video = FlowCandidate(name="v", kind="video", prompt="Bloco 01\nIdentidade: x", workflow_id="w")
    assert classify_candidates(candidates=[video], **base)[0] == "none"


# ------------------------------------------------------------------ recusas não viram sucesso


def test_download_ou_importacao_recusados_nao_concluem(cena):
    client, project, _, (p1, p2) = cena
    ext = _linked(client)
    flow = FakeFlow()
    _start(client, _run(client, project, _blocks((p1, p2))))
    task = ext.next()["task"]
    ext.send(task, flow, per_request=2)
    names = ext.candidates(task["attempt_id"], flow)["names"]
    ext.deliver(task["attempt_id"], names[0], flow.file(names[0]))
    finish = ext.finish(task["attempt_id"])  # a segunda não chegou (download falhou na extensão)
    assert finish["ok"] is False and finish["state"] == "error" and "1 de 2" in finish["message"]
    view = _current(client, project)
    assert view["status"] == "paused" and view["items"][0]["label"] == "erro"

    run = _start(client, view)
    task = ext.next()["task"]
    assert task["item_code"] == "B02"
    ext.send(task, flow, per_request=1)
    name = ext.candidates(task["attempt_id"], flow)["names"][0]
    bad = ext.deliver(task["attempt_id"], name, b"<html>erro do Flow</html>")
    assert bad.status_code == 422
    item = _current(client, project)["items"][1]
    assert item["attempts"][0]["state"] == "error" and item["attempts"][0]["stage"] == "importing"
    assert ext.finish(task["attempt_id"])["state"] == "error"
    assert len(client.get(f"/api/projects/{project}/flow/results").json()) == 1
    assert run["status"] == "running"


def test_recuperacao_incompleta_pode_ser_procurada_de_novo_sem_reenviar(cena):
    client, project, _, (p1, _p2) = cena
    ext = _linked(client)
    flow = FakeFlow()
    _start(client, _run(client, project, _blocks((p1,))))
    task = ext.next()["task"]
    attempt = ext.send(task, flow, per_request=2)
    names = ext.candidates(attempt, flow)["names"]
    ext.deliver(attempt, names[0], flow.file(names[0]))
    assert ext.finish(attempt)["state"] == "error"
    view = _current(client, project)
    item = view["items"][0]
    assert "verify" in item["actions"] and item["attempts"][0]["may_have_spent"] is True
    view = client.post(
        f"/api/flow-filas/{view['id']}/itens/{item['id']}/acao",
        json={"action": "verify", "expected_revision": view["revision"]},
    ).json()
    again = ext.next()
    assert again["action"] == "verify" and again["task"]["attempt_id"] == attempt
    pending = ext.candidates(attempt, flow)
    assert pending["names"] == [names[1]] and pending["state"] == "retrieving"
    assert ext.deliver(attempt, names[1], flow.file(names[1])).status_code == 201
    assert ext.finish(attempt)["state"] == "done"
    assert len(flow.sent) == 1  # um único envio
    results = client.get(f"/api/projects/{project}/flow/results").json()
    assert len(results) == 2 and all(
        r["status"] == "needs_review" and r["association"] == "matched" for r in results
    )


# ------------------------------------------------------------------ parar, reiniciar, retomar


def test_reinicio_depois_do_envio_nunca_reenvia(cena, settings):
    client, project, _, (p1, p2) = cena
    ext = _linked(client)
    flow = FakeFlow()
    _start(client, _run(client, project, _blocks((p1, p2))))
    task = ext.next()["task"]
    attempt = task["attempt_id"]
    ext.event(attempt, "attaching")
    ext.event(attempt, "ready_to_send", attached=ext.attach_all(task))
    ext.event(attempt, "sending", flow_project=flow.project, baseline=flow.names())
    # A extensão caiu logo depois de avisar o envio. O estúdio também reinicia.
    client2 = TestClient(create_app(settings), base_url=BASE)
    ext2 = FakeExtension(client2, ext.token)
    again = ext2.next()
    assert again["action"] == "verify" and again["task"]["attempt_id"] == attempt
    assert again["task"]["baseline"] == [] and again["task"]["submitted_at"]
    assert ext2.reference(again["task"]["references"][0]["url"]).status_code == 422  # nada de reanexar
    gave_up = ext2.candidates(attempt, flow, final=True)  # nada apareceu no Flow
    assert gave_up["decision"] == "uncertain"
    view = _current(client2, project)
    assert view["status"] == "paused" and view["items"][0]["actions"] == ["verify", "retry", "skip"]
    assert ext2.next()["action"] == "wait"
    assert len(flow.sent) == 0  # nada foi reenviado

    # A pessoa pede para procurar de novo (sem gastar): o resultado tinha saído.
    flow.submit(task["text"], [], per_request=1)
    view = client2.post(
        f"/api/flow-filas/{view['id']}/itens/{view['items'][0]['id']}/acao",
        json={"action": "verify", "expected_revision": view["revision"]},
    ).json()
    verify = ext2.next()
    assert verify["action"] == "verify" and verify["task"]["attempt_id"] == attempt
    names = ext2.candidates(attempt, flow)["names"]
    first = ext2.deliver(attempt, names[0], flow.file(names[0]))
    duplicate = ext2.deliver(attempt, names[0], flow.file(names[0]))  # entrega repetida
    assert first.status_code == 201 and duplicate.status_code == 200
    assert duplicate.json()["result_id"] == first.json()["result_id"]
    assert ext2.candidates(attempt, flow)["names"] == []  # decisão repetida: nada novo atribuído
    assert ext2.finish(attempt)["state"] == "done"
    assert len(client2.get(f"/api/projects/{project}/flow/results").json()) == 1
    assert _current(client2, project)["status"] == "paused"  # continua pausada até a pessoa iniciar


def test_reinicio_antes_do_envio_recomeca_a_mesma_tentativa(cena):
    client, project, _, (p1, _p2) = cena
    ext = _linked(client)
    run = _start(client, _run(client, project, [p1.block_id]))
    task = ext.next()["task"]
    ext.event(task["attempt_id"], "attaching")
    again = ext.next()  # reiniciou durante os anexos: nada foi enviado
    assert again["action"] == "send" and again["task"]["attempt_id"] == task["attempt_id"]
    assert again["task"]["attempt_number"] == 1
    paused = client.post(
        f"/api/flow-filas/{run['id']}/acao", json={"action": "pause", "expected_revision": run["revision"]}
    ).json()
    assert ext.next()["action"] == "wait"
    item = _current(client, project)["items"][0]
    assert item["attempts"][0]["state"] == "abandoned" and item["label"] == "na fila (nada enviado)"
    _start(client, paused)
    assert ext.next()["task"]["attempt_number"] == 2  # a abandonada não conta como gasto


def test_falha_do_flow_pausa_e_limite_de_tentativas(cena):
    client, project, _, (p1, _p2) = cena
    ext = _linked(client)
    flow = FakeFlow()
    run = _start(client, _run(client, project, [p1.block_id], max_attempts=2))
    task = ext.next()["task"]
    ext.send(task, flow, per_request=0)
    failed = ext.event(task["attempt_id"], "failed", message="Limite diário atingido")
    assert failed["state"] == "failed"
    view = _current(client, project)
    assert view["status"] == "paused" and view["items"][0]["actions"] == ["retry", "skip"]
    assert ext.next()["action"] == "wait"  # sem novo envio automático

    view = client.post(
        f"/api/flow-filas/{run['id']}/itens/{view['items'][0]['id']}/acao",
        json={"action": "retry", "expected_revision": view["revision"]},
    ).json()
    assert ext.next()["action"] == "wait"  # pedir nova tentativa não inicia a fila
    view = _start(client, view)
    second = ext.next()["task"]
    assert second["attempt_number"] == 2 and second["file_stem"].endswith("_tentativa2")
    ext.send(second, flow, per_request=1)
    ext.event(second["attempt_id"], "failed", message="De novo")
    view = _current(client, project)
    assert "retry" not in view["items"][0]["actions"]  # limite de 2 tentativas
    assert [a["number"] for a in view["items"][0]["attempts"]] == [1, 2]  # as anteriores ficam


def test_parar_descarta_o_que_nao_foi_enviado(cena):
    client, project, _, (p1, p2) = cena
    ext = _linked(client)
    run = _start(client, _run(client, project, _blocks((p1, p2))))
    task = ext.next()["task"]
    stopped = client.post(
        f"/api/flow-filas/{run['id']}/acao", json={"action": "stop", "expected_revision": run["revision"]}
    )
    assert stopped.json()["status"] == "stopped"
    assert ext.next()["action"] == "wait"
    answer = ext.event(task["attempt_id"], "ready_to_send", attached=[])
    assert answer["abort"] is True
    assert _current(client, project)["items"][0]["attempts"][0]["state"] == "abandoned"
    # Com a fila parada, outra pode ser criada.
    assert (
        client.post(f"/api/projects/{project}/flow-fila", json={"block_ids": [p2.block_id]}).status_code
        == 201
    )


def test_uma_fila_por_vez(cena):
    client, project, _, (p1, p2) = cena
    _run(client, project, [p1.block_id])
    again = client.post(f"/api/projects/{project}/flow-fila", json={"block_ids": [p2.block_id]})
    assert again.status_code == 422 and again.json()["detail"]["code"] == "run_active"


# ------------------------------------------------------------------ transporte e projeto escolhidos; dois consumidores

OUTRO_PROJETO = "99999999-8888-7777-6666-555555555555"


def _linked_other(client, flow_project) -> FakeExtension:
    """Segunda extensão vinculada (outro perfil do navegador), com outro projeto do Flow aberto."""
    code = client.post("/api/flow-ponte/codigo", headers={"origin": PAGE}).json()["code"]
    ext = FakeExtension(client, origin=OTHER_EXT, flow_project=flow_project)
    assert ext.pair(code).status_code == 201
    return ext


def test_iniciar_exige_transporte_e_projeto(cena):
    client, project, _, (p1, _p2) = cena
    run = _run(client, project, [p1.block_id])
    for falta in ({}, {"transport": "extension"}, {"flow_project": FLOW_PROJECT}):
        refused = client.post(
            f"/api/flow-filas/{run['id']}/acao",
            json={"action": "start", "expected_revision": run["revision"], "confirm_spend": True, **falta},
        )
        assert refused.status_code == 422 and refused.json()["detail"]["code"] == "transport_required"
    started = _start(client, run)
    assert started["transport"] == "extension" and started["flow_project"] == FLOW_PROJECT


def test_dois_projetos_abertos_e_dois_consumidores_sem_tomar_tentativa(cena):
    client, project, _, (p1, p2) = cena
    flow = FakeFlow()
    ext = _linked(client)  # projeto escolhido aberto
    other = _linked_other(client, OUTRO_PROJETO)  # outro projeto aberto: nunca recebe envio
    _start(client, _run(client, project, _blocks((p1, p2))))
    waiting = other.next()
    assert waiting["action"] == "wait" and FLOW_PROJECT in waiting["reason"]

    task = ext.next()["task"]
    assert task["required_flow_project"] == FLOW_PROJECT
    attempt = task["attempt_id"]
    assert ext.event(attempt, "attaching")["ok"]
    # A outra extensão abre o mesmo projeto: a tentativa em preparo continua com a primeira.
    other.flow_project = FLOW_PROJECT
    busy = other.next()
    assert busy["action"] == "wait" and "preparando" in busy["reason"]
    assert other.post(f"tentativas/{attempt}/eventos", {"state": "attaching"}).json()["detail"]["code"] == (
        "attempt_other_link"
    )
    ext.send(task, flow)  # a primeira envia
    flying = other.next()
    assert flying["action"] == "wait" and "outro consumidor" in flying["reason"]
    assert (
        other.post(f"tentativas/{attempt}/candidatos", {"candidates": [], "final": True}).status_code == 422
    )
    again = ext.next()  # a dona continua procurando, sem reenviar
    assert again["action"] == "verify" and again["task"]["attempt_id"] == attempt
    assert len(flow.sent) == 1


def test_procurar_de_novo_libera_o_envio_para_outro_consumidor(cena):
    client, project, _, (p1, _p2) = cena
    flow = FakeFlow()
    ext = _linked(client)
    _start(client, _run(client, project, [p1.block_id]))
    task = ext.next()["task"]
    attempt = ext.send(task, flow)
    # A primeira extensão sumiu (perfil fechado). A pessoa pede "Procurar de novo" no estúdio.
    other = _linked_other(client, OUTRO_PROJETO)
    view = _current(client, project)
    assert "verify" in view["items"][0]["actions"] and "retry" not in view["items"][0]["actions"]
    view = client.post(
        f"/api/flow-filas/{view['id']}/itens/{view['items'][0]['id']}/acao",
        json={"action": "verify", "expected_revision": view["revision"]},
    ).json()
    wrong = other.next()  # só procura no projeto em que o envio foi feito
    assert wrong["action"] == "wait" and FLOW_PROJECT in wrong["reason"]
    other.flow_project = FLOW_PROJECT
    verify = other.next()
    assert verify["action"] == "verify" and verify["task"]["attempt_id"] == attempt
    # A antiga dona não relata mais nada desta tentativa.
    assert ext.post(f"tentativas/{attempt}/candidatos", {"candidates": [], "final": False}).status_code == 422
    names = other.candidates(attempt, flow)["names"]
    assert names and other.deliver(attempt, names[0], flow.file(names[0])).status_code == 201
    assert len(flow.sent) == 1  # nada foi reenviado


def test_envio_em_outro_projeto_e_recusado_antes_de_gastar(cena):
    client, project, _, (p1, _p2) = cena
    ext = _linked(client)
    _start(client, _run(client, project, [p1.block_id]))
    task = ext.next()["task"]
    attempt = task["attempt_id"]
    ext.event(attempt, "attaching")
    assert ext.event(attempt, "ready_to_send", attached=ext.attach_all(task))["ok"]
    answer = ext.event(attempt, "sending", flow_project=OUTRO_PROJETO, baseline=[])
    assert answer["ok"] is False and answer["abort"] is True and "Nada foi enviado" in answer["message"]
    view = _current(client, project)
    assert view["status"] == "paused"
    assert view["items"][0]["attempts"][0]["state"] == "abandoned"
    assert view["items"][0]["attempts"][0]["may_have_spent"] is False


def test_fila_da_extensao_nao_vai_para_o_cdp_e_vice_versa(cena, db, store):
    from alterlife.domain.flow_queue import Heartbeat
    from alterlife.production import bridge
    from alterlife.production import queue as flow_queue
    from alterlife.production.playwright_worker import ensure_playwright_link

    client, project, _, (p1, _p2) = cena
    ext = _linked(client)
    cdp = ensure_playwright_link(db)
    bridge.heartbeat(
        db, cdp, Heartbeat(flow_open=True, flow_project=FLOW_PROJECT, extension_version="playwright-cdp")
    )
    run = _start(client, _run(client, project, [p1.block_id]))  # escolhida: extensão
    answer = flow_queue.next_action(db, store, cdp)
    assert answer.action == "wait" and "extensão" in (answer.reason or "")
    assert client.get("/api/flow-ponte").json()["links"][0]["origin"] == EXT  # o CDP não conta como extensão

    paused = client.post(
        f"/api/flow-filas/{run['id']}/acao", json={"action": "pause", "expected_revision": run["revision"]}
    ).json()
    _start(client, paused, transport="cdp")
    assert ext.next()["action"] == "wait"
    assert flow_queue.next_action(db, store, cdp).action == "send"


def test_tentativa_antes_do_envio_parada_pode_ser_retomada_sem_o_antigo_enviar(cena, db):
    client, project, _, (p1, _p2) = cena
    ext = _linked(client)
    other = _linked_other(client, FLOW_PROJECT)
    _start(client, _run(client, project, [p1.block_id]))
    task = ext.next()["task"]
    attempt = task["attempt_id"]
    ext.event(attempt, "attaching")
    old = (datetime.now(UTC) - timedelta(minutes=10)).isoformat()
    with db.transaction() as conn:
        conn.execute("UPDATE flow_attempts SET updated_at = ? WHERE id = ?", (old, attempt))
    taken = other.next()
    assert taken["action"] == "send" and taken["task"]["attempt_id"] == attempt  # nada tinha sido enviado
    late = ext.post(
        f"tentativas/{attempt}/eventos", {"state": "sending", "flow_project": FLOW_PROJECT, "baseline": []}
    )
    assert late.status_code == 422 and late.json()["detail"]["code"] == "attempt_other_link"


def test_fila_antiga_em_andamento_sem_escolha_nao_envia(cena, db):
    client, project, _, (p1, _p2) = cena
    ext = _linked(client)
    run = _start(client, _run(client, project, [p1.block_id]))
    with db.transaction() as conn:  # como uma fila criada antes da migração 0011
        conn.execute("UPDATE flow_runs SET transport = NULL, flow_project = NULL WHERE id = ?", (run["id"],))
    answer = ext.next()
    assert answer["action"] == "wait" and "Inicie de novo" in answer["reason"]


class FakeCdpSession:
    """PlaywrightSession simulada: uma aba por projeto do Flow; cada projeto tem o seu FakeFlow."""

    def __init__(self, flows: dict[str, FakeFlow]) -> None:
        self.flows = flows
        self.calls: list[tuple[str, str]] = []

    async def connect(self) -> None:
        return None

    async def close(self) -> None:
        return None

    async def prepare(self, project_id, text, refs):
        self.calls.append(("prepare", project_id))
        return {"ok": True, "attached": [{"index": r["index"], "sha256": r["sha256"]} for r in refs]}

    async def list_media(self, project_id):
        return self.flows[project_id].candidates()

    async def count_failures(self, project_id):
        return {"count": 0}

    async def submit(self, project_id, text):
        self.calls.append(("submit", project_id))
        self.flows[project_id].submit(text, [], per_request=1, delay_s=0)
        return {"ok": True, "confirmed": True}

    async def fetch_image(self, project_id, name):
        return self.flows[project_id].file(name)


def _cdp_worker(db, store, settings, monkeypatch, flows, order):
    import asyncio as _asyncio

    from alterlife.production import playwright_worker

    session = FakeCdpSession(flows)
    pages = [{"project_id": p, "url": f"https://labs.google/fx/tools/flow/project/{p}"} for p in order]
    monkeypatch.setattr(playwright_worker, "PlaywrightSession", lambda: session)
    monkeypatch.setattr(playwright_worker, "get_flow_pages", lambda: _asyncio.sleep(0, result=pages))
    worker = playwright_worker.PlaywrightWorker(db, store, settings, "Coletex")
    worker.SEARCH_S = 0
    worker.STABLE_POLLS = 1
    return worker, session


def test_worker_cdp_usa_o_projeto_escolhido_e_nao_a_primeira_aba(cena, db, store, settings, monkeypatch):
    import asyncio as _asyncio

    client, project, _, (p1, _p2) = cena
    escolhido, primeiro = FakeFlow(FLOW_PROJECT), FakeFlow(OUTRO_PROJETO)
    worker, session = _cdp_worker(
        db, store, settings, monkeypatch, {FLOW_PROJECT: escolhido, OUTRO_PROJETO: primeiro},
        order=[OUTRO_PROJETO, FLOW_PROJECT],  # a aba do outro projeto vem primeiro
    )  # fmt: skip
    _start(client, _run(client, project, [p1.block_id]), transport="cdp")
    _asyncio.run(worker.run_once())
    assert ("prepare", FLOW_PROJECT) in session.calls and ("submit", FLOW_PROJECT) in session.calls
    assert all(project_id == FLOW_PROJECT for _, project_id in session.calls)
    assert len(escolhido.sent) == 1 and primeiro.sent == []
    attempt = _current(client, project)["items"][0]["attempts"][0]
    assert attempt["state"] == "done" and len(attempt["result_ids"]) == 1


def test_worker_cdp_nao_envia_sem_o_projeto_da_fila_aberto(cena, db, store, settings, monkeypatch):
    import asyncio as _asyncio

    client, project, _, (p1, _p2) = cena
    outro = FakeFlow(OUTRO_PROJETO)
    worker, session = _cdp_worker(
        db, store, settings, monkeypatch, {OUTRO_PROJETO: outro}, order=[OUTRO_PROJETO]
    )
    _start(client, _run(client, project, [p1.block_id]), transport="cdp")
    _asyncio.run(worker.run_once())
    assert session.calls == [] and outro.sent == []
    assert _current(client, project)["items"][0]["attempts"] == []


def test_worker_cdp_nao_pega_fila_da_extensao(cena, db, store, settings, monkeypatch):
    import asyncio as _asyncio

    client, project, _, (p1, _p2) = cena
    flow = FakeFlow(FLOW_PROJECT)
    worker, session = _cdp_worker(
        db, store, settings, monkeypatch, {FLOW_PROJECT: flow}, order=[FLOW_PROJECT]
    )
    _start(client, _run(client, project, [p1.block_id]))  # fila da extensão, mesmo projeto aberto no Chrome
    _asyncio.run(worker.run_once())
    assert session.calls == [] and flow.sent == []


def test_worker_cdp_nao_liga_sozinho_no_startup(settings, monkeypatch):
    import asyncio as _asyncio

    from alterlife.api import app as app_module

    monkeypatch.setattr(app_module, "_playwright_available", True)
    monkeypatch.setattr(app_module, "find_chrome", lambda: _asyncio.sleep(0, result=False))
    with TestClient(create_app(settings), base_url=BASE) as client:
        status = client.get("/api/flow-playwright/status").json()
        assert status["worker_running"] is False
        assert all(
            link["origin"] != "playwright-cdp://local"
            for link in client.get("/api/flow-ponte").json()["links"]
        )
