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
from alterlife.prompts.service import get_prompt, update_prompt
from test_biblioteca import png
from test_prompts import _criar_aprovado, _entidade, piloto  # noqa: F401 - fixture

BASE = "http://127.0.0.1:8742"
EXT = "chrome-extension://" + "a" * 32
OTHER_EXT = "chrome-extension://" + "b" * 32
PAGE = "http://127.0.0.1:8742"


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

    def __init__(self) -> None:
        self.project = str(uuid.uuid4())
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
    def __init__(self, client: TestClient, token: str | None = None, origin: str = EXT) -> None:
        self.client = client
        self.origin = origin
        self.token = token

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

    def next(self) -> dict:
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


def _start(client, run) -> dict:
    started = client.post(
        f"/api/flow-filas/{run['id']}/acao",
        json={"action": "start", "expected_revision": run["revision"], "confirm_spend": True},
    )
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


def test_vinculo_direto_sem_codigo(cena):
    """Extensão local pode se vincular diretamente sem código manual."""
    client, *_ = cena
    # Sem código: vinculação direta permitida para origem da extensão
    resp = client.post("/api/ponte/vincular", json={}, headers={"origin": EXT})
    assert resp.status_code == 201
    token = resp.json()["token"]
    assert len(token) > 20

    # Com o token recebido, faz batimento normalmente
    ext = FakeExtension(client, token, EXT)
    assert (
        ext.post(
            "batimento",
            {"flow_open": True, "flow_project": "proj-abc", "extension_version": "1.5.3-alterlife.1"},
        ).status_code
        == 204
    )

    # Mas página web comum sem origem de extensão ainda é barrada com 403
    assert client.post("/api/ponte/vincular", json={}, headers={"origin": PAGE}).status_code == 403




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
    item = client.post(
        f"/api/projects/{piloto}/flow-fila/conferencia", json={"block_ids": [p4.block_id]}
    ).json()[0]
    assert len(item["references"]) == 4 and item["ok"] is False
    assert any(
        "4 imagens de referência" in p and "Nenhuma é descartada sozinha" in p for p in item["problems"]
    )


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
    assert t1["text"] == prompt.text and "\n" in t1["text"]  # multilinha = um item só, texto exato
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
