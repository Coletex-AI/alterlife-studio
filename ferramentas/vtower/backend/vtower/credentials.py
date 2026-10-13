"""Cookies de sessao, em memoria e com prazo.

Nunca vao para o SQLite, para log ou para uma resposta da API. O `__repr__`
e sobrescrito de proposito: um traceback que imprimisse a credencial do
usuario seria um vazamento silencioso.
"""

from __future__ import annotations

import os
import tempfile
import threading
import time
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

TTL_PADRAO_S = 12 * 60 * 60


@dataclass(frozen=True)
class Cookie:
    name: str
    value: str = field(repr=False)
    domain: str = ""
    path: str = "/"
    secure: bool = False
    http_only: bool = False
    expires: int = 0

    def __repr__(self) -> str:
        return f"Cookie(name={self.name!r}, domain={self.domain!r})"


class CredentialStore:
    """Cookies por projeto, em memoria, com expiracao."""

    def __init__(self) -> None:
        self._dados: dict[int, tuple[tuple[Cookie, ...], float]] = {}
        self._lock = threading.Lock()

    def guardar(
        self, projeto_id: int, cookies: Iterable[Cookie], ttl_s: int = TTL_PADRAO_S
    ) -> None:
        with self._lock:
            self._dados[projeto_id] = (tuple(cookies), time.monotonic() + ttl_s)

    def obter(self, projeto_id: int) -> tuple[Cookie, ...] | None:
        with self._lock:
            entrada = self._dados.get(projeto_id)
            if entrada is None:
                return None
            cookies, validade = entrada
            if time.monotonic() >= validade:
                del self._dados[projeto_id]
                return None
            return cookies

    def esquecer(self, projeto_id: int) -> None:
        with self._lock:
            self._dados.pop(projeto_id, None)

    def limpar_expirados(self) -> int:
        agora = time.monotonic()
        with self._lock:
            vencidos = [k for k, (_, validade) in self._dados.items() if agora >= validade]
            for chave in vencidos:
                del self._dados[chave]
        return len(vencidos)

    def __repr__(self) -> str:
        with self._lock:
            return f"CredentialStore(projetos={sorted(self._dados)})"


def escrever_cookiefile(cookies: Iterable[Cookie], destino: Path) -> Path:
    """Formato Netscape, que e o que o yt-dlp le."""
    linhas = ["# Netscape HTTP Cookie File", "# Gerado pelo vTower. Efemero.", ""]
    for c in cookies:
        if c.name == "__authorization__":
            continue
        # O prefixo #HttpOnly_ nao e comentario: sem ele o yt-dlp descarta o
        # cookie, e sao justamente os httpOnly que carregam a sessao.
        dominio = f"#HttpOnly_{c.domain}" if c.http_only else c.domain
        linhas.append(
            "\t".join(
                [
                    dominio,
                    "TRUE" if c.domain.startswith(".") else "FALSE",
                    c.path or "/",
                    "TRUE" if c.secure else "FALSE",
                    str(int(c.expires or 0)),
                    c.name,
                    c.value,
                ]
            )
        )
    destino.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return destino


@contextmanager
def cookiefile_temporario(cookies: Iterable[Cookie]) -> Iterator[Path | None]:
    """Arquivo que existe so durante o download.

    O `finally` importa: sem ele, um download que explode deixaria a sessao
    do usuario em texto puro no disco.
    """
    cookies = tuple(cookies)
    if not cookies:
        yield None
        return

    fd, nome = tempfile.mkstemp(prefix="vtower-", suffix=".cookies")
    os.close(fd)
    caminho = Path(nome)
    try:
        yield escrever_cookiefile(cookies, caminho)
    finally:
        caminho.unlink(missing_ok=True)
