"""Modelo determinístico do rascunho de prompt (versão 1). Sem API, sem aleatoriedade: mesma entrada, mesmo texto.

O modelo só reorganiza o que já existe — identidade e estilo da biblioteca, visual observado do bloco,
duração, vizinhos e elenco dos outros blocos. O que os dados não dizem fica vazio para decisão humana
(câmera, e estilo quando a biblioteca não o define); nada é inventado. O frame do original entra apenas
como guia de enquadramento, nunca como imagem da adaptação.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..domain.library import KIND_LABELS, EntityKind
from ..domain.prompts import FIELD_LABELS, TEXT_FIELDS, PromptFields
from ..domain.timecode import format_seconds_ptbr
from ..library.ages import describes_appearance

TEMPLATE_VERSION = 2  # 2: continuidade por aparência (vínculo exato de variante por bloco)
DEFAULT_NEGATIVES = (
    "Sem legendas, textos sobrepostos ou marcas d'água; sem voz gerada (as falas do original entram na montagem); "
    "não mudar forma, cor nem o número dos personagens; não acrescentar personagens fora do elenco do bloco."
)


@dataclass(frozen=True)
class TemplateMember:
    kind: EntityKind
    name: str
    identity_spec: str
    style_spec: str
    variant_name: str | None = None
    variant_spec: str | None = None
    other_positions: tuple[int, ...] = ()  # outros blocos com ESTA MESMA aparência
    other_appearances: tuple[
        tuple[str, tuple[int, ...]], ...
    ] = ()  # (aparência, blocos) das outras aparências


@dataclass(frozen=True)
class TemplateBlock:
    position: int
    title: str
    start_us: int
    end_us: int
    observed_visual: str
    frame_time_us: int | None = None


@dataclass(frozen=True)
class TemplateInput:
    block: TemplateBlock
    aspect_ratio: str
    members: tuple[TemplateMember, ...] = ()
    previous: tuple[int, str] | None = None
    following: tuple[int, str] | None = None


def _seconds(us: int) -> str:
    return f"{format_seconds_ptbr(us)} s"


def _orientation(aspect_ratio: str) -> str:
    try:
        width, height = (int(part) for part in aspect_ratio.split(":"))
    except ValueError:
        return ""
    if height > width:
        return " (vertical)"
    if width > height:
        return " (horizontal)"
    return " (quadrado)"


def _member_label(member: TemplateMember) -> str:
    return f"{member.name} ({KIND_LABELS[member.kind].lower()})"


def _identity(members: tuple[TemplateMember, ...]) -> str:
    lines = []
    for member in members:
        line = f"• {_member_label(member)}"
        if member.identity_spec:
            line += f": {member.identity_spec}"
        if member.variant_name:
            line += f" Variante “{member.variant_name}”"
            line += f": {member.variant_spec}" if member.variant_spec else "."
        lines.append(line)
    return "\n".join(lines)


def _style(members: tuple[TemplateMember, ...]) -> str:
    groups: dict[str, list[str]] = {}
    for member in members:
        # Estilo da ficha que descreve a aparência principal (idade, corpo, roupa): quem está noutra aparência na cena
        # usa a dela (na Identidade); a principal não entra, senão o corpo, a idade e a roupa dela iriam junto. Estilo
        # só de acabamento (render, luz) continua.
        if member.style_spec and not (member.variant_name and describes_appearance(member.style_spec)):
            groups.setdefault(member.style_spec, []).append(member.name)
    styled = sum(len(names) for names in groups.values())
    if len(groups) == 1 and styled == len(members):
        return next(iter(groups))
    return "\n".join(f"• {', '.join(names)}: {style}" for style, names in groups.items())


def _composition(data: TemplateInput) -> str:
    text = f"Formato {data.aspect_ratio}{_orientation(data.aspect_ratio)}."
    if data.block.frame_time_us is not None:
        text += (
            " Guia de enquadramento: use a imagem de enquadramento anexada só como referência de composição, não "
            "como imagem da adaptação."
        )
    return text


_SAME = {  # o que continua igual quando só a aparência muda
    EntityKind.CHARACTER: "a identidade (cabeça, rosto, cores) é a mesma.",
    EntityKind.SETTING: "o lugar (arquitetura, móveis, cores) é o mesmo.",
    EntityKind.PROP: "o objeto (forma, cores) é o mesmo.",
}


def _continuity(data: TemplateInput) -> str:
    lines = []
    for member in data.members:
        variant = f" (variante “{member.variant_name}”)" if member.variant_name else ""
        if member.other_positions:
            where = ", ".join(f"{p:02d}" for p in member.other_positions)
            lines.append(
                f"• {member.name}{variant} aparece assim também nos blocos {where}: manter a mesma identidade."
            )
        for name, positions in member.other_appearances:
            where = ", ".join(f"{p:02d}" for p in positions)
            lines.append(
                f"• {member.name} aparece com outra aparência (“{name}”) nos blocos {where}: não usar aquela "
                f"aparência aqui; {_SAME[member.kind]}"
            )
    if data.previous:
        lines.append(f"• Vem depois do bloco {data.previous[0]:02d} “{data.previous[1]}”.")
    if data.following:
        lines.append(f"• Segue para o bloco {data.following[0]:02d} “{data.following[1]}”.")
    return "\n".join(lines)


_NEIGHBOR = re.compile(r"^(• (?:Vem depois do|Segue para o) bloco (\d+) “)(.*)(”\.)$", re.MULTILINE)


def retitle_neighbors(continuity: str, titles: dict[int, str]) -> str:
    """Troca, nas linhas de vizinho que o modelo escreveu, o título pelo atual (posição → título); o resto fica."""
    return _NEIGHBOR.sub(
        lambda m: m.group(1) + titles.get(int(m.group(2)), m.group(3)) + m.group(4), continuity
    )


def draft_fields(data: TemplateInput) -> PromptFields:
    """Campos do rascunho determinístico. `camera` fica vazio: o original não registra o plano."""
    members = tuple(sorted(data.members, key=lambda m: (list(EntityKind).index(m.kind), m.name.casefold())))
    data = TemplateInput(data.block, data.aspect_ratio, members, data.previous, data.following)
    return PromptFields(
        identity=_identity(members),
        style=_style(members),
        composition=_composition(data),
        action=data.block.observed_visual,
        camera="",
        continuity=_continuity(data),
        negatives=DEFAULT_NEGATIVES,
        planned_duration_us=data.block.end_us - data.block.start_us,
    )


def assemble_text(
    fields: PromptFields,
    position: int,
    title: str,
    start_us: int,
    end_us: int,
    *,
    mode: str = "video",
    essentials: list[str] | tuple[str, ...] = (),
    notes: list[str] | tuple[str, ...] = (),
) -> str:
    """Texto final, na ordem dos campos. Campo vazio aparece como “(a definir)”.

    ``video`` (padrão): todos os campos, menos o quadro inicial; as falas (pt-BR) só aparecem quando preenchidas.
    ``image``: o que serve a uma imagem parada — sem câmera, sem falas e sem duração; o quadro inicial entra no
    lugar da ação (se estiver vazio, fica a ação).
    """
    lines = [
        f"Bloco {position:02d} — {title} ({format_seconds_ptbr(start_us)}–{format_seconds_ptbr(end_us)} s)"
    ]
    if essentials:  # itens que não podem faltar: vêm antes de tudo e com a descrição completa
        lines.append("Essencial nesta cena (não pode faltar nem mudar):")
        lines.extend(essentials)
    lines.extend(notes)  # imagens anexadas que são só apoio de identidade (de outra aparência)
    for name in TEXT_FIELDS:
        value = getattr(fields, name)
        if mode == "image":
            if name in ("camera", "dialogue", "still"):
                continue
            if name == "action" and fields.still:
                name, value = "still", fields.still
        elif name == "still" or (name == "dialogue" and not value):
            continue
        label = FIELD_LABELS[name]
        if value and "\n" in value:
            lines.append(f"{label}:\n{value}")
        else:
            lines.append(f"{label}: {value or '(a definir)'}")
    if mode != "image":
        lines.append(f"{FIELD_LABELS['planned_duration_us']}: {_seconds(fields.planned_duration_us)}")
    return "\n".join(lines)
