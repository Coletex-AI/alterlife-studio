"""Conversões de tempo. Internamente tudo é inteiro em microssegundos (µs).

Segundos vindos de JSON devem chegar como `Decimal` (``json.loads(..., parse_float=Decimal)``)
para não herdar erro de ponto flutuante binário: 5.76 s vira exatamente 5_760_000 µs.
"""

from __future__ import annotations

from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation

US_PER_SECOND = 1_000_000


def seconds_to_us(value: Decimal | int | str) -> tuple[int, bool]:
    """Converte segundos em µs. Retorna (µs, exato). Arredonda meio-par só abaixo de 1 µs.

    `float` é recusado de propósito: quem chama deve preservar a representação decimal.
    """
    if isinstance(value, bool) or isinstance(value, float):
        raise TypeError("tempo em segundos deve ser Decimal, int ou str, não float")
    try:
        seconds = value if isinstance(value, Decimal) else Decimal(value)
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"tempo inválido: {value!r}") from exc
    if not seconds.is_finite():
        raise ValueError(f"tempo inválido: {value!r}")
    scaled = seconds * US_PER_SECOND
    rounded = scaled.to_integral_value(rounding=ROUND_HALF_EVEN)
    return int(rounded), rounded == scaled


def us_to_seconds(us: int) -> Decimal:
    """µs → segundos como Decimal exato."""
    return Decimal(us).scaleb(-6)


def format_seconds(us: int) -> str:
    """Segundos com ponto decimal e sem zeros finais: 5_760_000 → '5.76'; 0 → '0'."""
    text = f"{us_to_seconds(us):f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def format_seconds_ptbr(us: int, decimals: int = 2) -> str:
    """Segundos para leitura em português: 69_400_000 → '69,40'."""
    quantum = Decimal(1).scaleb(-decimals)
    value = us_to_seconds(us).quantize(quantum, rounding=ROUND_HALF_EVEN)
    return f"{value:f}".replace(".", ",")


def format_srt_timestamp(us: int) -> str:
    """µs → 'HH:MM:SS,mmm' (SRT). Milissegundos arredondados meio-para-cima."""
    if us < 0:
        raise ValueError("tempo negativo não cabe em SRT")
    total_ms = (us + 500) // 1000
    hours, rest = divmod(total_ms, 3_600_000)
    minutes, rest = divmod(rest, 60_000)
    seconds, millis = divmod(rest, 1000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{millis:03d}"
