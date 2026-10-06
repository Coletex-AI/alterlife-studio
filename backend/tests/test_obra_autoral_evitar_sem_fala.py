"""M2 / R6 (F2-07/F2-08): “Evitar” da obra autoral sem fala. Na obra autoral não há original: a cena sem fala pede
sem diálogo e sem voz, com som ambiente leve. Com fala e projetos com vídeo ficam iguais byte a byte; “Evitar” editado
fica; o texto antigo de uma cena sem fala já materializada só muda por decisão sobre essa cena (conteúdo novo, fala nova
ou edição), nunca por uma aprovação que não a tocou; pacote antigo fica desatualizado e não é reescrito."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.authored import materialize
from alterlife.authored import script as authored
from alterlife.domain.models import Decision, ReviewState
from alterlife.domain.prompts import PromptFieldsPatch
from alterlife.prompts import service as prompts
from alterlife.prompts.template import DEFAULT_NEGATIVES
from obra_autoral_apoio import (
    S,
    aprovar_roteiros,
    blocos,
    cena,
    cenas_atuais,
    decidir,
    elenco,
    projeto_vazio,
    propor,
    roteiros,
)
from test_prompts import _criar, piloto  # noqa: F401 - fixture (piloto com vídeo e a Biblioteca aprovada)

SEM_FALA = (
    "Sem legendas, textos sobrepostos ou marcas d'água; ninguém fala nesta cena: sem diálogo e sem voz; som ambiente "
    "leve do lugar, sem música; não mudar forma, cor nem o número dos personagens; não acrescentar personagens fora do "
    "elenco do bloco."
)
COM_FALA = (
    "Sem legendas, textos sobrepostos ou marcas d'água; falas só em português do Brasil; não mudar forma, cor nem o "
    "número dos personagens; não acrescentar personagens fora do elenco do bloco."
)
PADRAO_VIDEO = (
    "Sem legendas, textos sobrepostos ou marcas d'água; sem voz gerada (as falas do original entram na montagem); "
    "não mudar forma, cor nem o número dos personagens; não acrescentar personagens fora do elenco do bloco."
)
FALA = (("Mãe, vai embora.", 1, 3),)


def _obra(db, store, falas_c01=(), falas_c02=FALA):
    e = elenco(db, store, projeto_vazio(db))
    propor(
        db,
        e,
        [
            cena(e, "A mãe espera calada", 6, falas=falas_c01),
            cena(e, "A mãe entrega a caixa", 4, falas=falas_c02),
        ],
    )
    decidir(db, e.project_id)
    return e


def _rever(db, e, mudar) -> None:
    scenes = cenas_atuais(authored.script_view(db, e.project_id))
    mudar(scenes)
    propor(db, e, scenes)
    decidir(db, e.project_id)


def test_cena_nova_sem_fala_e_com_fala(db, store) -> None:
    e = _obra(db, store)
    c01, c02 = roteiros(db, e.project_id)["c01"], roteiros(db, e.project_id)["c02"]
    assert c01.fields.negatives == SEM_FALA and not c01.fields.dialogue
    assert "falas do original" not in c01.text and "falas do original" not in c01.image_text
    assert c01.can_approve  # nada no texto novo se parece com o “sem voz gerada” que bloqueia falas
    assert c02.fields.negatives == COM_FALA  # byte a byte, como antes


def test_projeto_com_video_continua_com_o_padrao(db, store, piloto) -> None:  # noqa: F811
    assert DEFAULT_NEGATIVES == PADRAO_VIDEO  # o texto dos projetos com vídeo não muda
    assert _criar(db, store, piloto, 1).fields.negatives == PADRAO_VIDEO  # bloco do vídeo, como antes


def test_cena_antiga_sem_fala_so_muda_por_decisao_sobre_ela(db, store, monkeypatch) -> None:
    # Cena materializada antes da correção (com o padrão de vídeo), aprovada.
    monkeypatch.setattr(materialize, "NEGATIVES_SILENT", DEFAULT_NEGATIVES, raising=False)
    e = _obra(db, store)
    monkeypatch.undo()
    aprovado = aprovar_roteiros(db, e.project_id)
    assert roteiros(db, e.project_id)["c01"].fields.negatives == DEFAULT_NEGATIVES
    # Aprovar o roteiro autoral com mudança só na c02 não mexe na c01.
    _rever(db, e, lambda s: s[1].update(objects="Caixa de bolo com laço azul."))
    c01 = roteiros(db, e.project_id)["c01"]
    assert c01.revision == aprovado["c01"][1] and c01.review.state == ReviewState.APPROVED
    assert c01.fields.negatives == DEFAULT_NEGATIVES
    # Conteúdo novo na própria c01: revisão nova, com o texto novo, em revisão.
    _rever(db, e, lambda s: s[0].update(objects="Caixa de bolo no colo da mãe."))
    c01 = roteiros(db, e.project_id)["c01"]
    assert (
        c01.fields.negatives == SEM_FALA and c01.review.state != ReviewState.APPROVED
    )  # pede aprovação nova


def test_evitar_editado_fica(db, store) -> None:
    e = _obra(db, store)
    p = roteiros(db, e.project_id)["c01"]
    prompts.update_prompt(db, p.id, p.revision, PromptFieldsPatch(negatives="Evitar da direção."), "Coletex")
    _rever(db, e, lambda s: s[0].update(objects="Caixa de bolo no colo da mãe."))
    assert roteiros(db, e.project_id)["c01"].fields.negatives == "Evitar da direção."


def test_transicao_com_e_sem_fala(db, store) -> None:
    e = _obra(db, store)
    _rever(db, e, lambda s: s[0].update(lines=[{"key": None, "speaker_entity_id": e.ids["melancia"],
                                                  "speaker_label": None, "text": "Vai.", "start_us": 1 * S,
                                                  "end_us": 2 * S}]))  # fmt: skip
    c01 = roteiros(db, e.project_id)["c01"]
    assert c01.fields.dialogue and c01.fields.negatives == COM_FALA
    _rever(db, e, lambda s: s[1].update(lines=[]))  # a c02 perde a fala
    c02 = roteiros(db, e.project_id)["c02"]
    assert not c02.fields.dialogue and c02.fields.negatives == SEM_FALA


def test_evitar_da_direcao_com_sem_voz_gerada_continua_bloqueando_fala_nova(db, store) -> None:
    e = _obra(db, store)
    p = roteiros(db, e.project_id)["c01"]
    direcao = "Sem legendas; sem voz gerada nesta cena (direção)."  # diferente dos dois padrões: edição real
    prompts.update_prompt(db, p.id, p.revision, PromptFieldsPatch(negatives=direcao), "Coletex")
    _rever(db, e, lambda s: s[0].update(lines=[{"key": None, "speaker_entity_id": e.ids["melancia"],
                                                  "speaker_label": None, "text": "Vai.", "start_us": 1 * S,
                                                  "end_us": 2 * S}]))  # fmt: skip
    c01 = roteiros(db, e.project_id)["c01"]
    assert c01.fields.negatives == direcao and any(b.label == "Falas × Evitar" for b in c01.blockers)


@pytest.mark.parametrize("decidida", [True, False])
def test_pacote_antigo_sem_fala_fica_desatualizado_e_intacto(
    settings, db, store, monkeypatch, decidida
) -> None:
    client = TestClient(create_app(settings), base_url="http://127.0.0.1:8742")
    monkeypatch.setattr(materialize, "NEGATIVES_SILENT", DEFAULT_NEGATIVES, raising=False)
    e = _obra(db, store)
    monkeypatch.undo()
    aprovar_roteiros(db, e.project_id)
    block = blocos(db, e.project_id)["c01"]["id"]
    export = client.post(
        f"/api/projects/{e.project_id}/flow/exports", json={"media_kind": "image", "block_ids": [block]}
    )
    assert export.status_code == 201, export.text
    antes = export.json()["items"][0]
    alvo = 0 if decidida else 1  # decisão sobre a c01 (conteúdo novo) ou só sobre a c02
    _rever(db, e, lambda s: s[alvo].update(objects="Outro objeto."))
    item = next(x for x in client.get(f"/api/projects/{e.project_id}/flow/exports").json()
                if x["id"] == export.json()["id"])["items"][0]  # fmt: skip
    assert item["text"] == antes["text"]  # o pacote guarda o que foi exportado
    assert bool(item["stale_reason"]) is decidida
    if not decidida:
        p = roteiros(db, e.project_id)["c01"]
        prompts.record_prompt_decision(
            db, p.id, p.revision, Decision.APPROVED, "Coletex"
        )  # continua aprovável
