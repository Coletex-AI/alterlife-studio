"""Prompts revisáveis por bloco: rascunho determinístico, edição, versões exatas, dependências e aprovação.

Regras:
- cada revisão do prompt guarda as versões exatas de tudo o que usou (bloco, itens do elenco, variantes e
  imagens) e o texto montado; o histórico é imutável;
- a aprovação vale para a revisão exata **enquanto** essas dependências continuarem nas mesmas versões e
  aprovadas. Se algo de que o prompt depende muda (ou deixa de estar aprovado), a aprovação fica
  desatualizada — sem apagar nada. Prompts que não usam o que mudou não são afetados;
- para aprovar, o bloco, cada item, variante e imagem usados precisam estar aprovados e os campos
  essenciais preenchidos;
- editar campos não troca as versões usadas: “Atualizar para as versões atuais” é uma ação explícita.
"""

from __future__ import annotations

import json
import re
import sqlite3
import uuid
from contextlib import nullcontext
from dataclasses import dataclass, field, replace

from ..authored.origin import project_origin
from ..domain.errors import InvalidOperation, NotFound, RevisionConflict
from ..domain.flow_capabilities import SELECTION_CEILING, capability
from ..domain.library import KIND_LABELS
from ..domain.models import BlockView, Decision, DecisionInfo, ReviewInfo, ReviewState, SubjectType
from ..domain.prompts import (
    ALL_FIELDS,
    FIELD_LABELS,
    REQUIRED_FOR_APPROVAL,
    AdaptationOverview,
    ApprovalBlocker,
    BlockAdaptation,
    BlockPromptEntry,
    CastBrief,
    CastVersion,
    CastVersionRef,
    DependencyChange,
    DoubtDecision,
    DurationDecision,
    EssentialsUpdate,
    FlowReferencesUpdate,
    LibraryOverview,
    PromptCreate,
    PromptDependencies,
    PromptFields,
    PromptFieldsPatch,
    PromptRefresh,
    PromptRevisionEntry,
    PromptsBoard,
    PromptsOverview,
    PromptView,
    ReferenceVersion,
    VideoReferenceCandidate,
    VideoReferenceChoice,
    VideoReferenceDefault,
    VideoReferencesDefaultApply,
    VideoReferencesUpdate,
)
from ..domain.revisions import check_item_decision, check_revision, derive_item_review, is_repeated_decision
from ..domain.speech_budget import production_lines, speech_budget
from ..library.ages import age_conflict
from ..library.appearance_refs import SHORT as APPEARANCE_SHORT
from ..library.appearance_refs import load_decisions as load_appearance_decisions
from ..library.appearance_refs import needs_decision, support_for
from ..library.queries import LibraryData, blocks_by_entity_variant, cast_members, load_library
from ..storage.approvals import decision_summary, insert_decision
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history
from ..storyboard.content import content_revisions
from ..storyboard.queries import active_blocks, build_state, decisions_by_subject, project_row
from .flow_refs import (
    AGENT_RULE_ACTOR,
    DEFAULT_VIDEO_RULE,
    DEFAULT_VIDEO_RULE_LABEL,
    carry_selection,
    chosen_pairs,
    default_video_choice,
    essential_ids,
    essential_lines,
    flow_references,
    missing_essentials,
    role_label,
    support_lines,
    video_references,
    video_selection,
)
from .template import (
    TEMPLATE_VERSION,
    TemplateBlock,
    TemplateInput,
    TemplateMember,
    assemble_for,
    draft_fields,
    retitle_neighbors,
)

# Instrução do modelo padrão que contradiz falas geradas no vídeo.
NO_VOICE = re.compile(r"sem\s+voz\s+gerada", re.IGNORECASE)
STATE_WORDS = {
    ReviewState.NEEDS_REVIEW: "precisa revisar",
    ReviewState.DRAFT: "rascunho",
    ReviewState.APPROVED: "aprovado",
    ReviewState.REJECTED: "rejeitado",
    ReviewState.STALE: "aprovação desatualizada",
}


# ------------------------------------------------------------------ contexto de leitura


SPEC_FIELDS = ("identity", "style")  # campos que o modelo escreve a partir das fichas da Biblioteca
# Propostas pela leitura escrevem esses campos com o próprio modelo.
READING_AGENT = "Estúdio — pela leitura narrativa"
# Propostas e revisões pelo roteiro autoral escrevem os campos do roteiro com o próprio modelo (D-P3).
AUTHORED_AGENT = "Estúdio — pelo roteiro autoral"
# Dependências que só dizem a posição da cena (mudam numa revisão retimed sem mudar o conteúdo).
POSITIONAL_DEPS = {"block_revision", "block_position", "block_start_us", "block_end_us"}


def template_owned(conn: sqlite3.Connection, prompt_id: str, field_name: str) -> bool:
    """O campo só foi escrito pelo modelo do estúdio: gerado, trocado por uma proposta PELA LEITURA (que escreve esse
    campo com o próprio modelo) ou atualizado a partir das fichas. Edição humana, proposta de agente ou outra
    atualização contam como direção."""
    rows = conn.execute(
        "SELECT change_kind, changed_fields_json, provenance_json FROM prompt_revisions WHERE prompt_id = ?",
        (prompt_id,),
    ).fetchall()

    def by_model(row: sqlite3.Row) -> bool:
        provenance = json.loads(row["provenance_json"] or "{}")
        if row["change_kind"] in ("generated", "regenerated"):
            return field_name not in provenance.get(
                "human_fields", []
            )  # campo escrito por quem criou o prompt
        if row["change_kind"] == "proposal_accepted" and provenance.get("agent") in (
            READING_AGENT,
            AUTHORED_AGENT,
        ):
            return True
        if row["change_kind"] == "authored_script":  # campos escritos pelo modelo a partir do roteiro autoral
            return True
        return field_name in provenance.get("from_fichas", [])

    return not any(
        field_name in json.loads(r["changed_fields_json"] or "[]") for r in rows if not by_model(r)
    )


def sync_from_fichas(
    conn: sqlite3.Connection, prompt_id: str, fields: PromptFields, template: PromptFields
) -> list[str]:
    """Identidade e Estilo que só o modelo escreveu (nunca editados) seguem as fichas atuais; senão o texto continuaria
    com a ficha antiga (ex.: uma idade tirada da identidade). Nunca esvazia um campo: sem nada das fichas, fica o texto
    atual. Mesma regra no refresh ``keep_fields`` e na aprovação do roteiro autoral."""
    return [
        name
        for name in SPEC_FIELDS
        if getattr(template, name)
        and getattr(template, name) != getattr(fields, name)
        and template_owned(conn, prompt_id, name)
    ]


# O que o modelo usa de cada item para escrever cada campo (prompts/template.py: _identity e _style).
_ENTITY_SOURCES = {"identity": ("kind", "name", "identity_spec"), "style": ("name", "style_spec")}
_VARIANT_SOURCES = {"identity": ("name", "variant_spec")}


def _snapshot_at(
    conn: sqlite3.Connection, table: str, key: str, item_id: str, revision: int | None
) -> dict | None:
    row = conn.execute(
        f"SELECT snapshot_json FROM {table} WHERE {key} = ? AND revision = ?",  # noqa: S608 - nomes fixos
        (item_id, revision),
    ).fetchone()
    return json.loads(row["snapshot_json"]) if row else None


def cast_specs(conn: sqlite3.Connection, deps: PromptDependencies) -> dict[str, tuple[str, str | None]]:
    """(descrição base, descrição da variante ou None sem variante) de cada item do elenco, nas revisões que o roteiro
    gravou. Só leitura; usada pela conferência do pacote (base × variante, F2-25)."""
    out: dict[str, tuple[str, str | None]] = {}
    for c in deps.cast:
        entity = _snapshot_at(conn, "library_entity_revisions", "entity_id", c.entity_id, c.entity_revision) or {}
        variant = (
            _snapshot_at(conn, "library_variant_revisions", "variant_id", c.variant_id, c.variant_revision) or {}
            if c.variant_id
            else None
        )
        out[c.entity_id] = (
            entity.get("identity_spec") or "", None if variant is None else (variant.get("variant_spec") or "")
        )
    return out


def _fields_touched(before: dict | None, after: dict | None, sources: dict[str, tuple[str, ...]]) -> set[str]:
    """Campos cujo texto do modelo muda entre as duas versões do item (sem uma delas: todos, por cautela)."""
    if before is None or after is None:
        return set(sources)
    return {name for name, keys in sources.items() if any(before.get(k) != after.get(k) for k in keys)}


def cast_revised(recorded: PromptDependencies, current: PromptDependencies) -> bool:
    """Algum item do elenco gravado tem revisão nova de ficha ou da mesma aparência."""
    before = {c.entity_id: c for c in recorded.cast}
    return any(
        (r := before.get(c.entity_id)) is not None
        and (r.entity_revision != c.entity_revision
             or (c.variant_id and r.variant_id == c.variant_id and r.variant_revision != c.variant_revision))
        for c in current.cast
    )  # fmt: skip


