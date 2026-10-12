"""T40: área Influencers — ficha de 3 painéis com texto fixo, leitura de todos os projetos, “Novo vídeo” (rascunho
criado sozinho + pedido proposto pelo backend de troca) e o cadastro do Jonny. Dados sintéticos; nada real."""

from __future__ import annotations

import uuid

import pytest

from alterlife.domain.asset_prompts import CHARACTER_SHEET_PROMPT, AssetExportCreate
from alterlife.domain.errors import InvalidOperation
from alterlife.domain.influencer import InfluencerVideoCreate, MotionChecks, MotionPatch
from alterlife.influencer import hub, motions
from alterlife.influencer.importar import JONNY, import_character
from alterlife.library.asset_prompts import (
    asset_prompts,
    create_asset_export,
    import_asset_result,
    list_asset_exports,
)
from influencer_apoio import (
    ACTOR,
    FFMPEG,
    approve_entity,
    approved_influencer,
    character,
    make_clip,
    reference,
    save,
)
from test_biblioteca import png

ART = "Fotografia realista de estúdio."


def _sheet(db, store, project, entity, refs):  # noqa: ANN001
    return create_asset_export(
        db, store, project,
        AssetExportCreate.model_validate({"art_direction": ART, "items": [
            {"entity_id": entity, "support_reference_ids": refs, "preset": "ficha_3_paineis"}]}),
        ACTOR,
    )  # fmt: skip


def test_ficha_de_3_paineis_vai_com_o_texto_fixo_e_uma_imagem_aprovada(db, store):
    project, entity = character(db, store)
    approved = reference(db, store, project, entity, "frente", (200, 40, 40))
    draft = reference(db, store, project, entity, "rascunho", (40, 200, 40), approve=False)
    other_project, other = character(db, store, "Outra Pessoa")
    foreign = reference(db, store, other_project, other, "outra", (40, 40, 200))

    with pytest.raises(InvalidOperation, match="exatamente uma"):
        _sheet(db, store, project, entity, None)
    with pytest.raises(InvalidOperation, match="não aprovada"):
        _sheet(db, store, project, entity, [draft])
    with pytest.raises(InvalidOperation, match="deste personagem"):
        _sheet(db, store, project, entity, [foreign])

    # Não depende do cadastro aprovado: o texto não sai da Biblioteca nem da direção de arte.
    export = _sheet(db, store, project, entity, [approved])
    item = export.items[0]
    assert item.text == CHARACTER_SHEET_PROMPT and item.preset == "ficha_3_paineis"
    assert [s.reference_id for s in item.support] == [approved]
    listed = next(x for x in list_asset_exports(db, store, project) if x.id == export.id)
    assert listed.items[0].stale_reason is None  # o item vale para a fila (não vira “desatualizado” ao ler)

    result = import_asset_result(
        db, store, project, png(30, 16, (9, 9, 9)), f"{item.file_prefix}_tentativa1.png", ACTOR
    )
    assert result.entity_id == entity and result.variant_id is None
    # A ficha gerada não conta como “imagem gerada” da aparência principal do item.
    approve_entity(db, store, entity)
    main = next(i for i in asset_prompts(db, store, project).items if i.key == entity)
    assert main.generated_count == 0


def test_imagem_de_apoio_retirada_deixa_a_ficha_desatualizada(db, store):
    from alterlife.library.service import detach_reference  # noqa: PLC0415

    project, entity = character(db, store)
    approved = reference(db, store, project, entity, "frente", (200, 40, 40))
    export = _sheet(db, store, project, entity, [approved])
    with db.read() as conn:
        revision = conn.execute(
            "SELECT revision FROM library_references WHERE id = ?", (approved,)
        ).fetchone()[0]
    detach_reference(db, approved, revision, ACTOR)
    listed = next(x for x in list_asset_exports(db, store, project) if x.id == export.id)
    assert listed.items[0].stale_reason


def test_leitura_junta_os_projetos_e_diz_o_que_falta(db, store, settings, tmp_path):
    ready_project, ready_entity, _ = approved_influencer(db, store)
    draft_entity = character(db, store, "Nilo Rascunho")
    approve_entity(db, store, draft_entity[1])
    master = reference(db, store, draft_entity[0], draft_entity[1], "mestra", (10, 10, 10))
    save(db, store, draft_entity[1], {"master_reference_id": master}, fields={"niche": "dança"})
    candidate_project, candidate = character(db, store, "Téo Sem Ficha")

    view = hub.hub(db, store)
    by_id = {i.entity_id: i for i in view.influencers}
    assert by_id[ready_entity].ready and by_id[ready_entity].missing == []
    assert not by_id[draft_entity[1]].ready
    assert any("persona" in m for m in by_id[draft_entity[1]].missing)
    assert [(c.project_id, c.entity_id) for c in view.characters] == [(candidate_project, candidate)]
    assert view.home_project_id in {ready_project, draft_entity[0]}


