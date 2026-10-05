"""Tarefa 6 e ponto 1 do plano autoral, pelo protocolo MCP real (em processo).

Primeiros itens da Biblioteca num projeto vazio, sem frames: só com descrição (notes obrigatório) ou com imagens que
Coletex enviou (list_library_uploads + get_reference_image). O item fica em rascunho até a decisão na Biblioteca;
nenhuma ferramenta aprova. Roteiro autoral lido e proposto pelo MCP; a decisão é da interface."""

from __future__ import annotations

import asyncio
import hashlib

import pytest
from mcp import Client

from alterlife.authored import script as authored
from alterlife.domain.models import ReviewState
from alterlife.library.service import library_view, upload_reference_image
from alterlife.mcp.server import TOOL_NAMES, build_server
from alterlife.projects.service import project_history
from obra_autoral_apoio import S, cena, decidir, elenco, projeto_vazio, propor
from test_biblioteca import png

AGENT = "Claude Code (teste)"


@pytest.fixture
def server(settings, db, store):
    return build_server(settings, db=db, store=store)


def run(coro):
    return asyncio.run(coro)


def err(result) -> str:
    assert result.is_error, result.content
    return result.content[0].text


def ok(result) -> dict:
    assert not result.is_error, result.content
    return result.structured_content


def _item(project_id, **extra):
    return {"project_id": project_id, "kind": "character", "name": "Framboesa", "agent": AGENT,
            "identity_spec": "Moça framboesa de olhos grandes.", **extra}  # fmt: skip


def test_lista_de_ferramentas_sem_aprovacao(server) -> None:
    async def go():
        async with Client(server) as client:
            return await client.list_tools()

    names = {t.name for t in run(go()).tools}
    assert names == set(TOOL_NAMES)
    assert {
        "get_authored_script",
        "propose_authored_script",
        "list_library_uploads",
        "get_reference_image",
    } <= names
    assert not [n for n in names if "approve" in n or "decide" in n or "aprovar" in n]


def test_primeiro_personagem_so_com_descricao_no_projeto_vazio(server, db, store) -> None:
    pid = projeto_vazio(db)

    async def go():
        async with Client(server) as client:
            missing = await client.call_tool("propose_library_item", _item(pid))
            created = await client.call_tool(
                "propose_library_item", _item(pid, notes="Do briefing de Coletex (05/10).")
            )
            frame = await client.call_tool(
                "propose_library_item", _item(pid, notes="x", evidence=[{"frame_id": "f", "caption": "x"}])
            )
            scenes = await client.call_tool("propose_library_item", _item(pid, notes="x", block_ids=["b"]))
            again = await client.call_tool(
                "propose_library_item", _item(pid, notes="y", identity_spec="Outro texto.")
            )
            return missing, created, frame, scenes, again

    missing, created, frame, scenes, again = run(go())
    assert "[basis_missing]" in err(missing)
    assert "[no_media_frames]" in err(frame)
    assert "[no_scenes]" in err(scenes)
    data = ok(created)
    assert data["created"] is True and data["blocks"] == [] and data["references_added"] == []
    assert ok(again)["created"] is False  # mesmo nome: completa, não duplica
    entity = library_view(db, store, pid).entities[0]
    assert entity.review.state == ReviewState.DRAFT and entity.revision == 1  # rascunho, nada aprovado
    assert entity.identity_spec == "Moça framboesa de olhos grandes."  # texto anterior preservado
    assert "Do briefing de Coletex" in entity.notes and "sem imagem" in entity.notes
    with db.read() as conn:
        assert conn.execute("SELECT COUNT(*) FROM approvals WHERE project_id = ?", (pid,)).fetchone()[0] == 0
    assert any(h.event_kind == "library_entity_created" and h.actor.startswith("agente via MCP")
               for h in project_history(db, pid))  # fmt: skip


def test_personagem_com_imagem_enviada_por_coletex(server, db, store) -> None:
    pid = projeto_vazio(db)
    other = projeto_vazio(db, "Outro projeto")
    content = png(48, 48, (220, 40, 90))
    asset = upload_reference_image(db, store, pid, content, "framboesa-rascunho.png", "Coletex").asset
    foreign = upload_reference_image(
        db, store, other, png(40, 40, (10, 10, 200)), "alheia.png", "Coletex"
    ).asset

    async def go():
        async with Client(server) as client:
            uploads = await client.call_tool("list_library_uploads", {"project_id": pid})
            not_seen = await client.call_tool("propose_library_item", _item(
                pid, evidence=[{"reference_asset_id": asset.id, "caption": "Framboesa de frente"}]))  # fmt: skip
            await client.call_tool("get_reference_image", {"asset_id": asset.id})
            await client.call_tool("get_reference_image", {"asset_id": foreign.id})
            alien = await client.call_tool("propose_library_item", _item(
                pid, evidence=[{"reference_asset_id": foreign.id, "caption": "x"}]))  # fmt: skip
            good = await client.call_tool("propose_library_item", _item(
                pid, evidence=[{"reference_asset_id": asset.id, "caption": "Framboesa de frente"}]))  # fmt: skip
            after = await client.call_tool("list_library_uploads", {"project_id": pid})
            return uploads, not_seen, alien, good, after

    uploads, not_seen, alien, good, after = run(go())
    assert [u["asset_id"] for u in ok(uploads)["uploads"]] == [asset.id]
    assert "[image_not_received]" in err(not_seen)
    assert "[image_other_project]" in err(alien)
    added = ok(good)["references_added"]
    assert len(added) == 1 and added[0]["state"] == "draft"
    assert "Envio de Coletex “framboesa-rascunho.png”" in added[0]["caption"]
    entity = library_view(db, store, pid).entities[0]
    assert entity.references[0].asset.sha256 == hashlib.sha256(content).hexdigest()  # a mesma imagem
    assert ok(after)["uploads"] == []  # já está num item


