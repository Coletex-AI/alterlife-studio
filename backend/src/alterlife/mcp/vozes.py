"""Biblioteca de vozes pelo MCP: o agente lista vozes e propõe a voz de um personagem; a pessoa aprova no Estúdio.
Não há ferramenta para gerar áudio, ligar voz, importar ou mudar o teto do ElevenLabs."""

from typing import Annotated, Any

from pydantic import Field

from ..domain.errors import DomainError
from ..voices import service as voices
from .server import DATA_NOTE, PROPOSE, READ_ONLY, _actor, _dump, _fail


def register_voice_tools(server, db):
    @server.tool(title="Listar vozes", annotations=READ_ONLY,
                 description="Biblioteca de vozes (todos os projetos): nome, gênero, idade aparente, tom, idioma, "
                             "etiquetas, motor, origem e licença. Com project_id, também a voz atual e a proposta "
                             "pendente de cada personagem do projeto.")  # fmt: skip
    def list_voices(project_id: str | None = None) -> dict[str, Any]:
        try:
            result: dict[str, Any] = {"voices": [_dump(v) for v in voices.list_voices(db)]}
            if project_id:
                result["characters"] = voices.project_character_voices(db, project_id)
        except DomainError as exc:
            raise _fail(exc) from exc
        return {**result, "note": DATA_NOTE}

    @server.tool(title="Propor voz de personagem", annotations=PROPOSE,
                 description="Propõe uma voz da biblioteca para um personagem, com o motivo. Fica pendente até a "
                             "pessoa aceitar ou recusar na Biblioteca; nada é ligado nem gerado aqui.")  # fmt: skip
    def propose_character_voice(entity_id: str, voice_id: str,
                                reason: Annotated[str, Field(min_length=1, max_length=600)],
                                agent: Annotated[str, Field(min_length=1, max_length=80)]) -> dict[str, Any]:
        try:
            return voices.propose_character_voice(db, entity_id, voice_id, reason, _actor(agent))
        except DomainError as exc:
            raise _fail(exc) from exc
