import pytest
from sqlalchemy.exc import IntegrityError

from vtower.models import Item, Module, Project
from vtower.states import Estado


def _projeto(sessao, nome="Curso", categoria="Sem categoria") -> Project:
    p = Project(nome=nome, categoria=categoria, plataforma="youtube")
    sessao.add(p)
    sessao.flush()
    return p


def test_projeto_nasce_sem_categoria(sessao):
    p = Project(nome="Curso", plataforma="youtube")
    sessao.add(p)
    sessao.flush()
    assert p.categoria == "Sem categoria"
    assert p.precisa_reautenticar is False


def test_projeto_e_unico_por_categoria_e_nome(sessao):
    _projeto(sessao, "Curso", "Cripto")
    # Sem flush aqui: queremos que o erro estoure dentro do pytest.raises.
    sessao.add(Project(nome="Curso", categoria="Cripto", plataforma="youtube"))
    with pytest.raises(IntegrityError):
        sessao.flush()


def test_mesmo_nome_em_categorias_diferentes_e_permitido(sessao):
    _projeto(sessao, "Curso", "Cripto")
    _projeto(sessao, "Curso", "Marketing")
    sessao.flush()


def test_item_nasce_pendente(sessao):
    p = _projeto(sessao)
    m = Module(project=p, ordem=1, nome="Geral")
    i = Item(module=m, ordem=1, titulo="Aula", source_url="https://x/1")
    sessao.add(i)
    sessao.flush()
    assert i.estado == Estado.PENDING
    assert i.tentativas == 0
    assert i.removida_na_origem is False
    assert i.local_path is None


def test_item_e_unico_por_modulo_e_source_url(sessao):
    """A chave e a URL, nao a ordem: instrutor reordena curso o tempo todo."""
    p = _projeto(sessao)
    m = Module(project=p, ordem=1, nome="Geral")
    sessao.add(Item(module=m, ordem=1, titulo="A", source_url="https://x/1"))
    sessao.add(Item(module=m, ordem=2, titulo="B", source_url="https://x/1"))
    with pytest.raises(IntegrityError):
        sessao.flush()


def test_mesma_url_em_modulos_diferentes_e_permitida(sessao):
    p = _projeto(sessao)
    m1 = Module(project=p, ordem=1, nome="A")
    m2 = Module(project=p, ordem=2, nome="B")
    sessao.add(Item(module=m1, ordem=1, titulo="X", source_url="https://x/1"))
    sessao.add(Item(module=m2, ordem=1, titulo="X", source_url="https://x/1"))
    sessao.flush()


def test_modulos_saem_ordenados(sessao):
    p = _projeto(sessao)
    sessao.add(Module(project=p, ordem=3, nome="C"))
    sessao.add(Module(project=p, ordem=1, nome="A"))
    sessao.add(Module(project=p, ordem=2, nome="B"))
    sessao.flush()
    sessao.refresh(p)
    assert [m.nome for m in p.modules] == ["A", "B", "C"]


def test_apagar_projeto_apaga_modulos_e_itens(sessao):
    p = _projeto(sessao)
    m = Module(project=p, ordem=1, nome="Geral")
    sessao.add(Item(module=m, ordem=1, titulo="Aula", source_url="https://x/1"))
    sessao.flush()
    sessao.delete(p)
    sessao.flush()
    assert sessao.query(Module).count() == 0
    assert sessao.query(Item).count() == 0


def test_inicializar_cria_o_arquivo_de_banco(tmp_path):
    from vtower.db import inicializar

    db = tmp_path / "sub" / "vtower.db"
    inicializar(db)
    assert db.exists()


def test_projeto_nasce_com_qualidade_padrao(sessao):
    """Quem nao escolhe herda o formato global — o comportamento de sempre."""
    p = Project(nome="Curso", categoria="X", plataforma="youtube")
    sessao.add(p)
    sessao.commit()

    assert p.qualidade == ""


def test_garantir_colunas_acrescenta_a_coluna_a_um_banco_antigo(tmp_path):
    """O create_all cria tabelas que faltam, nunca colunas. Esta funcao sim."""
    import sqlite3

    from sqlalchemy import create_engine, text

    from vtower.db import garantir_colunas

    caminho = tmp_path / "antigo.db"
    # Esquema de antes da coluna existir, com dado dentro.
    con = sqlite3.connect(caminho)
    con.execute(
        "CREATE TABLE project (id INTEGER PRIMARY KEY, nome TEXT, categoria TEXT,"
        " plataforma TEXT, origem_url TEXT, precisa_reautenticar BOOLEAN, criado_em DATETIME)"
    )
    con.execute(
        "INSERT INTO project (id, nome, categoria, plataforma) VALUES (1, 'Antigo', 'X', 'hotmart')"
    )
    con.commit()
    con.close()

    engine = create_engine(f"sqlite:///{caminho}")
    garantir_colunas(engine)

    with engine.connect() as c:
        colunas = [linha[1] for linha in c.execute(text("PRAGMA table_info(project)"))]
        assert "qualidade" in colunas
        # E o acervo continua la.
        nomes = [linha[0] for linha in c.execute(text("SELECT nome FROM project"))]
        assert nomes == ["Antigo"]


def test_garantir_colunas_e_idempotente(tmp_path):
    """Roda em toda inicializacao: rodar duas vezes nao pode explodir."""
    from sqlalchemy import create_engine, text

    from vtower.db import garantir_colunas
    from vtower.models import Base

    engine = create_engine(f"sqlite:///{tmp_path / 'novo.db'}")
    Base.metadata.create_all(engine)

    garantir_colunas(engine)
    garantir_colunas(engine)

    with engine.connect() as c:
        colunas = [linha[1] for linha in c.execute(text("PRAGMA table_info(project)"))]
        assert colunas.count("qualidade") == 1
