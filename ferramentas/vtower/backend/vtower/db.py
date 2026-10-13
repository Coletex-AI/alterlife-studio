"""Engine, sessao e criacao do esquema."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from vtower.models import Base


def criar_engine(db_path: Path) -> Engine:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    # `timeout` e o busy_timeout do SQLite: com varios workers gravando, o
    # default de 5s estoura e o worker morre com "database is locked".
    # Esperar a vez e o certo — a espera dura milissegundos.
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"timeout": 60},
    )

    @event.listens_for(engine, "connect")
    def _configurar_conexao(dbapi_conn, _record):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA busy_timeout=60000")
        cur.close()

    return engine


def criar_sessionmaker(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(engine)


#: Colunas acrescentadas a tabelas que ja existiam em bancos de usuarios.
#: O `create_all` cria tabelas faltantes, nunca colunas — um banco antigo
#: quebraria com "no such column" na primeira consulta.
#:
#: Isto e deliberadamente pequeno. Se um dia a lista crescer, ou aparecer
#: mudanca que nao seja "acrescentar coluna com default", e hora de adotar uma
#: ferramenta de migracao de verdade em vez de esticar esta.
_COLUNAS_NOVAS: tuple[tuple[str, str, str], ...] = (
    ("project", "qualidade", "TEXT NOT NULL DEFAULT ''"),
)


def garantir_colunas(engine: Engine) -> None:
    """Acrescenta colunas que faltam. Idempotente: roda em toda inicializacao."""
    with engine.begin() as conexao:
        for tabela, coluna, tipo in _COLUNAS_NOVAS:
            existentes = {
                linha[1] for linha in conexao.execute(text(f"PRAGMA table_info({tabela})"))
            }
            if not existentes or coluna in existentes:
                continue
            conexao.execute(text(f"ALTER TABLE {tabela} ADD COLUMN {coluna} {tipo}"))


def inicializar(db_path: Path) -> sessionmaker[Session]:
    """Cria o arquivo, o esquema e devolve a fabrica de sessoes."""
    engine = criar_engine(db_path)
    Base.metadata.create_all(engine)
    garantir_colunas(engine)
    return criar_sessionmaker(engine)
