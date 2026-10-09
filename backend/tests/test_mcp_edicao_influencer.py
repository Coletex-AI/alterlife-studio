"""F2-28: ferramentas MCP da Edição profissional (F2-27) e do Influencer (F2-26).

O agente lê, grava revisões do plano com o nome dele, pede o MP4 editado e registra a conferência dos 7 itens; não
marca nem desfaz “pronto para postar” (revisor). No Influencer ele propõe a ficha em rascunho, importa movimento só de
uma pasta autorizada e cria rascunho de post; “só pesquisa” nunca vai para post e ficha não aprovada não serve.
Mídia sintética (FFmpeg lavfi); nada vem do banco real."""

from __future__ import annotations

import asyncio
import dataclasses
from pathlib import Path

import pytest
from mcp import Client

from alterlife.domain.editing import EditReviewIn
from alterlife.domain.errors import InvalidOperation
from alterlife.editing import service as editing
from alterlife.jobs import service as jobs
from alterlife.mcp.server import TOOL_NAMES, build_server
from alterlife.projects.service import project_history
from influencer_apoio import FIELDS, approve_entity, character, decide, make_clip, reference
from midia_sintetica import needs_ffmpeg
from test_edicao_profissional import _mp4_final, client, worker  # noqa: F401 - fixtures da F2-27

AGENTE = "Gemini (operador de teste)"
ATOR = f"agente via MCP ({AGENTE})"


def call(settings, db, store, name: str, args: dict):
    server = build_server(settings, db=db, store=store)

    async def go():
        async with Client(server) as mcp:
            return await mcp.call_tool(name, args)

    return asyncio.run(go())


def ok(result) -> dict:
    assert not result.is_error, result.content
    return result.structured_content


def err(result) -> str:
    assert result.is_error, result.structured_content
    return result.content[0].text


def test_nenhuma_ferramenta_marca_pronto_nem_decide(settings, db, store) -> None:
    server = build_server(settings, db=db, store=store)

    async def go():
        async with Client(server) as mcp:
            return (await mcp.list_tools()).tools

    tools = {t.name: t for t in asyncio.run(go())}
    assert set(tools) == set(TOOL_NAMES)
    assert not [
        n
        for n in tools
        if any(w in n for w in ("ready", "pronto", "approv", "decide", "decision", "post_to"))
    ]
    review = tools["propose_edit_review"].input_schema["properties"]
    assert "ready" not in review and {"render_id", "agent", "items"} <= set(review)


# ---------------------------------------------------------------- edição


