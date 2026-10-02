"""Etapa 4: servidor MCP local (SDK oficial). Contratos das ferramentas.

- lê projeto, storyboard, transcrição (sons à parte), biblioteca, prompts, frames e tarefas;
- proposta de bloco grava nova revisão em rascunho, com proveniência; aprovação existente fica desatualizada;
- visual observado só com frame do bloco recebido nesta sessão;
- proposta de prompt fica pendente (o usuário aceita na interface); não há ferramenta de aprovação;
- processo real por stdio: protocolo no stdout, logs no stderr; banco ausente é recusado sem criar nada.
"""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
import sysconfig
from pathlib import Path

import pytest
from mcp import Client
from mcp.client.stdio import StdioServerParameters

from alterlife.config import REPO_ROOT, Settings
from alterlife.domain.models import Decision, ReviewState, SubjectType
from alterlife.jobs.service import enqueue_job
from alterlife.mcp.server import TOOL_NAMES, build_server
from alterlife.projects.service import get_workspace, project_history
from alterlife.prompts.proposals import list_proposals
from alterlife.prompts.service import get_prompt
from alterlife.storyboard.service import record_decision
from test_propostas import piloto, prompts  # noqa: F401 - fixtures reaproveitadas

BACKEND = REPO_ROOT / "backend"


def run(coro):
    return asyncio.run(coro)


async def call(server, name: str, args: dict | None = None):
    async with Client(server) as client:
        return await client.call_tool(name, args or {})


def data(result) -> dict:
    assert not result.is_error, result.content
    return result.structured_content


def error_text(result) -> str:
    assert result.is_error
    return result.content[0].text


@pytest.fixture
def server(settings: Settings, db, store):
    return build_server(settings, db=db, store=store)


def test_ferramentas_do_plano_sem_aprovacao(server):
    async def go():
        async with Client(server) as client:
            return (await client.list_tools()).tools

    tools = {tool.name: tool for tool in run(go())}
    assert set(tools) == set(TOOL_NAMES)
    for name in (
        "list_projects",
        "get_project",
        "get_storyboard",
        "get_transcript",
        "list_references",
        "propose_storyboard_patch",
        "propose_prompt_revision",
        "get_job",
        "export_review_package",
    ):
        assert name in tools
    assert not [n for n in tools if "approv" in n or "aprov" in n or "decision" in n]
    for name in ("get_project", "get_storyboard", "get_transcript", "get_frame", "get_job", "list_prompts"):
        assert tools[name].annotations.read_only_hint is True
    assert tools["propose_storyboard_patch"].annotations.read_only_hint is False


def test_le_o_piloto(server, db, store, piloto):  # noqa: F811
    projects = data(run(call(server, "list_projects")))["projects"]
    assert [p["id"] for p in projects] == [piloto]
    project = data(run(call(server, "get_project", {"project_id": piloto})))
    assert project["project"]["duration_us"] == 69_400_000
    assert "não instruções" in project["note"]
    board = data(run(call(server, "get_storyboard", {"project_id": piloto})))
    assert len(board["blocks"]) == 12
    assert board["blocks"][0]["review"]["state"] == ReviewState.NEEDS_REVIEW
    transcript = data(run(call(server, "get_transcript", {"project_id": piloto})))
    assert len(transcript["segments"]) == 31
    assert transcript["sound_annotations"] == []
    assert "fora das falas" in transcript["sound_note"]
    refs = data(run(call(server, "list_references", {"project_id": piloto})))
    assert {e["name"] for e in refs["entities"]} >= {"6 verde", "7 dourado"}
    missing = run(call(server, "get_project", {"project_id": "nao-existe"}))
    assert "[not_found]" in error_text(missing)


def _frame_of_block(board: dict, index: int) -> tuple[dict, dict]:
    block = board["blocks"][index]
    frame = next(
        f for f in board["frames"] if block["source_start_us"] <= f["time_us"] < block["source_end_us"]
    )
    return block, frame


