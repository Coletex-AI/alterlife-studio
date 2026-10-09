"""Contratos F2-35. Dinheiro persistido em centavos USD, chave nunca é um campo."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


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
    engine: Literal["simulado", "genjutsu"] = "simulado"
    format: Literal["source"] = "source"
    duration: Literal[5, 10] = 5
    resolution: Literal["480p", "720p"] = "480p"
    keep_audio: bool = False


class SwapConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ceiling_cents: int = Field(default=0, ge=0)
    rate_480: Decimal = Field(default=Decimal("0.318"), ge=0, le=1000, decimal_places=6)
    rate_720: Decimal = Field(default=Decimal("0.681"), ge=0, le=1000, decimal_places=6)
    price_confirmed: bool = False


class SwapConfirm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    amount: str = Field(max_length=30, description="Valor USD digitado, ex.: 1.59; não é um booleano.")


class SwapReview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["approved", "redo"]
    note: str = Field(min_length=1, max_length=1000)
