"""Esteira por cena: estado de cada etapa, bloqueio concreto, próxima ação, escolhas no próprio percurso, execução em
lote pelos mecanismos existentes, sem aprovação repetida, com o ator registrado e “pacote pronto” ≠ “vídeo validado”."""

from __future__ import annotations

import io
import json
import zipfile

from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.library import EntityCreate
from alterlife.library.service import create_entity, library_view
from alterlife.projects.service import get_workspace
from quadro_aprovado import aprovar_quadro_montado, aprovar_quadros_esperando
from test_prompts import piloto  # noqa: F401 - fixture (piloto com a Biblioteca aprovada)

BASE = "http://127.0.0.1:8742"
OCTET = {"content-type": "application/octet-stream"}
CAMERA = "Plano médio fixo, à altura dos olhos; sem cortes."


def _scene(client, project_id, block_id):
    view = client.get(f"/api/projects/{project_id}/pipeline").json()
    return view, next(s for s in view["scenes"] if s["block_id"] == block_id)


def _answers(scene):
    """Responde as escolhas como um revisor faria: item novo na Biblioteca, câmera pelos frames, dúvidas assumidas."""
    out = []
    for c in scene["choices"]:
        value = {
            "biblioteca": "create",
            "duvida": "assumida",
            "duracao": "usar_cena",
            "campo": c.get("suggestion") or CAMERA,
            "referencia": c.get("suggestion") or "apoio",
            "nota": "Uso provisório no teste; revisão audiovisual pendente.",
        }[c["kind"]]
        out.append({"block_id": scene["block_id"], "kind": c["kind"], "key": c["key"], "value": value,
                    "note": "Teste da esteira." if c["kind"] == "duvida" else None})  # fmt: skip
    return out


def _run(client, project_id, scene, choices=None):
    out = client.post(
        f"/api/projects/{project_id}/pipeline/run",
        json={"block_ids": [scene["block_id"]], "expected": {scene["block_id"]: scene["next"]["kind"]},
              "choices": choices or []},
    )  # fmt: skip
    assert out.status_code == 200, out.text
    return out.json()


def _accept_reading(client, project_id, block, title, objects=()):
    doc = {"project_id": project_id, "agent": "Claude (teste da esteira)",
           "blocks": [{"block_id": block.id, "title": title, "objects": list(objects)}]}  # fmt: skip
    created = client.post(
        f"/api/projects/{project_id}/narrative/proposals", content=json.dumps(doc).encode(), headers=OCTET
    )
    assert created.status_code == 201, created.text
    assert (
        client.post(
            f"/api/narrative-proposals/{created.json()['proposal']['id']}/accept", json={}
        ).status_code
        == 200
    )


def test_cena_sem_leitura_fica_bloqueada_na_leitura(settings, db, store, piloto):  # noqa: F811
    client = TestClient(create_app(settings), base_url=BASE)
    ws = get_workspace(db, store, piloto)
    _view, scene = _scene(client, piloto, ws.blocks[0].id)
    assert scene["next"] is None and scene["production"] == "sem_pacote"
    assert scene["stages"][0]["status"] == "bloqueado" and "não inventa" in scene["blocker"]
    assert {s["status"] for s in scene["stages"][1:]} == {"espera"}


