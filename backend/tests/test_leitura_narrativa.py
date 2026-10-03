"""Leitura narrativa (rodada 2, entrega 2.1): contexto e leitura por bloco com evidência e base, propostos pelo agente
(MCP ou arquivo), aceitos em grupo com autoria registrada. A leitura não muda storyboard, Biblioteca nem prompts."""

from __future__ import annotations

import dataclasses
import json

from fastapi.testclient import TestClient
from mcp import Client

from alterlife.api.app import create_app
from alterlife.imports.pilot import import_pilot
from alterlife.projects.service import get_workspace
from conftest import PILOT
from test_mcp import error_text, run
from test_propostas import piloto  # noqa: F401 - fixture

BASE = "http://127.0.0.1:8742"


def _material(db, store, project_id):
    ws = get_workspace(db, store, project_id)
    b0, b1 = ws.blocks[0], ws.blocks[1]
    frame0 = next(f for f in ws.frames if b0.source_start_us <= f.time_us < b0.source_end_us)
    seg0 = next(s for s in ws.segments if b0.id in s.block_ids)
    return ws, b0, b1, frame0, seg0


def _doc(project_id, b0, b1, frame0, seg0, **over):
    doc = {
        "format": "alterlife.narrative-reading/1",
        "project_id": project_id,
        "agent": "Claude (teste)",
        "context": {
            "synopsis": "Uma personagem vê um cartaz de procurada e acha que se parece com ela.",
            "premise": "A semelhança vira um plano para ganhar a recompensa.",
            "characters": [{"name": "personagem verde", "description": "Cabeça em forma de 6.", "basis": "observado"}],
            "main_events": [{"text": "Ela lê a recompensa.", "basis": "dito", "evidence": {"segment_ids": [seg0.id]}}],
        },
        "blocks": [
            {
                "block_id": b0.id,
                "title": "O cartaz e a semelhança",
                "setting": {"text": "Rua de terra de vilarejo.", "basis": "observado", "evidence": {"frame_ids": [frame0.id]}},
                "characters": [
                    {
                        "name": "personagem verde",
                        "emotion": {"text": "Curiosidade leve, depois encanto.", "basis": "inferido", "confidence": "media"},
                        "behavior": [{"text": "Mão no queixo.", "basis": "observado", "evidence": {"frame_ids": [frame0.id]}}],
                    }
                ],
                "dialogue": [{"segment_id": seg0.id, "speaker": "personagem verde", "basis": "inferido", "confidence": "media"}],
                "narrative_function": {"text": "Apresenta o gancho.", "basis": "inferido"},
                "uncertainties": ["Quem fala não é confirmado pela imagem."],
            },
            {"block_id": b1.id, "title": "A ideia do companheiro", "action": {"text": "Ele pensa.", "basis": "inferido"}},
        ],
    }
    doc.update(over)
    return doc


def _post(client, project_id, doc):
    return client.post(
        f"/api/projects/{project_id}/narrative/proposals",
        content=json.dumps(doc, ensure_ascii=False).encode("utf-8"),
        headers={"content-type": "application/octet-stream"},
    )


def test_arquivo_vira_proposta_pendente_sem_duplicar_e_sem_mudar_o_storyboard(settings, db, store, piloto):  # noqa: F811
    client = TestClient(create_app(settings), base_url=BASE)
    ws, b0, b1, frame0, seg0 = _material(db, store, piloto)
    created = _post(client, piloto, _doc(piloto, b0, b1, frame0, seg0))
    assert created.status_code == 201, created.text
    proposal = created.json()["proposal"]
    assert proposal["status"] == "pending" and proposal["via"] == "arquivo" and proposal["has_context"] is True
    assert any("Cobertura parcial: 2 de" in w for w in proposal["warnings"])
    again = _post(client, piloto, _doc(piloto, b0, b1, frame0, seg0))
    assert again.status_code == 200 and again.json()["created"] is False
    view = client.get(f"/api/projects/{piloto}/narrative").json()
    assert view["context"] is None and len(view["proposals"]) == 1
    assert view["coverage"] == {
        "blocos": len(ws.blocks), "com_leitura": 0, "pendentes": 2, "sem_leitura": len(ws.blocks) - 2,
        "leituras_aguardando": 1, "blocos_aguardando": 2,
    }  # fmt: skip
    # Proposta não muda o storyboard (título continua o do bloco).
    assert get_workspace(db, store, piloto).blocks[0].title == b0.title


