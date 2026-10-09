"""Publicação manual: rascunho editável; decisões de postagem exclusivamente humanas."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PublicationDraft(Strict):
    series: str = Field(min_length=1, max_length=200)
    episode: int = Field(ge=1, le=9999)
    hook: str = Field(default="", max_length=500)
    caption: str = Field(default="", max_length=4000)
    tags: list[str] = Field(min_length=5, max_length=5)
    suggested_time: str = Field(default="11:00", pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    cover: str = Field(default="", max_length=2000)
    cover_seconds: float = Field(default=0, ge=0, allow_inf_nan=False)

    @field_validator("series")
    @classmethod
    def series_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Escreva a série.")
        return value

    @field_validator("tags")
    @classmethod
    def five_tags(cls, value: list[str]) -> list[str]:
        tags = ["#" + t.strip().lstrip("#") for t in value]
        if any(not re.fullmatch(r"#[\w]+", t) for t in tags) or len({t.casefold() for t in tags}) != 5:
            raise ValueError("Use exatamente 5 tags distintas, sem espaços.")
        return tags


class DraftSave(Strict):
    expected_revision: int = Field(ge=0)
    draft: PublicationDraft


class ReadyRequest(Strict):
    expected_revision: int = Field(ge=1)


class PostedRequest(ReadyRequest):
    url: str = Field(min_length=1, max_length=2000)
    posted_at: datetime

    @field_validator("url")
    @classmethod
    def tiktok_url(cls, value: str) -> str:
        value = value.strip()
        parsed = urlsplit(value)
        if (
            parsed.scheme != "https"
            or parsed.hostname not in {"tiktok.com", "www.tiktok.com", "vm.tiktok.com", "vt.tiktok.com"}
            or parsed.username
            or parsed.password
            or parsed.port not in (None, 443)
            or parsed.path in ("", "/")
        ):
            raise ValueError("Informe a URL HTTPS do post no TikTok.")
        return value

    @field_validator("posted_at")
    @classmethod
    def aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Informe data e hora com fuso horário.")
        if value > datetime.now(UTC):
            raise ValueError("A postagem não pode estar no futuro.")
        return value


class ReadingCreate(Strict):
    reading_date: date
    views: int = Field(ge=0)
    likes: int | None = Field(default=None, ge=0)
    comments: int | None = Field(default=None, ge=0)
    shares: int | None = Field(default=None, ge=0)
    completion_pct: float | None = Field(default=None, ge=0, le=100, allow_inf_nan=False)
    average_seconds: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    exit_2s_pct: float | None = Field(default=None, ge=0, le=100, allow_inf_nan=False)
    followers: int | None = Field(default=None, ge=0)


class ReadingView(ReadingCreate):
    id: int
    actor: str
    created_at: str


class PublicationFile(Strict):
    path: str
    kind: Literal["edicao_pro", "final"]
    sha256: str | None = None
    available: bool = True
    duration_seconds: float | None = None


class PublicationView(Strict):
    project_id: str
    project_name: str
    revision: int
    draft: PublicationDraft
    status: Literal["rascunho", "pronto_para_postar", "postado"]
    file: PublicationFile | None
    ready_by: str | None
    ready_at: str | None
    posted_url: str | None
    posted_at: str | None
    actor: str
    actor_kind: Literal["human", "agent"]
    updated_at: str
    readings: list[ReadingView]
    warnings: list[str]
    slot: SlotView | None = None


class PublicationSuggestion(Strict):
    draft: PublicationDraft
    file: PublicationFile | None
    notes: list[str]


class GoalView(Strict):
    start_date: date
    end_date: date
    followers: int | None
    followers_date: date | None
    followers_target: int = 10000
    views_30_days: int
    views_target: int = 100000
    incomplete: bool
    notes: list[str]


class SeriesQueue(Strict):
    series: str
    next_project_id: str | None
    episodes: list[PublicationView]


class PublicationQueue(Strict):
    series: list[SeriesQueue]
    goal: GoalView


# ------------------------------------------------------------------ agenda da semana (T36-R1)

HHMM = r"^(?:[01]\d|2[0-3]):[0-5]\d$"
SlotState = Literal["planejado", "agendado", "cancelado"]


class SlotPlan(Strict):
    """Planejar (ou replanejar) a vaga da ficha: data e hora de Brasília. Revisão 0 cria."""

    expected_revision: int = Field(ge=0)
    planned_date: date
    planned_time: str = Field(pattern=HHMM)


class SlotDecision(Strict):
    expected_revision: int = Field(ge=1)


class AgendaFill(Strict):
    """Preencher dias livres com as fichas prontas sem vaga, 1 por dia, na ordem série/episódio."""

    start_date: date | None = None
    days: int = Field(default=7, ge=1, le=31)


class SlotView(Strict):
    project_id: str
    project_name: str
    series: str
    episode: int
    channel: Literal["tiktok_studio"]
    planned_date: date
    planned_time: str
    state: SlotState
    revision: int
    planned_by: str
    planned_kind: Literal["human", "agent"]
    scheduled_by: str | None
    scheduled_at: str | None
    publication_status: Literal["rascunho", "pronto_para_postar", "postado"]
    posted_at: str | None
    updated_at: str


class PostedOnDay(Strict):
    project_id: str
    project_name: str
    series: str
    episode: int
    posted_at: str
    posted_url: str | None


class AgendaDay(Strict):
    day: date
    slots: list[SlotView]
    posts: list[PostedOnDay]
    covered: bool = Field(description="Tem post nesse dia ou vaga ativa de ficha pronta.")


class AgendaView(Strict):
    today: date
    days: list[AgendaDay]
    streak_days: int = Field(
        description="Dias seguidos com post, até hoje (ou até ontem, se hoje ainda não teve)."
    )
    streak_last_day: date | None
    covered_until: date | None = Field(
        description="Último dia coberto sem buraco a partir de hoje, dentro dos 7."
    )
    missing_days: int = Field(description="Dias dos próximos 7 sem post nem vaga de ficha pronta.")
    ready_without_slot: int
    warnings: list[str]


class TikTokStudioFill(Strict):
    """O que uma futura extensão própria preenche no TikTok Studio a partir da vaga. Só leitura; nada é enviado."""

    project_id: str
    channel: Literal["tiktok_studio"]
    slot_state: SlotState
    slot_revision: int
    file: PublicationFile
    description: str = Field(description="Legenda + as 5 tags, exatamente como vai no campo de descrição.")
    caption: str
    tags: list[str]
    hook: str
    ai_generated: bool = Field(
        description="Rótulo “conteúdo gerado por IA” do TikTok: sempre ligado no Dramatika."
    )
    scheduled_for: datetime = Field(description="Data e hora da vaga, com o fuso de Brasília (-03:00).")
    cover_seconds: float


# A ficha mostra a vaga dela (SlotView é declarado depois de PublicationView).
for _model in (PublicationView, SeriesQueue, PublicationQueue):
    _model.model_rebuild()
