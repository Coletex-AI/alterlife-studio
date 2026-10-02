"""Etapa 4 (depois do MCP básico): notas de direção por voz.

- a gravação fica guardada e a transcrição local (TVideo SIMULADO aqui) só preenche um rascunho editável;
- nada vale como instrução sem a confirmação da pessoa; confirmar não gera nem dispara nada;
- sem FFmpeg/TVideo a nota continua (sem texto, com o motivo) e a pessoa pode digitar;
- pelo MCP o agente só vê instruções confirmadas.
"""

from __future__ import annotations

import asyncio
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from mcp import Client

from alterlife.api.app import create_app
from alterlife.config import Settings
from alterlife.mcp.server import build_server
from ferramentas_simuladas import fake_tvideo
from midia_sintetica import FFMPEG, needs_ffmpeg

BASE = "http://127.0.0.1:8742"
FALA = [{"text": " Deixe o bloco dois mais lento.", "start": 0.2, "end": 1.6, "speaker": None}]


@pytest.fixture(scope="module")
def gravacao(tmp_path_factory) -> bytes:
    if FFMPEG is None:
        pytest.skip("precisa do FFmpeg")
    target = tmp_path_factory.mktemp("voz") / "voz.webm"
    subprocess.run(
        [FFMPEG, "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
         "-c:a", "libopus", "-b:a", "32k", str(target)],
        check=True,
    )  # fmt: skip
    return target.read_bytes()


def _app(settings: Settings, tmp_path: Path, **changes):
    tool = fake_tvideo(tmp_path / "Tvideo", FALA)
    configured = replace(
        settings, tvideo_dir=tool, tvideo_python=Path(sys.executable), tool_search_dirs=(), **changes
    )
    app = create_app(configured)
    client = TestClient(app, base_url=BASE)
    package = client.get("/api/packages").json()[0]
    project = client.post(
        "/api/imports/pilot", json={"package_id": package["package_id"], "mode": "link"}
    ).json()
    return client, app, project["project_id"], configured


def _drain(app) -> None:
    while app.state.worker.run_once() is not None:
        pass


@needs_ffmpeg
def test_voz_vira_rascunho_editavel_e_so_vale_apos_confirmar(settings, tmp_path, gravacao):
    client, app, project, configured = _app(settings, tmp_path)
    blocks = client.get(f"/api/projects/{project}").json()["blocks"]
    sent = client.post(
        f"/api/projects/{project}/direction-notes/voice",
        params={"block_id": blocks[1]["id"]},
        content=gravacao,
        headers={"content-type": "audio/webm;codecs=opus"},
    )
    assert sent.status_code == 201, sent.text
    note = sent.json()["note"]
    assert note["text"] == "" and note["status"] == "draft" and note["transcription"]["state"] == "pending"
    assert note["block_position"] == 2
    # Enquanto transcreve, não dá para confirmar.
    early = client.post(f"/api/direction-notes/{note['id']}/confirm", json={"expected_revision": 1})
    assert early.status_code == 422 and early.json()["detail"]["code"] == "empty_text"

    _drain(app)
    job = client.get(f"/api/jobs/{sent.json()['job_id']}").json()
    assert job["status"] == "succeeded", job
    note = client.get(f"/api/projects/{project}/direction-notes").json()[0]
    assert note["text"] == "Deixe o bloco dois mais lento."
    assert note["machine_text"] == note["text"] and note["status"] == "draft"
    assert note["transcription"]["state"] == "done" and note["transcription"]["method"]["tool"] == "TVideo"
    assert client.get(f"/api/direction-notes/{note['id']}/audio").content == gravacao

    # A pessoa corrige o texto antes de confirmar; a máquina fica registrada à parte.
    edited = client.patch(
        f"/api/direction-notes/{note['id']}",
        json={
            "expected_revision": note["revision"],
            "text": "Deixe o bloco 2 mais lento, sem cortar a fala.",
        },
    ).json()
    assert edited["edited_from_machine"] is True
    conflict = client.post(
        f"/api/direction-notes/{note['id']}/confirm", json={"expected_revision": note["revision"]}
    )
    assert conflict.status_code == 409

    # Pelo MCP, rascunho não é instrução.
    server = build_server(configured)

    async def instructions():
        async with Client(server) as mcp:
            result = await mcp.call_tool("list_direction_notes", {"project_id": project})
            return result.structured_content["instructions"]

    assert asyncio.run(instructions()) == []
    jobs_before = len(client.get("/api/jobs").json())
    confirmed = client.post(
        f"/api/direction-notes/{note['id']}/confirm", json={"expected_revision": edited["revision"]}
    ).json()
    assert confirmed["status"] == "confirmed" and confirmed["confirmed_by"] == "Revisor de teste"
    assert len(client.get("/api/jobs").json()) == jobs_before  # confirmar não dispara nenhuma tarefa
    listed = asyncio.run(instructions())
    assert [i["text"] for i in listed] == ["Deixe o bloco 2 mais lento, sem cortar a fala."]
    assert listed[0]["block_position"] == 2

    # Editar a instrução a devolve para rascunho; descartar não apaga.
    reopened = client.patch(
        f"/api/direction-notes/{note['id']}",
        json={"expected_revision": confirmed["revision"], "clear_block": True},
    ).json()
    assert reopened["status"] == "draft" and reopened["block_id"] is None and reopened["confirmed_by"] is None
    discarded = client.post(
        f"/api/direction-notes/{note['id']}/discard", json={"expected_revision": reopened["revision"]}
    ).json()
    assert discarded["status"] == "discarded"
    history = client.get(f"/api/direction-notes/{note['id']}/revisions").json()
    assert [h["change_kind"] for h in history] == [
        "recorded",
        "transcribed",
        "edited",
        "confirmed",
        "edited",
        "discarded",
    ]
    assert history[1]["actor"] == "transcrição local (TVideo)"
    kinds = [h["event_kind"] for h in client.get(f"/api/projects/{project}/history").json()]
    assert "direction_note_confirmed" in kinds and "direction_note_transcribed" in kinds