def hold_unreconciled(
    conn: sqlite3.Connection, prompt_id: str, recorded: PromptDependencies, current: PromptDependencies
) -> PromptDependencies:
    """M1: a revisão nova de uma ficha ou aparência só entra nas dependências se o texto acompanha. Se ela muda o que
    o modelo escreveria num campo editado pela direção (Identidade ou Estilo), esse item fica com a revisão gravada: a
    mudança continua visível e bloqueando até o refresh explícito, que mantém a edição. Mudança que não mexe no texto
    de nenhum campo editado (ex.: só as notas da ficha) entra normalmente. Fora daqui (refresh), nada muda."""
    edited = {name for name in SPEC_FIELDS if not template_owned(conn, prompt_id, name)}
    if not edited:
        return current
    before = {c.entity_id: c for c in recorded.cast}
    cast = []
    for c in current.cast:
        r, keep = before.get(c.entity_id), {}
        if r is not None and r.entity_revision != c.entity_revision:
            touched = _fields_touched(
                _snapshot_at(conn, "library_entity_revisions", "entity_id", c.entity_id, r.entity_revision),
                _snapshot_at(conn, "library_entity_revisions", "entity_id", c.entity_id, c.entity_revision),
                _ENTITY_SOURCES,
            )
            if touched & edited:
                keep["entity_revision"] = r.entity_revision
        if (
            r is not None
            and c.variant_id
            and r.variant_id == c.variant_id
            and r.variant_revision != c.variant_revision
        ):
            touched = _fields_touched(
                _snapshot_at(
                    conn, "library_variant_revisions", "variant_id", c.variant_id, r.variant_revision
                ),
                _snapshot_at(
                    conn, "library_variant_revisions", "variant_id", c.variant_id, c.variant_revision
                ),
                _VARIANT_SOURCES,
            )
            if touched & edited:
                keep["variant_revision"] = r.variant_revision
        cast.append(c.model_copy(update=keep) if keep else c)
    return current.model_copy(update={"cast": cast})


@dataclass
class _Context:
    project: sqlite3.Row
    blocks: list[BlockView]
    block_by_id: dict[str, BlockView]
    library: LibraryData
    frames: dict[str, int]
    decisions: dict[tuple[str, str], list[DecisionInfo]]
    adapted: bool = (
        False  # projeto com adaptação: os títulos de cena (da leitura do original) já saem pelo glossário
    )
    appearance_decisions: dict = field(
        default_factory=dict
    )  # (item, aparência) → decisão sobre a imagem principal
    origin: str = "video"  # video | autoral | vazio
    content_revisions: dict = field(default_factory=dict)  # bloco → revisão de conteúdo (A2)


def _context(conn: sqlite3.Connection, project_id: str) -> _Context:
    from ..adaptation.service import load_adaptation, production_titles  # noqa: PLC0415 - evita ciclo

    project = project_row(conn, project_id)
    decisions = decisions_by_subject(conn, project_id)
    blocks = build_state(conn, project).blocks
    # Adaptação: o título da cena vem da leitura do original; no texto de geração (cabeçalho, vizinhos na
    # continuidade) e no pacote ele sai pelo glossário. A leitura e o título da cena não mudam.
    titles = production_titles(conn, project_id, {b.id: b.title for b in blocks})
    blocks = [b.model_copy(update={"title": titles[b.id]}) for b in blocks]
    adaptation = load_adaptation(conn, project_id)
    library = load_library(conn, project_id, decisions=decisions, blocks=active_blocks(conn, project_id))
    frames = {
        row["id"]: row["source_time_us"]
        for row in conn.execute(
            "SELECT id, source_time_us FROM assets WHERE project_id = ? AND kind = 'observed_frame'",
            (project_id,),
        )
    }
    return _Context(
        project=project,
        blocks=blocks,
        block_by_id={b.id: b for b in blocks},
        library=library,
        frames=frames,
        decisions=decisions,
        adapted=adaptation is not None,
        appearance_decisions=load_appearance_decisions(conn, project_id),
        origin=project_origin(conn, project_id),
        content_revisions=content_revisions(conn, project_id),
    )


def _current_cast(ctx: _Context, block_id: str) -> list[CastVersion]:
    return [
        CastVersion(
            entity_id=m.entity_id,
            entity_revision=m.entity_revision,
            entity_kind=m.kind,
            entity_name=m.name,
            variant_id=m.variant_id,
            variant_revision=m.variant_revision,
            variant_name=m.variant_name,
            references=[
                ReferenceVersion(
                    reference_id=r.id,
                    reference_revision=r.revision,
                    asset_id=r.asset_id,
                    sha256=ctx.library.assets[r.asset_id]["sha256"],
                    caption=r.caption,
                    scope="aparencia"
                    if m.variant_id is None or r.variant_id == m.variant_id
                    else "principal",
                )
                # A imagem da própria aparência vem antes da principal (que, nela, é só apoio de identidade).
                for r in sorted(
                    m.references, key=lambda r: m.variant_id is not None and r.variant_id != m.variant_id
                )
            ],
            support=_support(ctx, m.entity_id, m.variant_id),
        )
        for m in cast_members(ctx.library, block_id)
    ]


def _support(ctx: _Context, entity_id: str, variant_id: str | None):
    """Aparência sem imagem própria e com imagem principal: a decisão vigente sobre a principal (ou nenhuma)."""
    principal = needs_decision(ctx.library, entity_id, variant_id)
    return support_for(ctx.appearance_decisions, entity_id, variant_id, principal) if principal else None


def _with_scopes(ctx: _Context, deps: PromptDependencies) -> PromptDependencies:
    """Revisões antigas não registravam de que aparência era cada imagem: completa pela Biblioteca (só leitura)."""
    if all(r.scope is not None for c in deps.cast for r in c.references):
        return deps

    def scope(cast: CastVersion, ref: ReferenceVersion) -> ReferenceVersion:
        if ref.scope is not None:
            return ref
        row = ctx.library.references.get(ref.reference_id)
        own = cast.variant_id is None or row is None or row["variant_id"] == cast.variant_id
        return ref.model_copy(update={"scope": "aparencia" if own else "principal"})

    cast = [c.model_copy(update={"references": [scope(c, r) for r in c.references]}) for c in deps.cast]
    return deps.model_copy(update={"cast": cast})


def _dependencies(ctx: _Context, block: BlockView, cast: list[CastVersion]) -> PromptDependencies:
    return PromptDependencies(
        block_id=block.id,
        block_revision=block.revision,
        block_position=block.position,
        block_title=block.title,
        block_start_us=block.source_start_us,
        block_end_us=block.source_end_us,
        cast=cast,
        composition_frame_id=block.frame_asset_ids[0] if block.frame_asset_ids else None,
        block_content_revision=ctx.content_revisions.get(block.id, block.revision),
        origin_kind="autoral" if ctx.origin == "autoral" else None,
    )


def _template_input(ctx: _Context, block: BlockView) -> TemplateInput:
    by_variant = blocks_by_entity_variant(ctx.library)
    members = []
    for member in cast_members(ctx.library, block.id):
        entity = ctx.library.entities[member.entity_id]
        variant = ctx.library.variants.get(member.variant_id) if member.variant_id else None
        members.append(
            TemplateMember(
                kind=member.kind,
                name=member.name,
                identity_spec=entity["identity_spec"],
                style_spec=entity["style_spec"],
                variant_name=variant["name"] if variant else None,
                variant_spec=variant["variant_spec"] if variant else None,
                other_positions=tuple(
                    p
                    for p in by_variant.get(member.entity_id, {}).get(member.variant_id, [])
                    if p != block.position
                ),
                other_appearances=tuple(
                    (
                        ctx.library.variants[v]["name"]
                        if v and v in ctx.library.variants
                        else "aparência principal",
                        tuple(ps),
                    )
                    for v, ps in by_variant.get(member.entity_id, {}).items()
                    if v != member.variant_id and ps
                ),
            )
        )
    index = block.position - 1
    previous = ctx.blocks[index - 1] if index > 0 else None
    following = ctx.blocks[index + 1] if index + 1 < len(ctx.blocks) else None
    frame_id = block.frame_asset_ids[0] if block.frame_asset_ids else None
    # Adaptação (projeto derivado): o frame e a observação do original não vão ao pacote nem ao texto de geração.
    adapted = bool(ctx.project["derived_from_project_id"])
    return TemplateInput(
        block=TemplateBlock(
            position=block.position,
            title=block.title,
            start_us=block.source_start_us,
            end_us=block.source_end_us,
            observed_visual="" if adapted else block.observed_visual,
            frame_time_us=ctx.frames.get(frame_id) if frame_id and not adapted else None,
        ),
        aspect_ratio=ctx.project["aspect_ratio"],
        members=tuple(members),
        previous=(previous.position, previous.title) if previous else None,
        following=(following.position, following.title) if following else None,
        authored=ctx.origin == "autoral",
    )


def _check_cast_versions(given: list[CastVersionRef], current: list[CastVersion]) -> None:
    def key(entity_id: str, revision: int, variant_id: str | None, variant_revision: int | None):
        return (entity_id, revision, variant_id or "", variant_revision or 0)

    wanted = sorted(key(g.entity_id, g.entity_revision, g.variant_id, g.variant_revision) for g in given)
    have = sorted(key(c.entity_id, c.entity_revision, c.variant_id, c.variant_revision) for c in current)
    if wanted != have:
        raise RevisionConflict(
            "O elenco do bloco ou as versões dos itens mudaram desde que a tela foi aberta. Nada foi gravado; "
            "recarregue para ver as versões atuais.",
            code="cast_changed",
        )


# ------------------------------------------------------------------ dependências e bloqueios


def _entity_label(cast: CastVersion) -> str:
    return f"{KIND_LABELS[cast.entity_kind]} “{cast.entity_name}”"


def _neighbor_titles(ctx: _Context) -> dict[int, str]:
    return {b.position: b.title for b in ctx.blocks}


