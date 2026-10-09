"""“Para aprovar”: o que está parado esperando uma decisão, num lugar só. Somente leitura."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Source = Literal["esteira", "publicacao", "agenda", "trocar_pessoa", "fila_flow", "laboratorio"]
# pessoa = Coletex (decisão humana exigida pelo Estúdio); revisor = Claude ou Coletex (instância de revisor/agente pela
# REST, sem MCP); pessoa_ou_agente = só o envio do simulado grátis do “Trocar a pessoa”.
Decider = Literal["pessoa", "revisor", "pessoa_ou_agente"]
# Tela que já existe para a decisão; a interface monta o endereço (o servidor não conhece as rotas da tela).
OpenTarget = Literal["esteira", "publicacao", "influencer", "fila", "laboratorio"]

DECIDER_LABELS: dict[str, str] = {
    "pessoa": "Pessoa (Coletex)",
    "revisor": "Revisor (Claude ou Coletex)",
    "pessoa_ou_agente": "Pessoa ou agente (simulado, sem custo)",
}


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PendingItem(Strict):
    key: str = Field(description="Identificador estável do item (fonte e objeto).")
    source: Source
    title: str = Field(description="O que é.")
    detail: str | None = None
    project_id: str | None = None
    project_name: str | None = None
    episode: str | None = Field(
        default=None, description="Série e episódio da ficha de publicação, se houver."
    )
    since: str | None = Field(default=None, description="Desde quando (ISO, UTC).")
    requested_by: str | None = Field(default=None, description="Quem pediu ou deixou a decisão pendente.")
    decider: Decider
    decider_label: str
    open: OpenTarget
    open_label: str
    count: int | None = Field(default=None, description="Laboratório: total de fichas no item.")


class PendingDecisions(Strict):
    today: date = Field(description="Hoje em Brasília (base de “hoje e amanhã” e das leituras).")
    total: int
    by_decider: dict[str, int]
    items: list[PendingItem]
    notes: list[str] = Field(default_factory=list)
