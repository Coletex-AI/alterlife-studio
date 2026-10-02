"""Ponto de entrada: detecção de porta ocupada sem falso positivo por TIME_WAIT."""

from __future__ import annotations

import asyncio
import contextlib
import os
import socket
import struct

import pytest

from alterlife.__main__ import _ignore_windows_connection_reset, _port_busy, _url


def test_porta_com_servidor_escutando_conta_como_ocupada():
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen()
        port = server.getsockname()[1]
        assert _port_busy("127.0.0.1", port)


def test_porta_livre_apos_conexao_encerrada():
    with socket.socket() as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(("127.0.0.1", 0))
        server.listen()
        port = server.getsockname()[1]
        client = socket.create_connection(("127.0.0.1", port))
        accepted, _ = server.accept()
        accepted.close()  # o lado que fecha primeiro fica em TIME_WAIT
        client.close()
    assert not _port_busy("127.0.0.1", port)


def test_url_exibida():
    assert _url("127.0.0.1", 8742) == "http://127.0.0.1:8742"
    assert _url("0.0.0.0", 8742) == "http://127.0.0.1:8742"
    assert _url("::1", 8742) == "http://[::1]:8742"


@pytest.fixture
def proactor_com_patch(monkeypatch):
    """Instala a proteção do WinError 10054 e devolve o método original ao fim do teste."""
    if os.name != "nt":
        pytest.skip("o laço Proactor só existe no Windows")
    from asyncio import proactor_events

    transport = proactor_events._ProactorBasePipeTransport
    monkeypatch.setattr(transport, "_call_connection_lost", transport._call_connection_lost)
    _ignore_windows_connection_reset()
    return transport


class _SocketComShutdownFalhando:
    """Socket real cujo shutdown() faz a chamada de verdade e depois falha como o Windows faria."""

    def __init__(self, sock, erro):
        self._sock, self._erro = sock, erro

    def shutdown(self, how):
        with contextlib.suppress(OSError):
            self._sock.shutdown(how)
        raise self._erro

    def __getattr__(self, name):
        return getattr(self._sock, name)


async def _servidor_com_conexoes(quantas, preparar_transporte=None):
    """Servidor asyncio real; cada cliente derruba a conexão com RST (SO_LINGER 0)."""
    loop = asyncio.get_running_loop()
    erros = []
    loop.set_exception_handler(lambda _loop, contexto: erros.append(contexto))
    transportes = []

    class Protocolo(asyncio.Protocol):
        def connection_made(self, transport):
            transportes.append(transport)

    server = await loop.create_server(Protocolo, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    reais = []
    for _ in range(quantas):
        cliente = socket.create_connection(("127.0.0.1", port))
        for _ in range(100):
            if len(transportes) > len(reais):
                break
            await asyncio.sleep(0.01)
        reais.append(transportes[-1]._sock)
        if preparar_transporte:
            preparar_transporte(transportes[-1])
        cliente.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("hh", 1, 0))
        cliente.close()
        for _ in range(100):
            if transportes[-1]._sock is None or transportes[-1]._called_connection_lost:
                break
            await asyncio.sleep(0.01)
    server.close()
    try:
        await asyncio.wait_for(server.wait_closed(), 3)
        encerrou = True
    except TimeoutError:
        encerrou = False
    return {
        "erros": erros,
        "encerrou": encerrou,
        "clientes_presos": len(server._clients) if hasattr(server, "_clients") else server._active_count,
        "perdidos": [t._called_connection_lost for t in transportes],
        "sockets_fechados": [s.fileno() == -1 for s in reais],
    }


def test_conexoes_derrubadas_liberam_o_servidor_real(proactor_com_patch):
    """Regressão do bf35a4a: Server._detach() exige o transporte desde o Python 3.12."""
    resultado = asyncio.run(_servidor_com_conexoes(3))
    assert resultado["erros"] == []
    assert resultado["perdidos"] == [True, True, True]
    assert resultado["sockets_fechados"] == [True, True, True]
    assert resultado["clientes_presos"] == 0
    assert resultado["encerrou"]


def test_reset_no_shutdown_nao_gera_traceback_e_completa_a_limpeza(proactor_com_patch):
    def falhar_shutdown(transport):
        erro = ConnectionResetError(
            10054, "Foi forçado o cancelamento de uma conexão existente pelo host remoto"
        )
        transport._sock = _SocketComShutdownFalhando(transport._sock, erro)

    resultado = asyncio.run(_servidor_com_conexoes(2, falhar_shutdown))
    assert resultado["erros"] == []
    assert resultado["perdidos"] == [True, True]
    assert resultado["sockets_fechados"] == [True, True]
    assert resultado["clientes_presos"] == 0
    assert resultado["encerrou"]


def test_outros_erros_do_shutdown_continuam_aparecendo(proactor_com_patch):
    def falhar_shutdown(transport):
        erro = OSError(10057, "soquete não conectado")
        transport._sock = _SocketComShutdownFalhando(transport._sock, erro)

    resultado = asyncio.run(_servidor_com_conexoes(1, falhar_shutdown))
    assert [type(c.get("exception")) for c in resultado["erros"]] == [OSError]
    assert resultado["erros"][0]["exception"].errno == 10057


def test_protecao_delega_ao_metodo_original_do_asyncio(proactor_com_patch):
    """Não copia o corpo do asyncio: a assinatura de Server._detach vem sempre da versão em uso."""
    metodo = proactor_com_patch._call_connection_lost
    assert metodo._alterlife_patched
    assert "_detach" not in metodo.__code__.co_names
    _ignore_windows_connection_reset()  # repetir não empilha outra camada
    assert proactor_com_patch._call_connection_lost is metodo


@pytest.mark.xfail(
    os.name == "nt",
    reason="Defeito do CPython no Windows (3.11 a 3.14): RST antes do accept faz o laço Proactor fechar o socket "
    "de escuta (WinError 64). Fora desta correção; ver docs/STATUS.md.",
    strict=False,
)
def test_servidor_continua_aceitando_depois_de_resets_antes_do_accept():
    async def cenario():
        server = await asyncio.get_running_loop().create_server(asyncio.Protocol, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        try:
            for _ in range(20):
                cliente = socket.socket()
                cliente.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("hh", 1, 0))
                cliente.connect(("127.0.0.1", port))
                cliente.close()
                await asyncio.sleep(0)
            await asyncio.sleep(0.3)
            _, writer = await asyncio.wait_for(asyncio.open_connection("127.0.0.1", port), 2)
            writer.close()
        finally:
            server.close()

    asyncio.run(cenario())