@needs_ffmpeg
def test_agente_edita_pelo_mcp_ate_a_conferencia_e_so_o_revisor_marca_pronto(
    settings,
    client,  # noqa: F811
    db,
    store,
    worker,  # noqa: F811
    tmp_path,
) -> None:
    pid = _mp4_final(client, db, store, worker, tmp_path)
    c = lambda name, **args: call(settings, db, store, name, args)  # noqa: E731

    first = ok(c("get_edit_plan", project_id=pid))
    assert first["plan"] is None and len(first["sources"]) == 1 and "revisor" in first["reviewer"]
    draft = ok(c("get_edit_draft", project_id=pid))
    assert [f["texto"] for f in draft["plan"]["falas"]] == ["Mãe, segura a caixa.", "Ninguém vai saber.",
                                                            "A caixa é da mãe!"]  # fmt: skip
    assert ok(c("get_edit_plan", project_id=pid))["plan"] is None  # ler o rascunho não grava

    saved = ok(c("propose_edit_draft", project_id=pid, agent=AGENTE, expected_revision=0))
    assert saved["revision"] == 1 and saved["plan"] == draft["plan"] and saved["problems"] == []
    assert "[revision_conflict]" in err(
        c("propose_edit_draft", project_id=pid, agent=AGENTE, expected_revision=0)
    )

    falas = draft["plan"]["falas"]
    falas[1]["alto"] = True
    changes = {
        "falas": falas,
        "gancho": {"texto": "Ela trocou\no bolo!", "fim": 1.8},
        "cta_final": {"texto": "Amanhã: o troco!", "inicio": 4.6},
        "nomes": [{"t": 0.0, "nome": "Framboesa", "papel": "a aluna", "lado": "esquerda"}],
        "batidas": [{"t": 2.0, "tipo": "tremor", "dur": 0.4, "forca": 8, "sfx": "impacto"}],
    }
    changed = ok(c("propose_edit_plan", project_id=pid, agent=AGENTE, expected_revision=1, changes=changes))
    plan = changed["plan"]
    assert changed["revision"] == 2 and changed["problems"] == []
    assert plan["falas"][1]["alto"] is True and plan["gancho"] == {
        "texto": "Ela trocou\\No bolo!",
        "fim": 1.8,
    }
    assert plan["nomes"] == [
        {"t": 0.0, "nome": "Framboesa", "papel": "a aluna", "lado": "esquerda", "dur": 2.6}
    ]
    assert (
        plan["cortes"] == draft["plan"]["cortes"] and plan["musica"] == draft["plan"]["musica"]
    )  # o resto fica
    tirar = ok(
        c("propose_edit_plan", project_id=pid, agent=AGENTE, expected_revision=2, changes={"cta_final": None})
    )
    assert "cta_final" not in tirar["plan"] and tirar["revision"] == 3
    # Limite da skill: zoom acima de 0,16 é recusado e nada é gravado.
    forte = {"batidas": [{"t": 1.0, "tipo": "zoom", "forca": 0.3}]}
    assert "[invalid_plan]" in err(c("propose_edit_plan", project_id=pid, agent=AGENTE, expected_revision=3,
                                     changes=forte))  # fmt: skip
    view = ok(c("get_edit_plan", project_id=pid))
    assert [r["revision"] for r in view["revisions"]] == [3, 2, 1]
    assert {(r["actor"], r["actor_kind"]) for r in view["revisions"]} == {(ATOR, "agent")}

    assert "[revision_conflict]" in err(
        c("start_edit_render", project_id=pid, agent=AGENTE, expected_revision=2)
    )
    started = ok(c("start_edit_render", project_id=pid, agent=AGENTE, expected_revision=3))
    assert worker.run_once() == started["job_id"] == started["render_id"]
    assert jobs.get_job(db, started["job_id"]).status == "succeeded"
    rid = started["render_id"]

    render = ok(c("get_edit_render", render_id=rid))
    assert render["plan_revision"] == 3 and render["status"] == "gerado" and render["on_target"]
    assert render["measures"]["I_LUFS"] == pytest.approx(-14, abs=1.0)
    assert set(render["files"]) == {"video", "folha", "folha-inicio", "legendas"}
    assert all(Path(p).is_file() for p in render["files"].values())
    assert Path(render["files"]["folha"]).read_bytes()[:2] == b"\xff\xd8"

    todos = [{"key": k, "ok": True, "note": "conferido na folha" if k == 2 else None} for k in range(1, 8)]
    review = ok(
        c("propose_edit_review", render_id=rid, agent=AGENTE, items=todos, note="conferência do agente")
    )
    assert review["status"] == "gerado" and review["ready_blockers"] == []  # tudo ✔, mas não fica pronto
    assert all(i["ok"] is True for i in review["review"])
    event = next(h for h in project_history(db, pid) if h.event_kind == "edit_render_reviewed")
    assert event.actor == ATOR
    # O serviço recusa “pronto” de quem não é revisor, mesmo com os 7 ✔.
    with pytest.raises(InvalidOperation) as exc:
        editing.review_render(
            db, store, rid, EditReviewIn(items=[], ready=True), ATOR, "agent", reviewer=False
        )
    assert exc.value.code == "reviewer_decision"

    # O revisor marca; depois disso o agente não muda a revisão (nem desfaz o pronto).
    done = client.post(f"/api/edit-renders/{rid}/review", json={"items": todos, "ready": True})
    assert done.status_code == 200 and done.json()["status"] == "pronto_para_postar"
    refused = c(
        "propose_edit_review", render_id=rid, agent=AGENTE, items=[{"key": 3, "ok": False, "note": "zoom"}]
    )
    assert "[reviewer_decision]" in err(refused)
    assert ok(c("get_edit_render", render_id=rid))["status"] == "pronto_para_postar"


# ---------------------------------------------------------------- influencer


def _personagem_com_imagens(db, store):
    project_id, entity_id = character(db, store)
    approve_entity(db, store, entity_id)
    refs = {name: reference(db, store, project_id, entity_id, name, color)
            for name, color in (("frente", (200, 40, 40)), ("corpo", (40, 40, 200)))}  # fmt: skip
    look = {
        "master_reference_id": refs["frente"],
        "views": [{"reference_id": refs["corpo"], "view": "corpo_inteiro"}],
    }
    return project_id, entity_id, look