def test_evidencia_alheia_ou_sem_base_e_recusada(settings, db, store, piloto):  # noqa: F811
    client = TestClient(create_app(settings), base_url=BASE)
    _ws, b0, b1, frame0, seg0 = _material(db, store, piloto)
    other = import_pilot(db, store, PILOT, mode="link", name="Piloto B", allow_duplicate=True).project_id
    _ows, ob0, _ob1, oframe, _oseg = _material(db, store, other)
    # frame de outro projeto
    bad = _doc(piloto, b0, b1, oframe, seg0)
    answer = _post(client, piloto, bad)
    assert answer.status_code == 422 and answer.json()["detail"]["code"] == "invalid_evidence"
    assert "não é deste projeto" in answer.json()["detail"]["message"]
    # "observado" sem frame
    doc = _doc(piloto, b0, b1, frame0, seg0)
    doc["blocks"][0]["setting"]["evidence"] = {}
    assert "precisa de frame" in _post(client, piloto, doc).json()["detail"]["message"]
    # bloco de outro projeto e leitura de outro projeto
    doc = _doc(piloto, b0, b1, frame0, seg0)
    doc["blocks"][1]["block_id"] = ob0.id
    assert _post(client, piloto, doc).json()["detail"]["code"] == "unknown_block"
    assert _post(client, piloto, _doc(other, b0, b1, frame0, seg0)).json()["detail"]["code"] == "other_project"
    # locutor "observado" num frame
    doc = _doc(piloto, b0, b1, frame0, seg0)
    doc["blocks"][0]["dialogue"][0]["basis"] = "observado"
    assert "locutor não é “observado”" in _post(client, piloto, doc).json()["detail"]["message"]
    # formato errado
    wrong = client.post(f"/api/projects/{piloto}/narrative/proposals", content=b"{}", headers={"content-type": "application/octet-stream"})
    assert wrong.status_code == 422 and wrong.json()["detail"]["code"] == "invalid_document"
    assert client.get(f"/api/projects/{piloto}/narrative").json()["proposals"] == []


def test_aceite_em_grupo_parcial_com_autoria_do_agente_e_decisao_registrada(settings, db, store, piloto):  # noqa: F811
    _ws, b0, b1, frame0, seg0 = _material(db, store, piloto)
    human = TestClient(create_app(settings), base_url=BASE)
    proposal = _post(human, piloto, _doc(piloto, b0, b1, frame0, seg0)).json()["proposal"]
    # Instância do agente (delegação): decide com actor_kind "agent".
    agent_settings = dataclasses.replace(settings, reviewer_name="Claude Code — agente", reviewer_kind="agent")
    agent = TestClient(create_app(agent_settings), base_url=BASE)
    assert agent.get("/api/reviewer").json() == {"name": "Claude Code — agente", "kind": "agent"}
    part = agent.post(f"/api/narrative-proposals/{proposal['id']}/accept", json={"block_ids": [b0.id]}).json()
    assert part["status"] == "partial" and part["accepted_block_ids"] == [b0.id] and part["context_accepted"] is True
    assert part["resolved_actor_kind"] == "agent"
    view = human.get(f"/api/projects/{piloto}/narrative").json()
    first = view["blocks"][0]
    assert first["reading"]["title"] == "O cartaz e a semelhança"
    assert first["agent"] == "Claude (teste)" and first["accepted_by"] == "Claude Code — agente"
    assert first["accepted_actor_kind"] == "agent"
    assert view["context"]["synopsis"].startswith("Uma personagem vê um cartaz")
    assert view["coverage"]["com_leitura"] == 1 and view["coverage"]["pendentes"] == 1
    # O resto pelo usuário; descartar depois de aceita não é permitido.
    done = human.post(f"/api/narrative-proposals/{proposal['id']}/accept", json={}).json()
    assert done["status"] == "accepted" and done["resolved_actor_kind"] == "human"
    assert human.post(f"/api/narrative-proposals/{proposal['id']}/accept", json={}).json()["detail"]["code"] == "nothing_to_accept"
    assert human.post(f"/api/narrative-proposals/{proposal['id']}/discard").json()["detail"]["code"] == "proposal_not_pending"
    history = human.get(f"/api/projects/{piloto}/history?limit=20").json()
    kinds = [(e["event_kind"], e["actor"]) for e in history]
    assert ("narrative_accepted", "Claude Code — agente") in kinds
    assert any(e["event_kind"] == "narrative_accepted" and "(agente)" in e["summary"] for e in history)


def test_descartar_pendente(settings, db, store, piloto):  # noqa: F811
    client = TestClient(create_app(settings), base_url=BASE)
    _ws, b0, b1, frame0, seg0 = _material(db, store, piloto)
    proposal = _post(client, piloto, _doc(piloto, b0, b1, frame0, seg0)).json()["proposal"]
    out = client.post(f"/api/narrative-proposals/{proposal['id']}/discard").json()
    assert out["status"] == "discarded" and out["resolved_actor_kind"] == "human"
    assert client.post(f"/api/narrative-proposals/{proposal['id']}/accept", json={}).json()["detail"]["code"] == "proposal_discarded"


def test_mcp_exige_frame_recebido_na_sessao(settings, db, store, piloto):  # noqa: F811
    from alterlife.mcp.server import build_server

    server = build_server(settings, db=db, store=store)
    _ws, b0, b1, frame0, seg0 = _material(db, store, piloto)
    doc = _doc(piloto, b0, b1, frame0, seg0)
    args = {"project_id": piloto, "agent": "Claude Code (teste)", "context": doc["context"], "blocks": doc["blocks"]}

    async def go():
        async with Client(server) as client:
            refused = await client.call_tool("propose_narrative_reading", args)
            await client.call_tool("get_frame", {"frame_id": frame0.id})
            accepted = await client.call_tool("propose_narrative_reading", args)
            return refused, accepted

    refused, accepted = run(go())
    assert "não foi recebido por get_frame nesta sessão" in error_text(refused)
    assert not accepted.is_error, accepted.content
    out = accepted.structured_content
    assert out["created"] is True and "nada foi aplicado" in out["result"]
    view = TestClient(create_app(settings), base_url=BASE).get(f"/api/projects/{piloto}/narrative").json()
    assert view["proposals"][0]["via"] == "mcp" and view["proposals"][0]["agent"] == "Claude Code (teste) (MCP)"
