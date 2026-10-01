"""Partição do vídeo em blocos.

O storyboard cobre o vídeo inteiro: o primeiro bloco começa em 0, o último termina na duração e cada
bloco começa exatamente onde o anterior termina. Nenhum trecho fica de fora e nenhum é coberto duas vezes.
"""

from __future__ import annotations

from collections.abc import Sequence
from itertools import pairwise

from .timecode import format_seconds_ptbr


def _span(start_us: int, end_us: int) -> str:
    return f"{format_seconds_ptbr(start_us)}–{format_seconds_ptbr(end_us)} s"


def coverage_problems(intervals: Sequence[tuple[int, int]], duration_us: int) -> list[str]:
    """Trechos do vídeo fora dos blocos (ou cobertos duas vezes), em português; vazio = partição completa.

    `intervals` são pares (início, fim) em µs, na ordem da linha do tempo. Sem blocos, não há o que cobrir.
    """
    if not intervals:
        return []
    problems: list[str] = []
    first_start = intervals[0][0]
    if first_start > 0:
        problems.append(f"O trecho {_span(0, first_start)}, no início do vídeo, não está em nenhum bloco.")
    for number, ((_, left_end), (right_start, right_end)) in enumerate(pairwise(intervals), start=1):
        if right_start > left_end:
            problems.append(
                f"O trecho {_span(left_end, right_start)}, entre os blocos {number:02d} e {number + 1:02d}, "
                "não está em nenhum bloco."
            )
        elif right_start < left_end:
            overlap = _span(right_start, min(left_end, right_end))
            problems.append(f"Os blocos {number:02d} e {number + 1:02d} se sobrepõem em {overlap}.")
    last_end = intervals[-1][1]
    if last_end < duration_us:
        problems.append(
            f"O trecho {_span(last_end, duration_us)}, no fim do vídeo, não está em nenhum bloco."
        )
    elif last_end > duration_us:
        problems.append(
            f"O bloco {len(intervals):02d} passa do fim do vídeo ({format_seconds_ptbr(duration_us)} s)."
        )
    return problems
