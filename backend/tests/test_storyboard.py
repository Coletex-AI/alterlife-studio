"""Edição, divisão/união, falas, histórico e aprovações sobre o piloto real."""

from __future__ import annotations

from decimal import Decimal

import pytest

from alterlife.domain.errors import InvalidOperation, NotFound, RevisionConflict
from alterlife.domain.models import BlockPatch, BoundaryKind, Decision, ReviewState, SegmentPatch, SubjectType
from alterlife.imports.pilot import import_pilot
from alterlife.projects.service import get_workspace, project_history
from alterlife.storage.database import Database
from alterlife.storyboard.service import (
    approve_subject,
    block_revisions,
    create_segment,
    delete_segment,
    merge_with_next,
    record_decision,
    segment_revisions,
    split_block,
    update_block,
    update_segment,
)
from conftest import PILOT

ACTOR = "Revisor de teste"


@pytest.fixture
def pilot(db, store):
    result = import_pilot(db, store, PILOT, mode="link")
    return result.project_id


def ws(db, store, project_id):
    return get_workspace(db, store, project_id)


# ------------------------------------------------------------- edição de bloco


def test_editar_bloco_cria_revisao_e_historico(db, store, pilot):
    block = ws(db, store, pilot).blocks[2]
    edited = update_block(
        db, block.id, 1, BlockPatch(title="Frascos de soro", observed_visual="Novo texto."), ACTOR
    )
    assert edited.revision == 2
    assert edited.title == "Frascos de soro" and edited.observed_visual == "Novo texto."
    assert edited.review.state == ReviewState.DRAFT
    revisions = block_revisions(db, block.id)
    assert [r.revision for r in revisions] == [2, 1]
    assert revisions[0].change_kind == "edited"
    assert set(revisions[0].changed_fields) == {"title", "observed_visual"}
    assert revisions[1].snapshot["title"] == "Frascos na loja"
    assert ws(db, store, pilot).project.storyboard_revision == 2
    assert "editado" in project_history(db, pilot)[0].summary


def test_editar_bloco_aprovado_o_torna_desatualizado(db, store, pilot):
    block = ws(db, store, pilot).blocks[0]
    outcome = approve_subject(db, SubjectType.STORYBOARD_BLOCK, block.id, 1, ACTOR)
    assert outcome.recorded and outcome.review.state == ReviewState.APPROVED
    edited = update_block(db, block.id, 1, BlockPatch(uncertainty_notes="Conferido no vídeo."), ACTOR)
    assert edited.review.state == ReviewState.STALE
    assert edited.review.approved_revision == 1


def test_conflito_de_revisao_nao_sobrescreve(db, store, pilot):
    block = ws(db, store, pilot).blocks[4]
    update_block(db, block.id, 1, BlockPatch(title="Primeira janela"), ACTOR)
    with pytest.raises(RevisionConflict) as info:
        update_block(db, block.id, 1, BlockPatch(title="Segunda janela"), ACTOR)
    assert info.value.details["current_revision"] == 2
    assert ws(db, store, pilot).blocks[4].title == "Primeira janela"


def test_salvar_sem_mudanca_nao_cria_revisao(db, store, pilot):
    block = ws(db, store, pilot).blocks[1]
    same = update_block(db, block.id, 1, BlockPatch(title=block.title), ACTOR)
    assert same.revision == 1
    with pytest.raises(InvalidOperation):
        update_block(db, block.id, 1, BlockPatch(), ACTOR)


