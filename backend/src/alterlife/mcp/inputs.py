"""Tipos das entradas que antes eram dicionários abertos no protocolo MCP."""
from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import MCPServer
from pydantic import BaseModel, ConfigDict, Field, create_model

from ..domain.editing import EditPlan


class Region(BaseModel):
    model_config = ConfigDict(extra="forbid")
    x: int = Field(ge=0)
    y: int = Field(ge=0)
    width: int = Field(ge=32)
    height: int = Field(ge=32)


class LibraryEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid")
    frame_id: str | None = None
    reference_asset_id: str | None = None
    caption: str = Field(min_length=1)
    region: Region | None = None


# O contrato changes tem as mesmas chaves/tipos do plano; omissão preserva, null limpa.
# Não herda os validadores do plano completo (duracao_s é obrigatória só ao criar).
EditPlanChanges = create_model(
    "EditPlanChanges",
    __config__=ConfigDict(extra="forbid"),
    **{name: (field.rebuild_annotation() | None, None) for name, field in EditPlan.model_fields.items()},
)


def close_tool_inputs(server: MCPServer) -> None:
    """SDK 2.x cria ArgModelBase aberto: fechar o validador E o schema publicado juntos.

    Único ponto de acesso ao gerenciador interno do SDK; o teste de protocolo cobre essa integração.
    """
    for tool in server._tool_manager.list_tools():
        model = tool.fn_metadata.arg_model
        model.model_config = ConfigDict(**{**model.model_config, "extra": "forbid"})
        model.model_rebuild(force=True)
        tool.parameters = model.model_json_schema(by_alias=True)


def tool_input_schemas(server: MCPServer) -> dict[str, Any]:
    return {tool.name: tool.parameters for tool in server._tool_manager.list_tools()}
