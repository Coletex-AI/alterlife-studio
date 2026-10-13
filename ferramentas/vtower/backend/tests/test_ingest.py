import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from vtower.api.app import criar_app
from vtower.credentials import CredentialStore
from vtower.eventos import Broker
from vtower.fila import Fila
from vtower.models import Base, Item, Project
from vtower.settings_store import salvar_settings

TOKEN = "token-de-teste"


def auth() -> dict[str, str]:
    return {"Authorization": f"Bearer {TOKEN}"}


CURSO = {
    "modules": [
        {
            "name": "Seja bem-vindo",
            "pages": [
                {"name": "Comece por aqui", "hash": "h1", "duration": 68},
                {"name": "Conheca o DISCORD", "hash": "h2"},
            ],
        },
        {"name": "Primeiros Passos", "pages": [{"name": "Exchanges", "hash": "h3"}]},
    ]
}


def payload(**extra) -> dict:
    base = {
        "plataforma": "hotmart",
        "origem_url": "https://hotmart.com/club/cripto/products/1",
        "titulo": "Criptocampos",
        "categoria": "Cripto",
        "base_url": "https://hotmart.com/club/cripto/products/1/content/",
        "capturas": [CURSO],
        "cookies": [{"name": "sessao", "value": "abc", "domain": ".hotmart.com"}],
    }
    base.update(extra)
    return base


@pytest.fixture
def ambiente(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'teste.db'}")
    Base.metadata.create_all(engine)
    Sessao = sessionmaker(engine)
    with Sessao() as s:
        salvar_settings(s, raiz_local=str(tmp_path), api_token=TOKEN)
        s.commit()

    broker = Broker()
    credenciais = CredentialStore()
    fila = Fila(Sessao, broker, credenciais=credenciais)
    cliente = TestClient(criar_app(Sessao, fila=fila, broker=broker, credenciais=credenciais))
    yield cliente, Sessao, credenciais
    fila.parar(timeout=5)


def test_ingest_cria_o_projeto_inteiro(ambiente):
    cliente, Sessao, _ = ambiente
    r = cliente.post("/api/ingest", headers=auth(), json=payload())

    assert r.status_code == 200, r.text
    corpo = r.json()
    assert corpo["nome"] == "Criptocampos"
    assert corpo["categoria"] == "Cripto"
    assert corpo["modulos"] == 2
    assert corpo["criados"] == 3

    with Sessao() as s:
        assert s.query(Item).count() == 3


def test_ingest_monta_a_url_da_aula(ambiente):
    cliente, Sessao, _ = ambiente
    cliente.post("/api/ingest", headers=auth(), json=payload())
    with Sessao() as s:
        urls = sorted(i.source_url for i in s.query(Item).all())
    assert urls[0].endswith("/content/h1")


def test_identificador_ja_absoluto_nao_e_prefixado(ambiente):
    captura = {"modules": [{"name": "M", "pages": [{"name": "a", "url": "https://outro.com/v.m3u8"}]}]}
    cliente, Sessao, _ = ambiente
    cliente.post("/api/ingest", headers=auth(), json=payload(capturas=[captura]))
    with Sessao() as s:
        assert s.query(Item).first().source_url == "https://outro.com/v.m3u8"


def test_ingest_guarda_os_cookies_em_memoria(ambiente):
    cliente, _, credenciais = ambiente
    projeto_id = cliente.post("/api/ingest", headers=auth(), json=payload()).json()["id"]

    guardados = credenciais.obter(projeto_id)
    assert guardados is not None
    assert guardados[0].name == "sessao"


def test_resposta_nunca_devolve_cookie(ambiente):
    cliente, _, _ = ambiente
    r = cliente.post("/api/ingest", headers=auth(), json=payload())
    assert "abc" not in r.text
    assert "cookie" not in r.text.lower()


def test_ingest_limpa_precisa_reautenticar(ambiente):
    cliente, Sessao, _ = ambiente
    projeto_id = cliente.post("/api/ingest", headers=auth(), json=payload()).json()["id"]
    with Sessao() as s:
        s.get(Project, projeto_id).precisa_reautenticar = True
        s.commit()

    cliente.post("/api/ingest", headers=auth(), json=payload())
    with Sessao() as s:
        assert s.get(Project, projeto_id).precisa_reautenticar is False