def test_mover_limite_ajusta_vizinho_e_desatualiza_aprovacao(db, store, pilot):
    blocks = ws(db, store, pilot).blocks
    approve_subject(db, SubjectType.STORYBOARD_BLOCK, blocks[1].id, 1, ACTOR)
    update_block(db, blocks[0].id, 1, BlockPatch(source_end_us=6_000_000), ACTOR)
    after = ws(db, store, pilot)
    first, second = after.blocks[0], after.blocks[1]
    assert first.source_end_us == second.source_start_us == 6_000_000
    assert second.revision == 2 and second.review.state == ReviewState.STALE
    assert first.boundary_kind == second.boundary_kind == BoundaryKind.HUMAN_ADJUSTED
    skinnier = next(s for s in after.segments if s.text == "Skinnier than me.")
    same_shape = next(s for s in after.segments if s.text.startswith("Same shape"))
    assert skinnier.block_ids == [first.id] and not skinnier.crosses_boundary
    assert same_shape.block_ids == [first.id, second.id]
    assert block_revisions(db, second.id)[0].change_kind == "boundary_moved"
    assert after.project.storyboard_revision == 2


@pytest.mark.parametrize(
    ("index", "patch"),
    [
        (11, BlockPatch(source_end_us=70_000_000)),  # além da duração
        (0, BlockPatch(source_start_us=5_500_000)),  # início igual ao fim
        (0, BlockPatch(source_end_us=16_450_000)),  # esmaga o bloco seguinte
        (1, BlockPatch(source_start_us=50_000)),  # esmaga o bloco anterior
    ],
)
def test_limites_invalidos_sao_recusados(db, store, pilot, index, patch):
    block = ws(db, store, pilot).blocks[index]
    with pytest.raises(InvalidOperation):
        update_block(db, block.id, 1, patch, ACTOR)
    assert ws(db, store, pilot).project.storyboard_revision == 1


def test_frame_candidato_precisa_ser_do_projeto(db, store, pilot):
    current = ws(db, store, pilot)
    block = current.blocks[0]
    chosen = current.frames[0].id  # o candidato importado é o de 2 s
    edited = update_block(db, block.id, 1, BlockPatch(frame_asset_ids=[chosen]), ACTOR)
    assert edited.frame_asset_ids == [chosen]
    with pytest.raises(InvalidOperation):
        update_block(db, block.id, 2, BlockPatch(frame_asset_ids=["inexistente"]), ACTOR)


# ------------------------------------------------------------- partição do vídeo inteiro

DURACAO = 69_400_000


def _rastro(db, store, project_id):
    """O que uma recusa não pode mudar: blocos, revisões de cada bloco e do conjunto, decisões e histórico."""
    current = ws(db, store, project_id)
    return (
        [
            (b.id, b.revision, b.source_start_us, b.source_end_us, b.title, b.review.state)
            for b in current.blocks
        ],
        {b.id: [r.revision for r in block_revisions(db, b.id)] for b in current.blocks},
        current.project.storyboard_revision,
        current.storyboard_review.model_dump(),
        [(h.id, h.summary) for h in project_history(db, project_id)],
    )


def _particao_completa(blocks, duration):
    assert blocks[0].source_start_us == 0
    assert blocks[-1].source_end_us == duration
    for left, right in zip(blocks, blocks[1:], strict=False):
        assert left.source_end_us == right.source_start_us


@pytest.mark.parametrize(
    ("index", "patch", "mensagem"),
    [
        (0, {"source_start_us": 1_000_000}, "primeiro bloco começa sempre em 0,00 s"),  # o caso relatado
        (0, {"source_start_us": 1, "title": "Cartaz"}, "primeiro bloco começa sempre em 0,00 s"),
        (11, {"source_end_us": 68_000_000}, "último bloco termina sempre em 69,40 s"),  # o caso relatado
        (11, {"source_end_us": DURACAO - 1, "title": "Final"}, "último bloco termina sempre em 69,40 s"),
    ],
)
def test_extremos_nao_deixam_trecho_do_video_fora_dos_blocos(db, store, pilot, index, patch, mensagem):
    block = ws(db, store, pilot).blocks[index]
    before = _rastro(db, store, pilot)
    with pytest.raises(InvalidOperation) as info:
        update_block(db, block.id, 1, BlockPatch(**patch), ACTOR)
    assert info.value.code == "partition_edge"
    assert mensagem in info.value.message
    # Nada foi gravado: nem o título enviado junto, nem revisão, nem histórico.
    assert _rastro(db, store, pilot) == before
    _particao_completa(ws(db, store, pilot).blocks, DURACAO)


