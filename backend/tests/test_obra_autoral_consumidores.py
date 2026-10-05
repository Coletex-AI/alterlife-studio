"""Tarefa 4 do plano autoral: consumidores da origem e guarda única das edições diretas (D-P3).

- Teste-guarda: todas as rotas GET da API e as ferramentas de leitura do MCP num projeto autoral materializado; nenhuma
  responde 500 e nenhuma tenta abrir arquivo de mídia de origem (MediaStore instrumentado).
- Edição direta (dividir, unir, mover limite, editar cena, falas, itens da cena) é recusada com ``authored_owned`` e
  não grava nada; nos projetos com vídeo nada muda."""

from __future__ import annotations

import asyncio
import re
import uuid

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from mcp import Client

from alterlife.adaptation.derive import DeriveRequest, derive_project
from alterlife.api.app import create_app
from alterlife.domain.errors import InvalidOperation
from alterlife.domain.library import EntityBlockLink, EntityBlocksUpdate
from alterlife.domain.models import BlockPatch, SegmentPatch
from alterlife.library.service import set_entity_blocks
from alterlife.mcp.server import build_server
from alterlife.storage.media import MediaStore
from alterlife.storyboard import service as storyboard
from obra_autoral_apoio import S, blocos, cena, decidir, elenco, falas, projeto_vazio, propor

BASE = "http://127.0.0.1:8742"


@pytest.fixture
def obra(db, store):
    e = elenco(db, store, projeto_vazio(db))
    propor(db, e, [cena(e, "A", 6, [("Oi.", 1, 2)]), cena(e, "B", 4, [("Tchau.", 0.5, 1.5)])])
    decidir(db, e.project_id)
    return e


def _fingerprint(db, project_id: str) -> dict:
    tables = ("storyboard_blocks", "transcript_segments", "block_library_links", "prompts", "approvals", "history",
              "storyboard_block_revisions")  # fmt: skip
    with db.read() as conn:
        out = {}
        for t in tables:
            where = "project_id = ?" if t != "storyboard_block_revisions" else (
                "block_id IN (SELECT id FROM storyboard_blocks WHERE project_id = ?)")  # fmt: skip
            out[t] = conn.execute(f"SELECT * FROM {t} WHERE {where} ORDER BY rowid", (project_id,)).fetchall()  # noqa: S608
        return out


def test_rotas_get_e_leituras_do_mcp_nao_quebram_nem_abrem_midia(
    db, store, settings, obra, monkeypatch
) -> None:
    opened: list[tuple[str, str]] = []
    original = MediaStore.resolve

    def spy(self, *, project_id, storage, relative_path, linked_root):
        opened.append((project_id, relative_path))
        return original(self, project_id=project_id, storage=storage, relative_path=relative_path,
                        linked_root=linked_root)  # fmt: skip

    monkeypatch.setattr(MediaStore, "resolve", spy)
    b = blocos(db, obra.project_id)
    f = falas(db, obra.project_id)
    with db.read() as conn:
        prompt_id = conn.execute(
            "SELECT id FROM prompts WHERE project_id = ?", (obra.project_id,)
        ).fetchone()[0]
    values = {
        "project_id": obra.project_id, "block_id": b["c01"]["id"], "segment_id": f["f01"]["id"],
        "entity_id": obra.ids["framboesa"], "variant_id": obra.variants["manha"], "prompt_id": prompt_id,
    }  # fmt: skip
    app = create_app(settings)
    client = TestClient(app, base_url=BASE)
    answers = {}
    for route in app.routes:
        if (
            not isinstance(route, APIRoute)
            or "GET" not in route.methods
            or not route.path.startswith("/api/")
        ):
            continue
        path = re.sub(r"\{(\w+)\}", lambda m: values.get(m.group(1), str(uuid.uuid4())), route.path)
        response = client.get(path)
        answers[route.path] = response.status_code
        assert response.status_code < 500, (route.path, response.status_code, response.text[:300])
    assert answers["/api/projects/{project_id}"] == 200
    assert answers["/api/projects/{project_id}/prompts"] == 200
    assert answers["/api/projects/{project_id}/exports/review-package.zip"] == 200  # sai sem mídia
    assert answers["/api/projects/{project_id}/timeline"] == 200  # Fase 2: linha do tempo da obra autoral
    project = client.get(f"/api/projects/{obra.project_id}").json()
    assert project["project"]["origin_kind"] == "autoral" and project["media"] == []

    server = build_server(settings, db=db, store=store)

    async def reads():
        async with Client(server) as mcp:
            out = {}
            for name in ("list_projects", "get_project", "get_storyboard", "get_transcript", "list_references",
                         "get_character_profiles", "get_story_synopsis", "list_prompts", "list_direction_notes",
                         "list_jobs", "get_assembly"):  # fmt: skip
                args = {} if name in ("list_projects", "list_jobs") else {"project_id": obra.project_id}
                out[name] = await mcp.call_tool(name, args)
            out["get_frame"] = await mcp.call_tool("get_frame", {"frame_id": str(uuid.uuid4())})
            return out

    results = asyncio.run(reads())
    for name, result in results.items():
        if name == "get_frame":
            assert result.is_error  # não há frames na obra autoral
        else:
            assert not result.is_error, (name, result.content)
    assert [p for p, rel in opened if p == obra.project_id and not rel.startswith("library/")] == []


