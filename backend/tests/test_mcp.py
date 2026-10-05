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
    assert tools["propose_library_item"].annotations.read_only_hint is False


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


# Sobe o processo com ``-S`` e depois aplica, à mão, os ``.pth`` do site-packages — menos os do próprio aplicativo
# (instalação editable, que só existe na nuvem). Assim as dependências inicializam como no uso documentado (no
# Windows o ``pywin32.pth`` põe ``win32``/``win32/lib``/``pythonwin`` no caminho e importa o ``pywin32_bootstrap``),
# mas o código do estúdio só pode vir do PYTHONPATH. Uso: ``python -S -c BOOT <módulo> [args...]``.
BOOT = """
import os, runpy, site, sys
for sitedir in os.environ["ALTERLIFE_TESTE_SITEDIRS"].split(os.pathsep):
    if sitedir not in sys.path:
        sys.path.append(sitedir)
    for name in sorted(os.listdir(sitedir)):
        if name.endswith(".pth") and "alterlife" not in name.lower():
            site.addpackage(sitedir, name, None)
module = sys.argv[1]
sys.argv = [module, *sys.argv[2:]]
runpy.run_module(module, run_name="__main__", alter_sys=True)
"""


def _documented_bootstrap(tmp_path: Path) -> tuple[list[str], dict[str, str], str]:
    """O ambiente do start.ps1/mcp-config.ps1: dependências do lock e PYTHONPATH=backend/src, SEM o pacote
    instalado em modo editable. Devolve o prefixo (``-S -c BOOT``; o módulo vem logo depois), o ambiente e uma
    pasta de trabalho de fora, para não achar o código por acaso."""
    env = {
        **os.environ,
        "PYTHONPATH": str(BACKEND / "src"),
        "PYTHONUTF8": "1",
        "ALTERLIFE_TESTE_SITEDIRS": sysconfig.get_paths()["purelib"],
    }
    workdir = tmp_path / "fora"
    workdir.mkdir(exist_ok=True)
    return ["-S", "-c", BOOT], env, str(workdir)


def test_sem_bootstrap_o_modulo_nao_e_achado(tmp_path: Path):
    """Controle: sem o PYTHONPATH documentado (e sem o editable), o módulo não existe. Prova que os testes stdio
    abaixo dependem só do ambiente documentado."""
    prefix, env, workdir = _documented_bootstrap(tmp_path)
    env.pop("PYTHONPATH")
    done = subprocess.run(
        [sys.executable, *prefix, "alterlife.mcp", "--help"], cwd=workdir, env=env, capture_output=True,
        text=True, timeout=60, stdin=subprocess.DEVNULL, check=False,
    )  # fmt: skip
    assert done.returncode != 0 and "No module named 'alterlife'" in done.stderr


def test_bootstrap_aplica_pth_das_dependencias_e_ignora_o_editable(tmp_path: Path):
    """Revisão de d936b4d: com ``-S`` puro, o ``pywin32.pth`` não rodava e o MCP caía com "No module named
    'pywintypes'" no Windows. Aqui um site-packages de mentira imita o pywin32 (pasta relativa + ``import`` de
    bootstrap) e um editable do aplicativo: o primeiro tem de valer, o segundo não."""
    fake = tmp_path / "site-packages"
    (fake / "win32" / "lib").mkdir(parents=True)
    (fake / "win32" / "lib" / "pywintypes.py").write_text("OK = True\n", encoding="utf-8")
    (fake / "pywin32_bootstrap.py").write_text(
        "import os\nos.environ['BOOTSTRAP_RODOU'] = '1'\n", encoding="utf-8"
    )
    (fake / "pywin32.pth").write_text("win32\nwin32/lib\nimport pywin32_bootstrap\n", encoding="utf-8")
    (fake / "_editable_impl_alterlife_studio.pth").write_text(str(BACKEND / "src") + "\n", encoding="utf-8")
    (fake / "sonda.py").write_text(
        "import importlib.util, os, pywintypes\n"
        "print(pywintypes.OK, os.environ.get('BOOTSTRAP_RODOU'), importlib.util.find_spec('alterlife') is None)\n",
        encoding="utf-8",
    )
    prefix, env, workdir = _documented_bootstrap(tmp_path)
    env.pop("PYTHONPATH")
    env["ALTERLIFE_TESTE_SITEDIRS"] = str(fake)
    done = subprocess.run(
        [sys.executable, *prefix, "sonda"], cwd=workdir, env=env, capture_output=True, text=True, timeout=60,
        stdin=subprocess.DEVNULL, check=False,
    )  # fmt: skip
    assert done.returncode == 0, done.stderr
    assert done.stdout.split() == ["True", "1", "True"]


