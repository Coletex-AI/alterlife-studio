"""Imagens de referência que vão ao Flow com o prompt e os itens essenciais da cena.

A escolha fica gravada na revisão do prompt (``PromptDependencies.flow_reference_ids``), em ordem, até
``SELECTION_CEILING``. O limite de cada operação/modelo (imagem 3; vídeo sem máximo conhecido, com o confirmado por
modelo) é aplicado na EXPORTAÇÃO, que lista o que ficou de fora — nada é cortado em silêncio
(``domain/flow_capabilities.py``).

Sem escolha manual vale a escolha automática, por importância narrativa: primeiro uma imagem de cada item marcado
como ESSENCIAL na cena (ex.: o cartaz que dispara a história), depois uma de cada personagem, do cenário e dos
objetos, e só então as demais, até ``AUTO_SIZE`` (o maior número confirmado em qualquer operação). Essenciais nunca ficam fora
da escolha automática, mesmo que passem desse número. As outras imagens continuam na Biblioteca.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..domain.flow_capabilities import CAPABILITIES
from ..domain.library import EntityKind
from ..domain.prompts import CastVersion, FlowReference, PromptDependencies, PromptFields, ReferenceVersion

# O maior número confirmado em QUALQUER operação (imagem: 6, em 03/10/2026). Antes era o do vídeo (4): numa cena com
# 5 personagens, o quinto e o cenário ficavam fora do quadro inicial. O limite de cada operação continua na exportação.
AUTO_SIZE = max(c.confirmed_references for c in CAPABILITIES)
ROLE_KIND = {EntityKind.CHARACTER: "Personagem", EntityKind.SETTING: "Cenário", EntityKind.PROP: "Objeto"}
_PRIORITY = {EntityKind.CHARACTER: 0, EntityKind.SETTING: 1, EntityKind.PROP: 2}


def role_label(cast: CastVersion, essential: bool = False, ref: ReferenceVersion | None = None) -> str:
    if ref is not None and ref.scope == "principal":  # imagem de outra aparência: nunca como a imagem desta
        return (
            f"Apoio de identidade: {cast.entity_name} — imagem da aparência principal, não da aparência "
            f"“{cast.variant_name}” (use só rosto, cores e acabamento)"
        )
    variant = f" ({cast.variant_name})" if cast.variant_name else ""
    return f"{ROLE_KIND.get(cast.entity_kind, 'Item')}{' essencial' if essential else ''}: {cast.entity_name}{variant}"


def essential_ids(deps: PromptDependencies) -> list[str]:
    present = {c.entity_id for c in deps.cast}
    return [i for i in (deps.essential_entity_ids or []) if i in present]


def _usable(cast: CastVersion, manual: bool) -> list[ReferenceVersion]:
    """Imagens que podem ir ao Flow por este item. A da própria aparência vem primeiro; a principal de um item numa
    outra aparência só vai como apoio de identidade — na escolha automática, só quando não há imagem própria e a
    decisão não a retirou (sem decisão ela continua visível, mas o prompt não aprova)."""
    own = [r for r in cast.references if r.scope != "principal"]
    support = [r for r in cast.references if r.scope == "principal"]
    if cast.support is not None and cast.support.decision in ("remover", "preparar"):
        support = []
    if own and not manual:
        return own
    return [*own, *support]


def chosen_pairs(deps: PromptDependencies) -> tuple[list[tuple[CastVersion, ReferenceVersion]], bool]:
    """(imagens escolhidas, em ordem; se a escolha é automática)."""
    if deps.flow_reference_ids is not None:
        by_id = {ref.reference_id: (cast, ref) for cast in deps.cast for ref in _usable(cast, manual=True)}
        return [by_id[i] for i in deps.flow_reference_ids if i in by_id], False
    essentials = essential_ids(deps)
    essential_cast = [c for i in essentials for c in deps.cast if c.entity_id == i]
    others = sorted(
        (c for c in deps.cast if c.entity_id not in essentials), key=lambda c: _PRIORITY.get(c.entity_kind, 3)
    )
    usable = {id(c): _usable(c, manual=False) for c in deps.cast}
    chosen: list[tuple[CastVersion, ReferenceVersion]] = []
    for cast in essential_cast:  # essenciais entram sempre
        if usable[id(cast)]:
            chosen.append((cast, usable[id(cast)][0]))
    for cast in others:  # depois, uma imagem de cada item
        if usable[id(cast)] and len(chosen) < AUTO_SIZE:
            chosen.append((cast, usable[id(cast)][0]))
    for cast in [*essential_cast, *others]:  # e as demais, se ainda houver lugar
        for ref in usable[id(cast)][1:]:
            if len(chosen) < AUTO_SIZE:
                chosen.append((cast, ref))
    return chosen, True


def support_lines(deps: PromptDependencies) -> list[str]:
    """Linhas do texto que avisam o modelo: a imagem anexada de um personagem é de outra aparência (só apoio)."""
    seen: list[str] = []
    lines: list[str] = []
    for cast, ref in chosen_pairs(deps)[0]:
        if ref.scope == "principal" and cast.entity_id not in seen:
            seen.append(cast.entity_id)
            lines.append(
                f"Imagem de apoio de {cast.entity_name}: a imagem anexada é da aparência principal, não da aparência "
                f"“{cast.variant_name}”. Use dela só rosto, cores e acabamento; idade, roupa, estatura e proporções "
                "seguem a Identidade acima."
            )
    return lines


def flow_references(deps: PromptDependencies) -> tuple[list[FlowReference], bool]:
    pairs, automatic = chosen_pairs(deps)
    essentials = set(essential_ids(deps))
    return [
        FlowReference(
            reference_id=ref.reference_id, reference_revision=ref.reference_revision, asset_id=ref.asset_id,
            sha256=ref.sha256, caption=ref.caption, entity_id=cast.entity_id, entity_name=cast.entity_name,
            entity_kind=cast.entity_kind, variant_name=cast.variant_name,
            role_label=role_label(cast, cast.entity_id in essentials, ref), essential=cast.entity_id in essentials,
            use="apoio_identidade" if ref.scope == "principal" else "aparencia",
        )
        for cast, ref in pairs
    ], automatic  # fmt: skip


def _unusable_reason(deps: PromptDependencies, reference_id: str) -> str | None:
    """Por que uma imagem escolhida não pode ir ao Flow por esta cena (None = pode)."""
    for cast in deps.cast:
        for ref in cast.references:
            if ref.reference_id != reference_id:
                continue
            if any(r.reference_id == reference_id for r in _usable(cast, manual=True)):
                return None
            decision = {"remover": "retirada", "preparar": "à espera da imagem certa (preparar)"}.get(
                cast.support.decision if cast.support else "", "não utilizável"
            )
            return f"a imagem principal de “{cast.entity_name}” está {decision} na aparência “{cast.variant_name}”"
    return "a imagem não está mais no elenco desta cena (nas versões usadas pelo roteiro)"


def video_selection(
    deps: PromptDependencies,
) -> tuple[list[tuple[CastVersion, ReferenceVersion]], list[str]]:
    """Vídeo em Elementos: (imagens escolhidas que vão junto do quadro inicial, em ordem; pendências com o motivo).

    Nada é retirado nem trocado sozinho: uma imagem escolhida que deixou de existir ou de ser utilizável vira
    pendência (o pacote de vídeo deixa a cena de fora até a pessoa revisar a escolha)."""
    by_id = {ref.reference_id: (cast, ref) for cast in deps.cast for ref in _usable(cast, manual=True)}
    pairs: list[tuple[CastVersion, ReferenceVersion]] = []
    problems: list[str] = []
    for i in deps.video_reference_ids or []:
        if i in by_id:
            pairs.append(by_id[i])
        else:
            problems.append(f"Imagem escolhida para o vídeo ({i[:8]}…): {_unusable_reason(deps, i)}.")
    return pairs, problems


def video_references(deps: PromptDependencies) -> list[FlowReference]:
    essentials = set(essential_ids(deps))
    return [
        FlowReference(
            reference_id=ref.reference_id, reference_revision=ref.reference_revision, asset_id=ref.asset_id,
            sha256=ref.sha256, caption=ref.caption, entity_id=cast.entity_id, entity_name=cast.entity_name,
            entity_kind=cast.entity_kind, variant_name=cast.variant_name,
            role_label=role_label(cast, cast.entity_id in essentials, ref), essential=cast.entity_id in essentials,
            use="apoio_identidade" if ref.scope == "principal" else "aparencia",
        )
        for cast, ref in video_selection(deps)[0]
    ]  # fmt: skip


def missing_essentials(deps: PromptDependencies) -> list[CastVersion]:
    """Essenciais sem nenhuma imagem na escolha (vão só pelo texto)."""
    chosen = {cast.entity_id for cast, _ in chosen_pairs(deps)[0]}
    return [
        c for i in essential_ids(deps) for c in deps.cast if c.entity_id == i and c.entity_id not in chosen
    ]


# Escolha padrão das imagens do VÍDEO (Elementos), como regra do agente (F2-21). Só é proposta quando a cena não tem
# escolha; é aplicada por ação explícita, que grava revisão nova em rascunho com autor "regra do agente". Nunca troca
# uma escolha existente e nunca é aplicada sozinha na exportação.
DEFAULT_VIDEO_RULE = "essenciais-v1"
DEFAULT_VIDEO_RULE_LABEL = (
    "Escolha padrão (regra do agente): os essenciais com imagem da própria aparência, depois os essenciais só com a "
    "imagem principal (apoio de identidade), na ordem do elenco, uma imagem por item, até o limite do modelo (o "
    "Quadro A conta)."
)
AGENT_RULE_ACTOR = "regra do agente (escolha padrão)"


@dataclass(frozen=True)
class DefaultVideoChoice:
    """(item, imagem, motivo) que entram, os que ficam fora pelo limite e as pendências (essencial sem imagem)."""

    chosen: list[tuple[CastVersion, ReferenceVersion, str]]
    left_out: list[tuple[CastVersion, ReferenceVersion, str]]
    pending: list[str]


def default_video_choice(deps: PromptDependencies, limit: int | None = None) -> DefaultVideoChoice:
    """Escolha padrão determinística das imagens que vão JUNTO do Quadro A (``limit`` = extras cabíveis; None = sem
    corte). Ordem: essenciais com imagem da própria aparência; depois essenciais só com a principal; empate pela
    ordem do elenco. Essencial sem imagem utilizável fica como pendência, com o motivo."""
    essentials = set(essential_ids(deps))
    own: list[tuple[CastVersion, ReferenceVersion, str]] = []
    support: list[tuple[CastVersion, ReferenceVersion, str]] = []
    pending: list[str] = []
    seen: set[str] = set()
    for cast in deps.cast:
        if cast.entity_id not in essentials or cast.entity_id in seen:
            continue
        seen.add(cast.entity_id)
        usable = _usable(cast, manual=False)
        if not usable:
            pending.append(
                f"“{cast.entity_name}” é essencial e não tem imagem utilizável nesta cena: vai só pelo texto (e pelo "
                "Quadro A)."
            )
        elif usable[0].scope != "principal":
            own.append((cast, usable[0], "essencial com imagem da própria aparência"))
        else:
            support.append((cast, usable[0], "essencial só com a imagem principal (apoio de identidade)"))
    ordered = [*own, *support]
    if limit is None:
        return DefaultVideoChoice(ordered, [], pending)
    return DefaultVideoChoice(ordered[:limit], ordered[limit:], pending)


def essential_lines(deps: PromptDependencies, fields: PromptFields) -> list[str]:
    """Linhas do texto exportado que garantem os itens essenciais (com a descrição deles da Identidade)."""
    lines: list[str] = []
    identity = fields.identity.splitlines()
    for cast in (c for i in essential_ids(deps) for c in deps.cast if c.entity_id == i):
        described = next((line.strip() for line in identity if cast.entity_name in line), "")
        kind = ROLE_KIND.get(cast.entity_kind, "Item").lower()
        lines.append(described or f"• {cast.entity_name} ({kind}): como descrito na Identidade.")
    return lines


def carry_selection(old: PromptDependencies, new: PromptDependencies) -> PromptDependencies:
    """Ao atualizar as versões, mantém a escolha manual e os essenciais (só o que ainda existe no elenco)."""
    present_refs = {ref.reference_id for cast in new.cast for ref in cast.references}
    present_cast = {cast.entity_id for cast in new.cast}
    update: dict[str, object] = {}
    if old.flow_reference_ids is not None:
        update["flow_reference_ids"] = [i for i in old.flow_reference_ids if i in present_refs]
    if old.essential_entity_ids:
        update["essential_entity_ids"] = [i for i in old.essential_entity_ids if i in present_cast]
    if old.video_reference_ids is not None:
        # A escolha do vídeo fica como está: o que deixou de existir vira pendência visível (video_selection).
        update["video_reference_ids"] = list(old.video_reference_ids)
    return new.model_copy(update=update) if update else new


FRAME_LABELS = {"inicio": "Quadro inicial", "fim": "Quadro final"}


def frame_text(prompt, which: str) -> tuple[str, list[str]]:
    """Texto do QUADRO (início ou fim) da cena como imagem parada, a partir do prompt aprovado (sem cadastro novo).

    Devolve (texto, avisos). O instante vem do Quadro inicial do prompt (se preenchido) ou de “Começa:”/“Termina:”
    da Ação; o enquadramento vem do campo da câmera; quem aparece e as imagens de apoio, do elenco do prompt.
    """
    from .template import assemble_for, frame_moment  # noqa: PLC0415 - evita ciclo

    fields = prompt.fields
    warnings: list[str] = []
    moment = frame_moment(fields, which)
    if moment is None:
        moment = fields.action
        warnings.append(
            f"A Ação do prompt não traz “{'Começa' if which == 'inicio' else 'Termina'}:”: o quadro usa a ação inteira. "
            "Preencha o Quadro inicial no prompt para fixar o instante."
        )
    elif which == "inicio" and not fields.still:
        warnings.append(
            "O campo Quadro inicial do prompt está vazio: o instante veio de “Começa:” da Ação (preencha o campo, numa "
            "revisão do prompt, para fixar o texto)."
        )
    deps = prompt.dependencies
    text = assemble_for(
        fields.model_copy(update={"still": moment}),
        deps,
        mode="frame",
        essentials=essential_lines(deps, fields),
        notes=support_lines(deps),
        frame_label=FRAME_LABELS[which],
    )
    return text, warnings
