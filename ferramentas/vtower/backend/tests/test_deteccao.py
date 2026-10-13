import pytest

from vtower.deteccao import melhor_arvore, procurar_arvores


def test_forma_com_modules_e_pages():
    dados = {
        "modules": [
            {
                "name": "Seja bem-vindo",
                "pages": [
                    {"name": "Comece por aqui", "hash": "abc", "duration": 68},
                    {"name": "Conheca o DISCORD", "hash": "def"},
                ],
            }
        ]
    }
    modulos = melhor_arvore([dados])
    assert modulos is not None
    assert modulos[0].nome == "Seja bem-vindo"
    assert [a.titulo for a in modulos[0].aulas] == ["Comece por aqui", "Conheca o DISCORD"]
    assert modulos[0].aulas[0].url == "abc"
    assert modulos[0].aulas[0].duracao_s == 68


def test_forma_em_portugues():
    dados = {"modulos": [{"titulo": "Introducao", "aulas": [{"titulo": "Aula 1", "id": "x1"}]}]}
    modulos = melhor_arvore([dados])
    assert modulos[0].nome == "Introducao"
    assert modulos[0].aulas[0].titulo == "Aula 1"


def test_forma_com_lessons_e_slug():
    dados = [
        {"title": "Modulo A", "lessons": [{"title": "L1", "slug": "l1"}, {"title": "L2", "slug": "l2"}]}
    ]
    modulos = melhor_arvore([dados])
    assert len(modulos[0].aulas) == 2


def test_arvore_aninhada_fundo():
    dados = {
        "data": {"course": {"content": {"modules": [{"name": "M", "pages": [{"name": "A", "hash": "h"}]}]}}}
    }
    assert melhor_arvore([dados])[0].nome == "M"


def test_varios_modulos_mantem_a_ordem():
    dados = {
        "modules": [
            {"name": "Primeiro", "pages": [{"name": "a", "hash": "1"}]},
            {"name": "Segundo", "pages": [{"name": "b", "hash": "2"}]},
        ]
    }
    modulos = melhor_arvore([dados])
    assert [m.nome for m in modulos] == ["Primeiro", "Segundo"]
    assert [m.ordem for m in modulos] == [1, 2]


def test_aulas_recebem_ordem_sequencial():
    dados = {
        "modules": [
            {
                "name": "M",
                "pages": [
                    {"name": "a", "hash": "1"},
                    {"name": "b", "hash": "2"},
                    {"name": "c", "hash": "3"},
                ],
            }
        ]
    }
    assert [a.ordem for a in melhor_arvore([dados])[0].aulas] == [1, 2, 3]


def test_ganha_a_arvore_com_mais_aulas():
    """Uma pagina trafega varios JSON parecidos; o maior costuma ser o curso."""
    pequena = {"modules": [{"name": "Menu", "pages": [{"name": "x", "hash": "1"}]}]}
    grande = {
        "modules": [{"name": "Curso", "pages": [{"name": f"aula {n}", "hash": str(n)} for n in range(20)]}]
    }
    assert melhor_arvore([pequena, grande])[0].nome == "Curso"


def test_ignora_lista_de_strings():
    assert melhor_arvore([{"tags": ["a", "b", "c"]}]) is None


def test_ignora_objeto_sem_filhos():
    assert melhor_arvore([{"user": {"name": "Coletex", "id": 1}}]) is None


def test_ignora_filhos_sem_identificador():
    """Sem algo que identifique a aula, nao da para baixar nada."""
    dados = {"modules": [{"name": "M", "pages": [{"name": "so titulo"}]}]}
    assert melhor_arvore([dados]) is None


def test_lista_vazia_de_capturas():
    assert melhor_arvore([]) is None


def test_json_irrelevante():
    assert melhor_arvore([{"ok": True}, {"erro": None}, [1, 2, 3]]) is None


def test_aula_sem_titulo_ganha_placeholder():
    """Identificador e obrigatorio; titulo nao. Sem titulo ainda da para baixar."""
    dados = {"modules": [{"name": "M", "pages": [{"hash": "h1"}, {"hash": "h2"}]}]}
    modulos = melhor_arvore([dados])
    assert modulos is not None
    assert [a.titulo for a in modulos[0].aulas] == ["Aula 1", "Aula 2"]


def _duracao_de(valor_bruto, chave="duration"):
    dados = {"modules": [{"name": "M", "pages": [{"name": "a", "hash": "1", chave: valor_bruto}]}]}
    return melhor_arvore([dados])[0].aulas[0].duracao_s


def test_duracao_em_ms_vira_segundos():
    """Plataformas costumam mandar milissegundos; 3 horas de aula nao existe."""
    assert _duracao_de(754000) == 754


def test_duracao_em_segundos_fica_como_esta():
    assert _duracao_de(754) == 754


@pytest.mark.parametrize(
    "bruto,esperado",
    [
        (68000, 68),        # 1:08  — "Comece por aqui!"
        (3273000, 3273),    # 54:33 — "Conceitos sobre portfolio"
        (612000, 612),      # 10:12 — "Onde obter informacoes?"
        (1058000, 1058),    # 17:38 — "Quais Exchanges utilizar?"
    ],
)
def test_duracoes_reais_de_um_curso_hotmart(bruto, esperado):
    """Valores conferidos contra a tela do curso.

    Com o limiar antigo de 24h, 68000 virava 18 horas de aula.
    """
    assert _duracao_de(bruto) == esperado


def test_nome_do_campo_vence_a_magnitude():
    """durationInSeconds e explicito: 20000 s sao 5h30, nao 20 segundos."""
    assert _duracao_de(20000, chave="durationInSeconds") == 20000


def test_campo_em_milis_e_sempre_dividido():
    assert _duracao_de(5000, chave="durationMs") == 5


def test_aula_longa_plausivel_nao_e_dividida():
    """Duas horas e uma aula longa, mas existe."""
    assert _duracao_de(7200) == 7200


def test_objeto_com_menu_e_aulas_prefere_as_aulas():
    """Se uma chave tem lista sem identificador, ainda se testa a proxima."""
    dados = {
        "modules": [
            {
                "name": "M",
                "children": [{"name": "so um rotulo"}],
                "pages": [{"name": "aula", "hash": "h1"}],
            }
        ]
    }
    modulos = melhor_arvore([dados])
    assert modulos is not None
    assert modulos[0].aulas[0].url == "h1"


def test_procurar_devolve_ordenado_por_pontos():
    dados = {
        "menu": [{"name": "M1", "items": [{"name": "i", "id": "1"}]}],
        "curso": [{"name": "C", "pages": [{"name": f"a{n}", "hash": str(n)} for n in range(10)]}],
    }
    candidatas = procurar_arvores(dados)
    assert len(candidatas) >= 2
    assert candidatas[0].pontos > candidatas[-1].pontos


def test_candidata_registra_onde_achou():
    dados = {"data": {"modules": [{"name": "M", "pages": [{"name": "a", "hash": "1"}]}]}}
    assert "modules" in procurar_arvores(dados)[0].caminho


def test_profundidade_limitada_nao_estoura():
    """JSON malicioso ou so muito aninhado nao pode derrubar o servidor."""
    fundo = {"a": {}}
    no = fundo["a"]
    for _ in range(500):
        no["a"] = {}
        no = no["a"]
    assert melhor_arvore([fundo]) is None
