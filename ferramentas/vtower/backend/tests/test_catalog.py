from vtower.captura import ArvoreCapturada, AulaCapturada, ModuloCapturado
from vtower.catalog import ingerir, ingerir_detalhado
from vtower.models import Item, Project
from vtower.states import Estado


def arvore(*aulas: tuple[int, str, str], nome="Criptocampos") -> ArvoreCapturada:
    return ArvoreCapturada(
        plataforma="hotmart",
        projeto_nome=nome,
        origem_url="https://hotmart.com/club/cripto",
        modulos=(
            ModuloCapturado(
                ordem=1,
                nome="Seja bem-vindo",
                aulas=tuple(AulaCapturada(ordem=o, titulo=t, url=u) for o, t, u in aulas),
            ),
        ),
    )


def test_ingestao_cria_projeto_modulos_e_itens(sessao):
    p = ingerir(sessao, arvore((1, "Aula A", "https://x/a"), (2, "Aula B", "https://x/b")))
    assert p.nome == "Criptocampos"
    assert p.categoria == "Sem categoria"
    assert len(p.modules) == 1
    assert [i.titulo for i in p.modules[0].items] == ["Aula A", "Aula B"]
    assert all(i.estado == Estado.PENDING for i in p.modules[0].items)


def test_ingestao_aceita_categoria_explicita(sessao):
    p = ingerir(sessao, arvore((1, "A", "https://x/a")), categoria="Cripto")
    assert p.categoria == "Cripto"


def test_reingestao_nao_duplica(sessao):
    a = arvore((1, "Aula A", "https://x/a"))
    ingerir(sessao, a)
    ingerir(sessao, a)
    assert sessao.query(Project).count() == 1
    assert sessao.query(Item).count() == 1


def test_reingestao_adiciona_aula_nova(sessao):
    ingerir(sessao, arvore((1, "Aula A", "https://x/a")))
    p = ingerir(sessao, arvore((1, "Aula A", "https://x/a"), (2, "Aula B", "https://x/b")))
    assert len(p.modules[0].items) == 2


def test_reingestao_preserva_estado_e_arquivo(sessao):
    """A regra que torna reclicar a extensao uma operacao segura."""
    p = ingerir(sessao, arvore((1, "Aula A", "https://x/a")))
    item = p.modules[0].items[0]
    item.estado = Estado.ARCHIVED
    item.local_path = "D:/vtower/a.mp4"
    item.bytes_local = 12345
    sessao.flush()

    p = ingerir(sessao, arvore((1, "Aula A", "https://x/a")))
    item = p.modules[0].items[0]
    assert item.estado == Estado.ARCHIVED
    assert item.local_path == "D:/vtower/a.mp4"
    assert item.bytes_local == 12345


def test_reingestao_atualiza_titulo_e_ordem(sessao):
    ingerir(sessao, arvore((1, "Titulo velho", "https://x/a")))
    p = ingerir(sessao, arvore((5, "Titulo novo", "https://x/a")))
    item = p.modules[0].items[0]
    assert item.titulo == "Titulo novo"
    assert item.ordem == 5


def test_aula_sumida_da_origem_e_marcada_nao_apagada(sessao):
    ingerir(sessao, arvore((1, "Aula A", "https://x/a"), (2, "Aula B", "https://x/b")))
    p = ingerir(sessao, arvore((1, "Aula A", "https://x/a")))

    assert len(p.modules[0].items) == 2
    sumida = next(i for i in p.modules[0].items if i.source_url == "https://x/b")
    assert sumida.removida_na_origem is True
    presente = next(i for i in p.modules[0].items if i.source_url == "https://x/a")
    assert presente.removida_na_origem is False


def test_aula_que_volta_para_a_origem_e_desmarcada(sessao):
    ingerir(sessao, arvore((1, "A", "https://x/a"), (2, "B", "https://x/b")))
    ingerir(sessao, arvore((1, "A", "https://x/a")))
    p = ingerir(sessao, arvore((1, "A", "https://x/a"), (2, "B", "https://x/b")))
    assert all(i.removida_na_origem is False for i in p.modules[0].items)


def test_reingestao_adiciona_modulo_novo(sessao):
    base = arvore((1, "A", "https://x/a"))
    ingerir(sessao, base)
    nova = ArvoreCapturada(
        plataforma="hotmart",
        projeto_nome="Criptocampos",
        origem_url="https://hotmart.com/club/cripto",
        modulos=base.modulos
        + (ModuloCapturado(2, "Primeiros Passos", (AulaCapturada(1, "C", "https://x/c"),)),),
    )
    p = ingerir(sessao, nova)
    assert [m.nome for m in p.modules] == ["Seja bem-vindo", "Primeiros Passos"]


def test_resultado_detalhado_conta_as_mudancas(sessao):
    ingerir(sessao, arvore((1, "A", "https://x/a"), (2, "B", "https://x/b")))
    r = ingerir_detalhado(sessao, arvore((1, "A renomeada", "https://x/a"), (2, "C", "https://x/c")))
    assert r.criados == 1
    assert r.atualizados == 1
    assert r.removidos == 1


def test_projetos_diferentes_nao_se_misturam(sessao):
    ingerir(sessao, arvore((1, "A", "https://x/a"), nome="Curso 1"))
    ingerir(sessao, arvore((1, "A", "https://x/a"), nome="Curso 2"))
    assert sessao.query(Project).count() == 2
