"""Montagem fina: conferência sem gravar e leitura da validade/autoria dos ajustes.

Pela REST, gravar corte exige a pessoa: não pertence aos quatro tipos delegáveis."""

from __future__ import annotations

import asyncio
import dataclasses

import pytest
from fastapi.testclient import TestClient
from mcp import Client

from alterlife.api.app import create_app
from alterlife.mcp.server import build_server
from midia_sintetica import needs_ffmpeg
from montagem_autoral_apoio import S, blocos, clipe_tom, importar, obra
from obra_autoral_apoio import cena
from test_corte_fino_api import conferir, gravar

BASE = "http://127.0.0.1:8799"
AGENTE = "Claude Code — agente (ensaio técnico)"
pytestmark = needs_ffmpeg


@pytest.fixture
def agent_settings(settings):
    return dataclasses.replace(settings, reviewer_name=AGENTE, reviewer_kind="agent")


@pytest.fixture
def client(settings):
    return TestClient(create_app(settings), base_url=BASE)


def _call(settings, db, store, name, args):
    server = build_server(settings, db=db, store=store)

    async def go():
        async with Client(server) as mcp:
            return await mcp.call_tool(name, args)

    return asyncio.run(go())


def _tools(settings, db, store) -> dict:
    server = build_server(settings, db=db, store=store)

    async def go():
        async with Client(server) as mcp:
            return await mcp.list_tools()

    return {t.name: t for t in asyncio.run(go()).tools}


def _obra(client, db, store, tmp_path):
    e = obra(db, store, lambda e: [cena(e, "A", 6, [("Vai dar certo.", 3.0, 4.9)])])
    bid = blocos(db, e.project_id)["c01"]["id"]
    importar(client, e.project_id, bid, clipe_tom(tmp_path, "a", 6.0, trechos=[(0.3, 5.7)]))
    return e.project_id, bid


def _contagem(db) -> tuple[int, int]:
    with db.read() as conn:
        return (conn.execute("SELECT COUNT(*) FROM timeline_clip_edits").fetchone()[0],
                conn.execute("SELECT COUNT(*) FROM history").fetchone()[0])  # fmt: skip


def test_check_clip_edit_so_le_e_nao_grava(client, agent_settings, db, store, tmp_path) -> None:
    pid, bid = _obra(client, db, store, tmp_path)
    antes = _contagem(db)
    result = _call(agent_settings, db, store, "check_clip_edit",
                   {"project_id": pid, "block_id": bid, "source_in_us": 400_000, "source_out_us": 4_700_000})  # fmt: skip
    assert not result.is_error, result.content
    data = result.structured_content
    assert data["check"]["ok"] and len(data["check"]["proposal_sha256"]) == 64
    assert [r["key"] for r in data["check"]["risks"]]
    assert _contagem(db) == antes
    tools = _tools(agent_settings, db, store)
    assert tools["check_clip_edit"].annotations.read_only_hint is True


def test_get_assembly_mostra_ajustes_validade_e_autoria(client, settings, agent_settings, db, store, tmp_path) -> None:
    pid, bid = _obra(client, db, store, tmp_path)
    c = conferir(client, pid, bid, 0, 5 * S, -3.0)
    gravar(client, pid, bid, c, i=0, o=5 * S, g=-3.0, note="ouvi no ensaio técnico")
    data = _call(agent_settings, db, store, "get_assembly", {"project_id": pid}).structured_content
    clip = data["timeline"]["clips"][0]
    assert (
        clip["edit"]["actor"] == settings.reviewer_name and clip["edit"]["actor_kind"] == "human" and clip["edit"]["applied"]
    )
    assert clip["montage_duration_us"] == 5 * S and clip["planned_duration_us"] == 6 * S

