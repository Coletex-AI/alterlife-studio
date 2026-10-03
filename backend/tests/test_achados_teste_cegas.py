"""Achados do teste às cegas da 2.3 (pacote L-b9aa53): grafias diferentes da mesma ficha na prévia da Biblioteca,
frame de outro plano usado como evidência, contador de leituras aguardando e objeto reaproveitado só pelo nome."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.library import EntityBlockLink, EntityBlocksUpdate, EntityCreate
from alterlife.library.service import create_entity, library_view, set_entity_blocks
from alterlife.projects.service import get_workspace
from test_pacote_analise import _export, _import
from test_prompts import piloto  # noqa: F401 - fixture (piloto com a Biblioteca aprovada)

BASE = "http://127.0.0.1:8742"


def _post(client, project_id, doc):
    return client.post(
        f"/api/projects/{project_id}/narrative/proposals",
        content=json.dumps(doc, ensure_ascii=False).encode("utf-8"),
        headers={"content-type": "application/octet-stream"},
    )


def _frame(ws, block):
    return next(f for f in ws.frames if block.source_start_us <= f.time_us < block.source_end_us)


def _claim(text, basis="inferido", frames=()):
    return {"text": text, "basis": basis, "evidence": {"frame_ids": list(frames)}}


def _accept(client, project_id, doc):
    created = _post(client, project_id, doc)
    assert created.status_code == 201, created.text
    proposal = created.json()["proposal"]
    out = client.post(f"/api/narrative-proposals/{proposal['id']}/accept", json={})
    assert out.status_code == 200, out.text
    return proposal["id"]


def _six(db, store, project_id):
    return next(e for e in library_view(db, store, project_id).entities if e.name == "6 verde")


# ------------------------------------------------------------------ 1. grafias da mesma ficha


def test_previa_agrupa_grafias_que_apontam_para_a_mesma_ficha(settings, db, store, piloto):  # noqa: F811
    """“6 verde” (cena 01) e “6 verde de vestido” (cena 02) são a mesma ficha, já vinculada às duas cenas: uma linha só,
    com as aparências, cenas e evidências de cada grafia preservadas. Aplicar não cria ficha nova."""
    client = TestClient(create_app(settings), base_url=BASE)
    ws = get_workspace(db, store, piloto)
    b0, b1 = ws.blocks[0], ws.blocks[1]
    six = _six(db, store, piloto)
    links = {b.block_id: b.variant_id for b in six.blocks} | {b0.id: None, b1.id: None}
    set_entity_blocks(
        db,
        store,
        six.id,
        EntityBlocksUpdate(blocks=[EntityBlockLink(block_id=k, variant_id=v) for k, v in links.items()]),
        "t",
    )
    f0, f1 = _frame(ws, b0), _frame(ws, b1)
    _accept(client, piloto, {
        "project_id": piloto, "agent": "Claude (teste)",
        "blocks": [
            {"block_id": b0.id, "title": "Um", "characters": [
                {"name": "6 verde", "appearance_label": "de capa", "appearance": _claim("Capa marrom.", "observado", [f0.id])}]},
            {"block_id": b1.id, "title": "Dois", "characters": [
                {"name": "6 verde de vestido", "appearance_label": "de vestido", "appearance": _claim("Vestido.", "observado", [f1.id])}]},
        ],
    })  # fmt: skip
    plan = client.get(f"/api/projects/{piloto}/narrative/library-plan").json()
    rows = [i for i in plan["items"] if i["entity_id"] == six.id]
    assert len(rows) == 1, [i["name"] for i in rows]
    row = rows[0]
    assert row["action"] == "reuse" and row["entity_name"] == "6 verde"
    assert sorted(row["aliases"]) == ["6 verde", "6 verde de vestido"]
    by_name = {o["name"]: o for o in row["occurrences"]}
    assert set(by_name) == {"6 verde", "6 verde de vestido"}
    assert [v["label"] for v in by_name["6 verde"]["variants"]] == ["de capa"]
    assert by_name["6 verde"]["variants"][0]["blocks"] == [1] and by_name["6 verde"]["variants"][0][
        "evidence"
    ] == [f0.id]
    assert [v["label"] for v in by_name["6 verde de vestido"]["variants"]] == ["de vestido"]
    assert by_name["6 verde de vestido"]["variants"][0]["evidence"] == [f1.id]
    assert sorted(by_name["6 verde"]["positions"] + by_name["6 verde de vestido"]["positions"]) == [1, 2]
    # A linha soma as aparências e as cenas das duas grafias.
    assert sorted(v["label"] for v in row["variants"]) == ["de capa", "de vestido"]
    assert sorted(link["position"] for link in row["links"]) == [1, 2]

    before = len(library_view(db, store, piloto).entities)
    done = client.post(
        f"/api/projects/{piloto}/narrative/library-apply",
        json={"reading_version": plan["reading_version"],
              "choices": [{"key": i["key"], "action": i["action"], "entity_id": i["entity_id"]} for i in plan["items"]]},
    )  # fmt: skip
    assert done.status_code == 200, done.text
    after = library_view(db, store, piloto)
    assert len(after.entities) == before
    assert sorted(v.name for v in _six(db, store, piloto).variants if v.name.startswith("de ")) == [
        "de capa",
        "de vestido",
    ]
    # Repetir: as duas grafias ficam lembradas na mesma ficha, ainda numa linha só.
    again = client.get(f"/api/projects/{piloto}/narrative/library-plan").json()
    rows = [i for i in again["items"] if i["entity_id"] == six.id]
    assert len(rows) == 1 and rows[0]["remembered"] is True and len(rows[0]["occurrences"]) == 2


def test_nao_agrupa_candidato_que_ainda_pede_conferencia(settings, db, store, piloto):  # noqa: F811
    """Grafia que só se parece (único candidato, não confirmado) fica em linha própria: agrupar esconderia a dúvida."""
    client = TestClient(create_app(settings), base_url=BASE)
    ws = get_workspace(db, store, piloto)
    b0, b2 = ws.blocks[0], ws.blocks[2]
    create_entity(
        db, store, piloto, EntityCreate(kind="prop", name="Balde de lata", identity_spec="Balde."), "t"
    )
    _accept(client, piloto, {
        "project_id": piloto, "agent": "Claude (teste)",
        "blocks": [
            {"block_id": b0.id, "title": "Um", "objects": [{"name": "balde de lata", "text": "Balde.", "basis": "inferido"}]},
            {"block_id": b2.id, "title": "Três", "objects": [{"name": "balde", "text": "Balde.", "basis": "inferido"}]},
        ],
    })  # fmt: skip
    items = {
        i["name"]: i for i in client.get(f"/api/projects/{piloto}/narrative/library-plan").json()["items"]
    }
    assert "balde de lata" in items and "balde" in items
    assert items["balde de lata"]["occurrences"] == [] and items["balde"]["occurrences"] == []


# ------------------------------------------------------------------ 2. frame de outro plano


def test_frame_de_outro_plano_recebe_aviso(settings, db, store, piloto, monkeypatch):  # noqa: F811
    """O pacote marca o primeiro frame da cena 02 como provavelmente ainda o plano da cena 01. A resposta que o usa
    como evidência é recebida (a marca é provável, não certa; a afirmação pode explicar a transição), mas a revisão
    mostra o aviso com a afirmação, o frame e a marca do pacote."""
    from alterlife.narrative import analysis_package

    ws = get_workspace(db, store, piloto)
    b1 = ws.blocks[1]
    inside = sorted(
        (f for f in ws.frames if b1.source_start_us <= f.time_us < b1.source_end_us), key=lambda f: f.time_us
    )
    cut = inside[0].time_us + 1
    monkeypatch.setattr(
        analysis_package,
        "boundary_cuts",
        lambda conn, project_id, media_id: {
            b1.source_start_us: {
                "cut_us": cut,
                "kind": "cut",
                "shift_us": b1.source_start_us - cut,
                "to": "x",
            }
        },
    )
    client = TestClient(create_app(settings), base_url=BASE)
    _package, archive = _export(client, piloto, [b1.id])
    doc = json.loads(archive.read("resposta-modelo.json"))
    block = json.loads(archive.read("blocos.json"))[0]
    flagged = block["frames_de_outro_plano"][0]
    normal = next(f for f in block["frame_ids"] if f != flagged)
    doc["agent"] = "Claude (teste do outro plano)"
    doc["blocks"] = [{
        "block_id": b1.id, "title": "Dois",
        "setting": _claim("Rua de terra.", "observado", [flagged]),
        "action": _claim("A cena passa da rua para a casa.", "inferido", [flagged, normal]),
        "characters": [{"name": "6 verde", "appearance": _claim("Vestido.", "observado", [normal])}],
    }]  # fmt: skip
    out = _import(client, piloto, doc)
    assert out.status_code == 201, out.text  # recebida: a marca não é certeza
    proposal = out.json()["proposal"]
    found = proposal["other_shot_evidence"]
    assert [(x["position"], x["field"], x["frame_id"], x["basis"]) for x in found] == [
        (2, "Onde", flagged, "observado"),
        (2, "O que acontece", flagged, "inferido"),
    ]
    assert "provavelmente ainda o plano da cena 01" in found[0]["mark"] and found[0]["time"]
    # Também na lista do projeto (é o que a página História usa).
    listed = next(
        p
        for p in client.get(f"/api/projects/{piloto}/narrative").json()["proposals"]
        if p["id"] == proposal["id"]
    )
    assert len(listed["other_shot_evidence"]) == 2


def test_resposta_sem_frame_de_outro_plano_nao_tem_aviso(settings, db, store, piloto):  # noqa: F811
    client = TestClient(create_app(settings), base_url=BASE)
    ws = get_workspace(db, store, piloto)
    _package, archive = _export(client, piloto, [ws.blocks[0].id])
    doc = json.loads(archive.read("resposta-modelo.json"))
    block = json.loads(archive.read("blocos.json"))[0]
    doc["agent"] = "Claude (teste)"
    doc["blocks"] = [
        {
            "block_id": block["block_id"],
            "title": "Um",
            "setting": _claim("Rua.", "observado", [block["frame_ids"][0]]),
        }
    ]
    out = _import(client, piloto, doc)
    assert out.status_code == 201, out.text
    assert out.json()["proposal"]["other_shot_evidence"] == []


# ------------------------------------------------------------------ 3. contador da História


def test_contador_conta_leituras_aguardando_mesmo_em_cenas_ja_lidas(settings, db, store, piloto):  # noqa: F811
    client = TestClient(create_app(settings), base_url=BASE)
    ws = get_workspace(db, store, piloto)
    b0 = ws.blocks[0]
    _accept(
        client,
        piloto,
        {"project_id": piloto, "agent": "Claude (a)", "blocks": [{"block_id": b0.id, "title": "Um"}]},
    )
    coverage = lambda: client.get(f"/api/projects/{piloto}/narrative").json()["coverage"]  # noqa: E731
    assert coverage()["leituras_aguardando"] == 0 and coverage()["blocos_aguardando"] == 0
    # Nova leitura da mesma cena (já lida): antes o contador dizia “0 aguardando”.
    second = _post(
        client,
        piloto,
        {
            "project_id": piloto,
            "agent": "Claude (b)",
            "blocks": [{"block_id": b0.id, "title": "Um, de novo"}],
        },
    )
    third = _post(
        client,
        piloto,
        {"project_id": piloto, "agent": "Claude (c)", "blocks": [{"block_id": b0.id, "title": "Um, outra"}]},
    )
    now = coverage()
    assert now["leituras_aguardando"] == 2 and now["blocos_aguardando"] == 1 and now["com_leitura"] == 1
    client.post(f"/api/narrative-proposals/{second.json()['proposal']['id']}/discard")
    assert coverage()["leituras_aguardando"] == 1
    client.post(f"/api/narrative-proposals/{third.json()['proposal']['id']}/accept", json={})
    assert coverage()["leituras_aguardando"] == 0 and coverage()["blocos_aguardando"] == 0


# ------------------------------------------------------------------ 4. objeto reaproveitado só pelo nome


def test_vassoura_nao_vira_vassoura_e_balde_sem_decisao(settings, db, store, piloto):  # noqa: F811
    """“vassoura” se parece com “Vassoura e balde” (único candidato), mas a ficha traz um balde que a cena não mostra:
    a prévia não pré-seleciona, mostra a diferença e pede decisão. A ficha aprovada não muda."""
    from alterlife.domain.models import Decision, SubjectType
    from alterlife.library.service import record_library_decision

    client = TestClient(create_app(settings), base_url=BASE)
    ws = get_workspace(db, store, piloto)
    b2 = ws.blocks[2]
    broom = create_entity(
        db,
        store,
        piloto,
        EntityCreate(kind="prop", name="Vassoura e balde", identity_spec="Vassoura, balde, xícara de chá."),
        "t",
    )
    record_library_decision(
        db, store, SubjectType.LIBRARY_ENTITY, broom.id, broom.revision, Decision.APPROVED, "Coletex"
    )
    _accept(client, piloto, {
        "project_id": piloto, "agent": "Claude (teste)",
        "blocks": [{"block_id": b2.id, "title": "Três",
                    "objects": [{"name": "vassoura", "text": "Vassoura na mão da menina negra.", "basis": "inferido"}]}],
    })  # fmt: skip
    plan = client.get(f"/api/projects/{piloto}/narrative/library-plan").json()
    item = next(i for i in plan["items"] if i["name"] == "vassoura")
    assert item["action"] == "decide" and item["preselected"] is False
    assert item["entity_id"] == broom.id  # continua como o candidato sugerido
    assert (
        item["differences"]
        and "balde" in item["differences"][0]
        and "Vassoura e balde" in item["differences"][0]
    )
    assert any("xícara" in d for d in item["differences"])
    blind = client.post(
        f"/api/projects/{piloto}/narrative/library-apply",
        json={"reading_version": plan["reading_version"],
              "choices": [{"key": i["key"], "action": i["action"], "entity_id": i["entity_id"]} for i in plan["items"]]},
    )  # fmt: skip
    assert blind.status_code == 422 and blind.json()["detail"]["code"] == "choice_required"
    choices = [
        {"key": i["key"], "action": "create" if i["name"] == "vassoura" else ("reuse" if i["action"] == "decide" else i["action"]),
         "entity_id": None if i["name"] == "vassoura" else i["entity_id"]}
        for i in plan["items"]
    ]  # fmt: skip
    done = client.post(
        f"/api/projects/{piloto}/narrative/library-apply",
        json={"reading_version": plan["reading_version"], "choices": choices},
    )
    assert done.status_code == 200, done.text
    after = {e.name: e for e in library_view(db, store, piloto).entities}
    assert after["Vassoura e balde"].identity_spec == "Vassoura, balde, xícara de chá."
    assert after["Vassoura e balde"].review.state.value == "approved" and b2.id not in {
        b.block_id for b in after["Vassoura e balde"].blocks
    }
    assert "vassoura" in after and after["vassoura"].review.state.value == "draft"
