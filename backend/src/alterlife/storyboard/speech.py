"""Fala × limites dos blocos.

Uma fala pode atravessar o limite entre dois blocos (corte em J ou L: a voz entra antes da imagem ou continua depois).
O texto e o intervalo originais nunca mudam; para a GERAÇÃO, a fala tem um bloco "dono" — o que tem a maior parte
dela (empate: onde ela começa) —, para não ser gerada duas vezes nem perdida.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from ..domain.timecode import format_seconds_ptbr


@dataclass(frozen=True)
class Span:
    id: str
    position: int
    start_us: int
    end_us: int


def overlap(a0: int, a1: int, b0: int, b1: int) -> int:
    return max(0, min(a1, b1) - max(a0, b0))


def speech_owner(start_us: int, end_us: int, blocks: Sequence[Span]) -> Span | None:
    touched = [b for b in blocks if overlap(start_us, end_us, b.start_us, b.end_us) > 0]
    if not touched:
        return None
    return max(touched, key=lambda b: (overlap(start_us, end_us, b.start_us, b.end_us), -b.start_us))


def _s(us: int) -> str:
    return f"{format_seconds_ptbr(us)} s"


def crossing_note(start_us: int, end_us: int, block: Span, blocks: Sequence[Span]) -> str | None:
    """Para o bloco dono: onde a fala começa ou termina fora dele (vazio se a fala cabe no bloco)."""
    ordered = sorted(blocks, key=lambda b: b.start_us)
    before = next((b for b in reversed(ordered) if b.end_us <= block.start_us), None)
    after = next((b for b in ordered if b.start_us >= block.end_us), None)
    parts = []
    if start_us < block.start_us:
        where = f", sobre o fim da cena {before.position:02d}" if before else ""
        parts.append(f"a voz entra {_s(block.start_us - start_us)} antes do início desta cena{where}")
    if end_us > block.end_us:
        where = f", sobre o começo da cena {after.position:02d}" if after else ""
        parts.append(f"a voz continua {_s(end_us - block.end_us)} depois do fim desta cena{where}")
    return "; ".join(parts) or None
