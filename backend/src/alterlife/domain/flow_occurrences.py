"""Ocorrências do Flow por cena (L4, 04/10/2026): consulta SÓ DE LEITURA das tentativas das filas de quadro e de vídeo.

Duas informações diferentes, separadas:
- ``last``: a última tentativa de cada operação da cena (quadro A, quadro B, vídeo; a imagem antiga da cena à parte),
  com o estado como está. Uma tentativa mais nova do quadro B não substitui a última do vídeo.
- ``history``: as ocorrências que merecem registro (o Flow recusou ou falhou, incerto, Enter incerto, erro com possível
  gasto, não aceito, não localizada), consultáveis mesmo depois de uma tentativa bem-sucedida.

Nada aqui decide o próximo passo: falha antiga não vira bloqueio atual. ``failed`` continua “o Flow recusou ou falhou”
(sem classificar como recusa de conteúdo), e a tentativa em ``sending`` com ``stage = enter_incerto`` sai como incerta,
com ``may_have_spent`` preservado (não é “nada enviado”).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

FlowOperation = Literal["quadro_a", "quadro_b", "video", "imagem"]
OccurrenceKind = Literal["falhou", "incerto", "enter_incerto", "erro", "nao_aceito", "nao_localizada"]

OPERATION_LABELS: dict[str, str] = {
    "quadro_a": "Quadro A (inicial)",
    "quadro_b": "Quadro B (final)",
    "video": "Vídeo",
    "imagem": "Imagem da cena",
}
OCCURRENCE_LABELS: dict[str, str] = {
    "falhou": "o Flow recusou ou falhou",
    "incerto": "incerto (pode ter gastado)",
    "enter_incerto": "Enter incerto: o envio pode ter acontecido (sem confirmação)",
    "erro": "erro depois de um envio que pode ter gastado",
    "nao_aceito": "não aceito pelo Flow (nada enviado)",
    "nao_localizada": "imagem não localizada nesta busca (nada enviado)",
}


class FlowOccurrence(BaseModel):
    block_id: str = Field(
        description="Cena pelo item gravado no pacote (flow_export_items), nunca pelo título."
    )
    operation: FlowOperation
    operation_label: str
    run_id: str
    run_source: Literal["scene_image", "scene_video"]
    export_id: str
    export_code: str
    item_code: str
    prompt_revision: int | None
    attempt_id: str
    attempt_number: int
    state: str = Field(description="Estado gravado da tentativa, como está.")
    state_label: str
    stage: str | None
    may_have_spent: bool
    message: str | None
    occurrence: OccurrenceKind | None = Field(
        default=None,
        description="Vazio = não é ocorrência (concluída, em andamento, descartada antes de enviar).",
    )
    occurrence_label: str | None = None
    created_at: str
    updated_at: str


class FlowOccurrencesView(BaseModel):
    project_id: str
    last: list[FlowOccurrence] = Field(description="A última tentativa de cada operação de cada cena.")
    history: list[FlowOccurrence] = Field(
        description="Ocorrências registradas, das mais novas para as mais antigas."
    )
