"""Tarefa 2 do plano autoral: propor, decidir e ler o roteiro autoral (fontes FD1/FD2, validações, projeto com
vídeo recusado). Nada aqui materializa além do que a aprovação faz (Tarefa 3 tem os testes próprios)."""

from __future__ import annotations

import pytest

from alterlife.authored import script as authored
from alterlife.domain.errors import InvalidOperation, RevisionConflict
from alterlife.domain.library import EntityPatch
from alterlife.imports.pilot import import_pilot
from alterlife.library.service import update_entity
from obra_autoral_apoio import S, cena, decidir, elenco, fontes, projeto_vazio, propor


@pytest.fixture
def base(db, store):
    project_id = projeto_vazio(db)
    return elenco(db, store, project_id)


def test_propor_no_projeto_vazio_grava_proposta_autoria_e_fontes(db, base) -> None:
    view = propor(db, base, [cena(base, "Framboesa esconde a mãe", 6, [("Mãe, fica aqui fora.", 0.3, 1.8)])])
    assert view.origin_kind == "vazio"
    rev = view.current
    assert rev.revision == 1 and rev.status == "proposed" and rev.author_kind == "agent"
    assert rev.scenes[0].key == "c01" and rev.scenes[0].lines[0].key == "f01"
    kinds = {(s.kind, s.ref_id) for s in rev.sources}
    for key in ("framboesa", "melancia", "entrada", "caixa"):
        assert ("identidade", base.ids[key]) in kinds  # cadastro de cada item citado, de qualquer tipo
    assert ("aparencia", base.variants["manha"]) in kinds and ("aparencia", base.variants["aluna"]) in kinds
    assert ("identidade", base.ids["ameixa"]) not in kinds  # só os citados
    assert not view.needs_review
    with db.read() as conn:  # proposta não materializa nada
        assert conn.execute("SELECT COUNT(*) FROM storyboard_blocks").fetchone()[0] == 0


def test_fonte_mudada_entre_leitura_e_proposta_e_recusada(db, store, base) -> None:
    lidas = fontes(db, base.project_id)
    entity = update_entity(
        db, store, base.ids["entrada"], 1, EntityPatch(identity_spec="Outra fachada."), "Coletex"
    )
    assert entity.revision == 2
    with pytest.raises(InvalidOperation) as exc:
        propor(db, base, [cena(base, "A", 6)], sources=lidas)
    assert exc.value.code == "authored_sources_changed"
    assert authored.script_view(db, base.project_id).current is None


def test_fonte_citada_sem_leitura_e_recusada(db, base) -> None:
    lidas = [s for s in fontes(db, base.project_id) if s["ref_id"] != base.ids["caixa"]]
    with pytest.raises(InvalidOperation) as exc:
        propor(db, base, [cena(base, "A", 6)], sources=lidas)
    assert (
        exc.value.code == "authored_sources_changed" and "não está entre as fontes lidas" in exc.value.message
    )


@pytest.mark.parametrize(
    ("ajuste", "code"),
    [
        (lambda e: [cena(e, "Longa demais", 21)], None),  # pydantic: 1–20 s
        (lambda e: [cena(e, f"C{i}", 20) for i in range(10)], "total_too_long"),
        (lambda e: [cena(e, "Fala fora", 6, [("Oi", 5.5, 6.5)])], "line_outside_scene"),
        (
            lambda e: [
                cena(
                    e,
                    "Locutor fora",
                    6,
                    lines=[{"speaker_entity_id": e.ids["ameixa"], "text": "Oi", "start_us": 0, "end_us": S}],
                )
            ],
            "speaker_outside_cast",
        ),  # fmt: skip
        (lambda e: [cena(e, "Mesmo locutor", 6, [("Um", 0, 2), ("Dois", 1, 3)])], "line_overlap"),
        (lambda e: [cena(e, "Chave inventada", 6, key="c07")], "scene_key_invalid"),
        (
            lambda e: [
                cena(e, "Cenário errado", 6, setting={"entity_id": e.ids["caixa"], "variant_id": None})
            ],
            "wrong_kind",
        ),
        (
            lambda e: [
                cena(
                    e,
                    "Aparência alheia",
                    6,
                    setting={"entity_id": e.ids["cozinha"], "variant_id": e.variants["manha"]},
                )
            ],
            "variant_mismatch",
        ),  # fmt: skip
        (
            lambda e: [
                cena(e, "Repetido", 6, props=[{"entity_id": e.ids["caixa"]}, {"entity_id": e.ids["caixa"]}])
            ],
            "duplicate_item",
        ),
    ],
)
def test_validacoes_recusam_sem_gravar(db, base, ajuste, code) -> None:
    with pytest.raises((InvalidOperation, ValueError)) as exc:
        propor(db, base, ajuste(base))
    if code is not None:
        assert exc.value.code == code
    assert authored.script_view(db, base.project_id).current is None


def test_projeto_com_video_recusa(db, store, mini_package) -> None:
    result = import_pilot(db, store, mini_package.root, mode="link")
    e = elenco(db, store, result.project_id)
    with pytest.raises(InvalidOperation) as exc:
        propor(db, e, [cena(e, "A", 6)])
    assert exc.value.code == "project_has_media"