def test_limites_internos_dos_extremos_continuam_editaveis(db, store, pilot):
    blocks = ws(db, store, pilot).blocks
    # Reenviar o próprio extremo não é mudança; mover o limite interno ajusta o vizinho.
    update_block(db, blocks[0].id, 1, BlockPatch(source_start_us=0, source_end_us=6_000_000), ACTOR)
    update_block(db, blocks[11].id, 1, BlockPatch(source_start_us=63_000_000, source_end_us=DURACAO), ACTOR)
    after = ws(db, store, pilot).blocks
    assert after[0].source_end_us == after[1].source_start_us == 6_000_000
    assert after[10].source_end_us == after[11].source_start_us == 63_000_000
    _particao_completa(after, DURACAO)


def test_bloco_unico_fica_preso_ao_inicio_e_ao_fim(db, store, pilot):
    current = ws(db, store, pilot)
    while len(current.blocks) > 1:
        first, second = current.blocks[0], current.blocks[1]
        merge_with_next(db, first.id, first.revision, second.id, second.revision, ACTOR)
        current = ws(db, store, pilot)
    only = current.blocks[0]
    assert (only.source_start_us, only.source_end_us) == (0, DURACAO)
    for patch in (BlockPatch(source_start_us=500_000), BlockPatch(source_end_us=69_000_000)):
        with pytest.raises(InvalidOperation) as info:
            update_block(db, only.id, only.revision, patch, ACTOR)
        assert info.value.code == "partition_edge"
    edited = update_block(db, only.id, only.revision, BlockPatch(title="Tudo"), ACTOR)
    assert (edited.source_start_us, edited.source_end_us) == (0, DURACAO)


def _aprovar_blocos(db, store, project_id):
    for block in ws(db, store, project_id).blocks:
        if block.review.state != ReviewState.APPROVED:
            approve_subject(db, SubjectType.STORYBOARD_BLOCK, block.id, block.revision, ACTOR)


def _abrir_trechos_sem_bloco(db, project_id):
    """Simula dados gravados por versão anterior à correção: início e fim do vídeo fora dos blocos."""
    with db.transaction() as conn:
        rows = conn.execute(
            "SELECT id FROM storyboard_blocks WHERE project_id = ? AND deleted = 0 ORDER BY source_start_us",
            (project_id,),
        ).fetchall()
        conn.execute("UPDATE storyboard_blocks SET source_start_us = 1000000 WHERE id = ?", (rows[0]["id"],))
        conn.execute("UPDATE storyboard_blocks SET source_end_us = 68000000 WHERE id = ?", (rows[-1]["id"],))


def test_storyboard_com_trecho_sem_bloco_nao_pode_ser_aprovado(db, store, pilot):
    _abrir_trechos_sem_bloco(db, pilot)
    _aprovar_blocos(db, store, pilot)
    review = ws(db, store, pilot).storyboard_review
    assert review.counts[ReviewState.APPROVED] == review.total == 12
    assert not review.can_approve
    assert review.problems == [
        "O trecho 0,00–1,00 s, no início do vídeo, não está em nenhum bloco.",
        "O trecho 68,00–69,40 s, no fim do vídeo, não está em nenhum bloco.",
    ]
    history = project_history(db, pilot)
    with pytest.raises(InvalidOperation) as info:
        approve_subject(db, SubjectType.STORYBOARD, pilot, review.revision, ACTOR)
    assert info.value.code == "storyboard_coverage"
    assert "não cobre o vídeo inteiro" in info.value.message
    assert project_history(db, pilot) == history
    assert ws(db, store, pilot).storyboard_review.last_decision is None