def test_processo_stdio_real(settings: Settings, db, store, piloto, tmp_path: Path):  # noqa: F811
    prefix, env, workdir = _documented_bootstrap(tmp_path)
    params = StdioServerParameters(
        command=sys.executable,
        args=[*prefix, "alterlife.mcp", "--data-dir", str(settings.data_dir)],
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
    prefix, env, workdir = _documented_bootstrap(tmp_path)
    target = tmp_path / "vazio"
    done = subprocess.run(
        [sys.executable, *prefix, "alterlife.mcp", "--data-dir", str(target)],
        cwd=workdir,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
        stdin=subprocess.DEVNULL,
        check=False,
    )
    assert done.returncode == 2
    assert done.stdout == ""
    assert "Banco do estúdio não encontrado" in done.stderr
    assert not target.exists()


# ------------------------------------------------------------------ biblioteca: proposta em rascunho com evidência


def test_proposta_de_item_da_biblioteca_vira_rascunho_com_evidencia(server, db, store, piloto):  # noqa: F811
    from alterlife.library.service import library_view
    from midia_sintetica import needs_ffmpeg  # noqa: F401 - o recorte usa o FFmpeg do computador

    async def go():
        async with Client(server) as client:
            board = (await client.call_tool("get_storyboard", {"project_id": piloto})).structured_content
            block, frame = _frame_of_block(board, 0)
            far_block, far_frame = _frame_of_block(board, 5)
            base = {
                "project_id": piloto,
                "kind": "setting",
                "name": "Rua de terra",
                "identity_spec": "Rua de terra com casa de madeira ao fundo.",
                "block_ids": [block["id"]],
                "agent": "Claude Code (teste)",
                "evidence": [
                    {
                        "frame_id": frame["id"],
                        "caption": "A rua ao fundo",
                        "region": {"x": 0, "y": 0, "width": 64, "height": 64},
                    }
                ],
            }
            not_seen = await client.call_tool("propose_library_item", base)
            await client.call_tool("get_frame", {"frame_id": frame["id"]})
            await client.call_tool("get_frame", {"frame_id": far_frame["id"]})
            outside = await client.call_tool(
                "propose_library_item", {**base, "evidence": [{"frame_id": far_frame["id"], "caption": "x"}]}
            )
            bad_region = await client.call_tool(
                "propose_library_item",
                {
                    **base,
                    "evidence": [
                        {
                            "frame_id": frame["id"],
                            "caption": "x",
                            "region": {"x": 0, "y": 0, "width": 99999, "height": 64},
                        }
                    ],
                },
            )
            ok = await client.call_tool("propose_library_item", base)
            again = await client.call_tool(
                "propose_library_item",
                {**base, "identity_spec": "Texto que não pode sobrescrever o anterior."},
            )
            return not_seen, outside, bad_region, ok, again, block

    not_seen, outside, bad_region, ok, again, block = run(go())
    assert "[frame_not_received]" in error_text(not_seen)
    assert "[frame_outside_blocks]" in error_text(outside)
    assert "[region]" in error_text(bad_region)
    created = data(ok)
    assert created["created"] is True and created["blocks"] == [block["position"]]
    assert len(created["references_added"]) == 1 and created["references_added"][0]["state"] == "draft"
    caption = created["references_added"][0]["caption"]
    assert "A rua ao fundo" in caption and "região x=0 y=0 64×64 px" in caption and "via MCP" in caption
    repeated = data(again)
    assert repeated["created"] is False and repeated["references_added"] == []  # mesma imagem: não duplica
    entity = next(e for e in library_view(db, store, piloto).entities if e.name == "Rua de terra")
    assert entity.review.state == ReviewState.DRAFT  # nada aprovado
    assert (
        entity.identity_spec == "Rua de terra com casa de madeira ao fundo."
    )  # texto humano/anterior preservado
    assert [b.block_id for b in entity.blocks] == [block["id"]]
    assert len(entity.references) == 1 and entity.references[0].review.state == ReviewState.DRAFT
    history = project_history(db, piloto)
    assert any(
        h.event_kind == "library_entity_created" and h.actor.startswith("agente via MCP") for h in history
    )


# ------------------------------------------------------------- ficha dramática (D2, 04/10/2026)

FICHA = {
    "role": "Rival elegante que provoca a transformação.",
    "voice": "Frases curtas e irônicas.",
}


def test_ficha_dramatica_le_propoe_e_nao_aprova(server, db, store, piloto, prompts):  # noqa: F811
    from alterlife.domain.prompts import PromptFieldsPatch
    from alterlife.library import dramatic_profiles
    from alterlife.prompts.service import update_prompt

    async def tools():
        async with Client(server) as client:
            return {t.name: t for t in (await client.list_tools()).tools}

    listed = run(tools())
    for name in ("get_character_profiles", "get_story_synopsis"):
        assert listed[name].annotations.read_only_hint is True
    assert listed["propose_character_profile"].annotations.read_only_hint is False

    lidas = data(run(call(server, "get_character_profiles", {"project_id": piloto})))
    assert "note" in lidas
    dourado = next(p for p in lidas["profiles"] if p["entity_name"] == "7 dourado")
    assert dourado["current"] is None
    sources = [{k: s[k] for k in ("kind", "ref_id", "revision")} for s in dourado["current_sources"]]
    assert any(s["kind"] == "roteiro" for s in sources)

    # Um roteiro do personagem muda depois da leitura: a proposta é recusada e nada é gravado.
    roteiro = next(s for s in dourado["current_sources"] if s["kind"] == "roteiro")
    prompt = next(p for p in prompts if p.id == roteiro["ref_id"])
    update_prompt(db, prompt.id, prompt.revision, PromptFieldsPatch(camera="Plano aberto, câmera parada."))
    args = {
        "entity_id": dourado["entity_id"],
        "agent": "Claude Code (teste)",
        "expected_revision": 0,
        "fields": FICHA,
        "sources_read": sources,
    }
    stale = error_text(run(call(server, "propose_character_profile", args)))
    assert "profile_sources_changed" in stale and prompt.id in stale
    assert dramatic_profiles.profile_view(db, dourado["entity_id"]).current is None

    # Relida, a proposta grava como do agente e fica pendente.
    again = data(run(call(server, "get_character_profiles", {"project_id": piloto})))
    dourado = next(p for p in again["profiles"] if p["entity_name"] == "7 dourado")
    args["sources_read"] = [
        {k: s[k] for k in ("kind", "ref_id", "revision")} for s in dourado["current_sources"]
    ]
    done = data(run(call(server, "propose_character_profile", args)))
    assert done["revision"] == 1 and done["status"] == "proposed"
    view = dramatic_profiles.profile_view(db, dourado["entity_id"])
    assert view.current.author_kind == "agent" and view.current.author.startswith("agente via MCP")
    assert view.approved is None

    assert data(run(call(server, "get_story_synopsis", {"project_id": piloto})))["current"] is None