def test_aprovar_exige_fontes_atuais_recusar_sempre_pode(db, store, base) -> None:
    propor(db, base, [cena(base, "A", 6)])
    update_entity(db, store, base.ids["caixa"], 1, EntityPatch(identity_spec="Caixa azul."), "Coletex")
    view = authored.script_view(db, base.project_id)
    assert view.needs_review and view.changes[0].ref_id == base.ids["caixa"]
    with pytest.raises(InvalidOperation) as exc:
        decidir(db, base.project_id)
    assert exc.value.code == "authored_sources_changed"
    recusada = decidir(db, base.project_id, "rejected")
    assert recusada.current.status == "rejected"


def test_revisao_recusada_mostra_a_aprovada_anterior(db, base) -> None:
    propor(db, base, [cena(base, "Primeira", 6)])
    decidir(db, base.project_id)
    view = authored.script_view(db, base.project_id)
    scenes = [s.model_dump() for s in view.current.scenes]
    scenes[0]["title"] = "Segunda versão"
    propor(db, base, scenes)
    view = decidir(db, base.project_id, "rejected")
    assert view.current.revision == 2 and view.current.status == "rejected"
    assert view.shown.revision == 1 and view.approved.revision == 1
    assert view.origin_kind == "autoral"


def test_controle_sem_mudanca_propor_aprovar_em_dia(db, base) -> None:
    propor(db, base, [cena(base, "A", 6)])
    view = decidir(db, base.project_id)
    assert view.current.status == "approved" and view.current.materialized_at
    assert not view.needs_review and not view.changes


def test_revisao_antiga_e_recusada(db, base) -> None:
    propor(db, base, [cena(base, "A", 6)])
    with pytest.raises(RevisionConflict):
        propor(db, base, [cena(base, "A", 6)], expected=0)


def test_chave_de_cena_retirada_nao_volta(db, base) -> None:
    propor(db, base, [cena(base, "A", 6), cena(base, "B", 4)])
    decidir(db, base.project_id)
    view = authored.script_view(db, base.project_id)
    a, b = [s.model_dump() for s in view.current.scenes]
    propor(db, base, [a])  # tira a c02
    decidir(db, base.project_id)
    with pytest.raises(InvalidOperation) as exc:
        propor(db, base, [a, b])  # tenta trazer a c02 de volta
    assert exc.value.code == "key_reused"


def test_recusada_que_tirou_cena_nao_impede_manter_a_chave(db, base) -> None:
    propor(db, base, [cena(base, "A", 6), cena(base, "B", 4)])
    decidir(db, base.project_id)
    a, b = [s.model_dump() for s in authored.script_view(db, base.project_id).current.scenes]
    propor(db, base, [a])
    decidir(db, base.project_id, "rejected")
    view = propor(db, base, [a, b])  # a c02 continua viva na aprovada
    assert [s.key for s in view.current.scenes] == ["c01", "c02"]


def test_mostrada_aprovada_desatualizada_e_renovacao_com_o_mesmo_texto(db, store, base) -> None:
    """AF1 (parecer 199d3eb): a validade da mostrada vem das fontes dela; renovar com o mesmo texto é uma proposta nova,
    sem aprovação automática, e aprovar não reescreve as cenas (só o que depende do item mudado)."""
    from obra_autoral_apoio import blocos, roteiros

    propor(db, base, [cena(base, "A", 6), cena(base, "B", 4)])
    decidir(db, base.project_id)
    antes_b = blocos(db, base.project_id)
    antes_p = {k: p.revision for k, p in roteiros(db, base.project_id).items()}
    update_entity(
        db, store, base.ids["framboesa"], 1, EntityPatch(identity_spec="Framboesa nova."), "Coletex"
    )
    view = authored.script_view(db, base.project_id)
    assert view.current.status == "approved" and view.needs_review and view.shown_needs_review
    mesmas = [s.model_dump() for s in view.current.scenes]
    propor(db, base, mesmas)  # mesmo texto, fontes de agora
    view = decidir(db, base.project_id, "rejected")
    assert (
        view.current.revision == 2 and not view.needs_review
    )  # a recusada foi escrita sobre as fontes de agora
    assert view.shown.revision == 1 and view.shown_needs_review  # a mostrada continua desatualizada
    assert any(c.ref_id == base.ids["framboesa"] for c in view.shown_changes)
    propor(db, base, mesmas)
    view = authored.script_view(db, base.project_id)
    assert view.current.status == "proposed" and not view.needs_review  # renovada: proposta, nada aprovado
    decidir(db, base.project_id)
    depois_b = blocos(db, base.project_id)
    assert {k: r["revision"] for k, r in depois_b.items()} == {k: r["revision"] for k, r in antes_b.items()}
    depois_p = {k: p.revision for k, p in roteiros(db, base.project_id).items()}
    assert all(depois_p[k] == antes_p[k] + 1 for k in antes_p)  # Framboesa está nas duas cenas: versões novas