def test_trecho_sem_bloco_pode_ser_reparado_e_entao_aprovado(db, store, pilot):
    _abrir_trechos_sem_bloco(db, pilot)
    current = ws(db, store, pilot).blocks
    # Voltar ao extremo é permitido; ir para outro valor que não seja o extremo, não.
    with pytest.raises(InvalidOperation):
        update_block(db, current[0].id, 1, BlockPatch(source_start_us=500_000), ACTOR)
    update_block(db, current[0].id, 1, BlockPatch(source_start_us=0), ACTOR)
    update_block(db, current[-1].id, 1, BlockPatch(source_end_us=DURACAO), ACTOR)
    _particao_completa(ws(db, store, pilot).blocks, DURACAO)
    _aprovar_blocos(db, store, pilot)
    review = ws(db, store, pilot).storyboard_review
    assert review.can_approve and review.problems == []
    outcome = approve_subject(db, SubjectType.STORYBOARD, pilot, review.revision, ACTOR)
    assert outcome.aggregate.state == ReviewState.APPROVED


def test_aprovacao_antiga_de_storyboard_sem_cobertura_nao_vale(db, store, pilot):
    _aprovar_blocos(db, store, pilot)
    approve_subject(db, SubjectType.STORYBOARD, pilot, 1, ACTOR)
    assert ws(db, store, pilot).storyboard_review.state == ReviewState.APPROVED
    _abrir_trechos_sem_bloco(db, pilot)
    review = ws(db, store, pilot).storyboard_review
    assert review.state == ReviewState.STALE
    assert not review.can_approve and len(review.problems) == 2


def test_pacote_que_nao_cobre_o_video_entra_mas_trava_a_aprovacao_do_conjunto(db, store, mini_package):
    mini_package.scenes[0]["start"] = Decimal("0.5")
    mini_package.scenes[-1]["end"] = Decimal("9.5")
    mini_package.write()
    result = import_pilot(db, store, mini_package.root, mode="link")
    coverage = next(d for d in result.diagnostics if d.code == "storyboard_partial_coverage")
    assert coverage.level == "warning"
    assert "aprovação do storyboard inteiro" in coverage.message
    _aprovar_blocos(db, store, result.project_id)
    review = ws(db, store, result.project_id).storyboard_review
    assert not review.can_approve
    assert review.problems == [
        "O trecho 0,00–0,50 s, no início do vídeo, não está em nenhum bloco.",
        "O trecho 9,50–10,00 s, no fim do vídeo, não está em nenhum bloco.",
    ]


# ------------------------------------------------------------- dividir e unir


def test_dividir_bloco(db, store, pilot):
    before = ws(db, store, pilot)
    block = before.blocks[1]  # 5,5–16,5 s, frame candidato em 12 s
    approve_subject(db, SubjectType.STORYBOARD_BLOCK, block.id, 1, ACTOR)
    first, second = split_block(db, block.id, 1, 11_000_000, ACTOR)
    assert (first.source_start_us, first.source_end_us) == (5_500_000, 11_000_000)
    assert (second.source_start_us, second.source_end_us) == (11_000_000, 16_500_000)
    assert first.review.state == ReviewState.STALE
    assert second.review.state == ReviewState.DRAFT and second.revision == 1
    frame_time = {f.id: f.time_us for f in before.frames}
    assert [frame_time[f] for f in second.frame_asset_ids] == [12_000_000]
    assert [frame_time[f] for f in first.frame_asset_ids] == [6_000_000]
    after = ws(db, store, pilot)
    assert len(after.blocks) == 13
    assert [b.position for b in after.blocks] == list(range(1, 14))
    assert len(after.segments) == 31
    with pytest.raises(InvalidOperation):
        split_block(db, second.id, 1, 11_050_000, ACTOR)


def test_unir_blocos_mantem_historico(db, store, pilot):
    blocks = ws(db, store, pilot).blocks
    third, fourth = blocks[2], blocks[3]
    merged = merge_with_next(db, third.id, 1, fourth.id, 1, ACTOR)
    assert (merged.source_start_us, merged.source_end_us) == (16_500_000, 25_000_000)
    assert (
        third.observed_visual in merged.observed_visual and fourth.observed_visual in merged.observed_visual
    )
    after = ws(db, store, pilot)
    assert len(after.blocks) == 11
    assert fourth.id not in {b.id for b in after.blocks}
    assert block_revisions(db, fourth.id)[0].change_kind == "merged_into"
    with pytest.raises(NotFound):
        update_block(db, fourth.id, 2, BlockPatch(title="x"), ACTOR)
    linked = [sid for b in after.blocks for sid in b.transcript_segment_ids]
    assert set(linked) == {s.id for s in after.segments}


