"""Para aprovar: pendências agrupáveis da Biblioteca, fichas e demais decisões. A ação traz a revisão exata
para a rota individual existente; a caixa continua somente leitura. Candidatos são conferidos pela sua rota própria."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Source = Literal["biblioteca", "influencer", "personagens_novos", "esteira", "publicacao", "agenda", "trocar_pessoa", "fila_flow", "laboratorio", "arquivo_teste", "roteiro", "cena", "prompt", "ficha_dramatica", "voz"]
# pessoa = Coletex (decisão humana exigida pelo Estúdio); revisor = Claude ou Coletex (instância de revisor/agente pela
# REST, sem MCP); pessoa_ou_agente = só o envio do simulado grátis do “Trocar a pessoa”.
Decider = Literal["pessoa", "revisor", "pessoa_ou_agente"]
# Tela que já existe para a decisão; a interface monta o endereço (o servidor não conhece as rotas da tela).
OpenTarget = Literal["esteira", "publicacao", "influencer", "fila", "laboratorio", "biblioteca", "personagens", "roteiro",
                     "prompts", "item_biblioteca", "vozes", "estudio"]  # fmt: skip

DECIDER_LABELS: dict[str, str] = {
    "pessoa": "Pessoa (Coletex)",
    "revisor": "Revisor (Claude ou Coletex)",
    "pessoa_ou_agente": "Pessoa ou agente (simulado, sem custo)",
}


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PendingAction(Strict):
    """Decisão na própria linha: a tela chama a rota que já existe com a revisão exata lida aqui."""

    kind: Literal[
        "biblioteca", "ficha_influencer", "arquivo_teste", "roteiro_autoral", "sinopse", "prompt", "ficha_dramatica",
        "voz_personagem", "cena",
    ] = Field(
        description="Decisão de Biblioteca, ficha de influencer, arquivamento, roteiro autoral, sinopse, prompt de cena, "
        "ficha dramática ou proposta de voz (12/10: decidir só em Para aprovar)."
    )  # fmt: skip
    subject_type: (
        Literal["library_entity", "library_variant", "library_reference", "prompt", "storyboard_block"] | None
    ) = None
    subject_id: str = Field(
        description="Item da Biblioteca, personagem (fichas), projeto (roteiro/sinopse), prompt ou proposta de voz."
    )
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
    block_id: str | None = Field(default=None, description="Cena do prompt (abre os Prompts nela).")
    entity_name: str | None = Field(default=None, description="Nome do item para agrupar sem interpretar títulos.")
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