@needs_ffmpeg
def test_texto_digitado_durante_a_transcricao_e_mantido(settings, tmp_path, gravacao):
    client, app, project, _ = _app(settings, tmp_path)
    sent = client.post(
        f"/api/projects/{project}/direction-notes/voice",
        content=gravacao,
        headers={"content-type": "audio/webm"},
    ).json()
    note = sent["note"]
    client.patch(f"/api/direction-notes/{note['id']}", json={"expected_revision": 1, "text": "Meu texto."})
    _drain(app)
    after = client.get(f"/api/projects/{project}/direction-notes").json()[0]
    assert after["text"] == "Meu texto." and after["machine_text"] == "Deixe o bloco dois mais lento."


def test_sem_ffmpeg_a_nota_fica_para_digitar(settings, tmp_path):
    client, app, project, _ = _app(settings, tmp_path, ffmpeg_path=str(tmp_path / "nao-existe" / "ffmpeg"))
    sent = client.post(
        f"/api/projects/{project}/direction-notes/voice",
        content=b"RIFF....",
        headers={"content-type": "audio/wav"},
    ).json()
    _drain(app)
    note = client.get(f"/api/projects/{project}/direction-notes").json()[0]
    assert note["id"] == sent["note"]["id"]
    assert note["text"] == "" and note["transcription"]["state"] == "unavailable"
    assert "FFmpeg" in note["transcription"]["message"]
    typed = client.patch(
        f"/api/direction-notes/{note['id']}",
        json={"expected_revision": note["revision"], "text": "Digitado."},
    ).json()
    ok = client.post(
        f"/api/direction-notes/{note['id']}/confirm", json={"expected_revision": typed["revision"]}
    )
    assert ok.status_code == 200 and ok.json()["status"] == "confirmed"


def test_validacoes_e_nota_digitada(settings, tmp_path):
    client, _, project, _ = _app(settings, tmp_path)
    bad_type = client.post(
        f"/api/projects/{project}/direction-notes/voice", content=b"x", headers={"content-type": "video/mp4"}
    )
    assert bad_type.status_code == 422 and bad_type.json()["detail"]["code"] == "unsupported_audio"
    empty = client.post(
        f"/api/projects/{project}/direction-notes/voice", content=b"", headers={"content-type": "audio/webm"}
    )
    assert empty.json()["detail"]["code"] == "empty_audio"
    too_big = client.post(
        f"/api/projects/{project}/direction-notes/voice",
        content=b"0" * (25 * 1024 * 1024 + 1),
        headers={"content-type": "audio/webm"},
    )
    assert too_big.status_code == 413
    other_block = client.post(
        f"/api/projects/{project}/direction-notes", json={"text": "x", "block_id": "nao"}
    )
    assert other_block.json()["detail"]["code"] == "unknown_block"
    typed = client.post(f"/api/projects/{project}/direction-notes", json={"text": "  Mais   close  no 6. "})
    assert typed.status_code == 201
    assert typed.json()["text"] == "Mais close no 6." and typed.json()["origin"] == "typed"
    assert typed.json()["transcription"] is None and typed.json()["status"] == "draft"
    assert client.get(f"/api/projects/{project}/direction-notes").json()[0]["has_audio"] is False


@needs_ffmpeg
def test_tarefa_de_voz_so_aparece_junto_com_a_nota(settings, tmp_path, gravacao, monkeypatch):
    """Revisão Windows (P1): o worker não pode pegar a tarefa antes de a nota existir. Aqui o worker REAL roda
    logo depois de CADA transação gravada (o momento mais cedo possível); antes da correção, a tarefa saía numa
    transação própria e falhava com "Nota de direção não encontrada"."""
    from contextlib import contextmanager

    client, app, project, _configured = _app(settings, tmp_path)
    db = app.state.db
    worker = app.state.worker
    original = db.transaction
    state = {"running": False, "runs": 0}

    @contextmanager
    def transaction_then_worker():
        with original() as conn:
            yield conn
        if not state["running"]:
            state["running"] = True
            try:
                if worker.run_once() is not None:
                    state["runs"] += 1
            finally:
                state["running"] = False

    monkeypatch.setattr(db, "transaction", transaction_then_worker)
    sent = client.post(
        f"/api/projects/{project}/direction-notes/voice",
        content=gravacao,
        headers={"content-type": "audio/webm"},
    )
    assert sent.status_code == 201, sent.text
    assert state["runs"] == 1  # o worker pegou a tarefa assim que ela ficou visível
    job = client.get(f"/api/jobs/{sent.json()['job_id']}").json()
    assert job["status"] == "succeeded", job
    notes = client.get(f"/api/projects/{project}/direction-notes").json()
    note = next(n for n in notes if n["id"] == sent.json()["note"]["id"])
    assert note["transcription"]["state"] == "done" and note["text"] == "Deixe o bloco dois mais lento."
