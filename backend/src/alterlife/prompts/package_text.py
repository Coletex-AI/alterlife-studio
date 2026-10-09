"""Texto de cada item do pacote para o Flow (F2-25): a linha INPUTS pela ordem REAL dos anexos e a limpeza do texto.

O campo Continuidade é o mesmo para o pacote de vídeo (imagem 1 = quadro inicial) e o de quadro (imagem 1 = 1º
personagem, última = cenário). Numeração de imagens escrita à mão nele vale para um pacote e mente para o outro: no
quadro A da C03 do ep. 4, a foto do Limão virou “o quadro inicial” e o cenário virou “a identidade do Limão”.

Regra (decisão da F2-25): o Estúdio escreve a linha INPUTS de cada pacote a partir dos anexos dele, com nome e papel
de cada imagem; frases com “Imagem N” (ou “a segunda imagem”) escritas à mão saem do texto exportado, com a
transformação registrada e um aviso. O texto aprovado do roteiro não muda (auditoria); só o texto do pacote. Recusar a
aprovação travaria os roteiros já aprovados dos eps. 2–4 sem ganho: a linha certa é sempre a do Estúdio.

No pacote de IMAGEM (imagem da cena e quadros), texto de clipe (“do começo ao fim do clipe”) também sai: é uma imagem
parada. Funções puras: a exportação, a fila antiga e a conferência do pacote usam as mesmas.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence

from ..domain.library import EntityKind
from ..domain.prompts import FIELD_LABELS, PromptDependencies

INPUTS_PREFIX = "INPUTS (imagens anexadas, nesta ordem):"
VARIANT_OVERRIDES = "a variante substitui o que contradiz a base"

# Rótulos de campo que abrem uma linha (“Continuidade: …”): a limpeza mexe só no valor, nunca no rótulo.
_LABELS = tuple(
    sorted({*FIELD_LABELS.values(), "Enquadramento", "Quadro inicial", "Quadro final"}, key=len, reverse=True)
)
_HAND_INPUTS = re.compile(r"^\s*INPUTS?\s*(?:\([^)]*\))?\s*:", re.IGNORECASE)
_NUMBERED = re.compile(
    r"\b(?:imagem|imagens|images?|img|foto)\s*(?:n[º°o.]\s*)?\d+\b"
    r"|\b(?:primeira|segunda|terceira|quarta|quinta|sexta|sétima|oitava|última)\s+(?:imagem|foto)\b",
    re.IGNORECASE,
)
_SENTENCE = re.compile(r"(?<=[.!?])\s+")
_CLIP = re.compile(
    r",?\s*\b(?:(?:do|desde o) (?:começo|início) (?:ao|até o) fim|durante todo|ao longo|em todo|até o fim|por todo)"
    r"\s+(?:do|o)\s+(?:clipe|clip|vídeo)\b"
    r"|,?\s*\b(?:durante|em|por)\s+o\s+(?:clipe|clip|vídeo)(?:\s+inteiro)?\b",
    re.IGNORECASE,
)


def numbered(text: str) -> bool:
    """O texto cita imagem por número ou ordinal (“Imagem 2”, “a segunda imagem”)."""
    return _NUMBERED.search(text) is not None


def _split_label(line: str) -> tuple[str, str]:
    for label in _LABELS:
        if line.startswith(f"{label}: "):
            return f"{label}: ", line[len(label) + 2 :]
    return "", line


def clean_lines(lines: Iterable[str], *, still: bool) -> tuple[list[str], list[str], list[str]]:
    """(linhas, numeração retirada, texto de clipe retirado). Linha sem nada a retirar fica idêntica. Sem número de
    bloco: a mesma linha sai igual no texto e na conferência, que limpa o bloco esperado com esta função."""
    out: list[str] = []
    removed_numbers: list[str] = []
    removed_clip: list[str] = []
    for line in lines:
        prefix, body = _split_label(line)
        if _HAND_INPUTS.match(body):
            removed_numbers.append(body.strip())
            if prefix:
                out.append(f"{prefix}(a definir)")
            continue
        sentences = _SENTENCE.split(body)
        kept: list[str] = []
        for sentence in sentences:
            if numbered(sentence):
                removed_numbers.append(sentence.strip())
                continue
            if still and _CLIP.search(sentence):
                removed_clip += [m.group().strip(" ,") for m in _CLIP.finditer(sentence)]
                sentence = _CLIP.sub("", sentence)
            kept.append(sentence)
        if kept == sentences:
            out.append(line)
        elif any(s.strip() for s in kept):
            out.append(prefix + " ".join(s for s in kept if s.strip()))
        elif prefix:
            out.append(f"{prefix}(a definir)")
    return out, removed_numbers, removed_clip


def clean_block(block: str, *, still: bool, settings: Sequence[str] = ()) -> str:
    lines = clean_lines(block.split("\n"), still=still)[0]
    return "\n".join(strip_empty_settings(lines, settings)[0])


# ------------------------------------------------------------------ cenário vazio no texto da cena

# A descrição de um cenário é escrita para gerar a imagem VAZIA do cenário na Biblioteca (“Sem personagens, sem
# pessoas, sem figuras humanas ou frutas, cenário vazio.”). No texto de uma CENA isso contradiz os personagens
# anexados — a mesma ordem oposta da mesa (F2-25). Sai só da Identidade do cenário na cena; a ficha não muda.
_EMPTY = re.compile(
    r"\b(?:sem|nenhum|nenhuma|nenhuns|nenhumas|nem)\s+(?:\w+\s+){0,2}?"
    r"(?:personage\w*|pessoas?|figuras?\s+humanas?|seres?\s+humanos?|humanos?|gente|ningu[ée]m|figurantes?)\b"
    r"|\b(?:ambiente|cen[áa]rio|lugar|espa[çc]o|sala|quarto|cozinha|jardim|local)\s+(?:\w+\s+)?vazi[oa]\b"
    r"|\bvazi[oa]\s+de\s+(?:pessoas|personagens|gente)\b|\bno\s+(?:people|characters|humans)\b"
    r"|\b(?:empty|unoccupied)\s+(?:room|scene|set|environment)\b",
    re.IGNORECASE,
)
_CLAUSE = re.compile(r"(\s*[,;]\s*)")
_END = re.compile(r"^(.*?)([.!?…]*)$", re.DOTALL)


def empty_phrases(text: str) -> list[str]:
    """Trechos que pedem o cenário vazio (“sem personagens”, “cenário vazio”, “nenhum personagem”…)."""
    return [m.group() for m in _EMPTY.finditer(text)]


def strip_empty(text: str) -> tuple[str, list[str]]:
    """Retira as orações que pedem o cenário vazio; o resto da frase (e das outras) fica igual. Oração que só começa
    depois de outro conteúdo (“chão livre sem personagens”) perde do pedido de vazio até o fim. Devolve (texto,
    trechos retirados); sem nada a retirar, o texto volta idêntico."""
    if not _EMPTY.search(text):
        return text, []
    removed: list[str] = []
    out: list[str] = []
    for sentence in _SENTENCE.split(text):
        if not _EMPTY.search(sentence):
            out.append(sentence)
            continue
        body, end = _END.match(sentence).groups()
        parts = _CLAUSE.split(body)  # oração, separador, oração, …
        kept = ""
        for i in range(0, len(parts), 2):
            clause = parts[i]
            if found := _EMPTY.search(clause):
                head = clause[: found.start()].rstrip(" ,;")
                removed.append(clause[found.start() :].strip() if head else clause.strip())
                clause = head
                if not clause:
                    continue
            kept += (parts[i - 1] if kept and i else "") + clause
        kept = kept.strip(" ,;")
        if kept:
            out.append((kept[0].upper() + kept[1:] if body[:1].isupper() else kept) + end)
    return " ".join(out), removed


def scene_settings(deps: PromptDependencies) -> list[str]:
    """Nomes dos cenários do elenco da cena."""
    return [c.entity_name for c in deps.cast if c.entity_kind == EntityKind.SETTING]


def _is_setting_line(line: str, settings: Sequence[str]) -> bool:
    return any(line.startswith(f"• {name} (cenário)") for name in settings)


def strip_empty_settings(lines: Iterable[str], settings: Sequence[str]) -> tuple[list[str], list[str]]:
    """Nas linhas da Identidade (e dos essenciais) de cada cenário da cena, sem as orações de cenário vazio."""
    out: list[str] = []
    removed: list[str] = []
    for line in lines:
        if _is_setting_line(line, settings) and _EMPTY.search(line):
            line, gone = strip_empty(line)
            removed += gone
        out.append(line)
    return out, removed


def empty_setting_lines(lines: Iterable[str], settings: Sequence[str]) -> list[str]:
    return [line for line in lines if _is_setting_line(line, settings) and _EMPTY.search(line)]


# ------------------------------------------------------------------ linha INPUTS


CONTINUATION_LABEL = "último quadro do vídeo da cena anterior (continua exatamente desta pose, sem corte)"


def _pin_label(role: str, video_mode: str | None, frame: str | None, continuation: bool = False) -> str:
    if continuation and role == "inicio" and video_mode:
        return CONTINUATION_LABEL
    if video_mode == "Frames":
        return (
            "quadro inicial aprovado (como a cena começa)"
            if role == "inicio"
            else "quadro final aprovado (como a cena termina)"
        )
    if video_mode == "Elementos":
        return "quadro inicial (cenário, enquadramento e posições)"
    if frame == "fim":
        return "quadro inicial aprovado desta cena (cenário, luz, roupas e posições de partida)"
    return f"quadro {'inicial' if role == 'inicio' else 'final'} aprovado"


def reference_label(kind: str | None, name: str, variant: str | None, *, support: bool) -> str:
    """Papel de uma imagem do elenco na linha INPUTS."""
    if support:
        other = f", não da aparência “{variant}”" if variant else ""
        return f"apoio de identidade de {name} (imagem da aparência principal{other}: use só rosto, cores e acabamento)"
    if kind == EntityKind.SETTING:
        return f"cenário {name}" + (f" — variante “{variant}”" if variant else "")
    if kind == EntityKind.PROP:
        return f"objeto {name}" + (f" — variante “{variant}”" if variant else "")
    return f"identidade de {name}" + (f" (aparência “{variant}”)" if variant else "")


def attachment_labels(
    deps: PromptDependencies,
    pin_roles: Sequence[str],
    refs: Sequence,
    *,
    video_mode: str | None,
    frame: str | None,
    continuation: bool = False,
) -> list[str]:
    """Papel de cada anexo, na ordem em que vai ao Flow: os quadros fixados primeiro, depois as imagens do elenco
    (``ExportedReference``, já no limite do modelo). ``continuation``: o quadro inicial é o último quadro do vídeo da
    cena anterior (F2-34)."""
    kinds = {c.entity_id: c.entity_kind for c in deps.cast}
    return [
        *(_pin_label(role, video_mode, frame, continuation) for role in pin_roles),
        *(
            reference_label(
                kinds.get(r.entity_id), r.entity_name, r.variant_name, support=r.use == "apoio_identidade"
            )
            for r in refs
        ),
    ]


def inputs_line(labels: Sequence[str]) -> str:
    if not labels:
        return f"{INPUTS_PREFIX} nenhuma; identidade e cenário só pelo texto."
    return f"{INPUTS_PREFIX} " + "; ".join(f"Imagem {n}: {label}" for n, label in enumerate(labels, 1)) + "."


def with_inputs(
    text: str, labels: Sequence[str], *, keep: Sequence[str], still: bool, settings: Sequence[str] = ()
) -> tuple[str, list[str], list[str]]:
    """Texto do item no pacote: título e abertura fixa (``keep``) como estão, a linha INPUTS logo depois, o resto
    limpo (e, na Identidade dos cenários da cena, ``settings``, sem as orações de cenário vazio). Devolve (texto,
    transformações registradas, avisos)."""
    lines = text.split("\n")
    head = 1 + (1 if len(lines) > 1 and lines[1] in keep else 0)
    body, removed_numbers, removed_clip = clean_lines(lines[head:], still=still)
    body, removed_empty = strip_empty_settings(body, settings)
    changes = [
        "Linha INPUTS escrita pelo Estúdio pela ordem real dos anexos deste pacote, logo depois da abertura."
    ]
    changes += [
        f"Retirada (numeração de imagens escrita à mão; vale a linha INPUTS do Estúdio): “{r}”"
        for r in removed_numbers
    ]
    changes += [f"Retirado (texto de clipe numa imagem parada): “{r}”" for r in removed_clip]
    changes += [
        f"Retirado da Identidade do cenário (pede o cenário vazio, contradiz os personagens da cena): “{r}”"
        for r in dict.fromkeys(removed_empty)
    ]
    warnings = (
        [
            "O roteiro aprovado numera imagens à mão (“"
            + removed_numbers[0]
            + "”): retirado deste pacote, vale a linha INPUTS do Estúdio. Tire a numeração do roteiro numa revisão."
        ]
        if removed_numbers
        else []
    )
    return "\n".join([*lines[:head], inputs_line(labels), *body]), changes, warnings


# ------------------------------------------------------------------ base × variante

_NEGATION = re.compile(r"\b(?:nenhum|nenhuma|nenhuns|nenhumas|sem|nem)\s+([^.,;:!?()]+)", re.IGNORECASE)
_NEGATION_LIST = re.compile(r"\b(?:nenhum|nenhuma|nenhuns|nenhumas|sem|nem)\s+([^.;:!?()]+)", re.IGNORECASE)
_PARTS = re.compile(r"\s+(?:ou|e|nem)\s+|,", re.IGNORECASE)
_WORD = re.compile(r"\w[\w-]*")
_SKIP = {
    "o",
    "a",
    "os",
    "as",
    "um",
    "uma",
    "uns",
    "umas",
    "de",
    "do",
    "da",
    "dos",
    "das",
    "qualquer",
    "outro",
    "outra",
}


def _stem(word: str) -> str:
    word = word.casefold()
    return word[:-1] if word.endswith("s") and len(word) > 3 else word


def negated_terms(text: str) -> list[str]:
    """Substantivos que o texto nega: “nenhuma mesa de jantar ou cadeira” → mesa, cadeira."""
    terms: list[str] = []
    for match in _NEGATION.finditer(text):
        for part in _PARTS.split(match.group(1)):
            head = next((w for w in _WORD.findall(part) if w.casefold() not in _SKIP), None)
            if head and len(head) > 2 and _stem(head) not in terms:
                terms.append(_stem(head))
    return terms


def variant_conflicts(base: str, variant: str) -> list[str]:
    """Termos que a variante nega e a base afirma (fora de uma negação da própria base): base e variante opostas."""
    if not base or not variant:
        return []
    spans = [m.span(1) for m in _NEGATION_LIST.finditer(base)]
    affirmed = {
        _stem(m.group())
        for m in _WORD.finditer(base)
        if not any(start <= m.start() < end for start, end in spans)
    }
    return [t for t in negated_terms(variant) if t in affirmed]
