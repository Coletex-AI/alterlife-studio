"""Localizador contra a forma real da Hotmart Club.

A fixture foi extraida de uma captura de verdade, feita pela extensao num
curso com 15 modulos e 276 aulas. Os nomes dos campos aqui nao sao
suposicao: sao o que a plataforma manda.
"""

import json
from pathlib import Path

import pytest

from vtower.deteccao import melhor_arvore

FIXTURE = Path(__file__).parent / "fixtures" / "hotmart_club.json"


@pytest.fixture
def captura() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


@pytest.fixture
def arvore(captura):
    modulos = melhor_arvore([captura])
    assert modulos is not None, "o localizador nao reconheceu a forma real da Hotmart"
    return modulos


def test_acha_os_modulos(arvore):
    assert [m.nome for m in arvore] == ["Seja bem-vindo!!!", "Primeiros Passos"]


def test_usa_o_hash_como_identificador(arvore):
    """O hash e o que completa a URL /content/<hash> da aula."""
    assert arvore[0].aulas[0].url == "RO9javlv4P"


def test_le_media_duration_in_seconds(arvore):
    """O campo da Hotmart e `mediaDurationInSeconds`, e ja vem em segundos."""
    assert arvore[0].aulas[0].duracao_s == 68


def test_duracao_nao_e_dividida_por_engano(arvore):
    """68 segundos sao 1:08 — conferido contra a tela do curso."""
    duracoes = [a.duracao_s for m in arvore for a in m.aulas if a.duracao_s]
    assert all(0 < d < 20000 for d in duracoes)
    assert max(duracoes) > 600


def test_aula_sem_midia_fica_de_fora(arvore):
    """Sem video nao ha o que baixar: incluir criaria uma falha garantida.

    No curso real sao 3 em 276 — avisos e lives sem gravacao.
    """
    titulos = " ".join(a.titulo for m in arvore for a in m.aulas)
    assert "Live Exclusiva para Membros" not in titulos


def test_duracoes_batem_com_a_tela_do_curso(arvore):
    """Conferido contra o print: 54:33, 10:12 e 17:38."""
    por_duracao = {a.duracao_s for m in arvore for a in m.aulas if a.duracao_s}
    assert {3273, 612, 1058} <= por_duracao


def test_aula_trancada_fica_de_fora(arvore):
    """Aula bloqueada pela plataforma falharia com 403."""
    assert "Aula trancada" not in [a.titulo for m in arvore for a in m.aulas]


def test_ordem_das_aulas_e_sequencial_apos_o_filtro(arvore):
    for modulo in arvore:
        assert [a.ordem for a in modulo.aulas] == list(range(1, len(modulo.aulas) + 1))


def test_nomes_preservam_acento(arvore):
    nomes = " ".join(a.titulo for m in arvore for a in m.aulas)
    assert "Conheça" in nomes


def test_titulo_do_modulo_sem_espaco_sobrando(arvore):
    """O nome vem com espaco no fim: 'Seja bem-vindo!!! '."""
    assert all(m.nome == m.nome.strip() for m in arvore)
