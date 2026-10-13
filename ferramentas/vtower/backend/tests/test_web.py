import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from vtower.credentials import CredentialStore
from vtower.api.app import criar_app
from vtower.eventos import Broker
from vtower.fila import Fila
from vtower.models import Base
from vtower.settings_store import salvar_settings

TOKEN = "token-de-teste"


@pytest.fixture
def cliente(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'teste.db'}")
    Base.metadata.create_all(engine)
    Sessao = sessionmaker(engine)
    with Sessao() as s:
        salvar_settings(s, raiz_local=str(tmp_path), api_token=TOKEN)
        s.commit()

    broker = Broker()
    fila = Fila(Sessao, broker)
    yield TestClient(criar_app(Sessao, fila=fila, broker=broker, credenciais=CredentialStore()))
    fila.parar(timeout=5)


def test_raiz_devolve_html(cliente):
    r = cliente.get("/")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")
    assert "vTower" in r.text


def test_raiz_injeta_o_token(cliente):
    """A pagina e servida pelo mesmo servidor que guarda o token, em
    127.0.0.1, e o CORS impede um site de ler esta resposta."""
    assert TOKEN in cliente.get("/").text


def test_raiz_nao_deixa_placeholder(cliente):
    assert "__TOKEN__" not in cliente.get("/").text


def test_raiz_nao_e_cacheada(cliente):
    assert "no-store" in cliente.get("/").headers.get("cache-control", "")


def test_css_e_servido(cliente):
    r = cliente.get("/static/css/tokens.css")
    assert r.status_code == 200
    assert "--ground" in r.text


def test_js_e_servido(cliente):
    assert cliente.get("/static/js/app.js").status_code == 200


def test_arquivo_inexistente_e_404(cliente):
    assert cliente.get("/static/nao-existe.css").status_code == 404


def test_api_continua_protegida(cliente):
    """Servir a interface nao pode ter afrouxado a autenticacao."""
    assert cliente.get("/api/projects").status_code == 401