def _changes(ctx: _Context, deps: PromptDependencies, fields: PromptFields) -> list[DependencyChange]:
    changes: list[DependencyChange] = []
    block = ctx.block_by_id.get(deps.block_id)
    if block is None:
        changes.append(
            DependencyChange(
                kind="block",
                subject_id=deps.block_id,
                label=f"Bloco {deps.block_position:02d}",
                recorded_revision=deps.block_revision,
                message="o bloco foi unido a outro ou não existe mais no storyboard",
            )
        )
    elif (current_content := ctx.content_revisions.get(block.id, block.revision)) != (
        recorded_content := deps.block_content_revision or deps.block_revision
    ):
        # A2: conteúdo gravado × conteúdo atual (revisão só de posição, “retimed”, não conta). Nos projetos com vídeo
        # as duas são a revisão real, como sempre.
        changes.append(
            DependencyChange(
                kind="block",
                subject_id=block.id,
                label=f"Bloco {block.position:02d}",
                recorded_revision=recorded_content,
                current_revision=current_content,
                message=f"mudou da revisão {recorded_content} para a {current_content} no storyboard",
            )
        )
    elif ctx.adapted:  # o glossário mudou depois desta revisão: o título no texto de geração também muda
        if block.title != deps.block_title:
            changes.append(
                DependencyChange(
                    kind="block",
                    subject_id=block.id,
                    label=f"Título do bloco {block.position:02d}",
                    message=f"pelo glossário da adaptação, passa a ser “{block.title}”",
                )
            )
        retitled = retitle_neighbors(fields.continuity, _neighbor_titles(ctx))
        if retitled != fields.continuity:
            new = [line for line in retitled.splitlines() if line not in fields.continuity.splitlines()]
            changes.append(
                DependencyChange(
                    kind="block",
                    subject_id=block.id,
                    label="Continuidade",
                    message="pelo glossário da adaptação, o título do vizinho passa a ser: " + " ".join(new),
                )
            )
    removed_entities: set[str] = set()
    removed_variants: set[str] = set()
    library = ctx.library
    for cast in deps.cast:  # decisão sobre a imagem principal numa aparência sem imagem própria
        if cast.entity_id not in library.entities or (
            cast.variant_id and cast.variant_id not in library.variants
        ):
            continue
        now = _support(ctx, cast.entity_id, cast.variant_id)
        current = now.decision if now else None
        recorded = cast.support.decision if cast.support else None
        # Só conta se esta revisão leva a imagem principal (sem imagem nenhuma, é “imagem nova”, como sempre).
        if now is not None and current != recorded and any(r.scope == "principal" for r in cast.references):
            changes.append(
                DependencyChange(
                    kind="variant",
                    subject_id=cast.variant_id,
                    label=f"Imagem de “{cast.entity_name}” na aparência “{cast.variant_name}”",
                    message=f"decisão sobre a imagem principal: {APPEARANCE_SHORT[now.decision]} ({now.actor})",
                )
            )
    for cast in deps.cast:
        entity = library.entities.get(cast.entity_id)
        if entity is None:
            removed_entities.add(cast.entity_id)
            changes.append(
                DependencyChange(
                    kind="entity",
                    subject_id=cast.entity_id,
                    label=_entity_label(cast),
                    recorded_revision=cast.entity_revision,
                    message="foi removido da biblioteca",
                )
            )
            continue
        if entity["revision"] != cast.entity_revision:
            changes.append(
                DependencyChange(
                    kind="entity",
                    subject_id=cast.entity_id,
                    label=_entity_label(cast),
                    recorded_revision=cast.entity_revision,
                    current_revision=entity["revision"],
                    message=f"mudou da revisão {cast.entity_revision} para a {entity['revision']}",
                )
            )
        if cast.variant_id:
            label = f"Variante “{cast.variant_name}” de “{cast.entity_name}”"
            variant = library.variants.get(cast.variant_id)
            if variant is None:
                removed_variants.add(cast.variant_id)
                changes.append(
                    DependencyChange(
                        kind="variant",
                        subject_id=cast.variant_id,
                        label=label,
                        recorded_revision=cast.variant_revision,
                        message="foi removida",
                    )
                )
            elif variant["revision"] != cast.variant_revision:
                changes.append(
                    DependencyChange(
                        kind="variant",
                        subject_id=cast.variant_id,
                        label=label,
                        recorded_revision=cast.variant_revision,
                        current_revision=variant["revision"],
                        message=f"mudou da revisão {cast.variant_revision} para a {variant['revision']}",
                    )
                )
        for ref in cast.references:
            caption = f" “{ref.caption}”" if ref.caption else ""
            label = f"Imagem{caption} de “{cast.entity_name}”"
            row = library.references.get(ref.reference_id)
            if row is None:
                changes.append(
                    DependencyChange(
                        kind="reference",
                        subject_id=ref.reference_id,
                        label=label,
                        recorded_revision=ref.reference_revision,
                        message="foi removida",
                    )
                )
            elif row["revision"] != ref.reference_revision:
                swapped = library.assets.get(row["asset_id"])
                replaced = swapped is not None and swapped["sha256"] != ref.sha256
                changes.append(
                    DependencyChange(
                        kind="reference",
                        subject_id=ref.reference_id,
                        label=label,
                        recorded_revision=ref.reference_revision,
                        current_revision=row["revision"],
                        message=f"mudou da revisão {ref.reference_revision} para a {row['revision']}"
                        + (" (imagem trocada)" if replaced else ""),
                    )
                )
    if block is not None:
        recorded = {c.entity_id: c for c in deps.cast if c.entity_id not in removed_entities}
        current = {m.entity_id: m for m in cast_members(library, block.id)}
        entered = [current[e].name for e in current if e not in recorded]
        left = [recorded[e].entity_name for e in recorded if e not in current]
        switched = [
            recorded[e].entity_name
            for e in recorded
            if e in current
            and current[e].variant_id != recorded[e].variant_id
            and recorded[e].variant_id not in removed_variants
        ]
        parts = []
        if entered:
            parts.append("entrou " + ", ".join(f"“{n}”" for n in entered))
        if left:
            parts.append("saiu " + ", ".join(f"“{n}”" for n in left))
        if switched:
            parts.append("variante trocada em " + ", ".join(f"“{n}”" for n in switched))
        if parts:
            changes.append(
                DependencyChange(
                    kind="cast",
                    subject_id=block.id,
                    label=f"Elenco do bloco {block.position:02d}",
                    message="; ".join(parts),
                )
            )
    return changes


def _blockers(
    ctx: _Context, deps: PromptDependencies, fields: PromptFields, changes: list[DependencyChange]
) -> list[ApprovalBlocker]:
    blockers: list[ApprovalBlocker] = []
    if changes:
        blockers.append(
            ApprovalBlocker(
                kind="dependencies",
                label="Versões usadas",
                message="Algo que o prompt usa mudou depois desta revisão: atualize-o para as versões atuais antes "
                "de aprovar.",
            )
        )
    block = ctx.block_by_id.get(deps.block_id)
    if block is not None and block.review.state != ReviewState.APPROVED:
        blockers.append(
            ApprovalBlocker(
                kind="block",
                subject_id=block.id,
                label=f"Bloco {block.position:02d}",
                message=f"Aprove o bloco {block.position:02d} no estúdio (agora: {STATE_WORDS[block.review.state]}).",
            )
        )
    library = ctx.library
    chosen, _ = chosen_pairs(deps)  # só as imagens que vão ao Flow precisam estar aprovadas
    for cast in deps.cast:
        if cast.support is None and _stands_in(cast):
            blockers.append(
                ApprovalBlocker(
                    kind="appearance",
                    subject_id=cast.variant_id,
                    label=f"Imagem de “{cast.entity_name}” na aparência “{cast.variant_name}”",
                    message=f"A única imagem de “{cast.entity_name}” é da aparência principal, não da “{cast.variant_name}”: "
                    "decida na Esteira se ela vai como apoio de identidade, se sai, ou se a imagem certa será preparada.",
                )
            )
        if cast.variant_id and cast.entity_id in library.entities and cast.variant_id in library.variants:
            # A identidade vai no texto junto com a aparência: a idade não pode vir das duas.
            entity, variant = library.entities[cast.entity_id], library.variants[cast.variant_id]
            conflict = age_conflict(
                entity["name"], entity["identity_spec"], variant["name"], variant["variant_spec"]
            )
            if conflict:
                blockers.append(
                    ApprovalBlocker(
                        kind="appearance",
                        subject_id=cast.variant_id,
                        label=f"Idade de “{cast.entity_name}” na aparência “{cast.variant_name}”",
                        message=conflict,
                    )
                )
        if cast.entity_id in library.entities:
            state = library.entity_review(cast.entity_id).state
            if state != ReviewState.APPROVED:
                blockers.append(
                    ApprovalBlocker(
                        kind="entity",
                        subject_id=cast.entity_id,
                        label=_entity_label(cast),
                        message=f"Aprove “{cast.entity_name}” na biblioteca (agora: {STATE_WORDS[state]}).",
                    )
                )
        if cast.variant_id and cast.variant_id in library.variants:
            state = library.variant_review(cast.variant_id).state
            if state != ReviewState.APPROVED:
                blockers.append(
                    ApprovalBlocker(
                        kind="variant",
                        subject_id=cast.variant_id,
                        label=f"Variante “{cast.variant_name}” de “{cast.entity_name}”",
                        message=f"Aprove a variante “{cast.variant_name}” na biblioteca (agora: {STATE_WORDS[state]}).",
                    )
                )
        for ref in (r for c, r in chosen if c is cast):
            if ref.reference_id in library.references:
                state = library.reference_review(ref.reference_id).state
                if state != ReviewState.APPROVED:
                    caption = f" “{ref.caption}”" if ref.caption else ""
                    blockers.append(
                        ApprovalBlocker(
                            kind="reference",
                            subject_id=ref.reference_id,
                            label=f"Imagem{caption} de “{cast.entity_name}”",
                            message=f"Aprove a imagem{caption} de “{cast.entity_name}” na biblioteca "
                            f"(agora: {STATE_WORDS[state]}).",
                        )
                    )
    if fields.dialogue.strip() and NO_VOICE.search(fields.negatives):
        blockers.append(
            ApprovalBlocker(
                kind="field",
                label="Falas × Evitar",
                message="As falas (pt-BR) estão preenchidas, mas “Evitar” ainda pede “sem voz gerada”. Tire essa "
                "instrução de “Evitar”: as falas da adaptação são geradas junto com o vídeo.",
            )
        )
    missing = [
        FIELD_LABELS[name].lower() for name in REQUIRED_FOR_APPROVAL if not getattr(fields, name).strip()
    ]
    if missing:
        blockers.append(
            ApprovalBlocker(
                kind="field", label="Campos", message=f"Preencha antes de aprovar: {', '.join(missing)}."
            )
        )
    return blockers


