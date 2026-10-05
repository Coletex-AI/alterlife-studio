"""Proteção das fontes da ficha dramática (FD1/FD2 da revisão do Codex, 04/10/2026).

FD1: além da revisão, cada fonte guarda o ESTADO lido (aprovado, a revisar, desatualizado…) e a DECISÃO que o
produziu. Retirar ou refazer uma aprovação sem mudar a revisão é mudança: recusa a proposta feita com a leitura
antiga, bloqueia a aprovação e marca a ficha aprovada como “precisa de revisão”.

FD2: a sinopse usada guarda também se estava em dia com os roteiros dela. Se um roteiro da sinopse muda — mesmo de
uma cena que não é fonte direta do personagem —, a ficha percebe.

Controles: sem mudança, nada é sinalizado; fonte que JÁ estava pendente ou desatualizada na leitura pode ser usada,
fica identificada e não é mudança depois. O histórico (revisões anteriores) é preservado."""

from __future__ import annotations

import json

import pytest

from alterlife.domain.errors import InvalidOperation
from alterlife.domain.library import BlockCastUpdate, CastLink
from alterlife.domain.models import Decision, SubjectType
from alterlife.domain.prompts import PromptFieldsPatch
from alterlife.domain.story_synopsis import SynopsisDecision, SynopsisPropose
from alterlife.library import dramatic_profiles as profiles
from alterlife.library.service import block_cast, record_library_decision, set_block_cast
from alterlife.narrative import story_synopsis
from alterlife.prompts.service import record_prompt_decision, update_prompt
from test_ficha_dramatica import _decide, _propose
from test_prompts import _blocos, _criar_aprovado, _entidade, piloto  # noqa: F401 - fixture

ACTOR = "Revisor de teste"


def _read(db, entity_id):
    """A leitura completa (como a interface e o MCP enviam): tipo, id, revisão, estado e decisão."""
    return [s.model_dump() for s in profiles.profile_view(db, entity_id).current_sources]


def _revoke_entity(db, store, entity):
    return record_library_decision(
        db, store, SubjectType.LIBRARY_ENTITY, entity.id, entity.revision, Decision.REVOKED, ACTOR, "teste"
    )


def _kinds(changes):
    return {(c.kind, c.source_kind) for c in changes}


# ------------------------------------------------------------- FD1: estado e decisão das fontes


def test_leitura_registra_estado_e_decisao_de_cada_fonte(db, store, piloto):  # noqa: F811
    prompt = _criar_aprovado(db, store, piloto, 2)
    dourado = _entidade(db, store, piloto, "7 dourado")
    sources = {(s.kind, s.ref_id): s for s in profiles.profile_view(db, dourado.id).current_sources}
    identity = sources[("identidade", dourado.id)]
    assert identity.state == "approved" and identity.decision_id == dourado.review.last_decision.id
    script = sources[("roteiro", prompt.id)]
    assert script.state == "approved" and script.decision_id == prompt.review.last_decision.id


def test_controle_sem_mudanca_propoe_aprova_e_continua_em_dia(db, store, piloto):  # noqa: F811
    _criar_aprovado(db, store, piloto, 2)
    dourado = _entidade(db, store, piloto, "7 dourado")
    read = _read(db, dourado.id)
    _propose(db, dourado.id, sources_read=read)
    view = _decide(db, dourado.id, 1)
    assert view.approved.revision == 1 and not view.shown_needs_review and view.shown_changes == []


def test_identidade_retirada_depois_da_leitura_recusa_a_proposta(db, store, piloto):  # noqa: F811
    dourado = _entidade(db, store, piloto, "7 dourado")
    read = _read(db, dourado.id)  # com estado e decisão: o teste não passa por falta de campo
    _revoke_entity(db, store, dourado)
    with pytest.raises(InvalidOperation) as caught:
        _propose(db, dourado.id, sources_read=read)
    assert caught.value.code == "profile_sources_changed"
    changes = caught.value.details["changes"]
    assert any(c["kind"] == "estado" and c["ref_id"] == dourado.id for c in changes)
    assert profiles.profile_view(db, dourado.id).current is None


def test_identidade_retirada_depois_da_proposta_bloqueia_aprovar_mas_nao_recusar(db, store, piloto):  # noqa: F811
    dourado = _entidade(db, store, piloto, "7 dourado")
    _propose(db, dourado.id)
    _revoke_entity(db, store, dourado)
    with pytest.raises(InvalidOperation) as caught:
        _decide(db, dourado.id, 1)
    assert caught.value.code == "profile_sources_changed"
    view = _decide(db, dourado.id, 1, decision="rejected")
    assert view.current.status == "rejected"


