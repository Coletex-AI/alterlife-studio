import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from vtower.credentials import CredentialStore
from vtower.api.app import criar_app
from vtower.eventos import Broker
from vtower.fila import Fila
from vtower.models import Base, Item, Module, Project
from vtower.settings_store import salvar_settings
from vtower.states import Estado

TOKEN = "token-de-teste"


def auth() -> dict[str, str]:
    return {"Authorization": f"Bearer {TOKEN}"}


@pytest.fixture
def ambiente(tmp_path):
    # Banco em arquivo: os workers da fila sao threads, e uma conexao
    # compartilhada daria "bad parameter or other API misuse".
    engine = create_engine(f"sqlite:///{tmp_path / 'teste.db'}")
    Base.metadata.create_all(engine)
    Sessao = sessionmaker(engine)

    with Sessao() as s:
        p = Project(nome="Curso", categoria="Cripto", plataforma="hotmart")
        m = Module(project=p, ordem=1, nome="Geral")
        s.add(Item(module=m, ordem=1, titulo="Aula 1", source_url="https://x/1"))
        salvar_settings(s, raiz_local=str(tmp_path), api_token=TOKEN)
        s.commit()
        projeto_id = p.id

    broker = Broker()

    def baixar(sessao, item, settings, **kwargs):
        item.estado = Estado.DOWNLOADED
        item.local_path = str(settings.raiz_local / "a.mp4")
        sessao.flush()
        return item

    def subir(sessao, item, settings, **kwargs):
        item.estado = Estado.ARCHIVED
        sessao.flush()
        return item

    fila = Fila(Sessao, broker, baixar_fn=baixar, subir_fn=subir)
    cliente = TestClient(criar_app(Sessao, fila=fila, broker=broker, credenciais=CredentialStore()))
    yield cliente, fila, Sessao, projeto_id
    fila.parar(timeout=5)


def test_health_mostra_estado_da_fila(ambiente):
    cliente, *_ = ambiente
    r = cliente.get("/api/health")
    assert r.status_code == 200
    assert r.json()["fila"]["estado"] == "parada"


def test_arvore_do_projeto(ambiente):
    cliente, _, _, pid = ambiente
    r = cliente.get(f"/api/projects/{pid}", headers=auth())
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["nome"] == "Curso"
    assert corpo["modulos"][0]["itens"][0]["titulo"] == "Aula 1"
    assert corpo["modulos"][0]["itens"][0]["estado"] == "pending"


def test_projeto_inexistente_e_404(ambiente):
    cliente, *_ = ambiente
    assert cliente.get("/api/projects/999", headers=auth()).status_code == 404


def test_start_enfileira(ambiente):
    cliente, fila, _, pid = ambiente
    fila.pausar("para inspecionar a fila")
    fila.iniciar()

    r = cliente.post(f"/api/projects/{pid}/start", headers=auth())
    assert r.status_code == 200
    assert r.json()["enfileirados"] == 1
    assert len(cliente.get("/api/jobs", headers=auth()).json()) == 1


def test_start_sem_token_e_401(ambiente):
    cliente, _, _, pid = ambiente
    assert cliente.post(f"/api/projects/{pid}/start").status_code == 401


def test_patch_renomeia(ambiente):
    cliente, _, _, pid = ambiente
    r = cliente.patch(f"/api/projects/{pid}", headers=auth(), json={"categoria": "Marketing"})
    assert r.status_code == 200
    assert r.json()["categoria"] == "Marketing"


def test_patch_e_409_com_job_ativo(ambiente):
    """Mover arquivo debaixo de um worker que escreve nele corrompe o download."""
    cliente, fila, _, pid = ambiente
    fila.pausar("segura os jobs na fila")
    fila.iniciar()
    cliente.post(f"/api/projects/{pid}/start", headers=auth())

    r = cliente.patch(f"/api/projects/{pid}", headers=auth(), json={"categoria": "Outra"})
    assert r.status_code == 409
    assert "job" in r.json()["detail"].lower()


def test_pausar_e_retomar(ambiente):
    cliente, fila, *_ = ambiente
    assert cliente.post("/api/queue/pause", headers=auth()).status_code == 200
    assert cliente.get("/api/health").json()["fila"]["estado"] == "pausada"
    assert cliente.post("/api/queue/resume", headers=auth()).status_code == 200
    assert cliente.get("/api/health").json()["fila"]["estado"] == "rodando"


def test_cancelar_job(ambiente):
    cliente, fila, _, pid = ambiente
    fila.pausar("para cancelar antes de rodar")
    fila.iniciar()
    cliente.post(f"/api/projects/{pid}/start", headers=auth())

    job_id = cliente.get("/api/jobs", headers=auth()).json()[0]["id"]
    assert cliente.post(f"/api/jobs/{job_id}/cancel", headers=auth()).status_code == 200
    assert cliente.post("/api/jobs/999/cancel", headers=auth()).status_code == 404