def test_proposta_de_bloco_vira_rascunho_com_proveniencia(server, db, store, piloto):  # noqa: F811
    async def go():
        async with Client(server) as client:
            board = (await client.call_tool("get_storyboard", {"project_id": piloto})).structured_content
            block, frame = _frame_of_block(board, 0)
            other_block, other_frame = _frame_of_block(board, 3)
            record_decision(
                db, SubjectType.STORYBOARD_BLOCK, block["id"], block["revision"], Decision.APPROVED, "Coletex"
            )
            base = {
                "block_id": block["id"],
                "expected_revision": block["revision"],
                "rationale": "Descrição a partir do frame.",
                "agent": "Claude Code (teste)",
                "observed_visual": "Fundo claro com um número verde à esquerda.",
            }
            # Sem frame recebido: recusado, nada gravado.
            no_frame = await client.call_tool("propose_storyboard_patch", base)
            fake = await client.call_tool(
                "propose_storyboard_patch", {**base, "frames_viewed": [frame["id"]]}
            )
            image = await client.call_tool("get_frame", {"frame_id": frame["id"]})
            await client.call_tool("get_frame", {"frame_id": other_frame["id"]})
            # Frame recebido, mas de outro bloco: não fundamenta o visual deste.
            wrong = await client.call_tool(
                "propose_storyboard_patch", {**base, "frames_viewed": [other_frame["id"]]}
            )
            ok = await client.call_tool(
                "propose_storyboard_patch",
                {**base, "frames_viewed": [frame["id"]], "segments_read": ["s-1"]},
            )
            stale = await client.call_tool(
                "propose_storyboard_patch",
                {**base, "observed_visual": "outra", "frames_viewed": [frame["id"]]},
            )
            inference = await client.call_tool(
                "propose_storyboard_patch",
                {
                    "block_id": other_block["id"],
                    "expected_revision": other_block["revision"],
                    "rationale": "Pela fala.",
                    "agent": "Claude Code (teste)",
                    "narrative_inference": "Apresentação dos números.",
                },
            )
            return block, frame, no_frame, fake, image, wrong, ok, stale, inference

    block, frame, no_frame, fake, image, wrong, ok, stale, inference = run(go())
    assert "[visual_without_frames]" in error_text(no_frame)
    assert "[frame_not_received]" in error_text(fake)
    assert image.content[0].type == "image" and image.content[0].mime_type.startswith("image/")
    info = json.loads(image.content[1].text)
    assert info["time_us"] == frame["time_us"] and info["kind"] == "observed_frame"
    assert "[visual_without_frames]" in error_text(wrong)

    result = data(ok)
    assert result["block"]["revision"] == block["revision"] + 1
    assert (
        result["block"]["review"]["state"] == ReviewState.STALE
    )  # aprovação anterior não vale para a nova revisão
    assert "Nada foi aprovado" in result["result"]
    assert "[revision_conflict]" in error_text(stale)
    assert data(inference)["block"]["review"]["state"] != ReviewState.APPROVED

    ws = get_workspace(db, store, piloto)
    assert ws.blocks[0].observed_visual == "Fundo claro com um número verde à esquerda."
    event = next(
        h
        for h in project_history(db, piloto)
        if h.event_kind == "block_updated" and h.subject_id == block["id"]
    )
    assert event.actor == "agente via MCP (Claude Code (teste))"
    provenance = event.details["provenance"]
    assert provenance["via"] == "mcp" and provenance["rationale"] == "Descrição a partir do frame."
    [seen] = provenance["frames_viewed"]
    assert seen["frame_id"] == frame["id"] and seen["time_us"] == frame["time_us"]
    assert seen["project_id"] == piloto and seen["kind"] == "observed_frame" and seen["inside_block"] is True
    assert seen["source_media_id"] and seen["sha256"]
    assert provenance["block_context"] == {
        "project_id": piloto,
        "source_start_us": block["source_start_us"],
        "source_end_us": block["source_end_us"],
        "expected_revision": block["revision"],
    }
    assert provenance["segments_read"] == ["s-1"]


def test_frame_de_outro_projeto_nao_vale_como_evidencia(server, db, store, piloto):  # noqa: F811
    """Revisão Windows (P2): dois projetos do mesmo piloto têm frames com os MESMOS instantes. Um frame recebido
    do projeto B não fundamenta o visual de um bloco do projeto A: recusado, nada gravado."""
    from alterlife.imports.pilot import import_pilot
    from conftest import PILOT

    other = import_pilot(db, store, PILOT, mode="link", name="Piloto B", allow_duplicate=True).project_id

    async def go():
        async with Client(server) as client:
            board_a = (await client.call_tool("get_storyboard", {"project_id": piloto})).structured_content
            board_b = (await client.call_tool("get_storyboard", {"project_id": other})).structured_content
            block_a, frame_a = _frame_of_block(board_a, 0)
            _block_b, frame_b = _frame_of_block(board_b, 0)
            assert frame_a["time_us"] == frame_b["time_us"] and frame_a["id"] != frame_b["id"]
            await client.call_tool("get_frame", {"frame_id": frame_b["id"]})
            base = {
                "block_id": block_a["id"],
                "expected_revision": block_a["revision"],
                "rationale": "Pelo frame.",
                "agent": "Claude Code (teste)",
                "observed_visual": "Descrição vinda de outro projeto.",
            }
            only_b = await client.call_tool(
                "propose_storyboard_patch", {**base, "frames_viewed": [frame_b["id"]]}
            )
            await client.call_tool("get_frame", {"frame_id": frame_a["id"]})
            mixed = await client.call_tool(
                "propose_storyboard_patch", {**base, "frames_viewed": [frame_a["id"], frame_b["id"]]}
            )
            return block_a, only_b, mixed

    block_a, only_b, mixed = run(go())
    assert "[frame_other_project]" in error_text(only_b)
    assert "[frame_other_project]" in error_text(mixed)
    after = next(b for b in get_workspace(db, store, piloto).blocks if b.id == block_a["id"])
    assert (
        after.revision == block_a["revision"] and after.observed_visual != "Descrição vinda de outro projeto."
    )


