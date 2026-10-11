"""Contratos F2-35. Dinheiro persistido em centavos USD, chave nunca é um campo."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class SwapPerson(BaseModel):
    model_config = ConfigDict(extra="forbid")
    entity_id: str
    profile_revision: int = Field(ge=1)
    replace: str = Field(min_length=1, max_length=1000)

    @field_validator("replace")
    @classmethod
    def target(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Diga quem trocar.")
        return value


class SwapPropose(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(description="UUID da intenção; repetir não cria outro pedido.")
    post_id: str
    motion_id: str
    motion_revision: int = Field(ge=1)
    people: list[SwapPerson] = Field(min_length=1, max_length=3)
    engine: Literal["simulado", "genjutsu", "flow_omni"] = "simulado"
    format: Literal["source"] = "source"
    duration: Literal[5, 10, "source"] = 5
    resolution: Literal["480p", "720p"] = "480p"
    keep_audio: bool = False

    @model_validator(mode="after")
    def engine_settings(self):
        if self.engine == "flow_omni":
            self.duration, self.resolution = "source", "720p"
        elif self.duration == "source":
            raise ValueError("Duração source é exclusiva de flow_omni.")
        return self


class SwapConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ceiling_cents: int = Field(default=0, ge=0)
    rate_480: Decimal = Field(default=Decimal("0.318"), ge=0, le=1000, decimal_places=6)
    rate_720: Decimal = Field(default=Decimal("0.681"), ge=0, le=1000, decimal_places=6)
    price_confirmed: bool = False
    flow_ceiling_credits: int = Field(default=0, ge=0)
    flow_chunk_credits: int = Field(default=20, ge=0)
    flow_price_confirmed: bool = False


class SwapConfirm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    amount: str = Field(
        max_length=30,
        description="Valor confirmado pela pessoa: USD (ex.: 1.59) ou créditos do Flow (ex.: 20); não é um booleano.",
    )
    request_ceiling: bool = Field(
        default=False,
        description="Se o teto do projeto não cobre, autoriza este valor como teto só deste pedido (o do projeto não muda).",
    )


class SwapReview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["approved", "redo"]
    note: str = Field(min_length=1, max_length=1000)

class FlowSwapEvent(BaseModel):
    model_config = ConfigDict(extra="ignore")
    state: Literal["sending", "refused", "failed", "error"]
    settings: dict = Field(default_factory=dict)
    attached: list[dict] = Field(default_factory=list, max_length=10)
    baseline: list[str] = Field(default_factory=list, max_length=1000)
    flow_project: str | None = Field(default=None, max_length=200)
    message: str = Field(default="", max_length=1000)


class FlowSwapDelivery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str = Field(max_length=2000)
    key: str = Field(min_length=1, max_length=1000)
    history_text: str = Field(max_length=30000)
    history_ref_ids: list[str] = Field(max_length=10)
