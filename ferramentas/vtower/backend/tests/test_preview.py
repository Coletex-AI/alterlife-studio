from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from vtower.api.app import criar_app
from vtower.credentials import CredentialStore
from vtower.eventos import Broker
from vtower.fila import Fila
from vtower.models import Base, Item
from vtower.settings_store import salvar_settings

TOKEN = "token-de-teste"


def auth() -> dict[str, str]:
    return {"Authorization": f"Bearer {TOKEN}"}


PLAYLIST = {
    "_type": "playlist",
    "title": "Blender Fundamentals",
    "webpage_url": "https://www.youtube.com/playlist?list=PL1",
    "entries": [
        {"title": "First Steps", "url": "https://youtu.be/a", "duration": 59},
        {"title": "Viewport Navigation", "url": "https://youtu.be/b", "duration": 222},
        {"title": "Interface Overview", "url": "https://youtu.be/c", "duration": 673},
    ],
}


@pytest.fixture
def ambiente(tmp_path, monkeypatch):
    @contextmanager
    def ydl_falso(opts):
        class Fake:
            def extract_info(self, url, download=False):
                ydl_falso.chamadas += 1
                return PLAYLIST

        yield Fake()

    ydl_falso.chamadas = 0
    monkeypatch.setattr("vtower.extrator._ydl_real", ydl_falso)

    engine = create_engine(f"sqlite:///{tmp_path / 'teste.db'}")
    Base.metadata.create_all(engine)
    Sessao = sessionmaker(engine)
    with Sessao() as s:
        salvar_settings(s, raiz_local=str(tmp_path), api_token=TOKEN)
        s.commit()

    broker = Broker()
    fila = Fila(Sessao, broker)
    cliente = TestClient(
        criar_app(Sessao, fila=fila, broker=broker, credenciais=CredentialStore())
    )
    yield cliente, Sessao, ydl_falso
    fila.parar(timeout=5)


# ------------------------------------------------------------------ previa


def test_preview_lista_os_videos(ambiente):
    cliente, _, _ = ambiente
    r = cliente.post("/api/preview", headers=auth(), json={"url": "https://x/pl"})

    assert r.status_code == 200
    corpo = r.json()
    assert corpo["projeto_nome"] == "Blender Fundamentals"
    assert len(corpo["itens"]) == 3
    assert corpo["itens"][0]["titulo"] == "First Steps"
    assert corpo["itens"][0]["duracao_s"] == 59
    assert corpo["itens"][0]["url"] == "https://youtu.be/a"


def test_preview_nao_grava_nada(ambiente):
    """Se gravar, deixou de ser previa."""
    cliente, Sessao, _ = ambiente
    cliente.post("/api/preview", headers=auth(), json={"url": "https://x/pl"})

    with Sessao() as s:
        assert s.query(Item).count() == 0


def test_preview_sem_url_e_400(ambiente):
    cliente, _, _ = ambiente
    assert cliente.post("/api/preview", headers=auth(), json={}).status_code == 400


def test_preview_sem_token_e_401(ambiente):
    cliente, _, _ = ambiente
    assert cliente.post("/api/preview", json={"url": "https://x/pl"}).status_code == 401


def test_preview_com_origem_ruim_e_502(ambiente, monkeypatch):
    @contextmanager
    def ydl_ruim(opts):
        class Fake:
            def extract_info(self, url, download=False):
                raise Exception("HTTP Error 403: Forbidden")

        yield Fake()

    monkeypatch.setattr("vtower.extrator._ydl_real", ydl_ruim)
    cliente, _, _ = ambiente
    r = cliente.post("/api/preview", headers=auth(), json={"url": "https://x/pl"})
    assert r.status_code == 502


# -------------------------------------------------------- ingestao seletiva


