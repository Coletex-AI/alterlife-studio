"""Edição profissional (F2-27): o PLANO de edição do método ``dramatika-edicao-profissional`` e o MP4 editado.

Os campos do plano são os mesmos do ``producao/edicao/editor_pro.py`` (gancho, falas com ``alto``, ``destaques``,
``nomes``, ``cortes``, ``batidas``, ``musica`` com silêncios e subida, ``cor``, ``barra_progresso``, ``loudness``,
``tempo: master`` e ``corte_inicio_s``). Duas diferenças, de propósito: a fonte é a saída MP4 final do projeto
(``fonte_id``) e a trilha é um arquivo local do projeto (``musica.trilha_id``) — o Estúdio nunca abre um caminho
vindo de fora. Um PLANO do ``editor_pro.py`` pode ser colado como está: ``fonte``, ``nome`` e ``musica.arquivo`` são
ignorados.

Limites da skill (seção 2) valem na gravação: zoom ≤ 0,16 de força; tremor ≤ 14 e ≤ 0,6 s.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

BeatKind = Literal["zoom", "zoom_lento", "tremor", "flash"]
CutKind = Literal["flash", "corte"]
SfxName = Literal["whoosh", "impacto", "pop", "brilho", "boing", "riser"]
Side = Literal["esquerda", "direita"]
RenderStatus = Literal["gerado", "pronto_para_postar"]

SFX_NAMES: tuple[str, ...] = ("whoosh", "impacto", "pop", "brilho", "boing", "riser")
MAX_ZOOM = 0.16
MAX_SHAKE = 14.0
MAX_SHAKE_S = 0.6
LUFS_RANGE = (-15.0, -13.0)  # item 5 da revisão (skill, seção 6)
MAX_PEAK_DBTP = -1.0
IGNORED_FIELDS = ("fonte", "nome")  # do editor_pro.py: o Estúdio usa a saída do projeto e nomeia o arquivo

REVIEW_ITEMS: tuple[tuple[int, str, str], ...] = (
    (1, "0–2 s", "O gancho está legível, não cobre o rosto do absurdo, e algo já se move no quadro 0."),
    (2, "Legenda × prova", "Nenhuma legenda cobre a prova, os olhos ou a boca de quem fala. Se cobrir, use “subir "
     "legenda” e gere de novo."),
    (3, "Zoom", "O zoom não corta coroa, folha, cabeça nem a prova. Se cortar, reduza a força."),
    (4, "Clarões", "Caem exatamente na troca de cenário (±0,1 s) e na revelação."),
    (5, "Áudio", "Medidas com −15 a −13 LUFS e pico ≤ −1 dBTP; a voz é sempre mais alta que a música; os efeitos "
     "não cobrem falas."),
    (6, "Final", "A chamada aparece por inteiro e o vídeo não termina no meio de uma palavra."),
    (7, "Duração", "O vídeo editado não perde fala, e a duração ≤ master − corte inicial."),
)  # fmt: skip


def _line(value: str) -> str:
    """Texto de uma linha para o ASS: sem quebra real (vira espaço) e sem chaves (abririam um comando do ASS)."""
    return " ".join(value.replace("{", "").replace("}", "").split())


def _block(value: str) -> str:
    """Texto que pode ter duas linhas (gancho, chamada, papel): a quebra real vira ``\\N``, como no PLANO."""
    parts = [_line(p) for p in value.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    return "\\N".join(p for p in parts if p)


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Speech(_Strict):
    inicio: float = Field(ge=0, le=3600, allow_inf_nan=False)
    fim: float = Field(gt=0, le=3600, allow_inf_nan=False)
    texto: str = Field(min_length=1, max_length=600)
    alto: bool = Field(default=False, description="Sobe a legenda para o terço superior (não cobre a prova).")

    @field_validator("texto")
    @classmethod
    def _clean(cls, value: str) -> str:
        value = _line(value)
        if not value:
            raise ValueError("fala vazia")
        return value

    @model_validator(mode="after")
    def _order(self) -> Speech:
        if self.fim <= self.inicio:
            raise ValueError("o fim da fala vem depois do início")
        return self


class Hook(_Strict):
    texto: str = Field(min_length=1, max_length=200)
    fim: float = Field(default=2.0, gt=0, le=4, allow_inf_nan=False)

    @field_validator("texto")
    @classmethod
    def _clean(cls, value: str) -> str:
        value = _block(value)
        if not value:
            raise ValueError("gancho vazio")
        return value


class CallToAction(_Strict):
    texto: str = Field(min_length=1, max_length=200)
    inicio: float = Field(ge=0, le=3600, allow_inf_nan=False)

    @field_validator("texto")
    @classmethod
    def _clean(cls, value: str) -> str:
        value = _block(value)
        if not value:
            raise ValueError("chamada vazia")
        return value


class NameTag(_Strict):
    t: float = Field(ge=0, le=3600, allow_inf_nan=False)
    nome: str = Field(min_length=1, max_length=60)
    papel: str | None = Field(default=None, max_length=80)
    lado: Side | None = Field(default=None, description="Lado de quem é (padrão: esquerda).")
    dur: float = Field(default=2.6, gt=0, le=10, allow_inf_nan=False)

    @field_validator("nome")
    @classmethod
    def _name(cls, value: str) -> str:
        value = _line(value)
        if not value:
            raise ValueError("nome vazio")
        return value

    @field_validator("papel")
    @classmethod
    def _role(cls, value: str | None) -> str | None:
        return (_line(value) or None) if value is not None else None


class Cut(_Strict):
    t: float = Field(ge=0, le=3600, allow_inf_nan=False)
    tipo: CutKind = "flash"
    sfx_db: float = Field(default=-8, ge=-40, le=0, allow_inf_nan=False)


class Beat(_Strict):
    t: float = Field(ge=0, le=3600, allow_inf_nan=False)
    tipo: BeatKind
    dur: float | None = Field(default=None, gt=0, le=10, allow_inf_nan=False)
    forca: float | None = Field(default=None, gt=0, le=MAX_SHAKE, allow_inf_nan=False)
    sfx: SfxName | None = None
    sfx_db: float | None = Field(default=None, ge=-40, le=0, allow_inf_nan=False)

    @model_validator(mode="after")
    def _limits(self) -> Beat:
        if self.tipo in ("zoom", "zoom_lento") and self.forca is not None and self.forca > MAX_ZOOM:
            raise ValueError(
                f"zoom com força {self.forca:g}: o limite é {MAX_ZOOM:g} (mais que isso corta cabeças)"
            )
        if self.tipo == "zoom_lento" and self.dur is None:
            raise ValueError("zoom_lento precisa da duração (dur)")
        if self.tipo == "tremor" and self.dur is not None and self.dur > MAX_SHAKE_S:
            raise ValueError(f"tremor de {self.dur:g} s: o limite é {MAX_SHAKE_S:g} s")
        return self


class Music(_Strict):
    trilha_id: str | None = Field(
        default=None, max_length=80, description="Trilha do projeto; vazio = sem música."
    )
    ganho_db: float = Field(default=-4, ge=-20, le=0, allow_inf_nan=False)
    silencios: list[tuple[float, float]] = Field(default_factory=list, max_length=20)
    riser_ate: list[float] = Field(default_factory=list, max_length=20)

    @model_validator(mode="before")
    @classmethod
    def _ignore_path(cls, data: Any) -> Any:
        if isinstance(data, dict) and "arquivo" in data:
            data = {k: v for k, v in data.items() if k != "arquivo"}
        return data

    @field_validator("silencios")
    @classmethod
    def _gaps(cls, value: list[tuple[float, float]]) -> list[tuple[float, float]]:
        for start, length in value:
            if start < 0 or not 0 < length <= 5:
                raise ValueError("silêncio: [início ≥ 0, duração entre 0 e 5 s]")
        return value

    @field_validator("riser_ate")
    @classmethod
    def _risers(cls, value: list[float]) -> list[float]:
        if any(t < 0 for t in value):
            raise ValueError("subida (riser) com tempo negativo")
        return value


class Color(_Strict):
    contraste: float = Field(default=1.06, ge=0.5, le=2, allow_inf_nan=False)
    saturacao: float = Field(default=1.12, ge=0, le=3, allow_inf_nan=False)
    vinheta: bool = True


class Loudness(_Strict):
    alvo: float = Field(default=-14, ge=-24, le=-8, allow_inf_nan=False)
    pico: float = Field(default=-1.5, ge=-6, le=-0.5, allow_inf_nan=False)


class EditPlan(_Strict):
    """O PLANO de edição. Tempos em segundos; com ``tempo: master`` eles vêm no tempo do MP4 final e o editor desloca
    tudo pelo ``corte_inicio_s`` (como o ``editor_pro.py``)."""

    fonte_id: str | None = Field(default=None, max_length=80, description="Saída MP4 final do projeto usada.")
    tempo: Literal["edicao", "master"] = "edicao"
    corte_inicio_s: float = Field(default=0, ge=0, le=30, allow_inf_nan=False)
    duracao_s: float = Field(gt=0, le=600, allow_inf_nan=False)
    falas: list[Speech] = Field(default_factory=list, max_length=400)
    destaques: list[str] = Field(default_factory=list, max_length=30)
    gancho: Hook | None = None
    cta_final: CallToAction | None = None
    nomes: list[NameTag] = Field(default_factory=list, max_length=20)
    cortes: list[Cut] = Field(default_factory=list, max_length=100)
    batidas: list[Beat] = Field(default_factory=list, max_length=200)
    musica: Music = Field(default_factory=Music)
    cor: Color = Field(default_factory=Color)
    barra_progresso: bool = True
    loudness: Loudness = Field(default_factory=Loudness)

    @model_validator(mode="before")
    @classmethod
    def _ignore_external(cls, data: Any) -> Any:
        if isinstance(data, dict):
            data = {k: v for k, v in data.items() if k not in IGNORED_FIELDS}
        return data

    @field_validator("destaques")
    @classmethod
    def _keywords(cls, value: list[str]) -> list[str]:
        out = []
        for word in value:
            word = _line(word)
            if word and len(word) <= 40 and word not in out:
                out.append(word)
        return out


# ---------------------------------------------------------------- pedidos


class EditPlanSave(_Strict):
    expected_revision: int = Field(ge=0, description="Revisão mais nova do plano (0 = ainda não existe).")
    plan: EditPlan
    note: str | None = Field(default=None, max_length=1000)


class EditRenderRequest(_Strict):
    expected_revision: int = Field(
        ge=1, description="A revisão do plano que você viu: ela é a que vai ser gerada."
    )


class ReviewItemIn(_Strict):
    key: int = Field(ge=1, le=7)
    ok: bool | None = Field(default=None, description="true = ✔, false = ✘, null = ainda não conferido.")
    note: str | None = Field(default=None, max_length=500)


class EditReviewIn(_Strict):
    items: list[ReviewItemIn] = Field(max_length=7)
    ready: bool = Field(default=False, description="Marcar como pronto para postar (exige os 7 itens ✔).")
    note: str | None = Field(default=None, max_length=1000)


# ---------------------------------------------------------------- vistas


class EditTrackView(BaseModel):
    id: str
    name: str
    original_name: str | None
    sha256: str
    size_bytes: int
    duration_us: int
    series_original: bool
    origin_note: str
    actor: str
    created_at: str


class EditPlanRevision(BaseModel):
    revision: int
    plan: EditPlan
    actor: str
    actor_kind: Literal["human", "agent"]
    note: str | None
    created_at: str


class EditSourceOption(BaseModel):
    output_id: str
    kind: Literal["final_mp4", "segment_final_mp4"]
    label: str
    file_name: str | None
    duration_us: int | None
    current: bool
    created_at: str


class ReviewItemView(BaseModel):
    key: int
    title: str
    description: str
    ok: bool | None = None
    note: str | None = None
    auto: bool | None = Field(
        default=None, description="Conferência automática (áudio e duração); None = só olho."
    )
    auto_note: str | None = None


class EditRenderView(BaseModel):
    id: str
    job_id: str
    plan_revision: int
    plan: dict[str, Any] = Field(description="O plano como foi gerado, já no tempo da edição.")
    source_output_id: str
    track_id: str | None
    track_name: str | None
    file_name: str
    sha256: str
    size_bytes: int
    duration_us: int
    measures: dict[str, Any] = Field(description="I_LUFS, LRA e pico_dBTP do MP4 editado (ebur128).")
    on_target: bool = Field(description="Volume entre −15 e −13 LUFS e pico ≤ −1 dBTP.")
    file_ok: bool = Field(
        description="O arquivo está no disco com o tamanho registrado (o hash é conferido ao marcar pronto)."
    )
    review: list[ReviewItemView]
    review_note: str | None
    status: RenderStatus
    status_label: str
    ready_blockers: list[str] = Field(description="O que impede marcar como pronto para postar.")
    reviewed_by: str | None
    reviewed_kind: Literal["human", "agent"] | None
    reviewed_at: str | None
    actor: str
    created_at: str


class EditDraft(BaseModel):
    plan: EditPlan
    notes: list[str] = Field(
        description="De onde veio cada parte do rascunho e o que falta o revisor decidir."
    )


class EditingView(BaseModel):
    project_id: str
    plan: EditPlanRevision | None = Field(description="A revisão mais nova do plano.")
    revisions: list[EditPlanRevision] = Field(description="Da mais nova para a mais antiga (até 20).")
    sources: list[EditSourceOption] = Field(description="MP4 finais do projeto (o mais novo primeiro).")
    tracks: list[EditTrackView]
    renders: list[EditRenderView] = Field(description="MP4 editados (o mais novo primeiro).")
    problems: list[str] = Field(description="O que impede gerar o plano mais novo agora.")
    review_items: list[ReviewItemView] = Field(description="Os 7 itens da revisão (skill, seção 6).")
    sfx: list[str] = Field(default_factory=lambda: list(SFX_NAMES))
    limits: dict[str, float] = Field(
        default_factory=lambda: {"zoom_max": MAX_ZOOM, "tremor_max": MAX_SHAKE, "tremor_max_s": MAX_SHAKE_S}
    )
