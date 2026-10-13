"""Correções do teste de ponta a ponta de 12/10 (entrega-claude/teste-e2e-frontend/RESULTADO/RELATORIO.md)."""

from __future__ import annotations

import pytest

from alterlife.laboratory.service import _segundos


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [
        (1.5, 1.5),
        (2, 2.0),
        ("1,5", 1.5),
        ("0,00 s", 0.0),  # o formato da transcrição da drika, que mostrava o erro de conversão
        (" 2.5s ", 2.5),
        ("00:01,5", 1.5),
        ("1:02:03.4", 3723.4),
        ("abc", 0.0),
        ("", 0.0),
        (None, 0.0),
        (True, 0.0),
    ],
)
def test_tempo_do_segmento_aceita_os_formatos_e_nunca_derruba_a_leitura(valor, esperado):
    assert _segundos(valor) == pytest.approx(esperado)


def test_conversa_em_para_aprovar_sabe_que_existe_lote_mesmo_com_a_lista_vazia(db):
    from alterlife.voice_conversation import Place, page_context

    ctx = page_context(db, Place(page="inbox", area="inbox", route="#/para-aprovar"))
    capacidades = ctx["capacidades_da_tela"]
    assert "Aprovação em lote existe" in capacidades and "nunca que a função não existe" in capacidades