def test_ficha_proposta_pelo_agente_fica_em_rascunho_e_nao_serve_para_post(settings, db, store) -> None:
    pid, eid, look = _personagem_com_imagens(db, store)
    c = lambda name, **args: call(settings, db, store, name, args)  # noqa: E731

    assert ok(c("list_influencers", project_id=pid))["candidates"][0]["entity_id"] == eid
    read = ok(c("get_influencer_profile", entity_id=eid))
    assert read["current"] is None and {s["kind"] for s in read["current_sources"]} == {
        "identidade",
        "imagem",
    }
    args = {
        "entity_id": eid,
        "agent": AGENTE,
        "fields": FIELDS,
        "look": look,
        "sources_read": read["current_sources"],
    }
    proposed = ok(c("propose_influencer_profile", expected_revision=0, **args))
    assert proposed["revision"] == 1 and proposed["status"] == "draft" and proposed["approval_blockers"] == []
    profile = ok(c("get_influencer_profile", entity_id=eid))["current"]
    assert profile["author"] == ATOR and profile["author_kind"] == "agent" and profile["decided_by"] is None
    assert "[revision_conflict]" in err(c("propose_influencer_profile", expected_revision=0, **args))

    post = {"project_id": pid, "agent": AGENTE, "entity_id": eid, "profile_revision": 1, "route": "image_to_video",
            "hook": "Gira o bigode no 1º segundo."}  # fmt: skip
    assert "[post_profile_not_approved]" in err(c("create_influencer_post", **post))
    decide(db, store, eid, 1)  # Coletex aprova na tela
    created = ok(c("create_influencer_post", **post))["post"]
    assert (
        created["status"] == "draft"
        and created["ready"]
        and created["full_caption"].endswith("personagem virtual.")
    )
    assert [p["id"] for p in ok(c("list_influencer_posts", project_id=pid))["posts"]] == [created["id"]]


@needs_ffmpeg
def test_movimento_so_de_pasta_autorizada_e_so_pesquisa_nunca_vai_para_post(
    settings, db, store, tmp_path
) -> None:
    pid, eid, look = _personagem_com_imagens(db, store)
    root = tmp_path / "movimentos-autorizados"
    dentro = make_clip(root / "giro.mp4", 4)
    estudo = make_clip(root / "estudo" / "trend.mp4", 4)
    fora = make_clip(tmp_path / "fora" / "outro.mp4", 4)
    base = {"project_id": pid, "agent": AGENTE, "title": "Giro do bigode", "kind": "danca",
            "origin": "gravado no estúdio (teste)"}  # fmt: skip

    def c(name, cfg=None, **args):  # noqa: ANN001
        return call(cfg or authorized, db, store, name, args)

    authorized = dataclasses.replace(settings, motion_roots=(root,))
    assert "[motion_roots_missing]" in err(c("import_influencer_motion", settings, path=str(dentro), rights="own",
                                             performer="Ana (adulta)", **base))  # fmt: skip
    assert "[path_not_authorized]" in err(c("import_influencer_motion", path=str(fora), rights="own", **base))
    escape = str(root / ".." / "fora" / "outro.mp4")
    assert "[path_not_authorized]" in err(c("import_influencer_motion", path=escape, rights="own", **base))
    assert "[path_not_absolute]" in err(c("import_influencer_motion", path="giro.mp4", rights="own", **base))
    assert ok(c("list_influencer_motions", project_id=pid))["motions"] == []  # nada entrou

    own = ok(c("import_influencer_motion", path=str(dentro), rights="own", performer="Ana (adulta, autorizou)",
               **base))["motion"]  # fmt: skip
    pesquisa = ok(c("import_influencer_motion", path=str(estudo), rights="research_only",
                    **{**base, "title": "Trend (estudo)"}))["motion"]  # fmt: skip
    assert own["original_sha256"] and own["checks"]["full_body"] is None and not own["compat"]["usable"]
    assert any("Só pesquisa" in b for b in pesquisa["compat"]["blockers"])
    assert {m["id"] for m in ok(c("list_influencer_motions", project_id=pid))["motions"]} == {
        own["id"],
        pesquisa["id"],
    }

    profile = ok(c("get_influencer_profile", entity_id=eid))
    ok(c("propose_influencer_profile", entity_id=eid, agent=AGENTE, expected_revision=0, fields=FIELDS, look=look,
         sources_read=profile["current_sources"]))  # fmt: skip
    decide(db, store, eid, 1)
    post = {"project_id": pid, "agent": AGENTE, "entity_id": eid, "profile_revision": 1, "route": "guided_motion",
            "hook": "Gira o bigode."}  # fmt: skip
    assert "[motion_research_only]" in err(c("create_influencer_post", motion_id=pesquisa["id"],
                                             motion_revision=pesquisa["revision"], **post))  # fmt: skip
    # Sem a conferência do corpo inteiro (feita na tela), o movimento ainda não vai para post.
    assert "[motion_blocked]" in err(c("create_influencer_post", motion_id=own["id"], motion_revision=own["revision"],
                                       **post))  # fmt: skip
    assert ok(c("list_influencer_posts", project_id=pid))["posts"] == []
