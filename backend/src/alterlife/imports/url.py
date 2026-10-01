"""Link público para baixar pelo vTower: só http(s), com servidor público, sem usuário/senha no endereço."""

from __future__ import annotations

import ipaddress
from urllib.parse import urlsplit, urlunsplit

from ..domain.errors import InvalidOperation

_LOCAL_SUFFIXES = (".localhost", ".local", ".internal", ".lan", ".home", ".intranet")


def _reject(message: str) -> InvalidOperation:
    return InvalidOperation(message, code="invalid_url")


def validate_public_url(text: str) -> str:
    """Devolve o link normalizado (sem fragmento) ou recusa com mensagem clara."""
    url = (text or "").strip()
    if not url or len(url) > 2000 or any(ch.isspace() for ch in url):
        raise _reject("Cole um link completo, começando com https://.")
    parts = urlsplit(url)
    if parts.scheme.lower() not in ("http", "https"):
        raise _reject(
            "Só links http:// ou https:// podem ser baixados. Para um arquivo do computador, use “Arquivo”."
        )
    if parts.username or parts.password:
        raise _reject("O link não pode conter usuário ou senha. O estúdio não usa credenciais para baixar.")
    host = (parts.hostname or "").strip(".").lower()
    if not host:
        raise _reject("O link não tem endereço de site.")
    if host == "localhost" or host.endswith(_LOCAL_SUFFIXES) or "." not in host and ":" not in host:
        raise _reject(
            "Use um link público da internet; endereços deste computador ou da rede local não são baixados."
        )
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address is not None and not address.is_global:
        raise _reject(
            "Use um link público da internet; endereços deste computador ou da rede local não são baixados."
        )
    return urlunsplit((parts.scheme.lower(), parts.netloc, parts.path or "/", parts.query, ""))
