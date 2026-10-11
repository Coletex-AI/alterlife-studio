"""MCP lê a montagem; decisões por bloco exigem delegação explícita.

Marcação final e exportação final permanecem humanas."""

from __future__ import annotations

import asyncio
import dataclasses
import json
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from mcp import Client

from alterlife.api.app import create_app
from alterlife.domain.assembly import AUTHORED_AUDIO_LABEL
from alterlife.jobs import service as jobs
from alterlife.mcp.server import build_server
from midia_sintetica import needs_ffmpeg
from montagem_autoral_apoio import blocos, clipe, importar, linha, obra
from obra_autoral_apoio import cena

BASE = "http://127.0.0.1:8799"
AGENTE = "ClaudeOMP"
pytestmark = needs_ffmpeg


@pytest.fixture
def agent_settings(settings):
    return dataclasses.replace(settings, reviewer_name=AGENTE, reviewer_kind="agent")


@pytest.fixture
def client(settings):
    return TestClient(create_app(settings), base_url=BASE)


def _obra(client, db, store, tmp_path):
    e = obra(
        db, store, lambda e: [cena(e, "A", 3, [("Oi.", 0.5, 1.5)]), cena(e, "B", 4, [("Tchau.", 0.5, 1.5)])]
    )
    b = blocos(db, e.project_id)
    importar(client, e.project_id, b["c01"]["id"], clipe(tmp_path, "a", 3.0, [(0.2, 2.0)]))
    importar(client, e.project_id, b["c02"]["id"], clipe(tmp_path, "b", 3.0, "ruido"))
    return e, b


def decidir_delegado(client, project_id, block_id, kind, note="Conferido no ensaio técnico."):
    grant = client.post("/api/autonomia", json={
        "project_id": project_id, "scope_kind": "project", "agent": AGENTE,
        "decision_types": ["montagem"],
        "expires_at": (datetime.now(UTC) + timedelta(hours=1)).isoformat(),
    })
    assert grant.status_code == 201, grant.text
    decision = client.post("/api/autonomia/decidir", headers={"X-Alterlife-Agente": AGENTE}, json={
        "delegation_id": grant.json()["id"], "project_id": project_id,
        "decision_type": "montagem", "subject_id": block_id, "action": "approved", "note": note,
        "payload": {"kind": kind, "expected_timeline_sha256": linha(client, project_id)["timeline_sha256"]},
    })
    assert decision.status_code == 200, decision.text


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
    decidir_delegado(client, e.project_id, b["c02"]["id"], "fill_freeze")
    decidir_delegado(client, e.project_id, b["c02"]["id"], "speech_checked")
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




def test_montagem_delegada_mas_final_e_exportacao_somente_humanos(client, settings, db, store, tmp_path) -> None:
    e, b = _obra(client, db, store, tmp_path)
    decidir_delegado(client, e.project_id, b["c02"]["id"], "fill_freeze")
    decidir_delegado(client, e.project_id, b["c02"]["id"], "speech_checked")
    with db.read() as conn:
        rows = conn.execute(
            "SELECT actor, actor_kind FROM timeline_block_decisions WHERE project_id = ?", (e.project_id,)
        ).fetchall()
    assert {(r["actor"], r["actor_kind"]) for r in rows} == {(AGENTE, "agent")}
    t = linha(client, e.project_id)
    refused = client.post(
        f"/api/projects/{e.project_id}/assembly/final", headers={"X-Alterlife-Agente": AGENTE},
        json={"expected_timeline_sha256": t["timeline_sha256"], "acknowledged_junctions": []},
    )
    assert refused.status_code == 403
    assert linha(client, e.project_id)["final"] == t["final"]
    final = client.post(
        f"/api/projects/{e.project_id}/assembly/final",
        json={"expected_timeline_sha256": t["timeline_sha256"], "acknowledged_junctions": []},
    ).json()
    assert final["actor_kind"] == "human"
    started = client.post(
        f"/api/projects/{e.project_id}/assembly/final-mp4",
        json={"expected_snapshot_sha256": linha(client, e.project_id)["snapshots"]["adaptation"]},
    )
    assert started.status_code == 202, started.text
    job = jobs.get_job(db, started.json()["job_id"])
    assert (job.params["actor"], job.params["actor_kind"]) == (settings.reviewer_name, "human")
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
    assert event["actor"] == settings.reviewer_name and json.loads(event["details_json"])["actor_kind"] == "human"
