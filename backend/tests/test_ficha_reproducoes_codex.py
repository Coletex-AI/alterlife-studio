"""Reproduções independentes do Codex (REVISAO-FICHA-DRAMATICA-545b2c6, FD1/FD2), trazidas para a suíte sem alterar
os testes (só esta docstring e a linha do ruff)."""
# ruff: noqa: I001, F401, F811
import pytest

from alterlife.domain.errors import InvalidOperation
from alterlife.domain.models import Decision, SubjectType
from alterlife.library import dramatic_profiles as profiles
from alterlife.library.service import record_library_decision
from test_ficha_dramatica import _propose, _decide
from test_prompts import _entidade, piloto
from test_prompts import _criar_aprovado
from test_prompts import _blocos
from alterlife.domain.library import BlockCastUpdate, CastLink
from alterlife.library.service import block_cast, set_block_cast
from alterlife.domain.prompts import PromptFieldsPatch
from alterlife.domain.story_synopsis import SynopsisPropose, SynopsisDecision
from alterlife.narrative import story_synopsis
from alterlife.prompts.service import update_prompt


def _withdraw(db, store, entity):
    return record_library_decision(
        db, store, SubjectType.LIBRARY_ENTITY, entity.id, entity.revision,
        Decision.REVOKED, "Revisor de teste", "Reproducao independente em banco descartavel",
    )


def test_identidade_revogada_depois_da_leitura_bloqueia_proposta(db, store, piloto):
    entity = _entidade(db, store, piloto, "7 dourado")
    old = profiles.profile_view(db, entity.id)
    outcome = _withdraw(db, store, entity)
    assert outcome.review.state.value != "approved"
    refs = [dict(kind=s.kind, ref_id=s.ref_id, revision=s.revision) for s in old.current_sources]
    with pytest.raises(InvalidOperation):
        _propose(db, entity.id, sources_read=refs)


def test_identidade_revogada_depois_da_proposta_bloqueia_aprovacao(db, store, piloto):
    entity = _entidade(db, store, piloto, "7 dourado")
    proposed = _propose(db, entity.id)
    outcome = _withdraw(db, store, entity)
    assert outcome.review.state.value != "approved"
    with pytest.raises(InvalidOperation):
        _decide(db, entity.id, proposed.current.revision)


def test_identidade_revogada_depois_da_aprovacao_exige_revisao(db, store, piloto):
    entity = _entidade(db, store, piloto, "7 dourado")
    proposed = _propose(db, entity.id)
    _decide(db, entity.id, proposed.current.revision)
    outcome = _withdraw(db, store, entity)
    assert outcome.review.state.value != "approved"
    assert profiles.profile_view(db, entity.id).shown_needs_review


def test_sinopse_desatualizada_invalida_ficha_mesmo_sem_trocar_revisao_da_sinopse(db, store, piloto):
    entity = _entidade(db, store, piloto, "7 dourado")
    block_id = _blocos(db, store, piloto)[0].id
    others = [CastLink(entity_id=m.entity_id, variant_id=m.variant_id) for m in block_cast(db, block_id).members if m.entity_id != entity.id]
    set_block_cast(db, block_id, BlockCastUpdate(links=others), "Revisor de teste")
    outside = _criar_aprovado(db, store, piloto, 1)
    _criar_aprovado(db, store, piloto, 2)
    entity = _entidade(db, store, piloto, "7 dourado")
    assert outside.id not in {s.ref_id for s in profiles.profile_view(db, entity.id).current_sources if s.kind == "roteiro"}
    synopsis = story_synopsis.propose_synopsis(db, piloto, SynopsisPropose(
        expected_revision=0, logline="Resumo de teste", synopsis="Resumo dos dois roteiros de teste."
    ), "Autor de teste", "agent")
    story_synopsis.decide_synopsis(db, piloto, SynopsisDecision(
        expected_revision=synopsis.current.revision, decision="approved"
    ), "Revisor de teste", "human")
    proposed = _propose(db, entity.id)
    _decide(db, entity.id, proposed.current.revision)
    update_prompt(db, outside.id, outside.revision, PromptFieldsPatch(camera="Nova camera, somente para teste."))
    assert story_synopsis.synopsis_view(db, piloto).shown_needs_review
    assert profiles.profile_view(db, entity.id).shown_needs_review
