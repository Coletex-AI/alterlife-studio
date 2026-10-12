"""Imagens pelo Gemini web (X01) pelo MCP: qualquer agente pede; a extensão executa na conta de Coletex, uma por vez,
e o resultado volta como candidato em Personagens novos. O agente não aprova nem fala com o Gemini."""

from typing import Annotated, Any

from pydantic import Field, ValidationError

from ..domain.errors import DomainError
from ..library import gemini_web
from .server import PROPOSE, READ_ONLY, ToolError, _actor, _fail


def register_gemini_image_tools(server, settings, db):
    root = settings.data_dir / "gemini-web"

    @server.tool(title="Pedir imagem ao Gemini", annotations=PROPOSE,
                 description="Cria uma ficha no Gemini web: descrição e referência externa de estilo opcional; "
                             "frente primeiro (9:16); depois, na mesma conversa, uma folha 16:9 com frente, 3/4, perfil e costas que o "
                             "Estúdio recorta, o close e as expressões. Vistas avulsas ('tres-quartos', 'perfil', "
                             "'costas') só se a folha falhar. Todo texto passa pelo pré-voo antes de ir para a fila. "
                             "A extensão Gemini executa uma imagem por vez com pausa de ritmo humano; "
                             "o lote completo entra em Personagens novos para a pessoa aprovar. "
                             "Modelo: '3.8 Flash' (padrão), '3.1 Pro' ou '3.5 Flash Lite'; nível: min, medio ou max "
                             "(padrão). Não gasta crédito. Acompanhe com get_gemini_image_result.")  # fmt: skip
    def request_gemini_image(
        name: Annotated[str, Field(min_length=1, max_length=120)],
        style: Annotated[str, Field(min_length=1, max_length=200)],
        description: Annotated[str, Field(min_length=1, max_length=2000)],
        agent: Annotated[str, Field(min_length=1, max_length=80)],
        reference_base64: str | None = None,
        kind: str = "character",
        views: list[str] | None = None,
        model: str = gemini_web.DEFAULT_MODEL,
        level: str = gemini_web.DEFAULT_LEVEL,
        reference_note: str = "",
        project_id: str | None = None,
    ) -> dict[str, Any]:
        try:
            data = gemini_web.SheetCreate(
                name=name, kind=kind, style=style, description=description, reference_base64=reference_base64,
                reference_note=reference_note, project_id=project_id, views=views, model=model, level=level,
            )  # fmt: skip
            return gemini_web.create_sheet(db, root, data, _actor(agent))
        except ValidationError as exc:
            raise ToolError(f"Pedido inválido: {exc.errors()[0]['msg']}") from exc
        except DomainError as exc:
            raise _fail(exc) from exc

    @server.tool(title="Ver resultado do Gemini", annotations=READ_ONLY,
                 description="Situação de um pedido feito com request_gemini_image: cada vista com estado, "
                             "tentativas, conta, tempo, modelo/nível/proporção pedidos e lidos na tela, dimensões, "
                             "SHA-256 e image_url (GET no estúdio) quando chegou; candidate_id quando o lote entrou "
                             "em Personagens novos.")  # fmt: skip
    def get_gemini_image_result(sheet_id: str) -> dict[str, Any]:
        try:
            return gemini_web.get_sheet(db, sheet_id)
        except DomainError as exc:
            raise _fail(exc) from exc