def _stands_in(cast: CastVersion) -> bool:
    """A aparência não tem imagem própria e a imagem principal está no lugar dela."""
    return (
        bool(cast.variant_id)
        and not [r for r in cast.references if r.scope != "principal"]
        and any(r.scope == "principal" for r in cast.references)
    )


def _snapshot(rev_row: sqlite3.Row) -> tuple[PromptFields, str, PromptDependencies]:
    data = json.loads(rev_row["snapshot_json"])
    return PromptFields(**data["fields"]), data["text"], PromptDependencies(**data["dependencies"])


def prompt_snapshot(
    conn: sqlite3.Connection, prompt_id: str, revision: int
) -> tuple[PromptFields, str, PromptDependencies] | None:
    """Campos, texto e dependências gravados numa revisão exata do prompt (None = revisão inexistente)."""
    row = conn.execute(
        "SELECT snapshot_json FROM prompt_revisions WHERE prompt_id = ? AND revision = ?", (prompt_id, revision)
    ).fetchone()
    return _snapshot(row) if row else None


def _view(ctx: _Context, prompt: sqlite3.Row, rev_row: sqlite3.Row, pending: int) -> PromptView:
    fields, text, deps = _snapshot(rev_row)
    deps = _with_scopes(ctx, deps)
    flow_refs = flow_references(deps)
    changes = _changes(ctx, deps, fields)
    blockers = _blockers(ctx, deps, fields, changes)
    review = derive_item_review(
        prompt["revision"],
        ReviewState(prompt["base_state"]),
        ctx.decisions.get((SubjectType.PROMPT.value, prompt["id"]), []),
    )
    dependency_trouble = bool(changes) or any(
        b.kind in ("block", "entity", "variant", "reference") for b in blockers
    )
    if review.state == ReviewState.APPROVED and dependency_trouble:
        review = review.model_copy(update={"state": ReviewState.STALE})
    return PromptView(
        id=prompt["id"],
        project_id=prompt["project_id"],
        block_id=prompt["block_id"],
        revision=prompt["revision"],
        fields=fields,
        speech_budget=speech_budget(production_lines(fields.dialogue), fields.planned_duration_us,
                                    ctx.project["speech_rate"], deps.block_position),
        text=text,
        image_text=assemble_for(
            fields, deps, mode="image", essentials=essential_lines(deps, fields), notes=support_lines(deps)
        ),
        dependencies=deps,
        flow_references=flow_refs[0],
        flow_references_auto=flow_refs[1],
        video_references=video_references(deps),
        video_reference_problems=video_selection(deps)[1],
        essential_entity_ids=essential_ids(deps),
        missing_essentials=[c.entity_name for c in missing_essentials(deps)],
        changes=changes,
        blockers=blockers,
        can_approve=not blockers,
        review=review,
        provenance=json.loads(rev_row["provenance_json"]),
        pending_proposals=pending,
        created_at=prompt["created_at"],
        updated_at=prompt["updated_at"],
    )


def _pending_counts(conn: sqlite3.Connection, project_id: str) -> dict[str, int]:
    rows = conn.execute(
        "SELECT prompt_id, COUNT(*) AS n FROM prompt_proposals WHERE project_id = ? AND status = 'pending' "
        "AND superseded_by IS NULL "
        "GROUP BY prompt_id",
        (project_id,),
    )
    return {row["prompt_id"]: row["n"] for row in rows}


def _current_revision_row(conn: sqlite3.Connection, prompt: sqlite3.Row) -> sqlite3.Row:
    return conn.execute(
        "SELECT * FROM prompt_revisions WHERE prompt_id = ? AND revision = ?",
        (prompt["id"], prompt["revision"]),
    ).fetchone()


def _prompt_row(conn: sqlite3.Connection, prompt_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM prompts WHERE id = ?", (prompt_id,)).fetchone()
    if row is None:
        raise NotFound("Prompt não encontrado.", prompt_id=prompt_id)
    return row


def prompt_view_in(conn: sqlite3.Connection, prompt_id: str, ctx: _Context | None = None) -> PromptView:
    prompt = _prompt_row(conn, prompt_id)
    ctx = ctx or _context(conn, prompt["project_id"])
    return _with_reading(
        conn,
        _view(
            ctx,
            prompt,
            _current_revision_row(conn, prompt),
            _pending_counts(conn, prompt["project_id"]).get(prompt_id, 0),
        ),
    )


def prompt_view_shared(conn: sqlite3.Connection, prompt_id: str, contexts: dict[str, _Context]) -> PromptView:
    """Igual a prompt_view_in, reaproveitando o contexto do projeto entre várias chamadas na mesma conexão (como o
    painel já faz com todos os blocos). As listagens de pacotes e resultados conferem um prompt por item (P64)."""
    project_id = _prompt_row(conn, prompt_id)["project_id"]
    if project_id not in contexts:
        contexts[project_id] = _context(conn, project_id)
    return prompt_view_in(conn, prompt_id, contexts[project_id])


def _with_reading(conn: sqlite3.Connection, view: PromptView) -> PromptView:
    from ..adaptation.service import original_doubts  # noqa: PLC0415 - evita ciclo de importação
    from ..domain.flow_capabilities import CAPABILITIES  # noqa: PLC0415
    from ..narrative.prompt_proposals import reading_notice  # noqa: PLC0415 - evita ciclo de importação
    from ..narrative.reading_doubts import (  # noqa: PLC0415
        composition_without_origin,
        prompt_doubts,
        technical_markers,
    )
    from ..production.duration import duration_divergence, duration_fit  # noqa: PLC0415

    view.reading_notice = reading_notice(conn, view.id, view.block_id)
    _with_video_choice(conn, view)
    block = conn.execute(
        "SELECT source_start_us, source_end_us FROM storyboard_blocks WHERE id = ?", (view.block_id,)
    ).fetchone()
    if block is not None:
        lines = [
            (r["start_us"], r["end_us"], r["text"])
            for r in conn.execute(
                "SELECT start_us, end_us, text FROM transcript_segments WHERE project_id = ? AND deleted = 0 "
                "AND end_us > ? AND start_us < ?",
                (
                    view.project_id,
                    block["source_start_us"],
                    block["source_start_us"] + view.fields.planned_duration_us,
                ),
            )
        ]
        groups: dict[tuple[int, int | None], list] = {}
        for cap in CAPABILITIES:
            if cap.operation == "video" and cap.confirmed_clip_us:
                groups.setdefault((cap.confirmed_clip_us, cap.max_clip_us), []).append(cap)
        fits = []
        for caps in groups.values():
            names = [c.label.replace("Vídeo — ", "") for c in caps]
            label = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " e " + names[-1]
            # O aviso vale para o grupo inteiro (mesma duração confirmada e mesmo máximo).
            group = replace(caps[0], label=label)
            fit = duration_fit(group, view.fields.planned_duration_us, block["source_start_us"], lines)
            fit.model_label = ", ".join(names)
            fits.append(fit.model_dump())
        view.duration_fits = fits
        divergence = duration_divergence(
            conn, view.id, view.fields.planned_duration_us, block["source_end_us"] - block["source_start_us"]
        )
        view.duration_divergence = divergence.model_dump() if divergence else None
    doubts, notes = prompt_doubts(conn, view.id, view.project_id)
    doubts += original_doubts(conn, view.id, view.project_id, f"{view.text}\n{view.image_text}")
    view.reading_doubts = [d.model_dump() for d in doubts]
    view.reading_notes = notes
    view.technical_markers = technical_markers(view.fields.action, view.fields.dialogue)
    view.composition_without_origin = composition_without_origin(view.fields.composition)
    open_doubts = [d for d in doubts if d.decision is None]
    extra: list[ApprovalBlocker] = []
    if open_doubts:
        extra.append(
            ApprovalBlocker(
                kind="doubt",
                label="Dúvidas da leitura",
                message=f"{len(open_doubts)} dúvida(s) da leitura sem decisão ("
                + ", ".join(dict.fromkeys(d.label.lower() for d in open_doubts))
                + "): resolva no texto ou assuma explicitamente antes de aprovar.",
            )
        )
    if view.technical_markers:
        extra.append(
            ApprovalBlocker(
                kind="technical",
                label="Notas da análise no texto",
                message="O texto de geração tem notas da análise ("
                + ", ".join(view.technical_markers)
                + "), que não devem ir ao Flow: proponha de novo pela leitura (o estúdio tira as notas) ou edite.",
            )
        )
    if extra:
        view.blockers = [*view.blockers, *extra]
        view.can_approve = False
    return view


def decide_doubt(
    db: Database, prompt_id: str, data: DoubtDecision, actor: str, actor_kind: str
) -> PromptView:
    """Dúvida da leitura resolvida no texto ou assumida explicitamente; fica registrada com quem decidiu."""
    with db.transaction() as conn:
        view = prompt_view_in(conn, prompt_id)
        doubt = next((d for d in view.reading_doubts if d["key"] == data.doubt_key), None)
        if doubt is None:
            raise InvalidOperation(
                "Esta dúvida não é do texto atual deste prompt (a leitura mudou?): recarregue.",
                code="unknown_doubt",
            )
        now = utc_now()
        conn.execute(
            "INSERT INTO prompt_doubt_decisions (prompt_id, doubt_key, decision, note, prompt_revision, actor, "
            "actor_kind, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (prompt_id, data.doubt_key, data.decision, data.note, view.revision, actor, actor_kind, now),
        )
        record_history(
            conn,
            view.project_id,
            "prompt_doubt_decided",
            f"Prompt do bloco {view.dependencies.block_position:02d}: dúvida da leitura {data.decision} por {actor} "
            f"({'agente' if actor_kind == 'agent' else 'usuário'}) — {doubt['text'][:160]}",
            actor,
            subject_type="prompt",
            subject_id=prompt_id,
            subject_revision=view.revision,
            details={"doubt_key": data.doubt_key, "decision": data.decision, "note": data.note,
                     "actor_kind": actor_kind},
            now=now,
        )  # fmt: skip
        return prompt_view_in(conn, prompt_id)


def decide_duration(
    db: Database, prompt_id: str, data: DurationDecision, actor: str, actor_kind: str
) -> PromptView:
    """Estratégia para a duração planejada diferente da cena (adaptar ou dividir), para os valores vistos."""
    from ..production.duration import record_duration_decision  # noqa: PLC0415

    with db.transaction() as conn:
        view = prompt_view_in(conn, prompt_id)
        div = view.duration_divergence
        if div is None:
            raise InvalidOperation(
                "A duração planejada já é a da cena: não há divergência para decidir.", code="no_divergence"
            )
        if (div["planned_us"], div["scene_us"]) != (data.expected_planned_us, data.expected_scene_us):
            raise RevisionConflict(
                "A duração planejada ou a da cena mudou depois que você abriu: nada foi registrado. Recarregue.",
                current_revision=view.revision,
            )
        record_duration_decision(
            conn,
            {"id": prompt_id, "project_id": view.project_id, "block_id": view.block_id, "revision": view.revision,
             "planned_us": div["planned_us"], "scene_us": div["scene_us"],
             "position": view.dependencies.block_position},
            data.strategy, data.note, actor, actor_kind, utc_now(),
        )  # fmt: skip
        return prompt_view_in(conn, prompt_id)


def get_prompt(db: Database, prompt_id: str) -> PromptView:
    with db.read() as conn:
        return prompt_view_in(conn, prompt_id)


# ------------------------------------------------------------------ escrita


def _what(deps: PromptDependencies) -> str:
    return f"O prompt do bloco {deps.block_position:02d}"


def _write_revision(
    conn: sqlite3.Connection,
    prompt: sqlite3.Row,
    fields: PromptFields,
    deps: PromptDependencies,
    *,
    change_kind: str,
    changed: list[str],
    provenance: dict,
    base_state: ReviewState,
    actor: str,
    note: str | None,
    now: str,
) -> int:
    revision = prompt["revision"] + 1
    text = assemble_for(fields, deps, essentials=essential_lines(deps, fields), notes=support_lines(deps))
    cursor = conn.execute(
        "UPDATE prompts SET revision = ?, base_state = ?, updated_at = ? WHERE id = ? AND revision = ?",
        (revision, base_state.value, now, prompt["id"], prompt["revision"]),
    )
    if cursor.rowcount != 1:
        raise RevisionConflict("O prompt mudou enquanto era gravado. Nada foi gravado; recarregue.")
    conn.execute(
        "INSERT INTO prompt_revisions (prompt_id, revision, change_kind, changed_fields_json, snapshot_json, "
        "provenance_json, actor, note, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            prompt["id"],
            revision,
            change_kind,
            dumps(changed),
            dumps(
                {"fields": fields.model_dump(), "text": text, "dependencies": deps.model_dump(mode="json")}
            ),
            dumps(provenance),
            actor,
            note,
            now,
        ),
    )
    conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (now, prompt["project_id"]))
    return revision


