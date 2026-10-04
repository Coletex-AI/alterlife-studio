"""Mídia do Flow já existente num projeto do Flow (gerada lá ou enviada pela fila), ligada ao conteúdo no estúdio."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class FlowMediaView(BaseModel):
    id: str
    project_id: str
    flow_project: str
    file_id: str = Field(description="Id da mídia no Flow (/image/<id>), lido no anexo ou no resultado.")
    sha256: str = Field(description="Versão da imagem no estúdio (conteúdo exato).")
    origin: Literal["gerada", "enviada"]
    copy_of: str | None = Field(
        default=None, description="Nas cópias: a mídia que já existia com o mesmo conteúdo."
    )
    edit_id: str | None = None
    flow_title: str | None = Field(
        default=None, description="Último título visto no Flow (enviadas: o nome do arquivo)."
    )
    attempt_id: str | None = None
    result_id: str | None = None
    preferred: bool = Field(
        description="A preferida do grupo (mesmo projeto do Flow e conteúdo); a busca começa por ela."
    )
    preference_reason: str | None = None
    preference_actor: str | None = Field(
        default=None, description="Quem escolheu a preferida (vazio = regra)."
    )
    last_found_at: str | None = None
    last_search: dict | None = Field(
        default=None, description="Última busca do grupo (motivo, termos, candidatas)."
    )
    source: Literal["resultado", "anexo", "carga_inicial", "copia_autorizada"]
    created_at: str


class FlowMediaPreferred(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note: str | None = Field(default=None, max_length=300)
