import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from vtower.credentials import CredentialStore
from vtower.api.app import criar_app
from vtower.eventos import Broker
from vtower.fila import Fila
from vtower.models import Base, Item, Module, Project
from vtower.settings_store import salvar_settings
from vtower.states import Estado

TOKEN = "token-de-teste"


@pytest.fixture
def cliente(tmp_path):
    # SQLite em memoria da um banco POR CONEXAO, e o TestClient roda a app
    # noutra thread. Sem StaticPool, a app abriria um banco vazio.
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    Sessao = sessionmaker(engine)
    with Sessao() as s:
        s.add(Project(nome="Criptocampos", categoria="Cripto", plataforma="hotmart"))
        salvar_settings(s, raiz_local=str(tmp_path), api_token=TOKEN)
        s.commit()

    broker = Broker()
    fila = Fila(Sessao, broker)
    return TestClient(criar_app(Sessao, fila=fila, broker=broker, credenciais=CredentialStore()))


def auth() -> dict[str, str]:
    return {"Authorization": f"Bearer {TOKEN}"}


def test_health_nao_exige_token(cliente):
    r = cliente.get("/api/health")
    assert r.status_code == 200
    assert r.json()["ok"] is True
    assert "ffmpeg" in r.json()["dependencias"]


def test_projects_sem_token_e_401(cliente):
    assert cliente.get("/api/projects").status_code == 401


def test_projects_com_token_errado_e_401(cliente):
    r = cliente.get("/api/projects", headers={"Authorization": "Bearer errado"})
    assert r.status_code == 401


def test_projects_com_esquema_errado_e_401(cliente):
    r = cliente.get("/api/projects", headers={"Authorization": TOKEN})
    assert r.status_code == 401


def test_projects_com_token_certo_responde(cliente):
    r = cliente.get("/api/projects", headers=auth())
    assert r.status_code == 200
    assert r.json()[0]["nome"] == "Criptocampos"
    assert r.json()[0]["categoria"] == "Cripto"


def test_origem_de_site_qualquer_e_rejeitada_no_preflight(cliente):
    r = cliente.options(
        "/api/projects",
        headers={
            "Origin": "https://site-malicioso.com",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        },
    )
    assert "access-control-allow-origin" not in {k.lower() for k in r.headers}


def test_completed_retorna_itens_baixados(cliente):
    r = cliente.get("/api/completed", headers=auth())
    assert r.status_code == 200
    dados = r.json()
    assert "total" in dados
    assert "bytes_total" in dados
    assert "itens" in dados
    assert isinstance(dados["itens"], list)


def test_open_folder_responde_ok_ou_erro(cliente, tmp_path):
    r = cliente.post("/api/open-folder", headers=auth(), json={"path": str(tmp_path)})
    assert r.status_code == 200
    dados = r.json()
    assert "ok" in dados


def test_open_folder_com_project_id(cliente, tmp_path):
    r = cliente.post("/api/open-folder", headers=auth(), json={"project_id": 1})
    assert r.status_code == 200
    assert r.json()["ok"] is True




@pytest.fixture
def cliente_com_job_ativo(tmp_path):
    """Igual ao `cliente`, mas a fila reporta um job rodando no projeto 1."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    Sessao = sessionmaker(engine)
    with Sessao() as s:
        s.add(Project(nome="Criptocampos", categoria="Cripto", plataforma="hotmart"))
        salvar_settings(s, raiz_local=str(tmp_path), api_token=TOKEN)
        s.commit()

    broker = Broker()
    fila = Fila(Sessao, broker)
    fila.snapshot = lambda: [{"projeto_id": 1}]
    return TestClient(
        criar_app(Sessao, fila=fila, broker=broker, credenciais=CredentialStore())
    )


def test_resolve_grava_a_qualidade_escolhida(cliente):
    r = cliente.post(
        "/api/resolve",
        headers=auth(),
        json={
            "url": "https://youtu.be/abc",
            "projeto": "Curso de Teste",
            "qualidade": "720p",
            "itens": [{"titulo": "Aula 1", "url": "https://youtu.be/abc", "duracao_s": 60}],
        },
    )
    assert r.status_code == 200, r.text
    assert r.json()["qualidade"] == "720p"

    detalhe = cliente.get(f"/api/projects/{r.json()['id']}", headers=auth())
    assert detalhe.json()["qualidade"] == "720p"


def test_projects_devolve_a_qualidade(cliente):
    lista = cliente.get("/api/projects", headers=auth())
    assert lista.status_code == 200
    assert lista.json()
    for projeto in lista.json():
        assert projeto["qualidade"] == ""


def test_patch_muda_so_a_qualidade_com_a_fila_rodando(cliente_com_job_ativo):
    """Trocar qualidade nao move arquivo, entao nao herda a guarda do rename."""
    r = cliente_com_job_ativo.patch(
        "/api/projects/1", headers=auth(), json={"qualidade": "480p"}
    )
    assert r.status_code == 200, r.text
    assert r.json()["qualidade"] == "480p"


def test_patch_de_nome_continua_recusado_com_job_ativo(cliente_com_job_ativo):
    """Renomear move pastas: com worker escrevendo, continua proibido."""
    r = cliente_com_job_ativo.patch(
        "/api/projects/1", headers=auth(), json={"nome": "Outro nome"}
    )
    assert r.status_code == 409


def test_sync_cookies_salva_arquivo_netscape(cliente, tmp_path, monkeypatch):
    fake_destino = tmp_path / "cookies.txt"
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    # Garante que Path.home() / "vTower" / ".vtower" / "cookies.txt" aponte para fake_destino
    monkeypatch.setattr(
        "vtower.api.app.Path.home",
        lambda: tmp_path,
    )

    r = cliente.post(
        "/api/cookies/sync",
        headers=auth(),
        json={
            "cookies": [
                {
                    "name": "SAPISID",
                    "value": "segredo123",
                    "domain": ".youtube.com",
                    "path": "/",
                    "secure": True,
                    "httpOnly": True,
                },
                {
                    "name": "__Secure-3PSID",
                    "value": "sessao_segura_3psid",
                    "domain": ".youtube.com",
                    "path": "/",
                    "secure": True,
                    "httpOnly": True,
                },
            ],
            "dominio": ".youtube.com",
        },
    )
    assert r.status_code == 200, r.text
    dados = r.json()
    assert dados["ok"] is True
    assert dados["cookies_salvos"] == 2

    arquivo = tmp_path / "vTower" / ".vtower" / "cookies.txt"
    assert arquivo.is_file()
    conteudo = arquivo.read_text(encoding="utf-8")
    assert "SAPISID" in conteudo
    assert "segredo123" in conteudo
    assert "__Secure-3PSID" in conteudo
    assert "sessao_segura_3psid" in conteudo