def _merge_fields(fields: PromptFields, patch: dict) -> PromptFields:
    try:
        return PromptFields.model_validate({**fields.model_dump(), **patch})
    except ValueError as exc:  # pydantic.ValidationError herda de ValueError
        raise InvalidOperation(f"Campos inválidos: {exc}", code="invalid_fields") from exc


def _active_block_view(ctx: _Context, block_id: str) -> BlockView:
    block = ctx.block_by_id.get(block_id)
    if block is None:
        raise NotFound("Bloco não encontrado (pode ter sido unido a outro).", block_id=block_id)
    return block


def create_prompt_in(
    conn: sqlite3.Connection,
    ctx: _Context,
    block: BlockView,
    fields: PromptFields,
    *,
    actor: str,
    now: str,
    provenance: dict,
    base_state: ReviewState = ReviewState.NEEDS_REVIEW,
    cast: list[CastVersion] | None = None,
) -> str:
    """Grava a revisão 1 do prompt do bloco dentro de uma transação já aberta (usada por ``create_prompt`` e pela
    materialização do roteiro autoral, que precisa da mesma transação da aprovação)."""
    cast = cast if cast is not None else _current_cast(ctx, block.id)
    deps = _dependencies(ctx, block, cast)
    text = assemble_for(fields, deps, essentials=essential_lines(deps, fields), notes=support_lines(deps))
    prompt_id = str(uuid.uuid4())
    project_id = ctx.project["id"]
    conn.execute(
        "INSERT INTO prompts (id, project_id, block_id, base_state, revision, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, 1, ?, ?)",
        (prompt_id, project_id, block.id, base_state.value, now, now),
    )
    conn.execute(
        "INSERT INTO prompt_revisions (prompt_id, revision, change_kind, changed_fields_json, snapshot_json, "
        "provenance_json, actor, note, created_at) VALUES (?, 1, 'generated', ?, ?, ?, ?, NULL, ?)",
        (
            prompt_id,
            dumps(list(ALL_FIELDS)),
            dumps(
                {"fields": fields.model_dump(), "text": text, "dependencies": deps.model_dump(mode="json")}
            ),
            dumps(provenance),
            actor,
            now,
        ),
    )
    origin = (
        "pelo roteiro autoral"
        if provenance.get("method") == "authored_script"
        else "pelo modelo determinístico"
    )
    record_history(
        conn,
        project_id,
        "prompt_created",
        f"Prompt do bloco {block.position:02d} criado {origin} (rascunho, sem aprovação).",
        actor,
        subject_type=SubjectType.PROMPT.value,
        subject_id=prompt_id,
        subject_revision=1,
        details={"template_version": TEMPLATE_VERSION, "cast": [c.entity_id for c in cast]},
        now=now,
    )
    conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (now, project_id))
    return prompt_id


def create_prompt(
    db: Database, block_id: str, data: PromptCreate, actor: str = "revisor local"
) -> PromptView:
    """create_prompt do plano: rascunho do bloco pelo modelo determinístico, com as versões exatas do elenco."""
    with db.transaction() as conn:
        row = conn.execute("SELECT project_id FROM storyboard_blocks WHERE id = ?", (block_id,)).fetchone()
        if row is None:
            raise NotFound("Bloco não encontrado.", block_id=block_id)
        ctx = _context(conn, row["project_id"])
        block = _active_block_view(ctx, block_id)
        existing = conn.execute("SELECT id FROM prompts WHERE block_id = ?", (block_id,)).fetchone()
        if existing is not None:
            raise InvalidOperation(
                f"O bloco {block.position:02d} já tem prompt: edite-o ou refaça pelo modelo.",
                code="prompt_exists",
                prompt_id=existing["id"],
            )
        if data.expected_block_revision != block.revision:
            raise RevisionConflict(
                f"O bloco {block.position:02d} está na revisão {block.revision}, não na {data.expected_block_revision}. "
                "Nada foi gravado; recarregue.",
                current_revision=block.revision,
            )
        cast = _current_cast(ctx, block_id)
        _check_cast_versions(data.entity_versions, cast)
        fields = draft_fields(_template_input(ctx, block))
        human = data.fields.changed_fields() if data.fields else {}
        if human:
            fields = _merge_fields(fields, human)
        prompt_id = create_prompt_in(
            conn, ctx, block, fields, actor=actor, now=utc_now(),
            provenance={"method": "template", "template_version": TEMPLATE_VERSION, "human_fields": sorted(human)},
            base_state=ReviewState.DRAFT if human else ReviewState.NEEDS_REVIEW, cast=cast,
        )  # fmt: skip
        return prompt_view_in(conn, prompt_id)


