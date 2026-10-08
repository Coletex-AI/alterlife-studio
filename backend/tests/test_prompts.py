"""Prompts revisáveis (etapa 2): rascunho determinístico, versões exatas, dependências e aprovação."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from alterlife.domain.errors import InvalidOperation, NotFound, RevisionConflict
from alterlife.domain.library import (
    BlockCastUpdate,
    CastLink,
    EntityPatch,
    ReferenceAttach,
    ReferencePatch,
    VariantPatch,
)
from alterlife.domain.models import BlockPatch, Decision, ReviewState, SubjectType
from alterlife.domain.prompts import CastVersionRef, PromptCreate, PromptFieldsPatch, PromptRefresh
from alterlife.imports.pilot import import_pilot
from alterlife.library.service import (
    apply_pilot_suggestions,
    attach_reference,
    block_cast,
    library_view,
    record_library_decision,
    set_block_cast,
    update_entity,
    update_reference,
    update_variant,
    upload_reference_image,
)
from alterlife.projects.service import get_workspace
from alterlife.prompts.service import (
    create_prompt,
    get_prompt,
    prompt_revisions,
    prompts_board,
    record_prompt_decision,
    refresh_prompt,
    update_prompt,
)
from alterlife.storyboard.service import merge_with_next, record_decision, update_block
from conftest import PILOT
from test_biblioteca import png

ESSENCIAIS = PromptFieldsPatch(
    camera="Plano médio, câmera parada na altura dos olhos.", style="Animação 3D realista."
)


def _aprovar_biblioteca(db, store, project_id):
    for entity in library_view(db, store, project_id).entities:
        record_library_decision(
            db, store, SubjectType.LIBRARY_ENTITY, entity.id, entity.revision, Decision.APPROVED, "Coletex"
        )
        for variant in entity.variants:
            record_library_decision(
                db,
                store,
                SubjectType.LIBRARY_VARIANT,
                variant.id,
                variant.revision,
                Decision.APPROVED,
                "Coletex",
            )
        for reference in entity.references:
            record_library_decision(
                db,
                store,
                SubjectType.LIBRARY_REFERENCE,
                reference.id,
                reference.revision,
                Decision.APPROVED,
                "Coletex",
            )


@pytest.fixture
def piloto(db, store):
    """Piloto com 6 verde, 7 dourado e cartaz sugeridos, vinculados, e tudo aprovado (blocos e biblioteca)."""
    project_id = import_pilot(db, store, PILOT, mode="link").project_id
    apply_pilot_suggestions(db, store, project_id, ["6-verde", "7-dourado", "cartaz"], link_blocks=True)
    _aprovar_biblioteca(db, store, project_id)
    for block in get_workspace(db, store, project_id).blocks:
        record_decision(
            db, SubjectType.STORYBOARD_BLOCK, block.id, block.revision, Decision.APPROVED, "Coletex"
        )
    return project_id


def _blocos(db, store, project_id):
    return get_workspace(db, store, project_id).blocks


def _versoes(db, block_id):
    return [
        CastVersionRef(
            entity_id=m.entity_id,
            entity_revision=m.entity_revision,
            variant_id=m.variant_id,
            variant_revision=m.variant_revision,
        )
        for m in block_cast(db, block_id).members
    ]


def _criar(db, store, project_id, position, fields=None):
    block = _blocos(db, store, project_id)[position - 1]
    return create_prompt(
        db,
        block.id,
        PromptCreate(
            expected_block_revision=block.revision, entity_versions=_versoes(db, block.id), fields=fields
        ),
    )


def _apoio_onde_falta(db, project_id):
    """Antes da rodada 3.1 a imagem principal ia como imagem das aparências sem imagem própria; nestes testes ela segue
    como apoio de identidade, por decisão registrada (“apoio”)."""
    from alterlife.library.appearance_refs import AppearanceReferenceDecide, decide, needs_decision
    from alterlife.library.queries import load_library
    from alterlife.storyboard.queries import decisions_by_subject

    with db.read() as conn:
        lib = load_library(conn, project_id, decisions=decisions_by_subject(conn, project_id))
        pending = [
            (v["entity_id"], v["id"])
            for v in lib.variants.values()
            if needs_decision(lib, v["entity_id"], v["id"])
        ]
    for entity_id, variant_id in pending:
        decide(db, project_id, AppearanceReferenceDecide(entity_id=entity_id, variant_id=variant_id, decision="apoio"),
               "Coletex", "human")  # fmt: skip


def _criar_aprovado(db, store, project_id, position):
    _apoio_onde_falta(db, project_id)
    prompt = _criar(db, store, project_id, position, fields=ESSENCIAIS)
    outcome = record_prompt_decision(db, prompt.id, prompt.revision, Decision.APPROVED, "Coletex")
    assert outcome.review.state == ReviewState.APPROVED
    return get_prompt(db, prompt.id)


def _entidade(db, store, project_id, name):
    return next(e for e in library_view(db, store, project_id).entities if e.name == name)


# ------------------------------------------------------------- rascunho determinístico


def test_rascunho_pelo_modelo_usa_biblioteca_e_bloco_sem_inventar(db, store, piloto):
    prompt = _criar(db, store, piloto, 1)
    block = _blocos(db, store, piloto)[0]
    fields = prompt.fields
    assert prompt.revision == 1 and prompt.review.state == ReviewState.NEEDS_REVIEW
    assert prompt.provenance == {"method": "template", "template_version": 3, "human_fields": []}
    assert fields.identity.startswith("• 6 verde (personagem): Personagem verde em forma do número 6")
    assert (
        "Variante “Antes da transformação” (a variante substitui o que contradiz a base): Corpo baixo e arredondado"
        in fields.identity
    )
    assert "• 7 dourado (personagem):" in fields.identity and "• Cartaz WANTED (objeto):" in fields.identity
    assert fields.action == block.observed_visual
    # Sem nota de origem (tempo e bloco do original) no texto de geração: só a instrução de direção.
    assert fields.composition == (
        "Formato 9:16 (vertical). Guia de enquadramento: use a imagem de enquadramento anexada só como referência de "
        "composição, não como imagem da adaptação."
    )
    assert fields.camera == ""  # o original não registra o plano: decisão humana
    assert fields.planned_duration_us == block.source_end_us - block.source_start_us == 5_500_000
    assert (
        "6 verde (variante “Antes da transformação”) aparece assim também nos blocos 03, 04, 05, 08, 09"
        in fields.continuity
    )
    # Continuidade por aparência: a outra aparência é nomeada, nunca contada como “a mesma”.
    assert "6 verde aparece com outra aparência (“Depois da transformação”) nos blocos 10, 11" in fields.continuity
    assert "Segue para o bloco 02 “A ideia do 7”." in fields.continuity
    assert "sem voz gerada" in fields.negatives
    assert prompt.text.startswith("Bloco 01 — Cartaz e semelhança (0,00–5,50 s)\nIdentidade:\n• 6 verde")
    assert "Câmera: (a definir)" in prompt.text and prompt.text.endswith("Duração planejada: 5,50 s")


def test_prompt_registra_versoes_exatas(db, store, piloto):
    six = _entidade(db, store, piloto, "6 verde")
    update_entity(
        db, store, six.id, six.revision, EntityPatch(identity_spec="Verde-limão, olhos grandes, forma de 6.")
    )
    six = _entidade(db, store, piloto, "6 verde")
    asset = upload_reference_image(db, store, piloto, png()).asset
    reference = attach_reference(db, store, six.id, ReferenceAttach(asset_id=asset.id, caption="Frente"))
    prompt = _criar(db, store, piloto, 1)
    cast = {c.entity_name: c for c in prompt.dependencies.cast}
    assert set(cast) == {"6 verde", "7 dourado", "Cartaz WANTED"}
    assert cast["6 verde"].entity_revision == 2 and cast["6 verde"].variant_name == "Antes da transformação"
    assert cast["6 verde"].variant_revision == 1
    assert [(r.reference_id, r.reference_revision, r.sha256) for r in cast["6 verde"].references] == [
        (reference.id, 1, asset.sha256)
    ]
    assert prompt.dependencies.block_revision == 1 and prompt.dependencies.block_position == 1
    assert prompt.dependencies.composition_frame_id == _blocos(db, store, piloto)[0].frame_asset_ids[0]


def test_mesma_entrada_gera_o_mesmo_rascunho(db, store, piloto):
    first = _criar(db, store, piloto, 3)
    again = refresh_prompt(
        db,
        first.id,
        PromptRefresh(
            expected_revision=1,
            expected_block_revision=first.dependencies.block_revision,
            entity_versions=_versoes(db, first.block_id),
            mode="regenerate",
        ),
    )
    assert again.revision == 1 and again.fields == first.fields  # nada mudou: nenhuma revisão nova


def test_criar_confere_bloco_elenco_e_unicidade(db, store, piloto):
    block = _blocos(db, store, piloto)[0]
    with pytest.raises(RevisionConflict) as error:
        create_prompt(db, block.id, PromptCreate(expected_block_revision=block.revision, entity_versions=[]))
    assert error.value.code == "cast_changed"
    with pytest.raises(RevisionConflict):
        create_prompt(
            db,
            block.id,
            PromptCreate(expected_block_revision=block.revision + 1, entity_versions=_versoes(db, block.id)),
        )
    prompt = _criar(db, store, piloto, 1)
    with pytest.raises(InvalidOperation) as error:
        _criar(db, store, piloto, 1)
    assert error.value.code == "prompt_exists" and error.value.details["prompt_id"] == prompt.id
    with pytest.raises(NotFound):
        create_prompt(db, "nao-existe", PromptCreate(expected_block_revision=1))


def test_campos_humanos_na_criacao_marcam_rascunho(db, store, piloto):
    prompt = _criar(db, store, piloto, 2, fields=PromptFieldsPatch(camera="Close lento."))
    assert prompt.fields.camera == "Close lento." and prompt.review.state == ReviewState.DRAFT
    assert prompt.provenance["human_fields"] == ["camera"]


# ------------------------------------------------------------- aprovação


def test_aprovar_exige_bloco_elenco_imagens_e_campos(db, store):
    project_id = import_pilot(db, store, PILOT, mode="link").project_id
    apply_pilot_suggestions(db, store, project_id, ["6-verde"], link_blocks=True)
    six = _entidade(db, store, project_id, "6 verde")
    asset = upload_reference_image(db, store, project_id, png()).asset
    attach_reference(db, store, six.id, ReferenceAttach(asset_id=asset.id))
    prompt = _criar(db, store, project_id, 1)
    kinds = sorted(b.kind for b in prompt.blockers)
    # “appearance”: a variante vinculada não tem imagem própria; a principal no lugar dela pede decisão.
    assert (
        kinds == ["appearance", "block", "entity", "field", "reference", "variant"] and not prompt.can_approve
    )
    field = next(b for b in prompt.blockers if b.kind == "field")
    assert field.message == "Preencha antes de aprovar: câmera."  # estilo veio da biblioteca
    with pytest.raises(InvalidOperation) as error:
        record_prompt_decision(db, prompt.id, 1, Decision.APPROVED, "Coletex")
    assert error.value.code == "prompt_blocked" and len(error.value.details["blockers"]) == 6
    # Rejeitar não exige nada.
    rejected = record_prompt_decision(db, prompt.id, 1, Decision.REJECTED, "Coletex", "câmera indefinida")
    assert rejected.review.state == ReviewState.REJECTED

    _aprovar_biblioteca(db, store, project_id)
    block = _blocos(db, store, project_id)[0]
    record_decision(db, SubjectType.STORYBOARD_BLOCK, block.id, 1, Decision.APPROVED, "Coletex")
    # A imagem principal vai como apoio de identidade da variante (decisão por aparência): o prompt passa a usá-la.
    from alterlife.library.appearance_refs import AppearanceReferenceDecide, decide

    variant_id = next(b.subject_id for b in prompt.blockers if b.kind == "appearance")
    decide(db, project_id, AppearanceReferenceDecide(entity_id=six.id, variant_id=variant_id, decision="apoio"),
           "Coletex", "human")  # fmt: skip
    prompt = refresh_prompt(
        db, prompt.id,
        PromptRefresh(expected_revision=1, expected_block_revision=1, entity_versions=_versoes(db, block.id), mode="keep_fields"),
    )  # fmt: skip
    prompt = update_prompt(db, prompt.id, 2, PromptFieldsPatch(camera="Plano americano, câmera parada."))
    assert prompt.can_approve and prompt.blockers == []
    assert "Imagem de apoio de 6 verde" in prompt.text
    approved = record_prompt_decision(db, prompt.id, 3, Decision.APPROVED, "Coletex")
    assert approved.recorded and approved.review.state == ReviewState.APPROVED
    assert not record_prompt_decision(db, prompt.id, 3, Decision.APPROVED, "Coletex").recorded


def test_retirar_aprovacao_do_prompt(db, store, piloto):
    prompt = _criar_aprovado(db, store, piloto, 1)
    revoked = record_prompt_decision(db, prompt.id, prompt.revision, Decision.REVOKED, "Coletex")
    assert revoked.review.state == ReviewState.DRAFT
    with pytest.raises(InvalidOperation):
        record_prompt_decision(db, prompt.id, prompt.revision, Decision.REVOKED, "Coletex")


# ------------------------------------------------------------- dependências


def test_mudar_identidade_desatualiza_so_os_prompts_que_a_usam(db, store, piloto):
    com_6 = _criar_aprovado(db, store, piloto, 1)  # 6 verde, 7 dourado e cartaz
    sem_6 = _criar_aprovado(db, store, piloto, 2)  # 7 dourado e cartaz
    six = _entidade(db, store, piloto, "6 verde")
    update_entity(db, store, six.id, six.revision, EntityPatch(identity_spec="Verde-escuro, forma de 6."))

    stale = get_prompt(db, com_6.id)
    assert stale.review.state == ReviewState.STALE and stale.review.approved_revision == com_6.revision
    assert [(c.kind, c.label, c.recorded_revision, c.current_revision) for c in stale.changes] == [
        ("entity", "Personagem “6 verde”", 1, 2)
    ]
    assert stale.changes[0].message == "mudou da revisão 1 para a 2"
    assert any(b.kind == "dependencies" for b in stale.blockers)
    assert get_prompt(db, sem_6.id).review.state == ReviewState.APPROVED  # não depende do 6

    # O histórico continua inteiro: a aprovação da revisão antiga não some.
    last = stale.review.last_decision
    assert last is not None and last.decision == Decision.APPROVED and last.subject_revision == com_6.revision
    assert len(prompt_revisions(db, com_6.id)) == com_6.revision


def test_trocar_imagem_desatualiza_quem_usa_a_imagem(db, store, piloto):
    seven = _entidade(db, store, piloto, "7 dourado")
    antes_da_imagem = _criar_aprovado(db, store, piloto, 2)  # usa o 7, mas não tinha imagem nenhuma
    asset = upload_reference_image(db, store, piloto, png()).asset
    reference = attach_reference(db, store, seven.id, ReferenceAttach(asset_id=asset.id, caption="Rosto"))
    record_library_decision(
        db, store, SubjectType.LIBRARY_REFERENCE, reference.id, 1, Decision.APPROVED, "Coletex"
    )
    # Na cena 06 o 7 usa a aparência “Roupas rústicas”, sem imagem própria: o rosto vai como apoio de identidade.
    from alterlife.library.appearance_refs import AppearanceReferenceDecide, decide

    rustic = next(v for v in seven.variants if v.name == "Roupas rústicas")
    decide(db, piloto, AppearanceReferenceDecide(entity_id=seven.id, variant_id=rustic.id, decision="apoio"),
           "Coletex", "human")  # fmt: skip
    com_imagem = _criar_aprovado(db, store, piloto, 6)
    assert com_imagem.dependencies.cast[0].references[0].reference_id == reference.id
    # Uma imagem nova não muda o prompt que não a usa.
    assert get_prompt(db, antes_da_imagem.id).review.state == ReviewState.APPROVED

    other = upload_reference_image(db, store, piloto, png(color=(5, 5, 5))).asset
    update_reference(db, store, reference.id, 1, ReferencePatch(asset_id=other.id))
    stale = get_prompt(db, com_imagem.id)
    assert stale.review.state == ReviewState.STALE
    assert [c.message for c in stale.changes] == ["mudou da revisão 1 para a 2 (imagem trocada)"]
    assert get_prompt(db, antes_da_imagem.id).review.state == ReviewState.APPROVED


def test_mudar_variante_desatualiza_so_quem_usa_a_variante(db, store, piloto):
    antes = _criar_aprovado(db, store, piloto, 1)  # 6 verde “antes”
    depois = _criar_aprovado(db, store, piloto, 10)  # 6 verde “depois”
    six = _entidade(db, store, piloto, "6 verde")
    variant = next(v for v in six.variants if v.name.startswith("Depois"))
    update_variant(
        db, store, variant.id, variant.revision, VariantPatch(variant_spec="Esguia, vestido vermelho.")
    )
    assert get_prompt(db, depois.id).review.state == ReviewState.STALE
    assert get_prompt(db, depois.id).changes[0].kind == "variant"
    assert get_prompt(db, antes.id).review.state == ReviewState.APPROVED


def test_editar_bloco_desatualiza_so_o_prompt_daquele_bloco(db, store, piloto):
    first = _criar_aprovado(db, store, piloto, 1)
    fourth = _criar_aprovado(db, store, piloto, 4)
    block = _blocos(db, store, piloto)[3]
    update_block(db, block.id, block.revision, BlockPatch(observed_visual="Carro velho na estrada."))
    stale = get_prompt(db, fourth.id)
    assert stale.review.state == ReviewState.STALE and stale.changes[0].kind == "block"
    assert get_prompt(db, first.id).review.state == ReviewState.APPROVED


def test_mudar_elenco_do_bloco_desatualiza_o_prompt(db, store, piloto):
    prompt = _criar_aprovado(db, store, piloto, 2)  # 7 dourado e cartaz
    six = _entidade(db, store, piloto, "6 verde")
    links = [
        CastLink(entity_id=m.entity_id, variant_id=m.variant_id)
        for m in block_cast(db, prompt.block_id).members
    ]
    set_block_cast(db, prompt.block_id, BlockCastUpdate(links=[*links, CastLink(entity_id=six.id)]))
    stale = get_prompt(db, prompt.id)
    assert stale.review.state == ReviewState.STALE
    assert [(c.kind, c.message) for c in stale.changes] == [("cast", "entrou “6 verde”")]


def test_dependencia_que_deixa_de_estar_aprovada_desatualiza(db, store, piloto):
    prompt = _criar_aprovado(db, store, piloto, 12)  # 7 dourado de smoking
    seven = _entidade(db, store, piloto, "7 dourado")
    record_library_decision(
        db, store, SubjectType.LIBRARY_ENTITY, seven.id, seven.revision, Decision.REJECTED, "Coletex"
    )
    stale = get_prompt(db, prompt.id)
    assert stale.review.state == ReviewState.STALE and stale.changes == []
    assert [b.kind for b in stale.blockers] == ["entity"]
    record_library_decision(
        db, store, SubjectType.LIBRARY_ENTITY, seven.id, seven.revision, Decision.APPROVED, "Coletex"
    )
    assert get_prompt(db, prompt.id).review.state == ReviewState.APPROVED


def test_atualizar_para_as_versoes_atuais_e_aprovar_de_novo(db, store, piloto):
    prompt = _criar_aprovado(db, store, piloto, 1)
    edited = update_prompt(db, prompt.id, prompt.revision, PromptFieldsPatch(negatives="Sem texto na tela."))
    approved = record_prompt_decision(db, edited.id, edited.revision, Decision.APPROVED, "Coletex")
    assert approved.review.state == ReviewState.APPROVED
    six = _entidade(db, store, piloto, "6 verde")
    update_entity(db, store, six.id, six.revision, EntityPatch(style_spec="Stop motion de massinha."))
    record_library_decision(
        db, store, SubjectType.LIBRARY_ENTITY, six.id, six.revision + 1, Decision.APPROVED, "Coletex"
    )

    # Editar campos não troca as versões usadas: continua desatualizado.
    still = update_prompt(db, prompt.id, edited.revision, PromptFieldsPatch(camera="Câmera na mão."))
    # A revisão aprovada foi editada depois: a aprovação fica desatualizada, como na etapa 1.
    assert still.review.state == ReviewState.STALE and still.changes and not still.can_approve
    with pytest.raises(InvalidOperation):
        record_prompt_decision(db, prompt.id, still.revision, Decision.APPROVED, "Coletex")

    refreshed = refresh_prompt(
        db,
        prompt.id,
        PromptRefresh(
            expected_revision=still.revision,
            expected_block_revision=still.dependencies.block_revision,
            entity_versions=_versoes(db, prompt.block_id),
            mode="keep_fields",
        ),
    )
    assert refreshed.revision == still.revision + 1 and refreshed.fields == still.fields
    assert refreshed.changes == [] and refreshed.can_approve
    assert next(c for c in refreshed.dependencies.cast if c.entity_name == "6 verde").entity_revision == 2
    assert record_prompt_decision(
        db, prompt.id, refreshed.revision, Decision.APPROVED, "Coletex"
    ).review.state == (ReviewState.APPROVED)
    kinds = [r.change_kind for r in prompt_revisions(db, prompt.id)]
    assert kinds == ["refreshed", "edited", "edited", "generated"]


def test_refazer_pelo_modelo_traz_a_identidade_nova(db, store, piloto):
    prompt = _criar(db, store, piloto, 9, fields=ESSENCIAIS)
    six = _entidade(db, store, piloto, "6 verde")
    update_entity(db, store, six.id, six.revision, EntityPatch(identity_spec="Seis de olhos azuis."))
    regenerated = refresh_prompt(
        db,
        prompt.id,
        PromptRefresh(
            expected_revision=1,
            expected_block_revision=prompt.dependencies.block_revision,
            entity_versions=_versoes(db, prompt.block_id),
            mode="regenerate",
        ),
    )
    assert "Seis de olhos azuis." in regenerated.fields.identity
    assert regenerated.fields.camera == ""  # refazer pelo modelo volta ao rascunho, sem a câmera humana
    assert regenerated.review.state == ReviewState.NEEDS_REVIEW
    assert regenerated.provenance["regenerated"] is True


def test_editar_prompt_confere_revisao_e_recusa_null(db, store, piloto):
    prompt = _criar(db, store, piloto, 5)
    with pytest.raises(RevisionConflict):
        update_prompt(db, prompt.id, prompt.revision + 1, PromptFieldsPatch(camera="x"))
    with pytest.raises(ValidationError):
        PromptFieldsPatch.model_validate({"camera": None})
    with pytest.raises(ValidationError):
        PromptFieldsPatch.model_validate({"planned_duration_us": 0})
    with pytest.raises(ValidationError):
        PromptFieldsPatch.model_validate({"aprovado": True})
    with pytest.raises(InvalidOperation):
        update_prompt(db, prompt.id, prompt.revision, PromptFieldsPatch())
    same = update_prompt(db, prompt.id, prompt.revision, PromptFieldsPatch(camera=""))
    assert same.revision == prompt.revision  # nada mudou: nenhuma revisão nova


# ------------------------------------------------------------- painel e estrutura


def test_painel_mostra_todos_os_blocos_e_prompts_de_blocos_unidos(db, store, piloto):
    first = _criar(db, store, piloto, 1)
    second = _criar(db, store, piloto, 2)
    board = prompts_board(db, piloto)
    assert len(board.entries) == 12 and board.without_prompt == 10
    assert board.counts[ReviewState.NEEDS_REVIEW] == 2
    assert [m.name for m in board.entries[0].cast] == ["6 verde", "7 dourado", "Cartaz WANTED"]
    blocks = _blocos(db, store, piloto)
    merge_with_next(db, blocks[0].id, blocks[0].revision, blocks[1].id, blocks[1].revision)
    board = prompts_board(db, piloto)
    assert [o.id for o in board.orphans] == [second.id]
    assert board.orphans[0].changes[0].message == "o bloco foi unido a outro ou não existe mais no storyboard"
    assert get_prompt(db, first.id).changes[0].kind == "block"
    with pytest.raises(InvalidOperation) as error:
        refresh_prompt(
            db, second.id, PromptRefresh(expected_revision=1, expected_block_revision=1, mode="keep_fields")
        )
    assert error.value.code == "block_removed"
