"""O agente de cada pedido (F2-24): cabeçalho ``X-Alterlife-Agente`` (ex.: ``Claude``, ``GeminiOMP``).

Na instância de agente (8799), revisor e operador usam o MESMO nome de revisor; o tipo (``agent``) vem da instância.
O cabeçalho diz qual agente fez o pedido. Ele fica gravado no histórico de tudo o que o pedido grava e na decisão dos
resultados, e é o nome que a trava de reaprovação compara. Pedido sem o cabeçalho = agente não identificado.
"""

from __future__ import annotations

from contextvars import ContextVar

AGENT_HEADER = "X-Alterlife-Agente"
MAX_AGENT_CHARS = 60

_current: ContextVar[str | None] = ContextVar("alterlife_request_agent", default=None)


def clean_agent(raw: str | None) -> str | None:
    """Nome do agente como veio, sem controles nem espaços repetidos, até 60 caracteres. Vazio = None."""
    text = "".join(ch for ch in (raw or "") if ch.isprintable())
    text = " ".join(text.split())[:MAX_AGENT_CHARS].strip()
    return text or None


def current_agent() -> str | None:
    """Agente do pedido em andamento (None fora de um pedido ou sem o cabeçalho)."""
    return _current.get()


def same_agent(a: str | None, b: str | None) -> bool:
    """Mesmo agente, identificado nos dois lados (sem diferença de maiúsculas)."""
    return bool(a) and bool(b) and a.casefold() == b.casefold()  # type: ignore[union-attr]


class AgentHeaderMiddleware:
    """ASGI: lê o cabeçalho de cada pedido HTTP e o deixa disponível para quem grava (histórico, decisões)."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        name = AGENT_HEADER.lower().encode("latin-1")
        raw = next((v for k, v in scope.get("headers") or [] if k == name), None)
        token = _current.set(clean_agent(raw.decode("latin-1")) if raw is not None else None)
        try:
            await self.app(scope, receive, send)
        finally:
            _current.reset(token)