def test_percurso_da_leitura_ao_pacote_sem_aprovacao_repetida(settings, db, store, piloto):  # noqa: F811
    client = TestClient(create_app(settings), base_url=BASE)
    ws = get_workspace(db, store, piloto)
    block = ws.blocks[2]
    broom = create_entity(db, store, piloto, EntityCreate(kind="prop", name="Vassoura e balde",
                                                          identity_spec="Vassoura, balde, xícara de chá."), "t")  # fmt: skip
    _accept_reading(client, piloto, block, "Na praça, com a vassoura",
                    [{"name": "vassoura", "text": "Vassoura encostada na parede.", "basis": "inferido"}])  # fmt: skip

    # Título primeiro, com o resumo do que muda.
    _view, scene = _scene(client, piloto, block.id)
    assert (
        scene["next"]["kind"] == "aplicar_titulo"
        and "Na praça, com a vassoura" in scene["next"]["summary"][0]
    )
    _run(client, piloto, scene)
    assert get_workspace(db, store, piloto).blocks[2].title == "Na praça, com a vassoura"

    # Biblioteca: a vassoura pede escolha na própria cena; sem escolha a cena fica de fora.
    _view, scene = _scene(client, piloto, block.id)
    assert scene["next"]["kind"] == "aplicar_biblioteca" and scene["next"]["needs_choice"] is True
    choice = next(c for c in scene["choices"] if c["kind"] == "biblioteca")
    assert (
        any("balde" in line for line in choice["context"])
        and choice["options"][0]["value"] == f"reuse:{broom.id}"
    )
    refused = _run(client, piloto, scene)
    assert refused["steps"] == [] and "falta escolher" in refused["skipped"][0]
    _run(client, piloto, scene, _answers(scene))
    names = {e.name: e for e in library_view(db, store, piloto).entities}
    assert "vassoura" in names and block.id not in {b.block_id for b in names["Vassoura e balde"].blocks}

    # Daqui até o pacote: uma ação por vez, sempre a que estava no resumo.
    seen = []
    for _ in range(12):
        _view, scene = _scene(client, piloto, block.id)
        if scene["next"] is None:
            break
        seen.append(scene["next"]["kind"])
        result = _run(client, piloto, scene, _answers(scene) if scene["next"]["needs_choice"] else None)
        assert all(step["ok"] for step in result["steps"]), result
    assert (
        "propor_prompt" in seen
        and "aceitar_proposta" in seen
        and "aprovar_conjunto" in seen
        and seen[-1] == "exportar_quadro"
    )
    # O pacote de vídeo fixa o quadro inicial aprovado: a Esteira monta o pacote do quadro (nada é gerado) e espera
    # a pessoa gerar e aprovar o quadro na tela da cena.
    assert scene["production"] == "aguarda_quadro" and scene["next"] is None
    assert "Gere o quadro inicial no Flow e aprove na tela da cena" in scene["stages"][-1]["summary"]
    aprovar_quadro_montado(client, piloto, block.id)
    _view, scene = _scene(client, piloto, block.id)
    assert scene["next"]["kind"] == "exportar"
    result = _run(client, piloto, scene)
    assert all(step["ok"] for step in result["steps"]), result
    _view, scene = _scene(client, piloto, block.id)
    assert scene["production"] == "pacote_pronto" and scene["production"] != "video_validado"
    assert (
        "Pacote pronto para gerar" in scene["stages"][-1]["summary"]
        and "ainda não gerado" in scene["stages"][-1]["summary"]
    )

    # Fidelidade: o texto no pacote é o texto da revisão aprovada.
    board = client.get(f"/api/projects/{piloto}/prompts").json()
    prompt = next(e["prompt"] for e in board["entries"] if e["block_id"] == block.id)
    assert prompt["review"]["state"] == "approved" and prompt["fields"]["camera"] == CAMERA
    package = scene["package"]
    raw = client.get(f"/api/flow-exports/{package['export_id']}/package.zip").content
    archive = zipfile.ZipFile(io.BytesIO(raw))
    text = next(n for n in archive.namelist() if n.endswith(f"{package['item_code']}.txt"))
    # O pacote grava o texto da revisão aprovada mais o fim de linha final (flow.py), byte a byte — em Elementos, com as
    # transformações REGISTRADAS no item (abertura aprovada; declarações de apoio de imagens que não vão) e nada mais.
    from alterlife.production.flow import ELEMENTS_FROM_START

    exported = {e["id"]: e for e in client.get(f"/api/projects/{piloto}/flow/exports").json()}
    item = next(i for i in exported[package["export_id"]]["items"] if i["code"] == package["item_code"])

    def quoted(change: str) -> str:
        return change.split("“", 1)[1].rsplit("”", 1)[0]

    removed = [quoted(c) for c in item["text_changes"] if c.startswith("Retirada")]
    added = [quoted(c) for c in item["text_changes"] if c.startswith("Acrescentada")]
    # F2-25: a linha INPUTS do Estúdio (pela ordem dos anexos) entra logo depois da abertura, registrada.
    inputs = archive.read(text).decode("utf-8").split("\n")[2]
    assert inputs.startswith("INPUTS (imagens anexadas, nesta ordem): Imagem 1: quadro inicial")
    assert any(c.startswith("Linha INPUTS escrita pelo Estúdio") for c in item["text_changes"])
    lines = prompt["text"].split("\n")
    expected = [lines[0], ELEMENTS_FROM_START, inputs, *added, *[line for line in lines[1:] if line not in removed]]
    assert archive.read(text) == ("\n".join(expected) + "\n").encode()

    # Nada a executar de novo e nenhuma aprovação repetida.
    with db.read() as conn:
        before = conn.execute("SELECT COUNT(*) FROM approvals").fetchone()[0]
    again = client.post(f"/api/projects/{piloto}/pipeline/run",
                        json={"block_ids": [block.id], "expected": {block.id: "aprovar_conjunto"}}).json()  # fmt: skip
    assert again["steps"] == [] and "nada a executar" in again["skipped"][0]
    with db.read() as conn:
        assert conn.execute("SELECT COUNT(*) FROM approvals").fetchone()[0] == before

    # Quem executou fica registrado (tipo de ator), também nas aprovações do conjunto.
    runs = client.get(f"/api/projects/{piloto}/pipeline/runs").json()
    assert runs and all(r["actor_kind"] == settings.reviewer_kind for r in runs)
    with db.read() as conn:
        kinds = {
            r["actor_kind"]
            for r in conn.execute(
                "SELECT actor_kind FROM decision_actor_kinds WHERE review_set_id IS NOT NULL"
            )
        }
    assert kinds == {settings.reviewer_kind}


