"""“Para aprovar”: o que está parado esperando uma decisão, num lugar só. Os itens de aprovar/recusar (ficha de
influencer e as fontes da Biblioteca que ela aponta) trazem a ação para decidir na própria linha, pelas rotas de
decisão que já existem; o resto é só leitura e abre a tela da decisão."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Source = Literal["influencer", "personagens_novos", "esteira", "publicacao", "agenda", "trocar_pessoa", "fila_flow", "laboratorio", "arquivo_teste"]
# pessoa = Coletex (decisão humana exigida pelo Estúdio); revisor = Claude ou Coletex (instância de revisor/agente pela
# REST, sem MCP); pessoa_ou_agente = só o envio do simulado grátis do “Trocar a pessoa”.
Decider = Literal["pessoa", "revisor", "pessoa_ou_agente"]
# Tela que já existe para a decisão; a interface monta o endereço (o servidor não conhece as rotas da tela).
OpenTarget = Literal["esteira", "publicacao", "influencer", "fila", "laboratorio", "biblioteca", "personagens"]

DECIDER_LABELS: dict[str, str] = {
    "pessoa": "Pessoa (Coletex)",
    "revisor": "Revisor (Claude ou Coletex)",
    "pessoa_ou_agente": "Pessoa ou agente (simulado, sem custo)",
}


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PendingAction(Strict):
    """Decisão na própria linha: a tela chama a rota que já existe com a revisão exata lida aqui."""

    kind: Literal["biblioteca", "ficha_influencer", "arquivo_teste"] = Field(
        description="Decisão de Biblioteca, ficha de influencer ou proposta reversível de arquivamento."
    )
    subject_type: Literal["library_entity", "library_variant", "library_reference"] | None = None
    subject_id: str = Field(description="Item da Biblioteca, ou o personagem (ficha de influencer).")
    revision: int = Field(description="Revisão exata a decidir (a da Biblioteca agora, ou a da ficha).")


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
    entity_id: str | None = Field(default=None, description="Personagem (abre direto a ficha do influencer).")
    thumbnail_asset_id: str | None = Field(default=None, description="Imagem para a miniatura, se houver.")
    action: PendingAction | None = Field(
        default=None, description="Aprovar/Recusar na linha; ausente = Abrir."
    )
    waits_for: list[str] = Field(
        default_factory=list, description="Itens (key) a aprovar antes deste (ex.: a imagem antes da ficha)."
    )
    blockers: list[str] = Field(
        default_factory=list,
        description="O que falta e só se resolve na tela do item (ex.: campos da ficha).",
    )


class DecidedToday(Strict):
    at: str = Field(description="Quando (ISO, UTC).")
    title: str = Field(description="O que foi decidido, com nome claro (ex.: Imagem de Jonny).")
    summary: str = Field(description="O registro do histórico, como foi gravado.")
    decision: Literal["approved", "rejected", "revoked"] | None = None
    actor: str
    project_id: str
    project_name: str | None = None


class PendingDecisions(Strict):
    today: date = Field(description="Hoje em Brasília (base de “hoje e amanhã” e das leituras).")
    total: int
    by_decider: dict[str, int]
    items: list[PendingItem]
    notes: list[str] = Field(default_factory=list)
    decided_today: list[DecidedToday] = Field(
        default_factory=list, description="Decisões de hoje (Brasília), da mais nova para a mais antiga."
    )
