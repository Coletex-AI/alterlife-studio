"""Testes do SSE contra um uvicorn de verdade, em porta livre do localhost.

Nao usa `TestClient` de proposito: ele so entrega `http.disconnect` depois
que o corpo da resposta e totalmente consumido, e um stream SSE nunca
termina — o teste travaria para sempre. Um servidor real tem a semantica
correta de desconexao, que e justamente o que precisamos verificar.
"""

import json
import socket
import threading
import time

import httpx
import pytest
import uvicorn
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from vtower.credentials import CredentialStore
from vtower.api.app import criar_app
from vtower.eventos import Broker, Evento
from vtower.fila import Fila
from vtower.models import Base
from vtower.settings_store import salvar_settings

TOKEN = "token-de-teste"


def _porta_livre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def servidor(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'teste.db'}")
    Base.metadata.create_all(engine)
    Sessao = sessionmaker(engine)
    with Sessao() as s:
        salvar_settings(s, raiz_local=str(tmp_path), api_token=TOKEN)
        s.commit()

    broker = Broker()
    fila = Fila(Sessao, broker)
    porta = _porta_livre()

    config = uvicorn.Config(
        criar_app(Sessao, fila=fila, broker=broker, credenciais=CredentialStore()),
        host="127.0.0.1",
        port=porta,
        log_level="error",
    )
    servidor_uv = uvicorn.Server(config)
    threading.Thread(target=servidor_uv.run, daemon=True).start()

    base = f"http://127.0.0.1:{porta}"
    limite = time.monotonic() + 15
    while time.monotonic() < limite:
        try:
            if httpx.get(f"{base}/api/health", timeout=1).status_code == 200:
                break
        except httpx.HTTPError:
            time.sleep(0.05)
    else:
        pytest.fail("o servidor nao subiu a tempo")

    yield base, broker

    servidor_uv.should_exit = True
    fila.parar(timeout=5)


def test_stream_sem_token_e_401(servidor):
    base, _ = servidor
    assert httpx.get(f"{base}/api/stream", timeout=5).status_code == 401


def test_stream_com_token_errado_e_401(servidor):
    base, _ = servidor
    assert httpx.get(f"{base}/api/stream?token=errado", timeout=5).status_code == 401


def test_stream_abre_com_ola_e_entrega_eventos(servidor):
    base, broker = servidor
    with httpx.Client(timeout=15) as c, c.stream("GET", f"{base}/api/stream?token={TOKEN}") as r:
        assert r.status_code == 200
        assert r.headers["content-type"].startswith("text/event-stream")

        linhas = r.iter_lines()
        # O primeiro evento e sempre um 'ola', para a conexao abrir na hora
        # em vez de a tela ficar em branco ate acontecer alguma coisa.
        assert next(linhas) == "event: ola"
        assert json.loads(next(linhas)[5:].strip())["estado_fila"] == "parada"

        threading.Timer(
            0.2, lambda: broker.publicar(Evento("item.estado", {"item_id": 7}))
        ).start()

        recebido = None
        for linha in linhas:
            if linha.startswith("data:"):
                dados = json.loads(linha[5:].strip())
                if dados.get("item_id") == 7:
                    recebido = dados
                    break

    assert recebido == {"item_id": 7}


def test_desconectar_libera_a_inscricao(servidor):
    base, broker = servidor
    with httpx.Client(timeout=15) as c, c.stream("GET", f"{base}/api/stream?token={TOKEN}") as r:
        next(r.iter_lines())
        assert broker.inscritos == 1

    # A liberacao leva ate ~1s: o gerador esta bloqueado no `receber(1.0)` e
    # so percebe a desconexao quando esse timeout expira.
    limite = time.monotonic() + 5
    while broker.inscritos and time.monotonic() < limite:
        time.sleep(0.05)
    assert broker.inscritos == 0


def test_dois_clientes_recebem_o_mesmo_evento(servidor):
    base, broker = servidor
    with (
        httpx.Client(timeout=15) as c1,
        httpx.Client(timeout=15) as c2,
        c1.stream("GET", f"{base}/api/stream?token={TOKEN}") as r1,
        c2.stream("GET", f"{base}/api/stream?token={TOKEN}") as r2,
    ):
        l1, l2 = r1.iter_lines(), r2.iter_lines()
        next(l1)
        next(l2)

        threading.Timer(0.2, lambda: broker.publicar(Evento("x", {"v": 42}))).start()

        def primeiro_dado(linhas):
            for linha in linhas:
                if linha.startswith("data:"):
                    dados = json.loads(linha[5:].strip())
                    if dados.get("v") == 42:
                        return dados
            return None

        assert primeiro_dado(l1) == {"v": 42}
        assert primeiro_dado(l2) == {"v": 42}
