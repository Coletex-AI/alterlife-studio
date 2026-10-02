"""Ponto de entrada: detecção de porta ocupada sem falso positivo por TIME_WAIT."""

from __future__ import annotations

import socket

from alterlife.__main__ import _port_busy, _url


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


def test_reset_de_conexao_no_windows_nao_gera_traceback(monkeypatch):
    import os

    import pytest

    if os.name != "nt":
        pytest.skip("o laço Proactor só existe no Windows")
    from asyncio import proactor_events

    from alterlife.__main__ import _ignore_windows_connection_reset

    transport = proactor_events._ProactorBasePipeTransport
    monkeypatch.setattr(transport, "_call_connection_lost", transport._call_connection_lost)
    _ignore_windows_connection_reset()

    class SocketDerrubado:
        fechado = False

        def fileno(self):
            return 3

        def shutdown(self, how):
            raise ConnectionResetError(10054, "conexão cancelada pelo host remoto")

        def close(self):
            self.fechado = True

    class Protocolo:
        perdido = False

        def connection_lost(self, exc):
            self.perdido = True

    falso = transport.__new__(transport)
    falso._called_connection_lost = False
    falso._protocol = Protocolo()
    falso._sock = sock = SocketDerrubado()
    falso._server = None
    transport._call_connection_lost(falso, None)
    assert falso._protocol.perdido and sock.fechado and falso._called_connection_lost