def update_prompt(
    db: Database,
    prompt_id: str,
    expected_revision: int,
    patch: PromptFieldsPatch,
    actor: str = "revisor local",
    *,
    conn: sqlite3.Connection | None = None,
) -> PromptView:
    """Edita campos e produz nova revisão. As versões usadas continuam as mesmas da revisão anterior."""
    changes = patch.changed_fields()
    if not changes:
        raise InvalidOperation("Nenhuma alteração informada.")
    with db.transaction() if conn is None else nullcontext(conn) as conn:
        prompt = _prompt_row(conn, prompt_id)
        fields, _, deps = _snapshot(_current_revision_row(conn, prompt))
        if prompt["revision"] != expected_revision:
            raise RevisionConflict(
                f"{_what(deps)} foi alterado (revisão atual {prompt['revision']}, esperada {expected_revision}). "
                "Nada foi gravado; recarregue para ver a versão atual.",
                current_revision=prompt["revision"],
            )
        new = _merge_fields(fields, changes)
        changed = [name for name in ALL_FIELDS if getattr(new, name) != getattr(fields, name)]
        if changed:
            now = utc_now()
            revision = _write_revision(
                conn,
                prompt,
                new,
                deps,
                change_kind="edited",
                changed=changed,
                provenance={"method": "human_edit"},
                base_state=ReviewState.DRAFT,
                actor=actor,
                note=None,
                now=now,
            )
            record_history(
                conn,
                prompt["project_id"],
                "prompt_updated",
                f"Prompt do bloco {deps.block_position:02d} editado: "
                + ", ".join(FIELD_LABELS[name].lower() for name in changed)
                + ".",
                actor,
                subject_type=SubjectType.PROMPT.value,
                subject_id=prompt_id,
                subject_revision=revision,
                details={"changed": changed},
                now=now,
            )
        return prompt_view_in(conn, prompt_id)


def refresh_prompt(
    db: Database, prompt_id: str, data: PromptRefresh, actor: str = "revisor local"
) -> PromptView:
    """Passa a usar as versões atuais do bloco e do elenco (mantendo o texto ou refazendo pelo modelo)."""
    with db.transaction() as conn:
        prompt = _prompt_row(conn, prompt_id)
        fields, _, deps = _snapshot(_current_revision_row(conn, prompt))
        if prompt["revision"] != data.expected_revision:
            raise RevisionConflict(
                f"{_what(deps)} foi alterado (revisão atual {prompt['revision']}, esperada {data.expected_revision}). "
                "Nada foi gravado; recarregue.",
                current_revision=prompt["revision"],
            )
        ctx = _context(conn, prompt["project_id"])
        block = ctx.block_by_id.get(prompt["block_id"])
        if block is None:
            raise InvalidOperation(
                "O bloco deste prompt não existe mais no storyboard (foi unido a outro).",
                code="block_removed",
            )
        if data.expected_block_revision != block.revision:
            raise RevisionConflict(
                f"O bloco {block.position:02d} está na revisão {block.revision}, não na {data.expected_block_revision}. "
                "Nada foi gravado; recarregue.",
                current_revision=block.revision,
            )
        cast = _current_cast(ctx, block.id)
        _check_cast_versions(data.entity_versions, cast)
        new_deps = carry_selection(deps, _dependencies(ctx, block, cast))
        new_fields = draft_fields(_template_input(ctx, block)) if data.mode == "regenerate" else fields
        synced: list[str] = []
        if data.mode == "keep_fields":  # Identidade e Estilo que vieram só das fichas seguem as fichas atuais
            template = draft_fields(_template_input(ctx, block))
            synced = sync_from_fichas(conn, prompt_id, fields, template)
            new_fields = new_fields.model_copy(update={name: getattr(template, name) for name in synced})
        if ctx.adapted:  # títulos dos vizinhos pelo glossário atual; o resto do texto fica como está
            new_fields = new_fields.model_copy(
                update={"continuity": retitle_neighbors(new_fields.continuity, _neighbor_titles(ctx))}
            )
        if new_deps == deps and new_fields == fields:
            return prompt_view_in(conn, prompt_id, ctx)
        if (
            ctx.origin == "autoral"
            and new_fields == fields
            and new_deps.model_dump(exclude=POSITIONAL_DEPS) == deps.model_dump(exclude=POSITIONAL_DEPS)
        ):
            # Obra autoral: só a posição da cena mudou (retimed). O texto de geração não tem posição (D-P2b), então
            # não há revisão nova nem aprovação perdida (A2).
            return prompt_view_in(conn, prompt_id, ctx)
        changed = [name for name in ALL_FIELDS if getattr(new_fields, name) != getattr(fields, name)]
        now = utc_now()
        regenerate = data.mode == "regenerate"
        revision = _write_revision(
            conn,
            prompt,
            new_fields,
            new_deps,
            change_kind="regenerated" if regenerate else "refreshed",
            changed=changed,
            provenance=(
                {"method": "template", "template_version": TEMPLATE_VERSION, "regenerated": True}
                if regenerate
                else {"method": "refresh", **({"from_fichas": synced} if synced else {})}
            ),
            base_state=ReviewState.NEEDS_REVIEW if regenerate else ReviewState.DRAFT,
            actor=actor,
            note=None,
            now=now,
        )
        what = "refeito pelo modelo com" if regenerate else "atualizado para"
        record_history(
            conn,
            prompt["project_id"],
            "prompt_refreshed",
            f"Prompt do bloco {block.position:02d} {what} as versões atuais do bloco e do elenco."
            + (
                f" {' e '.join(FIELD_LABELS[n] for n in synced)} seguem as fichas atuais (vinham só delas, sem edição)."
                if synced
                else ""
            ),
            actor,
            subject_type=SubjectType.PROMPT.value,
            subject_id=prompt_id,
            subject_revision=revision,
            details={"mode": data.mode, "changed": changed, "from_fichas": synced},
            now=now,
        )
        return prompt_view_in(conn, prompt_id, _context(conn, prompt["project_id"]))


def write_proposal_revision(
    conn: sqlite3.Connection,
    prompt_id: str,
    expected_revision: int,
    patch: dict,
    provenance: dict,
    actor: str,
    note: str,
) -> tuple[int, list[str]]:
    """Aceitar campos de uma proposta: nova revisão em rascunho, com as mesmas versões. Nunca aprova."""
    prompt = _prompt_row(conn, prompt_id)
    fields, _, deps = _snapshot(_current_revision_row(conn, prompt))
    if prompt["revision"] != expected_revision:
        raise RevisionConflict(
            f"{_what(deps)} mudou (revisão atual {prompt['revision']}, a comparação mostrava a {expected_revision}). "
            "Nada foi gravado; compare de novo com o texto atual.",
            current_revision=prompt["revision"],
        )
    new = _merge_fields(fields, patch)
    changed = [name for name in ALL_FIELDS if getattr(new, name) != getattr(fields, name)]
    if not changed:
        return prompt["revision"], []
    revision = _write_revision(
        conn,
        prompt,
        new,
        deps,
        change_kind="proposal_accepted",
        changed=changed,
        provenance=provenance,
        base_state=ReviewState.DRAFT,
        actor=actor,
        note=note,
        now=utc_now(),
    )
    return revision, changed


def prompt_revisions(db: Database, prompt_id: str) -> list[PromptRevisionEntry]:
    with db.read() as conn:
        _prompt_row(conn, prompt_id)
        rows = conn.execute(
            "SELECT * FROM prompt_revisions WHERE prompt_id = ? ORDER BY revision DESC", (prompt_id,)
        ).fetchall()
    entries = []
    for row in rows:
        fields, text, deps = _snapshot(row)
        entries.append(
            PromptRevisionEntry(
                revision=row["revision"],
                change_kind=row["change_kind"],
                changed_fields=json.loads(row["changed_fields_json"]),
                fields=fields,
                text=text,
                dependencies=deps,
                provenance=json.loads(row["provenance_json"]),
                actor=row["actor"],
                note=row["note"],
                created_at=row["created_at"],
            )
        )
    return entries


# ------------------------------------------------------------------ painel


def _board(conn: sqlite3.Connection, project_id: str) -> PromptsBoard:
    ctx = _context(conn, project_id)
    pending = _pending_counts(conn, project_id)
    prompts = conn.execute("SELECT * FROM prompts WHERE project_id = ?", (project_id,)).fetchall()
    by_block = {row["block_id"]: row for row in prompts}
    counts = {state: 0 for state in ReviewState}
    entries = []
    orphans = []
    for block in ctx.blocks:
        row = by_block.get(block.id)
        view = (
            _with_reading(conn, _view(ctx, row, _current_revision_row(conn, row), pending.get(row["id"], 0)))
            if row
            else None
        )
        if view is not None:
            counts[view.review.state] += 1
        entries.append(
            BlockPromptEntry(
                block_id=block.id,
                position=block.position,
                revision=block.revision,
                cast=cast_members(ctx.library, block.id),
                prompt=view,
            )
        )
    for row in prompts:
        if row["block_id"] not in ctx.block_by_id:
            orphans.append(_view(ctx, row, _current_revision_row(conn, row), pending.get(row["id"], 0)))
    return PromptsBoard(
        project_id=project_id,
        entries=entries,
        counts=counts,
        without_prompt=sum(1 for e in entries if e.prompt is None),
        pending_proposals=sum(pending.values()),
        orphans=orphans,
    )


def prompts_board(db: Database, project_id: str) -> PromptsBoard:
    with db.read() as conn:
        return _board(conn, project_id)


def prompt_reviews_in(conn: sqlite3.Connection, project_id: str) -> dict[str, ReviewInfo]:
    """Estado de revisão de cada roteiro das cenas ativas (o mesmo do painel, inclusive “desatualizado”)."""
    return {e.prompt.id: e.prompt.review for e in _board(conn, project_id).entries if e.prompt is not None}


