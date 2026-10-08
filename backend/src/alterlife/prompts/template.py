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
from .package_text import VARIANT_OVERRIDES, strip_empty

TEMPLATE_VERSION = 3  # 2: continuidade por aparência; 3: Identidade do cenário com variante = só a variante (F2-25)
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
    authored: bool = False  # obra autoral: continuidade sem números de bloco nem vizinhos (D-P2b)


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
    """Uma linha por item. Com variante (F2-25): o CENÁRIO usa só a descrição da variante, que é completa (base “mesa
    longa” + variante “nenhuma mesa” deixava a mesa no quadro); personagem e objeto levam a base e a variante, marcada
    “a variante substitui o que contradiz a base”. Cenário com variante sem descrição fica com a base. No cenário saem
    as orações de cenário vazio (“Sem personagens…”), escritas para a imagem da Biblioteca: esta é a cena."""
    lines = []
    for member in members:
        line = f"• {_member_label(member)}"
        if member.variant_name and member.kind == EntityKind.SETTING and member.variant_spec:
            line = f"{line}, variante “{member.variant_name}”: {member.variant_spec}"
        else:
            if member.identity_spec:
                line += f": {member.identity_spec}"
            if member.variant_name:
                line += f" Variante “{member.variant_name}” ({VARIANT_OVERRIDES})"
                line += f": {member.variant_spec}" if member.variant_spec else "."
        lines.append(strip_empty(line)[0] if member.kind == EntityKind.SETTING else line)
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
    if data.authored:
        return _authored_continuity(data)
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


def _authored_continuity(data: TemplateInput) -> str:
    """Obra autoral (D-P2b): cita o item e a aparência sem números de bloco e sem vizinhos — a passagem entre cenas
    vem de Começa/Termina do roteiro autoral; reordenar não muda este texto."""
    lines = []
    for member in data.members:
        variant = f" (variante “{member.variant_name}”)" if member.variant_name else ""
        if member.other_positions:
            lines.append(
                f"• {member.name}{variant}: manter a mesma identidade em todas as cenas com esta aparência."
            )
        for name, _positions in member.other_appearances:
            lines.append(
                f"• {member.name} tem outra aparência (“{name}”) em outras cenas: não usar aquela aparência aqui; "
                f"{_SAME[member.kind]}"
            )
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
    data = TemplateInput(data.block, data.aspect_ratio, members, data.previous, data.following, data.authored)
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
    frame_label: str = "Quadro inicial",
    heading: str | None = None,
) -> str:
    """Texto final, na ordem dos campos. Campo vazio aparece como “(a definir)”.

    ``video`` (padrão): todos os campos, menos o quadro inicial; as falas (pt-BR) só aparecem quando preenchidas.
    ``image``: o que serve a uma imagem parada — sem câmera, sem falas e sem duração; o quadro inicial entra no
    lugar da ação (se estiver vazio, fica a ação).
    ``frame``: o QUADRO (início ou fim) da cena como imagem parada, para o vídeo em Frames: como ``image``, mas com o
    enquadramento (o campo da câmera) e o instante no lugar da ação (``fields.still``, com o rótulo ``frame_label``).
    """
    span = f"{format_seconds_ptbr(start_us)}–{format_seconds_ptbr(end_us)} s"
    lines = [
        heading
        if heading is not None
        else f"{frame_label} da cena {position:02d} — {title} (imagem parada, um único instante; não é vídeo)"
        if mode == "frame"
        else f"Bloco {position:02d} — {title} ({span})"
    ]
    if essentials:  # itens que não podem faltar: vêm antes de tudo e com a descrição completa
        lines.append("Essencial nesta cena (não pode faltar nem mudar):")
        lines.extend(essentials)
    lines.extend(notes)  # imagens anexadas que são só apoio de identidade (de outra aparência)
    for name in TEXT_FIELDS:
        value = getattr(fields, name)
        if mode in ("image", "frame"):
            if name in ("dialogue", "still") or (name == "camera" and mode == "image"):
                continue
            if name == "action" and fields.still:
                name, value = "still", fields.still
        elif name == "still" or (name == "dialogue" and not value):
            continue
        label = FIELD_LABELS[name]
        if mode == "frame":
            label = {"still": frame_label, "camera": "Enquadramento"}.get(name, label)
        if value and "\n" in value:
            lines.append(f"{label}:\n{value}")
        else:
            lines.append(f"{label}: {value or '(a definir)'}")
    if mode not in ("image", "frame"):
        lines.append(f"{FIELD_LABELS['planned_duration_us']}: {_seconds(fields.planned_duration_us)}")
    return "\n".join(lines)