def test_identidade_retirada_depois_da_aprovacao_pede_revisao(db, store, piloto):  # noqa: F811
    dourado = _entidade(db, store, piloto, "7 dourado")
    _propose(db, dourado.id)
    _decide(db, dourado.id, 1)
    _revoke_entity(db, store, dourado)
    view = profiles.profile_view(db, dourado.id)
    assert view.shown.revision == 1 and view.shown.status == "approved"  # a aprovada continua mostrada
    assert view.shown_needs_review
    change = next(c for c in view.shown_changes if c.ref_id == dourado.id)
    assert change.kind == "estado" and change.recorded_revision == change.current_revision == dourado.revision
    assert "aprovado" in change.message


def test_aparencia_retirada_depois_da_aprovacao_pede_revisao(db, store, piloto):  # noqa: F811
    dourado = _entidade(db, store, piloto, "7 dourado")
    variant = dourado.variants[0]
    _propose(db, dourado.id)
    _decide(db, dourado.id, 1)
    record_library_decision(
        db, store, SubjectType.LIBRARY_VARIANT, variant.id, variant.revision, Decision.REVOKED, ACTOR, "teste"
    )
    view = profiles.profile_view(db, dourado.id)
    assert ("estado", "aparencia") in _kinds(view.shown_changes)


def test_roteiro_retirado_depois_da_leitura_recusa_e_depois_da_aprovacao_pede_revisao(db, store, piloto):  # noqa: F811
    prompt = _criar_aprovado(db, store, piloto, 2)
    dourado = _entidade(db, store, piloto, "7 dourado")
    read = _read(db, dourado.id)
    record_prompt_decision(db, prompt.id, prompt.revision, Decision.REVOKED, ACTOR, "teste")
    with pytest.raises(InvalidOperation) as caught:
        _propose(db, dourado.id, sources_read=read)
    assert any(c["kind"] == "estado" and c["ref_id"] == prompt.id for c in caught.value.details["changes"])
    # Relida (o roteiro agora a revisar), a proposta é aceita com o estado identificado; aprovar de novo o roteiro
    # depois da aprovação da ficha é mudança de estado.
    view = _propose(db, dourado.id)
    assert next(s for s in view.current.sources if s.ref_id == prompt.id).state != "approved"
    _decide(db, dourado.id, 1)
    record_prompt_decision(db, prompt.id, prompt.revision, Decision.APPROVED, ACTOR, "teste")
    view = profiles.profile_view(db, dourado.id)
    assert ("estado", "roteiro") in _kinds(view.shown_changes)


def test_aprovacao_refeita_na_mesma_revisao_e_percebida(db, store, piloto):  # noqa: F811
    dourado = _entidade(db, store, piloto, "7 dourado")
    _propose(db, dourado.id)
    _decide(db, dourado.id, 1)
    _revoke_entity(db, store, dourado)
    record_library_decision(
        db, store, SubjectType.LIBRARY_ENTITY, dourado.id, dourado.revision, Decision.APPROVED, ACTOR, "teste"
    )
    view = profiles.profile_view(db, dourado.id)
    change = next(c for c in view.shown_changes if c.ref_id == dourado.id)
    assert change.kind == "estado" and "decisão" in change.message


def test_fonte_ja_pendente_na_leitura_fica_identificada_e_nao_e_mudanca(db, store, piloto):  # noqa: F811
    dourado = _entidade(db, store, piloto, "7 dourado")
    _revoke_entity(db, store, dourado)  # antes da leitura
    view = _propose(db, dourado.id)
    identity = next(s for s in view.current.sources if s.ref_id == dourado.id)
    assert identity.state != "approved"
    view = _decide(db, dourado.id, 1)
    assert view.approved.revision == 1 and not view.shown_needs_review


def test_leitura_sem_estado_e_recusada(db, store, piloto):  # noqa: F811
    """Quem não envia o estado lido não comprova o que leu: a proposta é recusada com a lista do que faltou."""
    dourado = _entidade(db, store, piloto, "7 dourado")
    bare = [{k: s[k] for k in ("kind", "ref_id", "revision")} for s in _read(db, dourado.id)]
    with pytest.raises(InvalidOperation) as caught:
        _propose(db, dourado.id, sources_read=bare)
    assert caught.value.code == "profile_sources_changed"


def test_revisao_antiga_sem_estado_gravado_pede_revisao_e_fica_no_historico(db, store, piloto):  # noqa: F811
    dourado = _entidade(db, store, piloto, "7 dourado")
    _propose(db, dourado.id)
    with db.transaction() as conn:  # como as revisões gravadas antes desta correção (só tipo, id e revisão)
        row = conn.execute(
            "SELECT sources_json FROM character_profiles WHERE entity_id = ?", (dourado.id,)
        ).fetchone()
        legacy = [
            {k: s[k] for k in ("kind", "ref_id", "revision", "label", "position")} for s in json.loads(row[0])
        ]
        conn.execute(
            "UPDATE character_profiles SET sources_json = ? WHERE entity_id = ?",
            (json.dumps(legacy), dourado.id),
        )
    view = profiles.profile_view(db, dourado.id)
    assert view.needs_review and all(c.kind == "estado" for c in view.changes)
    assert "não registrado" in view.changes[0].message
    with pytest.raises(InvalidOperation):
        _decide(db, dourado.id, 1)
    view = _propose(db, dourado.id, note="mesmo texto, com o estado das fontes")
    assert [r.revision for r in view.revisions] == [2, 1] and view.revisions[1].status == "proposed"
    assert not view.needs_review