def test_free_space_sem_confirmar_nao_apaga(ambiente, tmp_path):
    cliente, _, Sessao, pid = ambiente
    arquivo = tmp_path / "a.mp4"
    arquivo.write_bytes(b"12345")
    with Sessao() as s:
        item = s.query(Item).first()
        item.estado = Estado.ARCHIVED
        item.local_path = str(arquivo)
        s.commit()

    r = cliente.post(f"/api/projects/{pid}/free-space", headers=auth(), json={})
    assert r.status_code == 200
    assert r.json()["apagados"] == 0
    assert r.json()["bytes_total"] == 5
    assert arquivo.exists()


def test_free_space_com_confirmar_apaga(ambiente, tmp_path):
    cliente, _, Sessao, pid = ambiente
    arquivo = tmp_path / "a.mp4"
    arquivo.write_bytes(b"12345")
    with Sessao() as s:
        item = s.query(Item).first()
        item.estado = Estado.ARCHIVED
        item.local_path = str(arquivo)
        s.commit()

    r = cliente.post(f"/api/projects/{pid}/free-space", headers=auth(), json={"confirmar": True})
    assert r.json()["apagados"] == 1
    assert not arquivo.exists()


def test_free_space_nao_toca_em_item_nao_arquivado(ambiente, tmp_path):
    """A invariante central: baixado mas nao verificado nao se apaga."""
    cliente, _, Sessao, pid = ambiente
    arquivo = tmp_path / "a.mp4"
    arquivo.write_bytes(b"12345")
    with Sessao() as s:
        item = s.query(Item).first()
        item.estado = Estado.DOWNLOADED
        item.local_path = str(arquivo)
        s.commit()

    r = cliente.post(f"/api/projects/{pid}/free-space", headers=auth(), json={"confirmar": True})
    assert r.json()["apagados"] == 0
    assert arquivo.exists()


def test_resolve_cria_projeto(ambiente, monkeypatch):
    from contextlib import contextmanager

    @contextmanager
    def ydl_falso(opts):
        class Fake:
            def extract_info(self, url, download=False):
                return {
                    "_type": "video",
                    "title": "Aula nova",
                    "duration": 42,
                    "webpage_url": "https://x/9",
                }

        yield Fake()

    monkeypatch.setattr("vtower.extrator._ydl_real", ydl_falso)

    cliente, *_ = ambiente
    r = cliente.post(
        "/api/resolve",
        headers=auth(),
        json={"url": "https://x/9", "categoria": "Marketing", "modulo": "Intro"},
    )
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["nome"] == "Aula nova"
    assert corpo["categoria"] == "Marketing"
    assert corpo["criados"] == 1


def test_resolve_sem_url_e_400(ambiente):
    cliente, *_ = ambiente
    assert cliente.post("/api/resolve", headers=auth(), json={}).status_code == 400


def test_resolve_com_origem_ruim_e_502(ambiente, monkeypatch):
    from contextlib import contextmanager

    @contextmanager
    def ydl_ruim(opts):
        class Fake:
            def extract_info(self, url, download=False):
                raise Exception("HTTP Error 403: Forbidden")

        yield Fake()

    monkeypatch.setattr("vtower.extrator._ydl_real", ydl_ruim)

    cliente, *_ = ambiente
    r = cliente.post("/api/resolve", headers=auth(), json={"url": "https://x/9"})
    assert r.status_code == 502
    assert "auth" in r.json()["detail"].lower()


def test_resolve_sem_token_e_401(ambiente):
    cliente, *_ = ambiente
    assert cliente.post("/api/resolve", json={"url": "https://x/9"}).status_code == 401


def test_retry_devolve_item_para_a_fila(ambiente):
    cliente, fila, Sessao, _ = ambiente
    fila.pausar("para inspecionar")
    fila.iniciar()

    with Sessao() as s:
        item = s.query(Item).first()
        item.estado = Estado.FAILED
        s.commit()
        item_id = item.id

    r = cliente.post(f"/api/items/{item_id}/retry", headers=auth())
    assert r.status_code == 200
    assert len(cliente.get("/api/jobs", headers=auth()).json()) == 1


def test_retry_de_item_inexistente_e_404(ambiente):
    cliente, *_ = ambiente
    assert cliente.post("/api/items/999/retry", headers=auth()).status_code == 404


def test_get_settings_nunca_devolve_o_token(ambiente):
    cliente, *_ = ambiente
    corpo = cliente.get("/api/settings", headers=auth()).json()
    assert "api_token" not in corpo
    assert corpo["concorrencia"] == 2


def test_put_settings(ambiente):
    cliente, *_ = ambiente
    r = cliente.put("/api/settings", headers=auth(), json={"concorrencia": 4})
    assert r.status_code == 200
    assert r.json()["concorrencia"] == 4


def test_put_settings_valor_invalido_e_400(ambiente):
    cliente, *_ = ambiente
    r = cliente.put("/api/settings", headers=auth(), json={"concorrencia": 999})
    assert r.status_code == 400


def test_put_settings_campo_desconhecido_e_400(ambiente):
    cliente, *_ = ambiente
    r = cliente.put("/api/settings", headers=auth(), json={"cor": "azul"})
    assert r.status_code == 400


def test_put_settings_nao_aceita_trocar_o_token(ambiente):
    cliente, *_ = ambiente
    r = cliente.put("/api/settings", headers=auth(), json={"api_token": "meu"})
    assert r.status_code == 400
