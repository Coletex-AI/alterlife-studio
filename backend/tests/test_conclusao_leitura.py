"""Conclusão da rodada de leitura narrativa: o aviso de frame provavelmente de outro plano vale para qualquer leitura
(pacote, MCP, arquivo e leitura aceita), calculado pelo corte visual; descartar uma leitura registra o motivo."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient
from mcp import Client

from alterlife.api.app import create_app
from alterlife.projects.service import get_workspace
from test_leitura_narrativa import run
from test_pacote_analise import _export, _import
from test_prompts import piloto  # noqa: F401 - fixture

BASE = "http://127.0.0.1:8742"
OCTET = {"content-type": "application/octet-stream"}


def _cut_after_first_frame(monkeypatch, db, store, project_id, position=2):
    """Simula a análise: o limite da cena foi levado para fora de uma fala e o corte de imagem ficou logo depois do
    primeiro frame da cena. Devolve (bloco, frame do outro lado do corte, frame da própria cena)."""
    from alterlife.narrative import analysis_package

    ws = get_workspace(db, store, project_id)
    block = ws.blocks[position - 1]
    inside = sorted(
        (f for f in ws.frames if block.source_start_us <= f.time_us < block.source_end_us),
        key=lambda f: f.time_us,
    )
    cut = inside[0].time_us + 1
    monkeypatch.setattr(
        analysis_package,
        "boundary_cuts",
        lambda conn, pid, media_id: {
            block.source_start_us: {
                "cut_us": cut,
                "kind": "cut",
                "shift_us": block.source_start_us - cut,
                "to": "x",
            }
        },
    )
    return block, inside[0], inside[-1]


def _reading(block, flagged, normal):
    return {
        "block_id": block.id,
        "title": "Dois",
        "setting": {"text": "Rua de terra.", "basis": "observado", "evidence": {"frame_ids": [flagged.id]}},
        "action": {"text": "Ela anda.", "basis": "observado", "evidence": {"frame_ids": [normal.id]}},
    }


def test_mcp_com_frame_de_outro_plano_recebe_aviso(settings, db, store, piloto, monkeypatch):  # noqa: F811
    from alterlife.mcp.server import build_server

    block, flagged, normal = _cut_after_first_frame(monkeypatch, db, store, piloto)
    server = build_server(settings, db=db, store=store)
    args = {
        "project_id": piloto,
        "agent": "Claude Code (teste)",
        "blocks": [_reading(block, flagged, normal)],
    }

    async def go():
        async with Client(server) as client:
            for f in (flagged, normal):
                await client.call_tool("get_frame", {"frame_id": f.id})
            return await client.call_tool("propose_narrative_reading", args)

    out = run(go())
    assert not out.is_error, out.content
    view = TestClient(create_app(settings), base_url=BASE).get(f"/api/projects/{piloto}/narrative").json()
    proposal = view["proposals"][0]
    assert proposal["via"] == "mcp"
    found = proposal["other_shot_evidence"]
    assert [(x["position"], x["field"], x["frame_id"]) for x in found] == [(2, "Onde", flagged.id)]
    assert (
        "provavelmente ainda o plano da cena 01" in found[0]["mark"]
        and "antes do corte de imagem" in found[0]["mark"]
    )


def test_mesmo_texto_de_marca_no_pacote_e_fora_dele(settings, db, store, piloto, monkeypatch):  # noqa: F811
    """Um só cálculo pelo corte visual: o pacote e a leitura sem pacote dizem a mesma coisa do mesmo frame."""
    block, flagged, normal = _cut_after_first_frame(monkeypatch, db, store, piloto)
    client = TestClient(create_app(settings), base_url=BASE)
    _package, archive = _export(client, piloto, [block.id])
    marked = next(f for f in json.loads(archive.read("pacote.json"))["frames"] if f["frame_id"] == flagged.id)
    loose = client.post(
        f"/api/projects/{piloto}/narrative/proposals",
        content=json.dumps({"project_id": piloto, "agent": "Claude (arquivo)", "blocks": [_reading(block, flagged, normal)]}).encode(),
        headers=OCTET,
    )  # fmt: skip
    assert loose.status_code == 201, loose.text
    found = loose.json()["proposal"]["other_shot_evidence"]
    assert (
        len(found) == 1 and found[0]["mark"] == marked["outro_plano"] and found[0]["time"] == marked["time"]
    )


def test_leitura_aceita_tambem_mostra_o_aviso_na_cena(settings, db, store, piloto, monkeypatch):  # noqa: F811
    block, flagged, normal = _cut_after_first_frame(monkeypatch, db, store, piloto)
    client = TestClient(create_app(settings), base_url=BASE)
    created = client.post(
        f"/api/projects/{piloto}/narrative/proposals",
        content=json.dumps({"project_id": piloto, "agent": "Claude (arquivo)", "blocks": [_reading(block, flagged, normal)]}).encode(),
        headers=OCTET,
    ).json()["proposal"]  # fmt: skip
    assert client.post(f"/api/narrative-proposals/{created['id']}/accept", json={}).status_code == 200
    entry = next(
        b
        for b in client.get(f"/api/projects/{piloto}/narrative").json()["blocks"]
        if b["block_id"] == block.id
    )
    assert [(x["field"], x["frame_id"]) for x in entry["other_shot_evidence"]] == [("Onde", flagged.id)]
    # Sem corte deslocado, nenhum aviso.
    other = next(
        b
        for b in client.get(f"/api/projects/{piloto}/narrative").json()["blocks"]
        if b["block_id"] != block.id
    )
    assert other["other_shot_evidence"] == []


def test_resposta_a_pacote_continua_avisada(settings, db, store, piloto, monkeypatch):  # noqa: F811
    block, flagged, normal = _cut_after_first_frame(monkeypatch, db, store, piloto)
    client = TestClient(create_app(settings), base_url=BASE)
    _package, archive = _export(client, piloto, [block.id])
    doc = json.loads(archive.read("resposta-modelo.json"))
    doc["agent"] = "Claude (pacote)"
    doc["blocks"] = [_reading(block, flagged, normal)]
    out = _import(client, piloto, doc)
    assert out.status_code == 201, out.text
    assert [x["frame_id"] for x in out.json()["proposal"]["other_shot_evidence"]] == [flagged.id]


def test_descartar_registra_o_motivo(settings, db, store, piloto):  # noqa: F811
    client = TestClient(create_app(settings), base_url=BASE)
    ws = get_workspace(db, store, piloto)
    doc = {
        "project_id": piloto,
        "agent": "Claude (velha)",
        "blocks": [{"block_id": ws.blocks[0].id, "title": "Um"}],
    }
    proposal = client.post(
        f"/api/projects/{piloto}/narrative/proposals", content=json.dumps(doc).encode(), headers=OCTET
    ).json()["proposal"]
    reason = "Superada pela leitura aceita; o que faltava foi incorporado na revisão das cenas 01–05."
    out = client.post(f"/api/narrative-proposals/{proposal['id']}/discard", json={"reason": reason})
    assert out.status_code == 200, out.text
    assert out.json()["status"] == "discarded" and out.json()["resolution_note"] == reason
    listed = next(
        p
        for p in client.get(f"/api/projects/{piloto}/narrative").json()["proposals"]
        if p["id"] == proposal["id"]
    )
    assert listed["resolution_note"] == reason
    history = client.get(f"/api/projects/{piloto}/history").json()
    assert any(reason in (h.get("message") or h.get("summary") or "") for h in history), history[:2]
    # Sem motivo continua possível (compatível com quem já chama sem corpo).
    other = client.post(
        f"/api/projects/{piloto}/narrative/proposals",
        content=json.dumps({**doc, "agent": "Claude (outra)"}).encode(), headers=OCTET,
    ).json()["proposal"]  # fmt: skip
    plain = client.post(f"/api/narrative-proposals/{other['id']}/discard")
    assert plain.status_code == 200 and plain.json()["resolution_note"] is None


def test_aplicar_biblioteca_so_nas_cenas_escolhidas(settings, db, store, piloto):  # noqa: F811
    """A esteira aplica a prévia da Biblioteca por cena: o que só aparece nas outras cenas fica para depois."""
    from alterlife.library.service import library_view

    client = TestClient(create_app(settings), base_url=BASE)
    ws = get_workspace(db, store, piloto)
    b0, b2 = ws.blocks[0], ws.blocks[2]
    doc = {
        "project_id": piloto,
        "agent": "Claude (teste)",
        "blocks": [
            {
                "block_id": b0.id,
                "title": "Um",
                "objects": [{"name": "regador azul", "text": "Regador.", "basis": "inferido"}],
            },
            {
                "block_id": b2.id,
                "title": "Três",
                "objects": [{"name": "cesto de vime", "text": "Cesto.", "basis": "inferido"}],
            },
        ],
    }
    created = client.post(
        f"/api/projects/{piloto}/narrative/proposals", content=json.dumps(doc).encode(), headers=OCTET
    )
    assert (
        client.post(
            f"/api/narrative-proposals/{created.json()['proposal']['id']}/accept", json={}
        ).status_code
        == 200
    )
    plan = client.get(f"/api/projects/{piloto}/narrative/library-plan").json()
    out = client.post(
        f"/api/projects/{piloto}/narrative/library-apply",
        json={
            "reading_version": plan["reading_version"],
            "block_ids": [b0.id],
            "choices": [
                {"key": i["key"], "action": i["action"], "entity_id": i["entity_id"]} for i in plan["items"]
            ],
        },
    )
    assert out.status_code == 200, out.text
    names = {e.name for e in library_view(db, store, piloto).entities}
    assert "regador azul" in names and "cesto de vime" not in names
    again = {
        i["name"]: i for i in client.get(f"/api/projects/{piloto}/narrative/library-plan").json()["items"]
    }
    assert again["cesto de vime"]["action"] == "create" and again["regador azul"]["remembered"] is True