# ------------------------------------------------------------- FD2: validade da sinopse usada


def _synopsis_over_scenes_1_and_2_without_dourado_in_1(db, store, piloto):  # noqa: F811
    """Cena 1 sem o 7 dourado (fonte só da sinopse); cena 2 com ele. Sinopse aprovada sobre as duas."""
    block_id = _blocos(db, store, piloto)[0].id
    dourado = _entidade(db, store, piloto, "7 dourado")
    others = [
        CastLink(entity_id=m.entity_id, variant_id=m.variant_id)
        for m in block_cast(db, block_id).members
        if m.entity_id != dourado.id
    ]
    set_block_cast(db, block_id, BlockCastUpdate(links=others), ACTOR)
    outside = _criar_aprovado(db, store, piloto, 1)
    inside = _criar_aprovado(db, store, piloto, 2)
    synopsis = story_synopsis.propose_synopsis(
        db,
        piloto,
        SynopsisPropose(expected_revision=0, logline="Resumo", synopsis="Resumo das duas cenas."),
        ACTOR,
        "agent",
    )
    story_synopsis.decide_synopsis(
        db,
        piloto,
        SynopsisDecision(expected_revision=synopsis.current.revision, decision="approved"),
        ACTOR,
        "human",
    )
    return _entidade(db, store, piloto, "7 dourado"), outside, inside


def test_sinopse_em_dia_e_controle_sem_mudanca(db, store, piloto):  # noqa: F811
    dourado, outside, _ = _synopsis_over_scenes_1_and_2_without_dourado_in_1(db, store, piloto)
    view = profiles.profile_view(db, dourado.id)
    synopsis = next(s for s in view.current_sources if s.kind == "sinopse")
    assert synopsis.state == "synopsis_ok" and synopsis.revision == 1
    assert outside.id not in {s.ref_id for s in view.current_sources}
    _propose(db, dourado.id)
    view = _decide(db, dourado.id, 1)
    assert not view.shown_needs_review


def test_roteiro_so_da_sinopse_muda_e_a_ficha_aprovada_pede_revisao(db, store, piloto):  # noqa: F811
    dourado, outside, _ = _synopsis_over_scenes_1_and_2_without_dourado_in_1(db, store, piloto)
    _propose(db, dourado.id)
    _decide(db, dourado.id, 1)
    update_prompt(
        db, outside.id, outside.revision, PromptFieldsPatch(camera="Outra câmera, só para o teste.")
    )
    assert story_synopsis.synopsis_view(db, piloto).shown_needs_review
    view = profiles.profile_view(db, dourado.id)
    change = next(c for c in view.shown_changes if c.source_kind == "sinopse")
    assert change.kind == "estado" and change.recorded_revision == change.current_revision == 1
    assert "precisa de revisão" in change.message
    assert (
        next(s for s in view.shown.sources if s.kind == "sinopse").state == "synopsis_ok"
    )  # fonte histórica intacta


def test_sinopse_fica_desatualizada_entre_leitura_e_proposta_e_entre_proposta_e_aprovacao(db, store, piloto):  # noqa: F811
    dourado, outside, _ = _synopsis_over_scenes_1_and_2_without_dourado_in_1(db, store, piloto)
    read = _read(db, dourado.id)
    changed = update_prompt(db, outside.id, outside.revision, PromptFieldsPatch(camera="Outra câmera."))
    with pytest.raises(InvalidOperation) as caught:
        _propose(db, dourado.id, sources_read=read)
    assert any(c["source_kind"] == "sinopse" for c in caught.value.details["changes"])
    # Relida, a sinopse entra identificada como “precisa de revisão”; se ela for refeita depois, aprovar é bloqueado.
    view = _propose(db, dourado.id)
    assert next(s for s in view.current.sources if s.kind == "sinopse").state == "synopsis_needs_review"
    update_prompt(db, outside.id, changed.revision, PromptFieldsPatch(camera="Câmera de novo."))
    synopsis = story_synopsis.synopsis_view(db, piloto)
    story_synopsis.propose_synopsis(
        db, piloto,
        SynopsisPropose(expected_revision=synopsis.current.revision, logline="Resumo", synopsis="Resumo novo."),
        ACTOR, "agent",
    )  # fmt: skip
    story_synopsis.decide_synopsis(
        db, piloto, SynopsisDecision(expected_revision=2, decision="approved"), ACTOR, "human"
    )
    with pytest.raises(InvalidOperation) as caught:
        _decide(db, dourado.id, 1)
    assert any(
        c["source_kind"] == "sinopse" and c["kind"] == "revisao" for c in caught.value.details["changes"]
    )
