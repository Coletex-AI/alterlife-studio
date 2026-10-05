"""Ponto 3 do plano autoral (D-P3): o roteiro autoral aprovado é a fonte da verdade da história.

Dividir e unir acontecem por uma revisão do roteiro (scene_key estável, derived_from rastreia a origem); a edição
direta é recusada (teste em test_obra_autoral_consumidores). Campo do roteiro de produção editado à mão nunca é
sobrescrito: a revisão nova do roteiro autoral vira proposta pendente; campo que só o modelo escreveu acompanha."""

from __future__ import annotations

import json

import pytest

from alterlife.authored import script as authored
from alterlife.authored.materialize import AUTHORED_AGENT
from alterlife.domain.errors import InvalidOperation
from alterlife.domain.prompts import PromptFieldsPatch
from alterlife.production import flow
from alterlife.prompts import service as prompts
from alterlife.prompts.proposals import list_proposals
from obra_autoral_apoio import (
    S,
    aprovar_roteiros,
    blocos,
    cena,
    cenas_atuais,
    decidir,
    elenco,
    falas,
    projeto_vazio,
    propor,
    roteiros,
)


@pytest.fixture
def obra(db, store):
    e = elenco(db, store, projeto_vazio(db))
    propor(db, e, [
        cena(e, "Entrada", 4, [("Bom dia.", 0.5, 1.5)]),
        cena(e, "A mãe e a caixa", 6, [("Fica aqui.", 1, 2), ("Já volto.", 4, 5)]),
        cena(e, "Framboesa sozinha", 5),
    ])  # fmt: skip
    decidir(db, e.project_id)
    aprovar_roteiros(db, e.project_id)
    return e


def _history(db, project_id) -> list[dict]:
    with db.read() as conn:
        return [json.loads(r[0]) for r in conn.execute(
            "SELECT details_json FROM history WHERE project_id = ? AND event_kind = 'authored_script_materialized' "
            "ORDER BY id", (project_id,))]  # fmt: skip


def test_dividir_pelo_roteiro(db, obra) -> None:
    antes_b, antes_f = blocos(db, obra.project_id), falas(db, obra.project_id)
    scenes = cenas_atuais(authored.script_view(db, obra.project_id))
    c02 = scenes[1]
    first = {**c02, "planned_duration_us": 3 * S, "lines": [c02["lines"][0]]}
    moved = {**c02["lines"][1], "start_us": 1 * S, "end_us": 2 * S}  # mesma fala, agora a 1 s da cena nova
    second = {**c02, "key": None, "title": "A mãe espera", "planned_duration_us": 3 * S, "lines": [moved],
              "derived_from": ["c02"]}  # fmt: skip
    propor(db, obra, [scenes[0], first, second, scenes[2]])
    decidir(db, obra.project_id)
    b, f = blocos(db, obra.project_id), falas(db, obra.project_id)
    assert b["c02"]["id"] == antes_b["c02"]["id"] and b["c02"]["revision"] == antes_b["c02"]["revision"] + 1
    assert b["c04"]["source_start_us"] == 7 * S and b["c04"]["source_end_us"] == 10 * S
    assert (
        f["f03"]["revision"] == antes_f["f03"]["revision"]
    )  # a fala às 8 s da obra continua às 8 s: nada escrito
    assert f["f03"]["start_us"] == 8 * S
    assert "c04" in roteiros(db, obra.project_id)
    created = _history(db, obra.project_id)[-1]["criadas"]
    assert created == [{"key": "c04", "derived_from": ["c02"]}]
    with db.read() as conn:
        links = conn.execute(
            "SELECT COUNT(*) FROM block_library_links WHERE block_id = ?", (b["c04"]["id"],)
        ).fetchone()[0]
    assert links == 4


def test_unir_pelo_roteiro(db, obra) -> None:
    old_c03 = roteiros(db, obra.project_id)["c03"]
    scenes = cenas_atuais(authored.script_view(db, obra.project_id))
    merged = {**scenes[1], "planned_duration_us": 11 * S, "derived_from": ["c02", "c03"]}
    propor(db, obra, [scenes[0], merged])
    decidir(db, obra.project_id)
    b = blocos(db, obra.project_id)
    assert b["c03"]["deleted"] == 1 and b["c02"]["source_end_us"] == 15 * S
    with db.read() as conn:
        assert flow._stale(conn, {"block_id": b["c03"]["id"], "prompt_id": old_c03.id,
                                  "prompt_revision": old_c03.revision}, flow._positions(conn, obra.project_id))  # fmt: skip
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM prompt_revisions WHERE prompt_id = ?", (old_c03.id,)
            ).fetchone()[0]
            >= 1
        )


def test_origem_e_chave_invalidas(db, obra) -> None:
    scenes = cenas_atuais(authored.script_view(db, obra.project_id))
    with pytest.raises(InvalidOperation) as exc:
        propor(db, obra, [*scenes, {**scenes[0], "key": None, "derived_from": ["c99"]}])
    assert exc.value.code == "unknown_origin"
    with pytest.raises(InvalidOperation) as exc:
        propor(db, obra, [scenes[0], {**scenes[1], "key": "c01"}])
    assert exc.value.code == "scene_key_invalid"


def test_campo_editado_vira_proposta_e_campo_do_modelo_acompanha(db, obra) -> None:
    p = roteiros(db, obra.project_id)["c02"]
    edited = prompts.update_prompt(
        db, p.id, p.revision, PromptFieldsPatch(camera="Close no rosto da mãe (direção).")
    )
    scenes = cenas_atuais(authored.script_view(db, obra.project_id))
    scenes[1]["camera"] = "Plano aberto."
    scenes[1]["what"] = "A mãe entrega a caixa e sai."
    propor(db, obra, scenes)
    decidir(db, obra.project_id)
    now = roteiros(db, obra.project_id)["c02"]
    assert now.fields.camera == "Close no rosto da mãe (direção)."  # nunca sobrescrito
    assert "sai" in now.fields.action and now.revision == edited.revision + 1  # o do modelo acompanhou
    pending = [x for x in list_proposals(db, obra.project_id, status="pending") if x.prompt_id == p.id]
    assert len(pending) == 1 and pending[0].fields == {"camera": "Plano aberto."}
    assert pending[0].agent == AUTHORED_AGENT
