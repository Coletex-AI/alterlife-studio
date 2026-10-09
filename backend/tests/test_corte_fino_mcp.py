"""Montagem fina, Tarefa 8: MCP só lê e confere (Contrato 8). ``check_clip_edit`` confere um corte/volume proposto sem
gravar; ``get_assembly`` mostra os ajustes, a validade e a autoria. Gravar continua na interface ou na instância de
agente (REST, ``actor_kind = agent``); nenhuma ferramenta MCP grava na montagem."""

from __future__ import annotations

import asyncio
import dataclasses

import pytest
from fastapi.testclient import TestClient
from mcp import Client

from alterlife.api.app import create_app
from alterlife.mcp.server import TOOL_NAMES, build_server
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
def client(agent_settings):
    return TestClient(create_app(agent_settings), base_url=BASE)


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
    assert [r["key"] for r in data["check"]["risks"]] and "não grava" in data["limits"]
    assert _contagem(db) == antes
    tools = _tools(agent_settings, db, store)
    assert tools["check_clip_edit"].annotations.read_only_hint is True


def test_get_assembly_mostra_ajustes_validade_e_autoria(client, agent_settings, db, store, tmp_path) -> None:
    pid, bid = _obra(client, db, store, tmp_path)
    c = conferir(client, pid, bid, 0, 5 * S, -3.0)
    gravar(client, pid, bid, c, i=0, o=5 * S, g=-3.0, note="ouvi no ensaio técnico")
    data = _call(agent_settings, db, store, "get_assembly", {"project_id": pid}).structured_content
    clip = data["timeline"]["clips"][0]
    assert (
        clip["edit"]["actor"] == AGENTE and clip["edit"]["actor_kind"] == "agent" and clip["edit"]["applied"]
    )
    assert clip["montage_duration_us"] == 5 * S and clip["planned_duration_us"] == 6 * S
    assert "corte" in data["limits"] and "instância de agente" in data["limits"]


def test_mcp_continua_sem_ferramenta_de_gravar_na_montagem(agent_settings, db, store) -> None:
    tools = _tools(agent_settings, db, store)
    assert set(tools) == set(TOOL_NAMES) and "check_clip_edit" in tools
    gravadores = ("edit_clip", "set_clip", "restore", "save", "write", "render", "mark", "decide", "approve")
    edicao = {"start_edit_render", "get_edit_render"}  # F2-28: o MP4 editado (edição profissional), não a montagem
    assert [n for n in tools if n not in edicao and any(w in n for w in gravadores)] == []