def test_roteiro_autoral_pelo_mcp_e_decisao_pela_interface(server, db, store) -> None:
    e = elenco(db, store, projeto_vazio(db))
    scene = cena(e, "Framboesa esconde a mãe", 6, [("Mãe, fica aqui fora.", 0.3, 1.8)])
    story = {"title": "O bolo da mãe (ensaio)", "cast": [{"entity_id": e.ids["framboesa"]}]}

    async def go():
        async with Client(server) as client:
            view = ok(await client.call_tool("get_authored_script", {"project_id": e.project_id}))
            stale_sources = view["current_sources"]
            from alterlife.domain.library import EntityPatch  # noqa: PLC0415
            from alterlife.library.service import update_entity  # noqa: PLC0415

            update_entity(db, store, e.ids["caixa"], 1, EntityPatch(identity_spec="Caixa azul."), "Coletex")
            stale = await client.call_tool("propose_authored_script", {
                "project_id": e.project_id, "agent": AGENT, "expected_revision": 0, "story": story,
                "scenes": [scene], "sources_read": stale_sources})  # fmt: skip
            fresh = ok(await client.call_tool("get_authored_script", {"project_id": e.project_id}))[
                "current_sources"
            ]
            proposed = await client.call_tool("propose_authored_script", {
                "project_id": e.project_id, "agent": AGENT, "expected_revision": 0, "story": story,
                "scenes": [scene], "sources_read": fresh})  # fmt: skip
            return stale, proposed

    stale, proposed = run(go())
    assert "[authored_sources_changed]" in err(stale)
    data = ok(proposed)
    assert data["status"] == "proposed" and data["scenes"][0]["key"] == "c01" and data["total_us"] == 6 * S
    view = decidir(db, e.project_id, kind="agent")  # ensaio técnico: decisão pela interface, como agente
    assert view.current.status == "approved" and view.current.decided_kind == "agent"
    assert view.current.author_kind == "agent" and view.current.author.startswith("agente via MCP")


def test_mcp_nao_edita_cena_nem_vincula_item_na_obra_autoral(server, db, store) -> None:
    e = elenco(db, store, projeto_vazio(db))
    propor(db, e, [cena(e, "A", 6)])
    decidir(db, e.project_id)
    block = authored.script_view(db, e.project_id)
    with db.read() as conn:
        row = conn.execute(
            "SELECT id, revision FROM storyboard_blocks WHERE project_id = ?", (e.project_id,)
        ).fetchone()

    async def go():
        async with Client(server) as client:
            patch = await client.call_tool("propose_storyboard_patch", {
                "block_id": row["id"], "expected_revision": row["revision"], "rationale": "x", "agent": AGENT,
                "title": "Outro título"})  # fmt: skip
            linked = await client.call_tool(
                "propose_library_item", _item(e.project_id, notes="x", block_ids=[row["id"]])
            )
            return patch, linked

    patch, linked = run(go())
    assert "[authored_owned]" in err(patch)
    assert "[authored_owned]" in err(linked)
    assert block.current.status == "approved"


def test_ficha_no_projeto_vazio_sem_fonte_roteiro(server, db, store) -> None:
    e = elenco(db, store, projeto_vazio(db))

    async def go():
        async with Client(server) as client:
            profiles = ok(await client.call_tool("get_character_profiles", {"project_id": e.project_id}))
            mine = next(p for p in profiles["profiles"] if p["entity_id"] == e.ids["framboesa"])
            return mine, await client.call_tool("propose_character_profile", {
                "entity_id": e.ids["framboesa"], "agent": AGENT, "expected_revision": 0,
                "fields": {"role": "Protagonista, aluna de confeitaria."}, "sources_read": mine["current_sources"]})  # fmt: skip

    mine, proposed = run(go())
    assert {s["kind"] for s in mine["current_sources"]} <= {
        "identidade",
        "aparencia",
    }  # sem cenas: sem “roteiro”
    assert ok(proposed)["status"] == "proposed"


def test_get_authored_script_separa_fonte_alterada_de_aprovacao_atualizada(server, db, store) -> None:
    """EA1 pelo MCP: needs_review/changes só com fonte alterada; approval_updates e approved_* chegam como aviso."""
    from alterlife.domain.models import Decision, SubjectType  # noqa: PLC0415
    from alterlife.library.service import record_library_decision  # noqa: PLC0415

    e = elenco(db, store, projeto_vazio(db))
    melancia = next(x for x in library_view(db, store, e.project_id).entities if x.id == e.ids["melancia"])
    record_library_decision(db, store, SubjectType.LIBRARY_ENTITY, melancia.id, melancia.revision, Decision.REVOKED,
                            "Coletex", "teste")  # fmt: skip
    propor(db, e, [cena(e, "A", 6)])  # cita a Dona Melancia pendente
    decidir(db, e.project_id)
    record_library_decision(db, store, SubjectType.LIBRARY_ENTITY, melancia.id, melancia.revision, Decision.APPROVED,
                            "Coletex", "teste")  # fmt: skip

    async def go():
        async with Client(server) as client:
            return ok(await client.call_tool("get_authored_script", {"project_id": e.project_id}))

    view = run(go())
    assert view["needs_review"] is False and view["changes"] == []
    assert view["approved_needs_review"] is False and view["approved_changes"] == []
    assert [c["ref_id"] for c in view["approval_updates"]] == [e.ids["melancia"]]
    assert [c["ref_id"] for c in view["approved_approval_updates"]] == [e.ids["melancia"]]
    assert "shown_approval_updates" in view