def test_acao_que_mudou_depois_do_resumo_nao_executa(settings, db, store, piloto):  # noqa: F811
    client = TestClient(create_app(settings), base_url=BASE)
    ws = get_workspace(db, store, piloto)
    block = ws.blocks[1]
    _accept_reading(client, piloto, block, "Outro título pela leitura")
    _view, scene = _scene(client, piloto, block.id)
    assert scene["next"]["kind"] == "aplicar_titulo"
    out = client.post(f"/api/projects/{piloto}/pipeline/run",
                      json={"block_ids": [block.id], "expected": {block.id: "exportar"}}).json()  # fmt: skip
    assert out["steps"] == [] and "mudou depois do resumo" in out["skipped"][0]
    assert get_workspace(db, store, piloto).blocks[1].title != "Outro título pela leitura"


def test_estilo_com_mais_de_uma_opcao_aprovada_vira_escolha_sem_sugestao(settings, db, store, piloto):  # noqa: F811
    """Dois estilos aprovados no projeto: a esteira mostra os dois (com as cenas de cada um) e não escolhe sozinha."""
    from alterlife.pipeline import service as pipeline

    styles = [("Estilo A, noite chuvosa.", [4, 5]), ("Estilo B, sala com velas.", [7])]
    choice = pipeline._style_choice(styles)
    assert choice.suggestion is None and [o.value for o in choice.options] == [
        "Estilo A, noite chuvosa.",
        "Estilo B, sala com velas.",
    ]
    assert "cenas 04, 05" in choice.options[0].label and "cena 07" in choice.options[1].label
    single = pipeline._style_choice([("Estilo único.", [7])])
    assert single.suggestion == "Estilo único." and single.options == []


