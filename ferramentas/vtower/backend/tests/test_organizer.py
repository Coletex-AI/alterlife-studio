from pathlib import Path

import pytest

from vtower.organizer import (
    MAX_CAMINHO,
    CaminhoLongoDemais,
    ajustar_limite,
    montar_caminho,
    nome_arquivo,
    nome_modulo,
    prefixo_ordem,
    resolver_colisao,
    sanitizar,
)


@pytest.mark.parametrize(
    "entrada,esperado",
    [
        ("Aula simples", "Aula simples"),
        ("Quais Exchanges: Binance/OKX?", "Quais Exchanges- Binance-OKX-"),
        ("Barra\\invertida", "Barra-invertida"),
        ("Pipe|asterisco*", "Pipe-asterisco-"),
        ('Aspas "duplas"', "Aspas -duplas-"),
        ("Menor<maior>", "Menor-maior-"),
    ],
)
def test_sanitizar_remove_caracteres_proibidos(entrada, esperado):
    assert sanitizar(entrada) == esperado


def test_sanitizar_remove_caracteres_de_controle():
    assert sanitizar("Aula\x00com\x1flixo") == "Aulacomlixo"


def test_sanitizar_colapsa_espacos():
    assert sanitizar("Aula    com   espacos") == "Aula com espacos"


def test_sanitizar_remove_ponto_e_espaco_finais():
    """O Windows descarta silenciosamente, criando divergencia entre banco e disco."""
    assert sanitizar("Aula final...") == "Aula final"
    assert sanitizar("Aula final   ") == "Aula final"


def test_sanitizar_prefixa_nomes_reservados_do_windows():
    assert sanitizar("CON") == "_CON"
    assert sanitizar("aux") == "_aux"
    assert sanitizar("COM1") == "_COM1"
    assert sanitizar("LPT9") == "_LPT9"
    assert sanitizar("NUL.txt") == "_NUL.txt"


def test_sanitizar_nao_prefixa_nome_que_so_comeca_parecido():
    assert sanitizar("CONTEUDO") == "CONTEUDO"
    assert sanitizar("COM10") == "COM10"


def test_sanitizar_trunca_no_limite_do_componente():
    resultado = sanitizar("a" * 300)
    assert len(resultado) == 120


def test_sanitizar_nome_vazio_vira_placeholder():
    assert sanitizar("") == "sem-nome"


def test_sanitizar_placeholder_so_quando_nada_sobra():
    """Sobrou algo -> usa o que sobrou; nao sobrou nada -> placeholder."""
    assert sanitizar("...") == "sem-nome"
    assert sanitizar("   ") == "sem-nome"
    assert sanitizar("\x00\x01") == "sem-nome"


def test_sanitizar_preserva_separadores_como_hifen():
    """A regra de substituicao vale sempre: '///' virou '---', e isso e um nome valido."""
    assert sanitizar("///") == "---"
    assert sanitizar("C/C++") == "C-C++"


def test_sanitizar_normaliza_unicode():
    import unicodedata

    decomposto = unicodedata.normalize("NFD", "Conheça")
    assert sanitizar(decomposto) == "Conheça"


def test_prefixo_ordem_usa_dois_digitos_ate_99():
    assert prefixo_ordem(1, total=9) == "01"
    assert prefixo_ordem(7, total=99) == "07"


def test_prefixo_ordem_expande_para_tres_digitos():
    assert prefixo_ordem(7, total=100) == "007"
    assert prefixo_ordem(120, total=250) == "120"


def test_nome_modulo_junta_prefixo_e_nome():
    assert nome_modulo(1, "Seja bem-vindo!!!", total=2) == "01 - Seja bem-vindo!!!"


def test_nome_arquivo_junta_prefixo_titulo_e_extensao():
    assert nome_arquivo(2, "Conheça o DISCORD", total=5, ext=".mp4") == "02 - Conheça o DISCORD.mp4"


def test_montar_caminho_segue_a_hierarquia():
    caminho = montar_caminho(
        Path("/raiz"), "Cripto", "Criptocampos", "01 - Boas vindas", "02 - Aula.mp4"
    )
    assert caminho == Path("/raiz/Cripto/Criptocampos/01 - Boas vindas/02 - Aula.mp4")


def test_montar_caminho_sanitiza_categoria_e_projeto():
    caminho = montar_caminho(Path("/raiz"), "Cripto/DeFi", "Curso: Avançado", "01 - M", "01 - A.mp4")
    assert caminho == Path("/raiz/Cripto-DeFi/Curso- Avançado/01 - M/01 - A.mp4")


def test_ajustar_limite_deixa_caminho_curto_intacto():
    caminho = Path("/raiz/a/b/c.mp4")
    assert ajustar_limite(caminho) == caminho


def test_ajustar_limite_encurta_o_nome_do_arquivo():
    caminho = Path("/raiz/cat/proj/mod") / ("t" * 200 + ".mp4")
    ajustado = ajustar_limite(caminho, max_total=100)
    assert len(str(ajustado)) <= 100
    assert ajustado.suffix == ".mp4"
    assert ajustado.parent == caminho.parent


def test_ajustar_limite_levanta_quando_nem_o_diretorio_cabe():
    caminho = Path("/raiz") / ("d" * 300) / "a.mp4"
    with pytest.raises(CaminhoLongoDemais):
        ajustar_limite(caminho, max_total=100)


def test_resolver_colisao_devolve_o_mesmo_quando_livre():
    caminho = Path("/raiz/a.mp4")
    assert resolver_colisao(caminho, existe=lambda p: False) == caminho


def test_resolver_colisao_anexa_sufixo_incremental():
    ocupados = {Path("/raiz/a.mp4"), Path("/raiz/a (2).mp4")}
    resultado = resolver_colisao(Path("/raiz/a.mp4"), existe=lambda p: p in ocupados)
    assert resultado == Path("/raiz/a (3).mp4")


def test_resolver_colisao_usa_o_disco_por_padrao(tmp_path):
    (tmp_path / "a.mp4").write_text("x")
    assert resolver_colisao(tmp_path / "a.mp4") == tmp_path / "a (2).mp4"


def test_caminho_realista_da_hotmart_cabe_no_limite():
    caminho = montar_caminho(
        Path("D:/vtower"),
        "Cripto",
        "Criptocampos Comunidade",
        nome_modulo(2, "Primeiros Passos", total=9),
        nome_arquivo(
            3,
            "Quais Exchanges utilizar? Binance, OKX e Kraken - Primeiros passos para comprar",
            total=12,
            ext=".mp4",
        ),
    )
    ajustado = ajustar_limite(caminho)
    assert len(str(ajustado)) <= MAX_CAMINHO
    assert ajustado.suffix == ".mp4"
