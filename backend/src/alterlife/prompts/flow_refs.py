"""Imagens de referência que vão ao Flow com o prompt: no máximo 3 por geração (o limite da modalidade em uso).

A escolha fica gravada na revisão do prompt (``PromptDependencies.flow_reference_ids``). Sem escolha manual vale a
escolha automática: uma imagem de cada personagem (na ordem do elenco), depois do cenário, depois dos objetos, e só
então as demais imagens, até 3. As outras imagens do elenco continuam na Biblioteca: não são apagadas nem
desligadas, só não vão nesta geração. Só as escolhidas precisam estar aprovadas para aprovar o prompt.
"""

from __future__ import annotations

from ..domain.library import EntityKind
from ..domain.prompts import CastVersion, FlowReference, PromptDependencies, ReferenceVersion

MAX_FLOW_REFERENCES = 3
ROLE_KIND = {EntityKind.CHARACTER: "Personagem", EntityKind.SETTING: "Cenário", EntityKind.PROP: "Objeto"}
_PRIORITY = {EntityKind.CHARACTER: 0, EntityKind.SETTING: 1, EntityKind.PROP: 2}


def role_label(cast: CastVersion) -> str:
    variant = f" ({cast.variant_name})" if cast.variant_name else ""
    return f"{ROLE_KIND.get(cast.entity_kind, 'Item')}: {cast.entity_name}{variant}"


def chosen_pairs(deps: PromptDependencies) -> tuple[list[tuple[CastVersion, ReferenceVersion]], bool]:
    """(imagens que vão ao Flow, se a escolha é automática)."""
    pairs = [(cast, ref) for cast in deps.cast for ref in cast.references]
    if deps.flow_reference_ids is not None:
        by_id = {ref.reference_id: (cast, ref) for cast, ref in pairs}
        return [by_id[i] for i in deps.flow_reference_ids if i in by_id][:MAX_FLOW_REFERENCES], False
    ordered = sorted(deps.cast, key=lambda c: _PRIORITY.get(c.entity_kind, 3))
    chosen: list[tuple[CastVersion, ReferenceVersion]] = []
    for cast in ordered:  # primeiro, uma imagem de cada item
        if cast.references and len(chosen) < MAX_FLOW_REFERENCES:
            chosen.append((cast, cast.references[0]))
    for cast in ordered:  # depois, as demais, se ainda houver lugar
        for ref in cast.references[1:]:
            if len(chosen) < MAX_FLOW_REFERENCES:
                chosen.append((cast, ref))
    return chosen, True


def flow_references(deps: PromptDependencies) -> tuple[list[FlowReference], bool]:
    pairs, automatic = chosen_pairs(deps)
    return [
        FlowReference(
            reference_id=ref.reference_id, reference_revision=ref.reference_revision, asset_id=ref.asset_id,
            sha256=ref.sha256, caption=ref.caption, entity_id=cast.entity_id, entity_name=cast.entity_name,
            entity_kind=cast.entity_kind, variant_name=cast.variant_name, role_label=role_label(cast),
        )
        for cast, ref in pairs
    ], automatic  # fmt: skip


def carry_selection(old: PromptDependencies, new: PromptDependencies) -> PromptDependencies:
    """Ao atualizar as versões, mantém a escolha manual (só o que ainda existe no elenco)."""
    if old.flow_reference_ids is None:
        return new
    present = {ref.reference_id for cast in new.cast for ref in cast.references}
    return new.model_copy(update={"flow_reference_ids": [i for i in old.flow_reference_ids if i in present]})