def adaptation_summaries(conn: sqlite3.Connection, project_id: str) -> list[BlockAdaptation]:
    """Elenco e estado do prompt de cada bloco, para mostrar no estúdio."""
    board = _board(conn, project_id)
    return [
        BlockAdaptation(
            block_id=entry.block_id,
            cast=[
                CastBrief(entity_id=m.entity_id, kind=m.kind, name=m.name, variant_name=m.variant_name)
                for m in entry.cast
            ],
            prompt_id=entry.prompt.id if entry.prompt else None,
            prompt_revision=entry.prompt.revision if entry.prompt else None,
            prompt_state=entry.prompt.review.state if entry.prompt else None,
        )
        for entry in board.entries
    ]


def adaptation_overview(conn: sqlite3.Connection, project_id: str, suggestions: bool) -> AdaptationOverview:
    """Contagens da biblioteca e dos prompts (sem montar imagens nem textos para a interface)."""
    board = _board(conn, project_id)
    library = load_library(conn, project_id)
    counts = {state: 0 for state in ReviewState}
    for entity_id in library.entities:
        counts[library.entity_review(entity_id).state] += 1
    states = [
        *(library.entity_review(i).state for i in library.entities),
        *(library.variant_review(i).state for i in library.variants),
        *(library.reference_review(i).state for i in library.references),
    ]
    return AdaptationOverview(
        project_id=project_id,
        library=LibraryOverview(
            items=len(library.entities),
            counts=counts,
            pending=sum(1 for s in states if s != ReviewState.APPROVED),
            stale=sum(1 for s in states if s == ReviewState.STALE),
            suggestions_available=suggestions,
        ),
        prompts=PromptsOverview(
            blocks=len(board.entries),
            counts=board.counts,
            without_prompt=board.without_prompt,
            pending_proposals=board.pending_proposals,
        ),
    )


# ------------------------------------------------------------------ decisões humanas


@dataclass
class PromptDecision:
    project_id: str
    recorded: bool
    decision: DecisionInfo
    review: ReviewInfo


def record_prompt_decision(
    db: Database,
    prompt_id: str,
    subject_revision: int,
    decision: Decision,
    human_actor: str,
    note: str | None = None,
    *,
    delegation_id: str | None = None,
) -> PromptDecision:
    """Aprovar exige o bloco, o elenco e as imagens usados aprovados, nas versões registradas."""
    actor = (human_actor or "").strip()
    if not actor:
        raise InvalidOperation("Decisões precisam identificar o revisor humano.")
    note = (note or "").strip() or None
    with db.transaction() as conn:
        prompt = _prompt_row(conn, prompt_id)
        ctx = _context(conn, prompt["project_id"])
        view = _with_reading(conn, _view(ctx, prompt, _current_revision_row(conn, prompt), 0))
        what = f"Prompt do bloco {view.dependencies.block_position:02d}"
        check_revision(subject_revision, prompt["revision"], what)
        check_item_decision(decision, view.review.state)
        if decision == Decision.APPROVED and not view.can_approve:
            raise InvalidOperation(
                "O prompt ainda não pode ser aprovado: " + " ".join(b.message for b in view.blockers),
                code="prompt_blocked",
                blockers=[b.model_dump() for b in view.blockers],
            )
        decisions = ctx.decisions.get((SubjectType.PROMPT.value, prompt_id), [])
        latest = decisions[-1] if decisions else None
        recorded = not is_repeated_decision(decision, subject_revision, latest)
        if recorded:
            now = utc_now()
            insert_decision(
                conn,
                project_id=prompt["project_id"],
                subject_type=SubjectType.PROMPT.value,
                subject_id=prompt_id,
                subject_revision=subject_revision,
                decision=decision,
                actor=actor,
                note=note,
                summary=decision_summary(what, subject_revision, decision, actor, feminine=False),
                now=now,
                delegation_id=delegation_id,
            )
            conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (now, prompt["project_id"]))
        view = prompt_view_in(conn, prompt_id)
        return PromptDecision(
            project_id=prompt["project_id"],
            recorded=recorded,
            decision=view.review.last_decision,
            review=view.review,
        )


__all__ = [
    "adaptation_summaries",
    "create_prompt",
    "get_prompt",
    "prompt_revisions",
    "prompts_board",
    "record_prompt_decision",
    "refresh_prompt",
    "update_prompt",
    "write_proposal_revision",
]


def set_flow_references(
    db: Database, prompt_id: str, data: FlowReferencesUpdate, actor: str = "revisor local"
) -> PromptView:
    """Escolhe quais imagens do elenco vão ao Flow (até 3) e com qual ordem. Cria revisão nova, em rascunho."""
    with db.transaction() as conn:
        prompt = _prompt_row(conn, prompt_id)
        fields, _, deps = _snapshot(_current_revision_row(conn, prompt))
        if prompt["revision"] != data.expected_revision:
            raise RevisionConflict(
                f"{_what(deps)} foi alterado (revisão atual {prompt['revision']}, esperada {data.expected_revision}). "
                "Nada foi gravado; recarregue.",
                current_revision=prompt["revision"],
            )
        ids = data.reference_ids
        if ids is not None:
            known = {ref.reference_id for cast in deps.cast for ref in cast.references}
            if len(set(ids)) != len(ids):
                raise InvalidOperation(
                    "A mesma imagem aparece duas vezes na escolha.", code="flow_reference_repeated"
                )
            if len(ids) > SELECTION_CEILING:
                raise InvalidOperation(
                    f"No máximo {SELECTION_CEILING} imagens na escolha. O limite de cada operação do Flow é "
                    "aplicado ao exportar.",
                    code="flow_reference_limit",
                )
            unknown = [i for i in ids if i not in known]
            if unknown:
                raise InvalidOperation(
                    "Só imagens do elenco desta cena (nas versões usadas pelo prompt) podem ir ao Flow. Atualize o "
                    "prompt se acabou de acrescentar uma imagem.",
                    code="flow_reference_unknown",
                    references=unknown,
                )
        new_deps = deps.model_copy(update={"flow_reference_ids": ids})
        if new_deps == deps:
            return prompt_view_in(conn, prompt_id)
        now = utc_now()
        revision = _write_revision(
            conn, prompt, fields, new_deps, change_kind="flow_references", changed=[],
            provenance={"method": "flow_references", "automatic": ids is None}, base_state=ReviewState.DRAFT,
            actor=actor, note=None, now=now,
        )  # fmt: skip
        view = prompt_view_in(conn, prompt_id)
        summary = (
            "escolha automática"
            if ids is None
            else "; ".join(f"{r.role_label}" for r in view.flow_references) or "nenhuma imagem"
        )
        record_history(
            conn, prompt["project_id"], "prompt_flow_references",
            f"Prompt do bloco {deps.block_position:02d}: imagens para o Flow — {summary}. As outras ficam na Biblioteca.",
            actor, subject_type=SubjectType.PROMPT.value, subject_id=prompt_id, subject_revision=revision,
            details={"reference_ids": ids}, now=now,
        )  # fmt: skip
        return view


def set_video_references(
    db: Database, prompt_id: str, data: VideoReferencesUpdate, actor: str = "revisor local"
) -> PromptView:
    """Vídeo em Elementos: quais imagens do elenco vão junto do quadro inicial. Cria revisão nova, em rascunho.

    Só imagens UTILIZÁVEIS desta cena (a principal retirada ou à espera da imagem certa não entra). Remover uma
    imagem da escolha é esta mesma edição explícita, com revisão e histórico. “Só o Quadro A” (lista vazia) numa cena
    ainda sem escolha também grava revisão: é a escolha explícita que a conferência do pacote exige."""
    with db.transaction() as conn:
        prompt = _prompt_row(conn, prompt_id)
        fields, _, deps = _snapshot(_current_revision_row(conn, prompt))
        if prompt["revision"] != data.expected_revision:
            raise RevisionConflict(
                f"{_what(deps)} foi alterado (revisão atual {prompt['revision']}, esperada {data.expected_revision}). "
                "Nada foi gravado; recarregue.",
                current_revision=prompt["revision"],
            )
        ids = data.reference_ids
        if len(set(ids)) != len(ids):
            raise InvalidOperation(
                "A mesma imagem aparece duas vezes na escolha.", code="video_reference_repeated"
            )
        known = {ref.reference_id for cast in deps.cast for ref in cast.references}
        if unknown := [i for i in ids if i not in known]:
            raise InvalidOperation(
                "Só imagens do elenco desta cena (nas versões usadas pelo roteiro) podem ir ao vídeo.",
                code="video_reference_unknown",
                references=unknown,
            )
        trial = deps.model_copy(update={"video_reference_ids": ids or None})
        if problems := video_selection(trial)[1]:
            raise InvalidOperation(
                "Imagem que não pode ir ao vídeo nesta cena: " + " ".join(problems),
                code="video_reference_unusable",
                problems=problems,
            )
        if trial == deps and video_choice_origin(conn, prompt_id, prompt["revision"], deps) is not None:
            return prompt_view_in(conn, prompt_id)
        now = utc_now()
        revision = _write_revision(
            conn, prompt, fields, trial, change_kind="video_references", changed=[],
            provenance={"method": "video_references"}, base_state=ReviewState.DRAFT, actor=actor, note=None, now=now,
        )  # fmt: skip
        view = prompt_view_in(conn, prompt_id)
        summary = "; ".join(r.role_label for r in view.video_references) or "só o quadro inicial"
        record_history(
            conn, prompt["project_id"], "prompt_video_references",
            f"Roteiro do bloco {deps.block_position:02d}: imagens que vão no vídeo (Elementos) — {summary}.",
            actor, subject_type=SubjectType.PROMPT.value, subject_id=prompt_id, subject_revision=revision,
            details={"reference_ids": ids}, now=now,
        )  # fmt: skip
        return view


VIDEO_CHOICE_KINDS = ("video_references", "video_references_default")