@pytest.mark.skipif(not FFMPEG, reason="FFmpeg necessário")
def test_novo_video_cria_o_rascunho_sozinho_e_propoe_sem_enviar(db, store, settings, tmp_path):
    project, entity, _ = approved_influencer(db, store)
    motion = motions.import_motion(
        db, store, settings, project, make_clip(tmp_path / "danca.mp4", 6), original_name="danca.mp4",
        title="Giro do bigode", kind="danca", rights="own", origin="teste", performer="Adulto sintético",
        rights_note="", actor=ACTOR,
    )  # fmt: skip
    motion = motions.update_motion(
        db, store, settings, motion.id,
        MotionPatch(expected_revision=1, checks=MotionChecks(full_body=True, single_person=True, no_cuts=True)),
        ACTOR,
    )  # fmt: skip

    def body(**patch):
        return InfluencerVideoCreate.model_validate({
            "id": str(uuid.uuid4()), "entity_id": entity, "motion_id": motion.id, "motion_revision": motion.revision,
            "replace": "o adulto no centro", "engine": "simulado", **patch,
        })  # fmt: skip

    def posts():
        with db.read() as conn:
            return conn.execute("SELECT id, route, hook FROM influencer_posts").fetchall()

    first = body()
    proposal = hub.create_video(db, store, settings, project, first, ACTOR, "human")
    assert proposal["state"] == "awaiting_confirmation" and proposal["engine"] == "simulado"
    assert hub.create_video(db, store, settings, project, first, ACTOR, "human")["id"] == proposal["id"]
    second = hub.create_video(db, store, settings, project, body(), ACTOR, "human")
    assert second["id"] != proposal["id"] and second["post_id"] == proposal["post_id"]
    assert [(p["route"], p["hook"]) for p in posts()] == [("guided_motion", "Giro do bigode")]

    with pytest.raises(InvalidOperation, match="motor"):
        hub.create_video(db, store, settings, project, body(engine="inexistente"), ACTOR, "human")

    # Recusa do backend de troca (trecho abaixo de 4 s): nada enviado e o rascunho não se multiplica.
    short = motions.update_motion(
        db,
        store,
        settings,
        motion.id,
        MotionPatch(expected_revision=motion.revision, trim_end_us=3_500_000),
        ACTOR,
    )
    short = motions.update_motion(
        db, store, settings, motion.id,
        MotionPatch(expected_revision=short.revision, checks=MotionChecks(full_body=True, single_person=True, no_cuts=True)),
        ACTOR,
    )  # fmt: skip
    for _ in range(2):
        with pytest.raises(InvalidOperation) as refused:
            hub.create_video(
                db, store, settings, project, body(motion_revision=short.revision), ACTOR, "human"
            )
        assert refused.value.code == "swap_duration"
    assert len(posts()) == 2


def test_novo_video_recusa_influencer_sem_ficha_aprovada_sem_criar_rascunho(db, store, settings):
    project, entity = character(db, store)
    approve_entity(db, store, entity)
    master = reference(db, store, project, entity, "mestra", (10, 10, 10))
    save(db, store, entity, {"master_reference_id": master})
    data = InfluencerVideoCreate(
        id=str(uuid.uuid4()),
        entity_id=entity,
        motion_id="qualquer",
        motion_revision=1,
        replace="x",
        engine="simulado",
    )
    with pytest.raises(InvalidOperation, match="ainda não pode fazer vídeos"):
        hub.create_video(db, store, settings, project, data, ACTOR, "human")
    with db.read() as conn:
        assert conn.execute("SELECT COUNT(*) FROM influencer_posts").fetchone()[0] == 0


def test_cadastro_do_jonny_fica_em_rascunho_e_nao_duplica(db, store):
    image = png(27, 15, (150, 130, 200))
    first = import_character(db, store, JONNY, image, "jonny-rosto-e-corpo.png", ACTOR, "human")
    assert first["created"] == [
        "projeto “Influencers”",
        "personagem na Biblioteca",
        "imagem de referência",
        "ficha de influencer em rascunho",
    ]
    assert first["profile_status"] == "draft" and first["profile_revision"] == 1
    assert any("persona" in m for m in first["missing_to_approve"])
    again = import_character(db, store, JONNY, image, "jonny-rosto-e-corpo.png", ACTOR, "human")
    assert again["created"] == [] and again["entity_id"] == first["entity_id"]
    assert again["project_id"] == first["project_id"] and again["reference_id"] == first["reference_id"]
    view = hub.hub(db, store)
    jonny = next(i for i in view.influencers if i.entity_id == first["entity_id"])
    assert not jonny.ready and jonny.profile_status == "draft"
    from alterlife.library.service import library_view  # noqa: PLC0415

    entity = next(
        e for e in library_view(db, store, first["project_id"]).entities if e.id == first["entity_id"]
    )
    assert entity.review.state != "approved" and all(r.review.state != "approved" for r in entity.references)


@pytest.mark.skipif(not FFMPEG, reason="FFmpeg necessário")
def test_pedidos_globais_incluem_outros_projetos_e_todos_os_participantes(db, store, settings, tmp_path):
    from alterlife.influencer import swaps
    from alterlife.domain.swaps import SwapPropose
    from test_trocar_pessoa import context

    project, first, _, _, intent = context.__wrapped__(db, store, settings, tmp_path)
    _, second, _ = approved_influencer(db, store, project_id=project)
    data = intent().model_dump(mode="json")
    data["people"].append({"entity_id": second, "profile_revision": 1, "replace": "adulto à direita"})
    request = swaps.propose(db, store, settings, project, SwapPropose.model_validate(data), ACTOR, "human")
    foreign, foreign_entity, _, _, foreign_intent = context.__wrapped__(db, store, settings, tmp_path / "other")
    other = swaps.propose(db, store, settings, foreign, foreign_intent(), ACTOR, "human")
    with db.transaction() as conn:
        # Data bem no futuro: o pedido é o mais novo seja qual for o relógio (a data fixa de 12/10 venceu).
        conn.execute("UPDATE influencer_swaps SET created_at='2999-01-01T00:00:00Z',state='failed' WHERE id=?", (request["id"],))
    view = hub.hub(db, store)
    assert [r["id"] for r in view.requests] == [request["id"], other["id"]]
    assert view.requests[0]["state"] == "failed"
    assert {p["entity_id"] for p in view.requests[0]["intent"]["people"]} == {first, second}
    assert {i.entity_id: i.videos for i in view.influencers} == {first: 1, second: 1, foreign_entity: 1}
