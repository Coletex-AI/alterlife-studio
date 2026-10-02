"""Inicia o servidor local do estúdio.

Uso: python -m alterlife [--host 127.0.0.1] [--port 8742] [--data-dir CAMINHO] [--abrir-navegador]
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

from . import __version__
from .config import load_settings


def _url(host: str, port: int) -> str:
    shown = "127.0.0.1" if host in ("0.0.0.0", "::", "") else host  # noqa: S104 - só para exibir o endereço
    if ":" in shown:
        shown = f"[{shown}]"
    return f"http://{shown}:{port}"


def _port_busy(host: str, port: int) -> bool:
    """Verdadeiro só se outro programa estiver escutando na porta.

    Em Linux/macOS, SO_REUSEADDR ignora conexões antigas em TIME_WAIT (o uvicorn usa a mesma opção).
    No Windows a opção teria outro efeito (permitiria disputar uma porta em uso), então não é usada.
    """
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    with socket.socket(family, socket.SOCK_STREAM) as probe:
        if os.name != "nt":
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind((host, port))
        except OSError:
            return True
    return False


def _studio_answers(url: str, timeout: float = 2.0) -> bool:
    # Sem proxy: no Windows o urllib leria o proxy do sistema até para 127.0.0.1.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(f"{url}/api/health", timeout=timeout) as response:
            return json.load(response).get("app") == "AlterLife Studio"
    except (OSError, ValueError):
        return False


def _open_when_ready(url: str) -> None:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if _studio_answers(url, timeout=1.0):
            webbrowser.open(url)
            return
        time.sleep(0.3)


class _SocketToleranteAReset:
    """Repassa o socket ao asyncio; só o ConnectionResetError do shutdown() é ignorado."""

    def __init__(self, sock: socket.socket) -> None:
        self._sock = sock

    def shutdown(self, how: int) -> None:
        with contextlib.suppress(ConnectionResetError):
            self._sock.shutdown(how)

    def __getattr__(self, name: str):  # type: ignore[no-untyped-def]
        return getattr(self._sock, name)


def _ignore_windows_connection_reset() -> None:
    """Evita o traceback do ConnectionResetError (WinError 10054) no console do Windows.

    Quando o navegador ou a extensão fecham a conexão de forma abrupta, o laço Proactor do asyncio
    chama shutdown() num socket que o outro lado já derrubou e imprime um traceback inofensivo.
    O método original do asyncio continua fazendo todo o encerramento (fechar o socket e liberar o
    servidor, com a assinatura de Server._detach da versão do Python em uso); só o shutdown() passa
    por um invólucro que ignora o ConnectionResetError. Qualquer outro erro continua aparecendo.
    """
    if os.name != "nt":
        return
    from asyncio import proactor_events

    transport = proactor_events._ProactorBasePipeTransport
    original = transport._call_connection_lost
    if getattr(original, "_alterlife_patched", False):
        return

    def _call_connection_lost(self, exc):  # type: ignore[no-untyped-def]
        sock = self._sock
        if sock is not None and not isinstance(sock, _SocketToleranteAReset):
            self._sock = _SocketToleranteAReset(sock)
        return original(self, exc)

    _call_connection_lost._alterlife_patched = True  # type: ignore[attr-defined]
    transport._call_connection_lost = _call_connection_lost  # type: ignore[method-assign]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m alterlife", description="AlterLife Studio — servidor local"
    )
    parser.add_argument("--host", help="endereço de escuta (padrão 127.0.0.1, só este computador)")
    parser.add_argument("--port", type=int, help="porta (padrão 8742)")
    parser.add_argument("--data-dir", type=Path, help="pasta de dados (padrão data/alterlife)")
    parser.add_argument(
        "--abrir-navegador", action="store_true", help="abre o navegador quando estiver pronto"
    )
    parser.add_argument("--version", action="version", version=f"AlterLife Studio {__version__}")
    args = parser.parse_args(argv)

    settings = load_settings().with_overrides(
        host=args.host, port=args.port, data_dir=args.data_dir.resolve() if args.data_dir else None
    )
    url = _url(settings.host, settings.port)
    if not settings.is_loopback:
        print(
            f"ATENÇÃO: escutando em {settings.host}. Outros computadores da rede poderão acessar o estúdio.",
            file=sys.stderr,
        )
    if _port_busy(settings.host, settings.port):
        if _studio_answers(url):
            print(f"O AlterLife Studio já está rodando em {url}")
            if args.abrir_navegador:
                webbrowser.open(url)
            return 0
        print(
            f"A porta {settings.port} já está em uso por outro programa. "
            f"Feche-o ou escolha outra porta (ex.: --port {settings.port + 1}).",
            file=sys.stderr,
        )
        return 2

    import uvicorn

    from .api.app import create_app

    app = create_app(settings)
    migration = app.state.migration
    if migration.applied:
        print(f"Banco preparado: {', '.join(migration.applied)}", file=sys.stderr)
        if migration.backup_path:
            print(f"Backup anterior à migração: {migration.backup_path}", file=sys.stderr)
    print(f"AlterLife Studio {__version__} em {url}  (dados: {settings.data_dir})")
    print("Para encerrar: Ctrl+C nesta janela.")
    if args.abrir_navegador:
        threading.Thread(target=_open_when_ready, args=(url,), daemon=True).start()
    _ignore_windows_connection_reset()
    uvicorn.run(app, host=settings.host, port=settings.port, log_level="info", access_log=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