def video_choice_origin(
    conn: sqlite3.Connection, prompt_id: str, revision: int, deps: PromptDependencies
) -> VideoReferenceChoice | None:
    """A escolha das imagens do vídeo em vigor nesta revisão: a última revisão que gravou uma escolha (pessoa ou
    regra do agente). “Só o Quadro A” escolhido explicitamente também é escolha (é gravado como lista vazia → null)."""
    row = conn.execute(
        "SELECT revision, change_kind, actor, created_at, provenance_json FROM prompt_revisions WHERE prompt_id = ? "
        "AND revision <= ? AND change_kind IN (?, ?) ORDER BY revision DESC LIMIT 1",
        (prompt_id, revision, *VIDEO_CHOICE_KINDS),
    ).fetchone()
    if row is None:
        if deps.video_reference_ids is None:
            return None
        return VideoReferenceChoice(origin="manual", actor="não registrado")
    if row["change_kind"] == "video_references":
        return VideoReferenceChoice(
            origin="manual", actor=row["actor"], revision=row["revision"], at=row["created_at"]
        )
    provenance = json.loads(row["provenance_json"] or "{}")
    return VideoReferenceChoice(
        origin="regra_padrao", actor=row["actor"], revision=row["revision"], at=row["created_at"],
        requested_by=provenance.get("requested_by"), requested_by_kind=provenance.get("requested_by_kind"),
        reasons=[*(f"{c['entity_name']}: {c['reason']}" for c in provenance.get("chosen", [])),
                 *provenance.get("left_out", []), *provenance.get("pending", [])],
    )  # fmt: skip


def _with_video_choice(conn: sqlite3.Connection, view: PromptView) -> None:
    """Origem da escolha das imagens do vídeo e, na cena sem escolha, a escolha padrão proposta (sem aplicar)."""
    deps = view.dependencies
    view.video_reference_choice = video_choice_origin(conn, view.id, view.revision, deps)
    if view.video_reference_choice is not None:
        return
    proposal = default_video_choice(deps)
    essentials = set(essential_ids(deps))
    view.video_reference_default = VideoReferenceDefault(
        rule=DEFAULT_VIDEO_RULE, rule_label=DEFAULT_VIDEO_RULE_LABEL, pending=proposal.pending,
        candidates=[
            VideoReferenceCandidate(
                reference_id=ref.reference_id, entity_id=cast.entity_id, entity_name=cast.entity_name,
                role_label=role_label(cast, cast.entity_id in essentials, ref), reason=reason,
            )
            for cast, ref, reason in proposal.chosen
        ],
    )  # fmt: skip


def apply_default_video_references(
    db: Database, prompt_id: str, data: VideoReferencesDefaultApply, actor: str, actor_kind: str
) -> PromptView:
    """Vídeo em Elementos, cena SEM escolha: grava a escolha padrão (regra do agente) como revisão nova, em rascunho
    (aprove de novo). O autor da revisão é a regra; quem pediu fica na proveniência e no histórico. Nunca troca uma
    escolha existente (de pessoa ou da própria regra)."""
    cap = capability("video", data.model)
    if cap.key != data.model:
        raise InvalidOperation(
            f"Modelo de vídeo desconhecido: {data.model}. Use uma chave de /api/flow/capabilities.",
            code="video_model_unknown",
        )
    with db.transaction() as conn:
        prompt = _prompt_row(conn, prompt_id)
        fields, _, deps = _snapshot(_current_revision_row(conn, prompt))
        if prompt["revision"] != data.expected_revision:
            raise RevisionConflict(
                f"{_what(deps)} foi alterado (revisão atual {prompt['revision']}, esperada {data.expected_revision}). "
                "Nada foi gravado; recarregue.",
                current_revision=prompt["revision"],
            )
        current = prompt_view_in(conn, prompt_id)
        if (choice := current.video_reference_choice) is not None:
            who = "a regra do agente" if choice.origin == "regra_padrao" else choice.actor
            raise InvalidOperation(
                f"{_what(deps)} já tem escolha das imagens do vídeo (por {who}"
                + (f", revisão {choice.revision}" if choice.revision else "")
                + "). A escolha padrão não troca uma escolha existente: mude na tela da cena. Nada foi gravado.",
                code="video_reference_choice_exists",
                choice=choice.model_dump(),
            )
        limit = max(0, cap.confirmed_references - 1)  # o Quadro A ocupa uma das confirmadas
        proposal = default_video_choice(current.dependencies, limit)
        if not proposal.chosen:
            raise InvalidOperation(
                "Sem escolha padrão: "
                + (
                    f"o limite de {cap.label} ({cap.confirmed_references} no total) não deixa imagem além do Quadro A."
                    if proposal.left_out
                    else "nenhum essencial desta cena tem imagem utilizável."
                )
                + (" " + " ".join(proposal.pending) if proposal.pending else "")
                + " Nada foi gravado.",
                code="video_reference_default_empty",
                pending=proposal.pending,
            )
        ids = [ref.reference_id for _, ref, _ in proposal.chosen]
        if problems := video_selection(current.dependencies.model_copy(update={"video_reference_ids": ids}))[1]:
            raise InvalidOperation(  # defensivo: a regra só escolhe imagens utilizáveis
                "Imagem que não pode ir ao vídeo nesta cena: " + " ".join(problems),
                code="video_reference_unusable",
                problems=problems,
            )
        chosen = [
            {"reference_id": ref.reference_id, "entity_id": cast.entity_id, "entity_name": cast.entity_name,
             "reason": reason}
            for cast, ref, reason in proposal.chosen
        ]  # fmt: skip
        left_out = [
            f"“{cast.entity_name}” ficou fora pelo limite de {cap.label} ({cap.confirmed_references} no total, com o "
            "Quadro A)."
            for cast, _, _ in proposal.left_out
        ]
        reasons = [f"{c['entity_name']}: {c['reason']}" for c in chosen]
        now = utc_now()
        revision = _write_revision(
            conn, prompt, fields, deps.model_copy(update={"video_reference_ids": ids}),
            change_kind="video_references_default", changed=[],
            provenance={"method": "video_references_default", "rule": DEFAULT_VIDEO_RULE, "author": "regra_do_agente",
                        "requested_by": actor, "requested_by_kind": actor_kind, "model": cap.key,
                        "limit_total": cap.confirmed_references, "chosen": chosen, "left_out": left_out,
                        "pending": proposal.pending},
            base_state=ReviewState.DRAFT, actor=AGENT_RULE_ACTOR,
            note="; ".join([*reasons, *left_out, *proposal.pending]), now=now,
        )  # fmt: skip
        who = "agente" if actor_kind == "agent" else "usuário"
        record_history(
            conn, prompt["project_id"], "prompt_video_references_default",
            f"Roteiro do bloco {deps.block_position:02d}: imagens que vão no vídeo (Elementos) pela ESCOLHA PADRÃO — "
            f"regra do agente, não escolha humana; pedida por {actor} ({who}). {'; '.join(reasons)}."
            + (" " + " ".join(left_out) if left_out else "")
            + (" " + " ".join(proposal.pending) if proposal.pending else "")
            + " Aprove de novo antes do pacote de vídeo.",
            AGENT_RULE_ACTOR, subject_type=SubjectType.PROMPT.value, subject_id=prompt_id, subject_revision=revision,
            details={"reference_ids": ids, "rule": DEFAULT_VIDEO_RULE, "actor_kind": "agent", "requested_by": actor,
                     "requested_by_kind": actor_kind, "model": cap.key, "left_out": left_out,
                     "pending": proposal.pending},
            now=now,
        )  # fmt: skip
        return prompt_view_in(conn, prompt_id)


def set_essentials(
    db: Database, prompt_id: str, data: EssentialsUpdate, actor: str = "revisor local"
) -> PromptView:
    """Marca os itens que não podem faltar na cena. Entram no texto exportado e na frente da escolha automática."""
    with db.transaction() as conn:
        prompt = _prompt_row(conn, prompt_id)
        fields, _, deps = _snapshot(_current_revision_row(conn, prompt))
        if prompt["revision"] != data.expected_revision:
            raise RevisionConflict(
                f"{_what(deps)} foi alterado (revisão atual {prompt['revision']}, esperada {data.expected_revision}). "
                "Nada foi gravado; recarregue.",
                current_revision=prompt["revision"],
            )
        present = {cast.entity_id for cast in deps.cast}
        unknown = [i for i in data.entity_ids if i not in present]
        if unknown:
            raise InvalidOperation(
                "Só itens do elenco desta cena podem ser essenciais.",
                code="essential_unknown",
                entities=unknown,
            )
        ids = list(dict.fromkeys(data.entity_ids)) or None
        new_deps = deps.model_copy(update={"essential_entity_ids": ids})
        if new_deps == deps:
            return prompt_view_in(conn, prompt_id)
        now = utc_now()
        revision = _write_revision(
            conn, prompt, fields, new_deps, change_kind="essentials", changed=[],
            provenance={"method": "essentials"}, base_state=ReviewState.DRAFT, actor=actor, note=None, now=now,
        )  # fmt: skip
        names = [c.entity_name for i in (ids or []) for c in deps.cast if c.entity_id == i]
        record_history(
            conn, prompt["project_id"], "prompt_essentials",
            f"Prompt do bloco {deps.block_position:02d}: essenciais — {', '.join(names) or 'nenhum'}.",
            actor, subject_type=SubjectType.PROMPT.value, subject_id=prompt_id, subject_revision=revision,
            details={"entity_ids": ids}, now=now,
        )  # fmt: skip
        return prompt_view_in(conn, prompt_id)
