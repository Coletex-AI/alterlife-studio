"""Fase 2, Tarefa 8: MCP de leitura da montagem e rotas que registram quem fez e o tipo (pessoa ou agente delegado).

O MCP só lê (Contrato 6): linha do tempo, conflitos, medições, decisões, snapshot e saídas com a validade e o rótulo
de origem. Decidir por bloco, marcar final, exportar e medir de novo exigem a interface ou a instância de agente
(REST, ``actor_kind = agent``); nenhuma ferramenta MCP faz isso."""

from __future__ import annotations

import asyncio
import dataclasses
import json

import pytest
from fastapi.testclient import TestClient
from mcp import Client

from alterlife.api.app import create_app
from alterlife.domain.assembly import AUTHORED_AUDIO_LABEL
from alterlife.jobs import service as jobs
from alterlife.mcp.server import TOOL_NAMES, build_server
from midia_sintetica import needs_ffmpeg
from montagem_autoral_apoio import blocos, clipe, decidir_bloco, importar, linha, obra
from obra_autoral_apoio import cena

BASE = "http://127.0.0.1:8799"
AGENTE = "Claude Code — agente (ensaio técnico)"
pytestmark = needs_ffmpeg


@pytest.fixture
def agent_settings(settings):
    return dataclasses.replace(settings, reviewer_name=AGENTE, reviewer_kind="agent")


@pytest.fixture
def client(agent_settings):
    return TestClient(create_app(agent_settings), base_url=BASE)


def _obra(client, db, store, tmp_path):
    e = obra(
        db, store, lambda e: [cena(e, "A", 3, [("Oi.", 0.5, 1.5)]), cena(e, "B", 4, [("Tchau.", 0.5, 1.5)])]
    )
    b = blocos(db, e.project_id)
    importar(client, e.project_id, b["c01"]["id"], clipe(tmp_path, "a", 3.0, [(0.2, 2.0)]))
    importar(client, e.project_id, b["c02"]["id"], clipe(tmp_path, "b", 3.0, "ruido"))
    return e, b


def _call(settings, db, store, name, args):
    server = build_server(settings, db=db, store=store)

    async def go():
        async with Client(server) as mcp:
            return await mcp.call_tool(name, args)

    return asyncio.run(go())


def test_get_assembly_le_linha_do_tempo_medicoes_decisoes_e_saidas_com_rotulos(
    client, agent_settings, db, store, tmp_path
) -> None:
    e, b = _obra(client, db, store, tmp_path)
    decidir_bloco(client, e.project_id, b["c02"]["id"], "fill_freeze")
    decidir_bloco(client, e.project_id, b["c02"]["id"], "speech_checked", note="Conferido no ensaio técnico.")
    t = linha(client, e.project_id)
    r = client.post(
        f"/api/projects/{e.project_id}/assembly/final",
        json={"expected_timeline_sha256": t["timeline_sha256"], "acknowledged_junctions": []},
    )
    assert r.status_code == 201, r.text
    result = _call(agent_settings, db, store, "get_assembly", {"project_id": e.project_id})
    assert not result.is_error, result.content
    data = result.structured_content
    timeline = data["timeline"]
    assert timeline["origin_kind"] == "autoral" and timeline["audio_source"]["label"] == AUTHORED_AUDIO_LABEL
    first, second = sorted(timeline["clips"], key=lambda c: c["block_position"])
    assert "energia; não reconhece fala" in first["sound_label"]
    assert second["sound_status"] == "continuo" and second["fill_mode"] == "freeze"
    assert {d["kind"] for d in second["decisions"] if d["valid"]} == {"fill_freeze", "speech_checked"}
    assert all(d["actor_kind"] == "agent" for d in second["decisions"])
    assert timeline["snapshots"]["adaptation"] and timeline["final"]["final_kind"] == "marcacao_nova"
    assert data["export"]["ok"] is True
    assert "não renderiza" in data["limits"]


def test_mcp_nao_tem_ferramenta_que_renderiza_decide_ou_marca_final(agent_settings, db, store) -> None:
    server = build_server(agent_settings, db=db, store=store)

    async def go():
        async with Client(server) as mcp:
            return await mcp.list_tools()

    tools = {t.name: t for t in asyncio.run(go()).tools}
    assert set(tools) == set(TOOL_NAMES) and "get_assembly" in tools
    assert tools["get_assembly"].annotations.read_only_hint is True
    forbidden = ("render", "decide", "final", "export_final", "mp4", "measure", "approve", "mark", "preview")
    edicao = {"export_review_package", "start_edit_render", "get_edit_render"}  # F2-28: MP4 editado, não a montagem
    assert [n for n in tools if n not in edicao and any(w in n for w in forbidden)] == []


def test_rotas_de_decisao_e_exportacao_registram_quem_e_o_tipo(client, db, store, tmp_path) -> None:
    e, b = _obra(client, db, store, tmp_path)
    decidir_bloco(client, e.project_id, b["c02"]["id"], "fill_freeze")
    decidir_bloco(client, e.project_id, b["c02"]["id"], "speech_checked", note="Conferido no ensaio técnico.")
    with db.read() as conn:
        rows = conn.execute(
            "SELECT actor, actor_kind FROM timeline_block_decisions WHERE project_id = ?", (e.project_id,)
        ).fetchall()
    assert {(r["actor"], r["actor_kind"]) for r in rows} == {(AGENTE, "agent")}
    t = linha(client, e.project_id)
    final = client.post(
        f"/api/projects/{e.project_id}/assembly/final",
        json={"expected_timeline_sha256": t["timeline_sha256"], "acknowledged_junctions": []},
    ).json()
    assert final["actor_kind"] == "agent"
    started = client.post(
        f"/api/projects/{e.project_id}/assembly/final-mp4",
        json={"expected_snapshot_sha256": linha(client, e.project_id)["snapshots"]["adaptation"]},
    )
    assert started.status_code == 202, started.text
    job = jobs.get_job(db, started.json()["job_id"])
    assert (job.params["actor"], job.params["actor_kind"]) == (AGENTE, "agent")
    # “Medir o áudio de novo” também fica no histórico com quem pediu.
    result_id = next(c for c in t["clips"] if c["block_id"] == b["c01"]["id"])["result_id"]
    measured = client.post(f"/api/flow-results/{result_id}/measure-sound")
    assert measured.status_code == 200, measured.text
    assert measured.json()["status"] == "som_ate" and "não reconhece fala" in measured.json()["label"]
    with db.read() as conn:
        event = conn.execute(
            "SELECT actor, details_json FROM history WHERE project_id = ? AND event_kind = 'result_sound_measured'",
            (e.project_id,),
        ).fetchone()
    assert event["actor"] == AGENTE and json.loads(event["details_json"])["actor_kind"] == "agent"