_ACTION_KEYS = (("onde", "onde:"), ("acontece", "o que acontece:"), ("comeca", "começa:"), ("termina", "termina:"),
                ("objetos", "objetos:"))  # fmt: skip


def action_parts(action: str) -> dict:
    """As partes do campo Ação como o estúdio o escreve (Onde, O que acontece, Começa, Termina, Atuação, Objetos)."""
    parts: dict = {"onde": "", "acontece": "", "comeca": "", "termina": "", "objetos": "", "atuacao": []}
    in_acting = False
    for raw in (action or "").splitlines():
        line = raw.strip()
        low = line.casefold()
        key = next((k for k, prefix in _ACTION_KEYS if low.startswith(prefix)), None)
        if key:
            parts[key] = line.split(":", 1)[1].strip()
            in_acting = False
        elif low.startswith("atuação:"):
            in_acting = True
        elif in_acting and line.startswith("•"):
            parts["atuacao"].append(line)
    return parts


def _beat(line: str, which: str) -> str:
    """“• Alba (lichia) [Menina]: o que se vê: A; B · emoção …” → “Alba (lichia) [Menina]: A” (ou B, no fim)."""
    body = line.lstrip("•").strip()
    if "o que se vê:" not in body:
        return ""
    who, seen = body.split("o que se vê:", 1)
    beats = [b.strip() for b in seen.split("·")[0].split(";") if b.strip()]
    if not beats:
        return ""
    return f"{who.strip().rstrip(':').strip()}: {beats[0] if which == 'inicio' else beats[-1]}"


def frame_moment(fields: PromptFields, which: str) -> str | None:
    """O instante do quadro (início ou fim), tirado do roteiro de produção da cena: o Quadro inicial do prompt, se
    preenchido; senão “Começa:”/“Termina:” da Ação, com onde, como cada um aparece nesse instante e os objetos.
    None = a Ação não traz esse instante."""
    if which == "inicio" and fields.still:
        return fields.still
    parts = action_parts(fields.action or "")
    moment = parts["comeca"] if which == "inicio" else parts["termina"]
    if not moment:
        return None
    lines = [moment]
    if parts["onde"]:
        lines.append(f"Onde: {parts['onde']}")
    # No início, como cada um aparece (o primeiro gesto de cada um); no fim, “Termina:” já diz o instante.
    beats = [b for b in (_beat(line, which) for line in parts["atuacao"]) if b] if which == "inicio" else []
    if beats:
        lines.append("Como cada um aparece neste instante:")
        lines.extend(f"• {b}" for b in beats)
    if parts["objetos"]:
        lines.append(f"Objetos: {parts['objetos']}")
    return "\n".join(lines)


def generation_heading(deps, mode: str = "video", frame_label: str = "Quadro inicial") -> str | None:
    """Cabeçalho do texto de geração (D-P2b). Obra autoral: sem número e sem tempo absoluto — só o título e a duração
    da cena, para que mudar a posição não mude o texto enviado. Projeto com vídeo: None (cabeçalho de sempre)."""
    if getattr(deps, "origin_kind", None) != "autoral":
        return None
    if mode == "frame":
        return f"{frame_label} da cena “{deps.block_title}” (imagem parada, um único instante; não é vídeo)"
    return f"Cena “{deps.block_title}” ({format_seconds_ptbr(deps.block_end_us - deps.block_start_us)} s)"


def assemble_for(
    fields: PromptFields,
    deps,
    *,
    mode: str = "video",
    essentials: list[str] | tuple[str, ...] = (),
    notes: list[str] | tuple[str, ...] = (),
    frame_label: str = "Quadro inicial",
) -> str:
    """Função única para os textos efetivamente enviados (vídeo, imagem, quadros, Elementos e tarefa da fila): monta
    pelas dependências gravadas, com o cabeçalho de ``generation_heading``."""
    return assemble_text(
        fields, deps.block_position, deps.block_title, deps.block_start_us, deps.block_end_us, mode=mode,
        essentials=essentials, notes=notes, frame_label=frame_label,
        heading=generation_heading(deps, mode, frame_label),
    )  # fmt: skip
