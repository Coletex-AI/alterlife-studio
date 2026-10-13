import pytest

from vtower.config import FORMATO_PADRAO
from vtower.models import Setting
from vtower.settings_store import (
    CampoDesconhecido,
    ValorInvalido,
    carregar_settings,
    garantir_token,
    salvar_settings,
)


def test_sem_nada_no_banco_usa_o_ambiente(sessao, monkeypatch, tmp_path):
    monkeypatch.setenv("VTOWER_RAIZ", str(tmp_path))
    s = carregar_settings(sessao)
    assert s.raiz_local == tmp_path
    assert s.concorrencia == 2
    assert s.formato_preferido == FORMATO_PADRAO


def test_banco_vence_o_ambiente(sessao, monkeypatch, tmp_path):
    """A tela de Ajustes precisa ser a fonte da verdade."""
    monkeypatch.setenv("VTOWER_RCLONE_REMOTE", "do-ambiente")
    salvar_settings(sessao, rclone_remote="do-banco")
    assert carregar_settings(sessao).rclone_remote == "do-banco"


def test_salvar_e_recarregar(sessao, tmp_path):
    salvar_settings(
        sessao,
        raiz_local=str(tmp_path / "acervo"),
        rclone_remote="gdrive",
        rclone_prefixo="cursos",
        concorrencia=4,
        formato_preferido="worst",
    )
    s = carregar_settings(sessao)
    assert s.raiz_local == tmp_path / "acervo"
    assert s.rclone_remote == "gdrive"
    assert s.rclone_prefixo == "cursos"
    assert s.concorrencia == 4
    assert s.formato_preferido == "worst"


def test_db_path_acompanha_a_raiz(sessao, tmp_path):
    salvar_settings(sessao, raiz_local=str(tmp_path / "novo"))
    assert carregar_settings(sessao).db_path == tmp_path / "novo" / ".vtower" / "vtower.db"


def test_salvar_parcial_nao_apaga_o_resto(sessao):
    salvar_settings(sessao, rclone_remote="gdrive", concorrencia=3)
    salvar_settings(sessao, concorrencia=5)
    s = carregar_settings(sessao)
    assert s.rclone_remote == "gdrive"
    assert s.concorrencia == 5


def test_salvar_duas_vezes_nao_duplica_linha(sessao):
    salvar_settings(sessao, rclone_remote="a")
    salvar_settings(sessao, rclone_remote="b")
    assert sessao.query(Setting).filter(Setting.chave == "rclone_remote").count() == 1


def test_campo_desconhecido_e_rejeitado(sessao):
    with pytest.raises(CampoDesconhecido) as exc:
        salvar_settings(sessao, cor_preferida="azul")
    assert "cor_preferida" in str(exc.value)


@pytest.mark.parametrize("valor", [0, -1, 33, "muitos"])
def test_concorrencia_invalida_e_rejeitada(sessao, valor):
    """Concorrencia alta demais deixa de parecer uso humano."""
    with pytest.raises(ValorInvalido):
        salvar_settings(sessao, concorrencia=valor)


def test_concorrencia_nos_limites_e_aceita(sessao):
    salvar_settings(sessao, concorrencia=1)
    assert carregar_settings(sessao).concorrencia == 1
    salvar_settings(sessao, concorrencia=32)
    assert carregar_settings(sessao).concorrencia == 32


def test_concorrencia_corrompida_no_banco_cai_no_default(sessao):
    """Alguem editou o SQLite a mao; o app nao pode quebrar por isso."""
    sessao.add(Setting(chave="concorrencia", valor="nao-e-numero"))
    sessao.flush()
    assert carregar_settings(sessao).concorrencia == 2


def test_garantir_token_cria_uma_vez_e_mantem(sessao):
    primeiro = garantir_token(sessao)
    assert len(primeiro) > 20
    assert garantir_token(sessao) == primeiro
    assert carregar_settings(sessao).api_token == primeiro


def test_raiz_local_vazia_e_rejeitada(sessao):
    with pytest.raises(ValorInvalido):
        salvar_settings(sessao, raiz_local="   ")
