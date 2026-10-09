"""F2-34 — “continuar deste vídeo”: a cena B continua do último quadro nítido do vídeo da cena A.

O quadro vira o quadro inicial APROVADO de B (pacote de quadro da cena + resultado aprovado, o caminho de sempre); a
proveniência e a emenda na montagem ficam em ``scene_continuations`` (migração 0041)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

JoinMode = Literal["cut", "dissolve"]
DISSOLVE_FRAMES = (2, 3, 4)
# Salto na emenda (diferença média de pixels, 0–1): até SMOOTH é suave; acima de WARN, aviso.
JUMP_SMOOTH = 0.04
JUMP_WARN = 0.10
CONTINUATION_TITLE_SUFFIX = " — continuação"


def join_label(mode: str, frames: int | None) -> str:
    return "corte seco" if mode == "cut" else f"fusão de {frames} quadros"


class ContinuationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(
        ge=1, description="Revisão do resultado de vídeo de origem (como na decisão)."
    )
    target_block_id: str | None = Field(
        default=None,
        description="Cena que continua (indicada). Vazio = o estúdio cria a cena seguinte no roteiro autoral, logo "
        "depois da cena de origem, com o mesmo elenco, cenário e aparências e a Ação vazia.",
    )
    replace: bool = Field(
        default=False,
        description="A cena indicada já tem quadro inicial aprovado: trocar por este (o anterior vira substituído).",
    )
    note: str | None = Field(default=None, max_length=500)


class FrameCandidateView(BaseModel):
    time_us: int
    sharpness: float
    frames_from_end: int = Field(description="0 = o último quadro do vídeo.")


class FrameSelectionView(BaseModel):
    window_us: int
    method: str
    candidates: list[FrameCandidateView]
    chosen_time_us: int
    chosen_sharpness: float
    chosen_frames_from_end: int
    last_time_us: int


class JoinView(BaseModel):
    mode: JoinMode
    frames: int | None
    label: str
    actor: str | None = None
    at: str | None = None


class ContinuationView(BaseModel):
    id: str
    project_id: str
    block_id: str
    block_position: int | None
    block_title: str
    source_block_id: str
    source_position: int | None
    source_title: str
    source_result_id: str
    source_sha256: str
    source_current: bool = Field(
        description="O vídeo aprovado de A ainda é o de origem (se outro foi aprovado, a emenda não é mais exata)."
    )
    frame_result_id: str
    frame_sha256: str
    frame_time_us: int
    frame_url: str
    selection: FrameSelectionView
    created_scene: bool
    active: bool = Field(description="O quadro ainda é o quadro inicial aprovado de B.")
    inactive_reason: str | None = None
    join: JoinView
    actor: str
    actor_kind: str
    created_at: str


class ChainLink(BaseModel):
    block_id: str
    position: int
    code: str = Field(description="C01, C02… (posição da cena).")
    title: str


class ContinuationChain(BaseModel):
    """Cenas emendadas em sequência, cada uma continuando da anterior."""

    links: list[ChainLink]
    label: str = Field(description="“continua de C01 → C02 → C03”.")


class JunctionMeasure(BaseModel):
    jump: float | None = Field(
        description="Diferença média de pixels (0–1) entre o último quadro usado de A e o primeiro de B."
    )
    level: Literal["suave", "visivel", "grande", "nao_medido"]
    a_time_us: int | None = Field(default=None, description="Instante do último quadro usado de A.")
    b_time_us: int | None = Field(default=None, description="Instante do primeiro quadro usado de B.")
    reason: str | None = Field(default=None, description="Por que não mediu.")


class ContinuationJunction(BaseModel):
    continuation_id: str
    before_block_id: str
    after_block_id: str
    before_position: int
    after_position: int
    adjacent: bool = Field(description="B vem logo depois de A na montagem (senão a emenda não acontece).")
    exact: bool = Field(description="O vídeo de A na montagem é o de onde o quadro foi tirado.")
    join: JoinView
    measure: JunctionMeasure
    warning: str | None = Field(
        default=None, description="Aviso: salto grande, vídeo trocado ou cenas separadas."
    )
    cut_hint: str | None = Field(
        default=None,
        description="O quadro saiu antes do fim de A: cortar a saída de A nesse instante emenda exatamente.",
    )


class ContinuationsView(BaseModel):
    project_id: str
    continuations: list[ContinuationView]
    chains: list[ContinuationChain]
    junctions: list[ContinuationJunction]


class ContinuationCreated(BaseModel):
    continuation: ContinuationView
    chain: ContinuationChain | None
    message: str
    warnings: list[str] = Field(default_factory=list)


class SceneContinuation(BaseModel):
    """Tela da cena: de onde ela continua, quem continua dela e a corrente."""

    continues_from: ContinuationView | None
    continued_by: list[ContinuationView]
    chain: ContinuationChain | None


class JoinChoice(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: JoinMode
    frames: int | None = Field(default=None, description="Fusão: 2 a 4 quadros (30 fps). Corte seco: vazio.")
    expected_timeline_sha256: str = Field(min_length=64, max_length=64)

    @model_validator(mode="after")
    def _frames(self) -> JoinChoice:
        if self.mode == "dissolve" and self.frames not in DISSOLVE_FRAMES:
            raise ValueError("a fusão vai de 2 a 4 quadros")
        if self.mode == "cut" and self.frames is not None:
            raise ValueError("corte seco não tem quadros de fusão")
        return self


class ClipJoin(BaseModel):
    """Como este clipe entra depois do anterior, quando continua dele (F2-34)."""

    continuation_id: str
    from_block_id: str
    mode: JoinMode
    frames: int | None
    label: str
    exact: bool
