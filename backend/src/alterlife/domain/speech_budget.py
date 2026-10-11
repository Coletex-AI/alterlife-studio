"""Estimativa editorial, não medição do áudio nem limite confirmado do modelo."""
from __future__ import annotations

import re
from collections.abc import Iterable
from decimal import Decimal

from pydantic import BaseModel

DEFAULT_SPEECH_RATE = 2.5
_WORD = re.compile(r"[^\W_]+(?:[’'\-][^\W_]+)*", re.UNICODE)
_QUOTED = re.compile(r'“(.*?)”|"(.*?)"', re.DOTALL)
_TIMING = re.compile(r"\([^)]*\)|\[[^]]*\]")


class SpeechBudget(BaseModel):
    scene: int
    words: int
    duration_us: int
    max_words: int
    excess_words: int
    message: str | None


def count_words(text: str) -> int:
    """Palavras/números; apóstrofos e hífens internos contam como uma palavra."""
    return sum(1 for _ in _WORD.finditer(text))


def production_lines(dialogue: str) -> list[str]:
    """Só texto falado: exclui locutores, tempos e instruções de idioma/posse da fala."""
    out = []
    for line in dialogue.splitlines():
        line = line.strip()
        if not line or line.startswith(("Falas em ", "Sem fala", "(a definir)")):
            continue
        quotes = list(_QUOTED.finditer(line))
        if quotes:
            out.extend(m.group(1) if m.group(1) is not None else m.group(2) for m in quotes)
        else:
            _, separator, body = line.partition(":")
            out.append(_TIMING.sub("", body if separator else line))
    return out


def speech_budget(lines: Iterable[str], duration_us: int, rate: float, scene: int) -> SpeechBudget:
    """Puro. Soma todas as falas, não usa seus tempos como duração da cena."""
    if duration_us < 0 or not Decimal(str(rate)).is_finite() or rate <= 0:
        raise ValueError("duração não negativa e taxa positiva finita são obrigatórias")
    words = sum(count_words(text) for text in lines)
    maximum = int(Decimal(duration_us) * Decimal(str(rate)) / 1_000_000)
    excess = max(0, words - maximum)
    seconds = format(Decimal(duration_us) / 1_000_000, "f").rstrip("0").rstrip(".") if duration_us else "0"
    # Inteiros de segundos não podem perder os zeros (10 s, 20 s).
    seconds = str(duration_us // 1_000_000) if duration_us % 1_000_000 == 0 else seconds
    message = (f"Cena {scene}: {words} palavras em {seconds.replace('.', ',')} s; máximo {maximum}. "
               f"Corte {excess} palavras.") if excess else None
    return SpeechBudget(scene=scene, words=words, duration_us=duration_us, max_words=maximum,
                        excess_words=excess, message=message)