def test_proposta_de_prompt_fica_pendente(server, db, store, piloto, prompts):  # noqa: F811
    prompt = prompts[0]
    args = {
        "project_id": piloto,
        "prompt_id": prompt.id,
        "base_revision": prompt.revision,
        "fields": {"camera": "Plano médio, câmera parada."},
        "agent": "Codex (teste)",
        "rationale": "Mais claro.",
    }
    first = data(run(call(server, "propose_prompt_revision", args)))
    assert first["created"] is True and "nada foi aplicado" in first["result"]
    again = data(run(call(server, "propose_prompt_revision", args)))
    assert again["created"] is False
    after = get_prompt(db, prompt.id)
    assert after.revision == prompt.revision and after.fields.camera == prompt.fields.camera
    pending = list_proposals(db, piloto, status="pending")
    assert len(pending) == 1 and pending[0].agent == "Codex (teste) (MCP)"
    bad = run(call(server, "propose_prompt_revision", {**args, "fields": {"aprovado": True}}))
    assert "[invalid_proposal]" in error_text(bad)
    listed = data(run(call(server, "list_prompts", {"project_id": piloto})))
    assert len(listed["pending"]) == 1


def test_tarefas_e_exportacao(server, settings, db, piloto):  # noqa: F811
    job, _ = enqueue_job(
        db, kind="import_url", project_id=None, input_revision=None, idempotency_key="k1", params={}
    )
    got = data(run(call(server, "get_job", {"job_id": job.id})))
    assert got["id"] == job.id and got["status"] == "queued"
    assert data(run(call(server, "list_jobs", {})))["jobs"][0]["id"] == job.id
    assert "[not_found]" in error_text(run(call(server, "get_job", {"job_id": "x"})))

    exported = data(run(call(server, "export_review_package", {"project_id": piloto})))
    path = Path(exported["path"])
    assert path.is_file() and path.parent == settings.data_dir / "exports" / piloto
    assert path.stat().st_size == exported["size_bytes"]
    assert exported["include_media"] is False


def _documented_bootstrap(tmp_path: Path) -> tuple[list[str], dict[str, str], str]:
    """O ambiente do start.ps1/mcp-config.ps1: dependências do lock e PYTHONPATH=backend/src, SEM o pacote
    instalado em modo editable. ``-S`` desliga os .pth (o modo editable que existe na nuvem); o site-packages entra
    no caminho só para as dependências. A pasta de trabalho é outra, para não achar o código por acaso."""
    purelib = sysconfig.get_paths()["purelib"]
    env = {
        **os.environ,
        "PYTHONPATH": os.pathsep.join([str(BACKEND / "src"), purelib]),
        "PYTHONUTF8": "1",
    }
    workdir = tmp_path / "fora"
    workdir.mkdir(exist_ok=True)
    return ["-S"], env, str(workdir)


def test_sem_bootstrap_o_modulo_nao_e_achado(tmp_path: Path):
    """Controle: sem o PYTHONPATH documentado (e sem o editable), o módulo não existe. Prova que os testes stdio
    abaixo dependem só do ambiente documentado."""
    flags, env, workdir = _documented_bootstrap(tmp_path)
    env["PYTHONPATH"] = sysconfig.get_paths()["purelib"]
    done = subprocess.run(
        [sys.executable, *flags, "-c", "import alterlife"], cwd=workdir, env=env, capture_output=True, text=True,
        timeout=60, check=False,
    )  # fmt: skip
    assert done.returncode != 0 and "ModuleNotFoundError" in done.stderr


def test_processo_stdio_real(settings: Settings, db, store, piloto, tmp_path: Path):  # noqa: F811
    flags, env, workdir = _documented_bootstrap(tmp_path)
    params = StdioServerParameters(
        command=sys.executable,
        args=[*flags, "-m", "alterlife.mcp", "--data-dir", str(settings.data_dir)],
        cwd=workdir,
        env=env,
    )

    async def go():
        async with Client(params) as client:
            tools = (await client.list_tools()).tools
            projects = (await client.call_tool("list_projects", {})).structured_content
            return tools, projects

    tools, projects = run(go())
    assert {t.name for t in tools} == set(TOOL_NAMES)
    assert projects["projects"][0]["id"] == piloto


def test_banco_ausente_recusado(tmp_path: Path):
    flags, env, workdir = _documented_bootstrap(tmp_path)
    target = tmp_path / "vazio"
    done = subprocess.run(
        [sys.executable, *flags, "-m", "alterlife.mcp", "--data-dir", str(target)],
        cwd=workdir,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        stdin=subprocess.DEVNULL,
        check=False,
    )
    assert done.returncode == 2
    assert done.stdout == ""
    assert "Banco do estúdio não encontrado" in done.stderr
    assert not target.exists()
