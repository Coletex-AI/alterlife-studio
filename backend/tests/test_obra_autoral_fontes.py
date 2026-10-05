"""EA1 (parecer da Esteira autoral): “fonte alterada” × “aprovação atualizada” nas fontes do roteiro autoral.

Aprovação atualizada (mesma revisão, agora aprovada) é aviso: não pede revisão, não impede aprovar a proposta e não
pede renovação. As fontes gravadas continuam como foram lidas. Propor com leitura velha continua recusado. Fichas
dramáticas e sinopse não mudam (FD1/FD2: test_ficha_protecao_fontes.py roda sem mudança)."""

from __future__ import annotations

import pytest

from alterlife.authored import script as authored
from alterlife.domain.errors import InvalidOperation
from alterlife.domain.library import EntityPatch
from alterlife.domain.models import Decision, SubjectType
from alterlife.library.service import library_view, record_library_decision, update_entity
from obra_autoral_apoio import cena, decidir, elenco, fontes, projeto_vazio, propor


def _entity(db, store, project_id: str, entity_id: str):
    return next(x for x in library_view(db, store, project_id).entities if x.id == entity_id)


def _decide_item(db, store, project_id: str, entity_id: str, decision: Decision) -> None:
    e = _entity(db, store, project_id, entity_id)
    record_library_decision(
        db, store, SubjectType.LIBRARY_ENTITY, e.id, e.revision, decision, "Coletex", "teste"
    )


@pytest.fixture
def pendente(db, store):
    """Elenco aprovado, menos a Dona Melancia (aprovação retirada antes da leitura), citada nas cenas de exemplo."""
    e = elenco(db, store, projeto_vazio(db))
    _decide_item(db, store, e.project_id, e.ids["melancia"], Decision.REVOKED)
    return e


def test_aprovacao_depois_da_proposta_e_aviso_e_nao_impede_aprovar(db, store, pendente) -> None:
    propor(db, pendente, [cena(pendente, "A", 6)])
    _decide_item(db, store, pendente.project_id, pendente.ids["melancia"], Decision.APPROVED)
    view = authored.script_view(db, pendente.project_id)
    assert not view.needs_review and view.changes == []
    assert [c.ref_id for c in view.approval_updates] == [pendente.ids["melancia"]]
    view = decidir(db, pendente.project_id)  # sem renovar
    assert view.current.status == "approved" and not view.approved_needs_review
    gravada = next(s for s in view.current.sources if s.ref_id == pendente.ids["melancia"])
    assert gravada.state != "approved"  # a fonte gravada continua como foi lida
    with db.read() as conn:
        row = conn.execute(
            "SELECT details_json FROM history WHERE project_id = ? AND event_kind = 'authored_script_decided' "
            "ORDER BY rowid DESC LIMIT 1",
            (pendente.project_id,),
        ).fetchone()
    assert "Dona Melancia" in row["details_json"]  # a decisão registra a aprovação atualizada


def test_aprovacao_depois_da_aprovacao_do_roteiro_e_aviso_sem_ciclo(db, store, pendente) -> None:
    propor(db, pendente, [cena(pendente, "A", 6)])
    decidir(db, pendente.project_id)
    _decide_item(db, store, pendente.project_id, pendente.ids["melancia"], Decision.APPROVED)
    view = authored.script_view(db, pendente.project_id)
    assert not view.shown_needs_review and not view.approved_needs_review
    assert [c.ref_id for c in view.approved_approval_updates] == [pendente.ids["melancia"]]
    assert len(view.revisions) == 1  # nada foi renovado nem proposto sozinho


def test_retirar_a_aprovacao_e_fonte_alterada(db, store) -> None:
    e = elenco(db, store, projeto_vazio(db))
    propor(db, e, [cena(e, "A", 6)])
    decidir(db, e.project_id)
    _decide_item(db, store, e.project_id, e.ids["melancia"], Decision.REVOKED)
    view = authored.script_view(db, e.project_id)
    assert view.approved_needs_review and view.approved_changes[0].kind == "estado"
    assert view.approved_approval_updates == []


def test_aprovada_de_novo_na_mesma_revisao_volta_a_aviso_com_historico(db, store) -> None:
    e = elenco(db, store, projeto_vazio(db))
    propor(db, e, [cena(e, "A", 6)])
    decidir(db, e.project_id)
    _decide_item(db, store, e.project_id, e.ids["melancia"], Decision.REVOKED)
    _decide_item(db, store, e.project_id, e.ids["melancia"], Decision.APPROVED)
    view = authored.script_view(db, e.project_id)
    assert not view.approved_needs_review
    assert view.approved_approval_updates[0].ref_id == e.ids["melancia"]
    with db.read() as conn:
        decisions = [
            r["decision"]
            for r in conn.execute(
                "SELECT decision FROM approvals WHERE subject_id = ? ORDER BY seq", (e.ids["melancia"],)
            )
        ]
    assert decisions[-3:] == ["approved", "revoked", "approved"]  # histórico intacto


def test_texto_mudou_e_fonte_alterada_e_aprovar_continua_recusado(db, store, pendente) -> None:
    propor(db, pendente, [cena(pendente, "A", 6)])
    caixa = _entity(db, store, pendente.project_id, pendente.ids["caixa"])
    update_entity(db, store, caixa.id, caixa.revision, EntityPatch(identity_spec="Caixa azul."), "Coletex")
    view = authored.script_view(db, pendente.project_id)
    assert view.needs_review and view.changes[0].kind == "revisao"
    with pytest.raises(InvalidOperation) as exc:
        decidir(db, pendente.project_id)
    assert exc.value.code == "authored_sources_changed"


def test_proposta_com_leitura_velha_continua_recusada(db, store, pendente) -> None:
    lidas = fontes(db, pendente.project_id)
    _decide_item(db, store, pendente.project_id, pendente.ids["melancia"], Decision.APPROVED)
    with pytest.raises(InvalidOperation) as exc:
        propor(db, pendente, [cena(pendente, "A", 6)], sources=lidas)
    assert exc.value.code == "authored_sources_changed"  # relê uma vez: a proposta grava o que foi lido