def test_unir_exige_bloco_imediatamente_seguinte(db, store, pilot):
    blocks = ws(db, store, pilot).blocks
    with pytest.raises(InvalidOperation):
        merge_with_next(db, blocks[0].id, 1, blocks[2].id, 1, ACTOR)
    with pytest.raises(RevisionConflict):
        merge_with_next(db, blocks[0].id, 1, blocks[1].id, 7, ACTOR)


def test_dividir_e_unir_de_volta(db, store, pilot):
    block = ws(db, store, pilot).blocks[5]
    first, second = split_block(db, block.id, 1, 33_000_000, ACTOR)
    merged = merge_with_next(db, first.id, first.revision, second.id, second.revision, ACTOR)
    assert (merged.source_start_us, merged.source_end_us) == (block.source_start_us, block.source_end_us)
    assert merged.observed_visual == block.observed_visual


# ------------------------------------------------------------- falas


def test_editar_fala_e_aprovacao_desatualizada(db, store, pilot):
    segment = ws(db, store, pilot).segments[9]  # "It's nothing."
    approve_subject(db, SubjectType.TRANSCRIPT_SEGMENT, segment.id, 1, ACTOR)
    edited = update_segment(db, segment.id, 1, SegmentPatch(text="It's nothing!", speaker_label="7"), ACTOR)
    assert edited.text == "It's nothing!" and edited.speaker_label == "7"
    assert edited.review.state == ReviewState.STALE
    assert ws(db, store, pilot).project.transcript_revision == 2
    assert segment_revisions(db, segment.id)[0].changed_fields == ["text", "speaker_label"]


def test_fala_com_intervalo_invalido_e_recusada(db, store, pilot):
    segment = ws(db, store, pilot).segments[0]
    with pytest.raises(InvalidOperation):
        update_segment(db, segment.id, 1, SegmentPatch(end_us=80_000_000), ACTOR)
    with pytest.raises(RevisionConflict):
        update_segment(db, segment.id, 3, SegmentPatch(text="x"), ACTOR)


def test_acrescentar_e_excluir_fala(db, store, pilot):
    current = ws(db, store, pilot)
    added = create_segment(db, pilot, 1, 66_800_000, 68_900_000, "[risos]", "7", ACTOR)
    assert added.source_method == "manual" and added.review.state == ReviewState.DRAFT
    after = ws(db, store, pilot)
    assert len(after.segments) == 32 and after.segments[-1].id == added.id
    assert added.block_ids == [after.blocks[-1].id]
    with pytest.raises(RevisionConflict):
        create_segment(db, pilot, 1, 0, 1_000_000, "atrasada", None, ACTOR)
    delete_segment(db, added.id, 1, ACTOR)
    final = ws(db, store, pilot)
    assert len(final.segments) == 31
    assert segment_revisions(db, added.id)[0].change_kind == "deleted"
    assert final.project.transcript_revision == current.project.transcript_revision + 2


# ------------------------------------------------------------- aprovações


def test_aprovacao_exige_revisao_exata(db, store, pilot):
    block = ws(db, store, pilot).blocks[0]
    with pytest.raises(RevisionConflict):
        approve_subject(db, SubjectType.STORYBOARD_BLOCK, block.id, 2, ACTOR)


def test_clique_repetido_nao_duplica_decisao(db, store, pilot):
    block = ws(db, store, pilot).blocks[0]
    first = approve_subject(db, SubjectType.STORYBOARD_BLOCK, block.id, 1, ACTOR)
    second = approve_subject(db, SubjectType.STORYBOARD_BLOCK, block.id, 1, ACTOR)
    assert first.recorded and not second.recorded
    assert first.decision.id == second.decision.id