def test_resolve_com_itens_grava_so_os_escolhidos(ambiente):
    cliente, Sessao, _ = ambiente
    r = cliente.post(
        "/api/resolve",
        headers=auth(),
        json={
            "url": "https://x/pl",
            "categoria": "Blender",
            "projeto": "Fundamentos",
            "itens": [
                {"titulo": "First Steps", "url": "https://youtu.be/a", "duracao_s": 59},
                {"titulo": "Interface Overview", "url": "https://youtu.be/c", "duracao_s": 673},
            ],
        },
    )

    assert r.status_code == 200
    assert r.json()["criados"] == 2

    with Sessao() as s:
        titulos = [i.titulo for i in s.query(Item).order_by(Item.ordem).all()]
    assert titulos == ["First Steps", "Interface Overview"]


def test_resolve_com_itens_nao_consulta_a_origem(ambiente):
    """A previa ja pagou essa consulta; repetir seria desperdicio."""
    cliente, _, ydl = ambiente
    antes = ydl.chamadas

    cliente.post(
        "/api/resolve",
        headers=auth(),
        json={
            "url": "https://x/pl",
            "itens": [{"titulo": "A", "url": "https://youtu.be/a"}],
        },
    )
    assert ydl.chamadas == antes


def test_itens_recebem_ordem_sequencial(ambiente):
    cliente, Sessao, _ = ambiente
    cliente.post(
        "/api/resolve",
        headers=auth(),
        json={
            "url": "https://x/pl",
            "itens": [
                {"titulo": "C", "url": "https://youtu.be/c"},
                {"titulo": "A", "url": "https://youtu.be/a"},
            ],
        },
    )
    with Sessao() as s:
        assert [(i.ordem, i.titulo) for i in s.query(Item).order_by(Item.ordem)] == [
            (1, "C"),
            (2, "A"),
        ]


def test_itens_vazio_e_400(ambiente):
    cliente, _, _ = ambiente
    r = cliente.post("/api/resolve", headers=auth(), json={"url": "https://x/pl", "itens": []})
    assert r.status_code == 400
    assert "nenhum" in r.json()["detail"].lower()


def test_item_sem_url_e_ignorado(ambiente):
    cliente, _, _ = ambiente
    r = cliente.post(
        "/api/resolve",
        headers=auth(),
        json={
            "url": "https://x/pl",
            "itens": [
                {"titulo": "Bom", "url": "https://youtu.be/a"},
                {"titulo": "Sem url"},
            ],
        },
    )
    assert r.json()["criados"] == 1


def test_resolve_sem_itens_continua_trazendo_tudo(ambiente):
    """O comportamento antigo nao pode ter mudado."""
    cliente, _, _ = ambiente
    r = cliente.post("/api/resolve", headers=auth(), json={"url": "https://x/pl"})
    assert r.json()["criados"] == 3


def test_reenviar_a_mesma_selecao_nao_duplica(ambiente):
    cliente, _, _ = ambiente
    corpo = {
        "url": "https://x/pl",
        "projeto": "Fundamentos",
        "itens": [{"titulo": "A", "url": "https://youtu.be/a"}],
    }
    cliente.post("/api/resolve", headers=auth(), json=corpo)
    r = cliente.post("/api/resolve", headers=auth(), json=corpo)
    assert r.json()["criados"] == 0


def test_acrescentar_videos_depois_soma_ao_projeto(ambiente):
    """Selecionar mais videos do mesmo canal aumenta o projeto existente."""
    cliente, Sessao, _ = ambiente
    base = {"url": "https://x/pl", "projeto": "Fundamentos"}

    cliente.post(
        "/api/resolve",
        headers=auth(),
        json={**base, "itens": [{"titulo": "A", "url": "https://youtu.be/a"}]},
    )
    r = cliente.post(
        "/api/resolve",
        headers=auth(),
        json={
            **base,
            "itens": [
                {"titulo": "A", "url": "https://youtu.be/a"},
                {"titulo": "B", "url": "https://youtu.be/b"},
            ],
        },
    )

    assert r.json()["criados"] == 1
    with Sessao() as s:
        assert s.query(Item).count() == 2