@pytest.mark.parametrize(
    "acao",
    [
        lambda db, b, f, e: storyboard.update_block(
            db, b["c01"]["id"], b["c01"]["revision"], BlockPatch(title="X")
        ),
        lambda db, b, f, e: storyboard.update_block(
            db, b["c01"]["id"], b["c01"]["revision"], BlockPatch(source_end_us=5 * S)
        ),  # fmt: skip
        lambda db, b, f, e: storyboard.split_block(db, b["c01"]["id"], b["c01"]["revision"], 3 * S),
        lambda db, b, f, e: storyboard.merge_with_next(
            db, b["c01"]["id"], b["c01"]["revision"], b["c02"]["id"], b["c02"]["revision"]
        ),  # fmt: skip
        lambda db, b, f, e: storyboard.update_segment(
            db, f["f01"]["id"], f["f01"]["revision"], SegmentPatch(text="Y")
        ),
        lambda db, b, f, e: storyboard.delete_segment(db, f["f01"]["id"], f["f01"]["revision"]),
        lambda db, b, f, e: storyboard.create_segment(db, e.project_id, 2, 0, S, "Nova"),
    ],
    ids=["editar", "mover-limite", "dividir", "unir", "editar-fala", "excluir-fala", "nova-fala"],
)
def test_edicao_direta_na_obra_autoral_e_recusada(db, obra, acao) -> None:
    antes = _fingerprint(db, obra.project_id)
    with pytest.raises(InvalidOperation) as exc:
        acao(db, blocos(db, obra.project_id), falas(db, obra.project_id), obra)
    assert exc.value.code == "authored_owned"
    assert _fingerprint(db, obra.project_id) == antes


def test_itens_da_cena_pela_biblioteca_sao_recusados(db, store, obra) -> None:
    b = blocos(db, obra.project_id)
    antes = _fingerprint(db, obra.project_id)
    with pytest.raises(InvalidOperation) as exc:
        set_entity_blocks(db, store, obra.ids["ameixa"], EntityBlocksUpdate(blocks=[EntityBlockLink(block_id=b["c01"]["id"])]),
                          "Coletex")  # fmt: skip
    assert exc.value.code == "authored_owned"
    assert _fingerprint(db, obra.project_id) == antes


def test_obra_autoral_nao_e_origem_de_adaptacao(db, store, obra) -> None:
    with pytest.raises(InvalidOperation) as exc:
        derive_project(db, store, obra.project_id, DeriveRequest(name="Derivado"), "Coletex", "human")
    assert exc.value.code == "project_is_authored"


def test_esteira_da_obra_autoral_nao_pede_leitura(db, store, obra) -> None:
    from alterlife.pipeline.service import build_pipeline

    view = build_pipeline(db, store, obra.project_id)
    assert len(view.scenes) == 2
    for scene in view.scenes:
        first = scene.stages[0]
        assert first.label == "Roteiro autoral" and "leia pelo MCP" not in first.summary
        assert first.summary.startswith("Roteiro autoral aprovado (rev. 1")