def test_rejeitar_e_retirar(db, store, pilot):
    block = ws(db, store, pilot).blocks[0]
    with pytest.raises(InvalidOperation):
        record_decision(db, SubjectType.STORYBOARD_BLOCK, block.id, 1, Decision.REVOKED, ACTOR)
    rejected = record_decision(
        db, SubjectType.STORYBOARD_BLOCK, block.id, 1, Decision.REJECTED, ACTOR, note="limite errado"
    )
    assert rejected.review.state == ReviewState.REJECTED and rejected.decision.note == "limite errado"
    approve_subject(db, SubjectType.STORYBOARD_BLOCK, block.id, 1, ACTOR)
    revoked = record_decision(db, SubjectType.STORYBOARD_BLOCK, block.id, 1, Decision.REVOKED, ACTOR)
    assert revoked.review.state == ReviewState.NEEDS_REVIEW
    with pytest.raises(InvalidOperation):
        record_decision(db, SubjectType.STORYBOARD_BLOCK, block.id, 1, Decision.APPROVED, "  ")


def test_storyboard_inteiro_exige_cada_bloco_e_fica_desatualizado(db, store, pilot):
    current = ws(db, store, pilot)
    with pytest.raises(InvalidOperation) as info:
        approve_subject(db, SubjectType.STORYBOARD, pilot, 1, ACTOR)
    assert "faltam 12 de 12" in info.value.message
    for block in current.blocks:
        approve_subject(db, SubjectType.STORYBOARD_BLOCK, block.id, block.revision, ACTOR)
    outcome = approve_subject(db, SubjectType.STORYBOARD, pilot, 1, ACTOR)
    assert outcome.aggregate.state == ReviewState.APPROVED
    # A transcrição é aprovada separadamente e continua pendente.
    assert ws(db, store, pilot).transcript_review.state == ReviewState.NEEDS_REVIEW
    update_block(db, current.blocks[6].id, 1, BlockPatch(title="Copo em close"), ACTOR)
    after = ws(db, store, pilot)
    assert after.storyboard_review.state == ReviewState.STALE
    assert after.storyboard_review.revision == 2 and not after.storyboard_review.can_approve


def test_transcricao_inteira_aprovada_separadamente(db, store, pilot):
    current = ws(db, store, pilot)
    for segment in current.segments:
        approve_subject(db, SubjectType.TRANSCRIPT_SEGMENT, segment.id, 1, ACTOR)
    outcome = approve_subject(db, SubjectType.TRANSCRIPT, pilot, 1, ACTOR)
    assert outcome.aggregate.state == ReviewState.APPROVED
    record_decision(db, SubjectType.TRANSCRIPT_SEGMENT, current.segments[0].id, 1, Decision.REVOKED, ACTOR)
    assert ws(db, store, pilot).transcript_review.state == ReviewState.STALE


# ------------------------------------------------------------- persistência


def test_reabrir_banco_preserva_texto_editado(db, store, pilot, settings):
    block = ws(db, store, pilot).blocks[7]
    update_block(db, block.id, 1, BlockPatch(narrative_inference="Ela aceita o copo sem desconfiar."), ACTOR)
    reopened = Database(settings.db_path)
    reopened.migrate(settings.backups_dir)
    again = get_workspace(reopened, store, pilot)
    assert again.blocks[7].narrative_inference == "Ela aceita o copo sem desconfiar."
    assert again.blocks[7].revision == 2


def test_historico_do_projeto_em_ordem(db, store, pilot):
    block = ws(db, store, pilot).blocks[0]
    update_block(db, block.id, 1, BlockPatch(title="Cartaz"), ACTOR)
    approve_subject(db, SubjectType.STORYBOARD_BLOCK, block.id, 2, ACTOR)
    kinds = [entry.event_kind for entry in project_history(db, pilot)]
    assert kinds == ["decision_recorded", "block_updated", "pilot_imported"]
    assert project_history(db, pilot)[0].summary.endswith(f"aprovado por {ACTOR}.")