def test_recapturar_nao_duplica(ambiente):
    cliente, Sessao, _ = ambiente
    cliente.post("/api/ingest", headers=auth(), json=payload())
    r = cliente.post("/api/ingest", headers=auth(), json=payload())
    assert r.json()["criados"] == 0
    with Sessao() as s:
        assert s.query(Item).count() == 3


def test_sem_arvore_reconhecivel_e_422(ambiente):
    cliente, _, _ = ambiente
    r = cliente.post("/api/ingest", headers=auth(), json=payload(capturas=[{"ok": True}]))
    assert r.status_code == 422
    assert "estrutura" in r.json()["detail"].lower()


def test_sem_capturas_e_400(ambiente):
    cliente, _, _ = ambiente
    assert cliente.post("/api/ingest", headers=auth(), json=payload(capturas=[])).status_code == 400


def test_sem_token_e_401(ambiente):
    cliente, _, _ = ambiente
    assert cliente.post("/api/ingest", json=payload()).status_code == 401


def test_categoria_ausente_usa_sem_categoria(ambiente):
    cliente, _, _ = ambiente
    r = cliente.post("/api/ingest", headers=auth(), json=payload(categoria=None))
    assert r.json()["categoria"] == "Sem categoria"


def test_titulo_ausente_usa_a_url(ambiente):
    cliente, _, _ = ambiente
    r = cliente.post("/api/ingest", headers=auth(), json=payload(titulo=None))
    assert r.json()["nome"]


def test_cookies_chegam_ao_downloader(tmp_path):
    """A prova de que a sessao percorre o caminho inteiro ate o yt-dlp."""
    from vtower.credentials import Cookie
    from vtower.downloader import ResultadoDownload
    from vtower.models import Module
    from vtower.pipeline import baixar_item
    from vtower.settings_store import carregar_settings

    engine = create_engine(f"sqlite:///{tmp_path / 'c.db'}")
    Base.metadata.create_all(engine)
    Sessao = sessionmaker(engine)

    visto = {}

    def downloader_falso(url, destino, formato, **kwargs):
        caminho = kwargs.get("cookiefile")
        visto["existe"] = caminho is not None and caminho.exists()
        visto["conteudo"] = caminho.read_text(encoding="utf-8") if caminho else ""
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(b"video")
        return ResultadoDownload(destino, 5)

    with Sessao() as s:
        salvar_settings(s, raiz_local=str(tmp_path))
        p = Project(nome="Curso", categoria="Cripto", plataforma="hotmart")
        m = Module(project=p, ordem=1, nome="Geral")
        item = Item(module=m, ordem=1, titulo="Aula", source_url="https://x/1")
        s.add(item)
        s.commit()

        baixar_item(
            s,
            item,
            carregar_settings(s),
            downloader=downloader_falso,
            cookies=(Cookie(name="sessao", value="segredo", domain=".hotmart.com"),),
        )

    assert visto["existe"] is True
    assert "segredo" in visto["conteudo"]


def test_cookiefile_some_depois_do_download(tmp_path):
    """A sessao do usuario nao pode ficar em texto puro no disco."""
    from vtower.credentials import Cookie
    from vtower.downloader import ResultadoDownload
    from vtower.models import Module
    from vtower.pipeline import baixar_item
    from vtower.settings_store import carregar_settings

    engine = create_engine(f"sqlite:///{tmp_path / 'c.db'}")
    Base.metadata.create_all(engine)
    Sessao = sessionmaker(engine)
    visto = {}

    def downloader_falso(url, destino, formato, **kwargs):
        visto["caminho"] = kwargs.get("cookiefile")
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(b"v")
        return ResultadoDownload(destino, 1)

    with Sessao() as s:
        salvar_settings(s, raiz_local=str(tmp_path))
        p = Project(nome="C", categoria="X", plataforma="hotmart")
        m = Module(project=p, ordem=1, nome="G")
        item = Item(module=m, ordem=1, titulo="A", source_url="https://x/1")
        s.add(item)
        s.commit()
        baixar_item(
            s,
            item,
            carregar_settings(s),
            downloader=downloader_falso,
            cookies=(Cookie(name="s", value="v", domain=".hotmart.com"),),
        )

    assert not visto["caminho"].exists()