def test_resumo_da_biblioteca_nao_nomeia_a_ficha_sugerida_antes_da_escolha(settings, db, store, piloto):  # noqa: F811
    client = TestClient(create_app(settings), base_url=BASE)
    ws = get_workspace(db, store, piloto)
    block = ws.blocks[2]
    create_entity(
        db,
        store,
        piloto,
        EntityCreate(kind="prop", name="Vassoura e balde", identity_spec="Vassoura, balde."),
        "t",
    )
    _accept_reading(
        client,
        piloto,
        block,
        ws.blocks[2].title,
        [{"name": "vassoura", "text": "Vassoura.", "basis": "inferido"}],
    )
    _view, scene = _scene(client, piloto, block.id)
    summary = " | ".join(scene["next"]["summary"])
    assert "Vassoura e balde" not in summary and "“vassoura”" in summary and "conforme a escolha" in summary


def _walk(client, project_id, block_ids, export_together=True, rounds=20):
    """Executa a esteira nas cenas até não haver próxima ação (escolhas respondidas como um revisor). Cena parada no
    quadro inicial: o quadro do pacote montado é aprovado (como a pessoa faria na tela da cena) e a esteira segue."""
    for _ in range(rounds):
        view = client.get(f"/api/projects/{project_id}/pipeline").json()
        scenes = [s for s in view["scenes"] if s["block_id"] in block_ids and s["next"]]
        if not scenes:
            if aprovar_quadros_esperando(client, project_id, view, block_ids):
                continue
            return view
        out = client.post(
            f"/api/projects/{project_id}/pipeline/run",
            json={"block_ids": [s["block_id"] for s in scenes], "expected": {s["block_id"]: s["next"]["kind"] for s in scenes},
                  "choices": [c for s in scenes if s["next"]["needs_choice"] for c in _answers(s)],
                  "export_together": export_together, "trecho_ids": block_ids},
        )  # fmt: skip
        assert out.status_code == 200, out.text
        assert all(step["ok"] for step in out.json()["steps"]), out.json()
    raise AssertionError("a esteira não terminou")


def test_pacote_unico_do_trecho_e_pacote_substituido(settings, db, store, piloto):  # noqa: F811
    client = TestClient(create_app(settings), base_url=BASE)
    ws = get_workspace(db, store, piloto)
    ids = [ws.blocks[1].id, ws.blocks[2].id]
    for b in (ws.blocks[1], ws.blocks[2]):
        _accept_reading(client, piloto, b, f"{b.title} (leitura)")
    view = _walk(client, piloto, ids)
    scenes = {s["block_id"]: s for s in view["scenes"]}
    first = {scenes[i]["package"]["code"] for i in ids}
    assert len(first) == 1 and all(scenes[i]["production"] == "pacote_pronto" for i in ids)

    # Uma cena muda depois: com “pacote único do trecho”, o novo pacote leva as duas e o antigo fica substituído.
    board = client.get(f"/api/projects/{piloto}/prompts").json()
    prompt = next(e["prompt"] for e in board["entries"] if e["block_id"] == ids[0])
    edited = client.patch(
        f"/api/prompts/{prompt['id']}",
        json={"expected_revision": prompt["revision"], "patch": {"still": "Quadro inicial."}},
    )
    assert edited.status_code == 200, edited.text
    view = _walk(client, piloto, ids)
    scenes = {s["block_id"]: s for s in view["scenes"]}
    second = {scenes[i]["package"]["code"] for i in ids}
    assert len(second) == 1 and second != first
    exports = {e["code"]: e for e in client.get(f"/api/projects/{piloto}/flow/exports").json()}
    old, new = exports[first.pop()], exports[second.pop()]
    assert old["superseded_by_code"] == new["code"] and old["superseded_at"]
    assert new["superseded_by"] is None and sorted(i["code"] for i in new["items"]) == sorted(
        i["code"] for i in old["items"]
    )
