"""Idade é da aparência, não da identidade.

“Quem é” (identidade) é o que não muda entre as aparências: cabeça, rosto, cores, voz. Idade, estatura, proporções e
roupa são de cada aparência. Quando “Quem é” fixa uma idade (ex.: “Mulher adulta”) e uma aparência pede outra (ex.:
“Menina (uns 6 anos)”), o texto de geração dessa aparência levaria as duas: o estúdio não escolhe qual vale nem
reescreve a ficha — aponta a contradição para quem cuida da Biblioteca corrigir.

A classificação é por palavras e por “N anos”: serve para achar a contradição, não para descrever a personagem.
"""

from __future__ import annotations

import re

AGE_LABEL = {"crianca": "criança", "adolescente": "adolescente", "adulta": "adulta", "idosa": "idosa"}
_WORDS = {
    "crianca": ("criança", "criancinha", "menina", "menino", "garotinha", "garotinho", "bebê", "infantil"),
    "adolescente": ("adolescente",),
    "adulta": ("adulta", "adulto", "mulher", "homem", "moça", "rapaz"),
    "idosa": ("idosa", "idoso", "velha", "velhinha", "velho", "velhinho", "anciã", "ancião"),
}
_WORD_RE = re.compile(
    r"\b(" + "|".join(w for words in _WORDS.values() for w in words) + r")\b", re.IGNORECASE
)
_YEARS_RE = re.compile(r"\b(\d{1,3})\s*anos\b", re.IGNORECASE)
_BY_WORD = {w: kind for kind, words in _WORDS.items() for w in words}


def _years(n: int) -> str:
    return "crianca" if n < 13 else "adolescente" if n < 18 else "adulta" if n < 60 else "idosa"


def _phrase(text: str, start: int) -> str:
    """O trecho da ficha em que a idade aparece (entre pontos ou ponto e vírgula)."""
    left = max(text.rfind(".", 0, start), text.rfind(";", 0, start)) + 1
    ends = [i for i in (text.find(".", start), text.find(";", start)) if i != -1]
    return text[left : min(ends) if ends else len(text)].strip()


def ages_in(text: str) -> dict[str, str]:
    """Faixas de idade que o texto declara → o trecho que declara cada uma (o primeiro)."""
    found: dict[str, str] = {}
    for match in _WORD_RE.finditer(text or ""):
        found.setdefault(_BY_WORD[match.group(1).lower()], _phrase(text, match.start()))
    for match in _YEARS_RE.finditer(text or ""):
        found.setdefault(_years(int(match.group(1))), _phrase(text, match.start()))
    return found


_BODY_RE = re.compile(
    r"\b(estatura|altura|corpo|tronco|pernas?|braços|cintura|barriga|ombros|esguia|esguio|magra|magro|gorda|gordo|"
    r"roupas?|vestidos?|camisa|calça|saia|blusa|casaco|capa|avental|uniforme|smoking|terno|colete|sapatos?|"
    r"chinelos?|sandálias?|botas?)\b",
    re.IGNORECASE,
)


def describes_appearance(text: str) -> bool:
    """O texto descreve uma aparência (idade, corpo ou roupa), e não só o acabamento (render, luz, texturas)?

    O Estilo da ficha serve aos dois usos: numa ficha é a aparência principal (“estatura baixa… vestido de chita”), noutra
    é o acabamento (“render 3D realista, luz quente”). Só o primeiro deixa de valer quando a cena usa outra aparência.
    """
    return bool(ages_in(text) or _BODY_RE.search(text or ""))


def age_conflict(name: str, identity_spec: str, appearance: str, appearance_spec: str) -> str | None:
    """“Quem é” fixa uma idade que a aparência contradiz: a mensagem para corrigir a ficha (ou None)."""
    fixed = ages_in(identity_spec)
    wanted = ages_in(appearance_spec)
    if not fixed or not wanted or set(fixed) & set(wanted):
        return None
    said = next(iter(fixed.values()))
    other = ", ".join(AGE_LABEL[k] for k in wanted)
    return (
        f"“Quem é” de “{name}” fixa a idade (“{said}”), e a aparência “{appearance}” pede outra ({other}): o texto "
        "de geração levaria as duas. Tire a idade de “Quem é” e deixe-a em cada aparência, na Biblioteca."
    )
