"""Revisão em conjunto de uma ou mais cenas: tudo o que ainda falta aprovar para o prompt da cena (o bloco, os itens
do elenco, as aparências usadas, as imagens e o prompt) numa só decisão, com as revisões exatas vistas ao abrir.

- Se algum item mudou entre abrir e aprovar, nada é aprovado (recusa tudo, sem deixar metade).
- O prompt só entra se o que o bloqueia for resolvido pelo próprio conjunto; falta de campo, texto desatualizado ou
  proposta pendente ficam de fora, com o motivo.
- Cada decisão guarda o ator e o tipo (usuário ou agente) e fica ligada ao conjunto; o histórico resume o conjunto.
"""

from __future__ import annotations

import uuid

from pydantic import BaseModel, ConfigDict, Field

from ..adaptation.service import production_titles
from ..domain.errors import DomainError, InvalidOperation, RevisionConflict
from ..domain.models import Decision, ReviewState, SubjectType
from ..library.service import record_library_decision
from ..projects.service import get_workspace
from ..prompts.service import prompts_board, record_prompt_decision
from ..storage.database import Database, dumps, utc_now
from ..storage.history import record_history
from ..storage.media import MediaStore
from ..storyboard.service import record_decision

ORDER = {
    "storyboard_block": 0,
    "library_entity": 1,
    "library_variant": 2,
    "library_reference": 3,
    "prompt": 4,
}
RESOLVED_BY_SET = {"block", "entity", "variant", "reference"}


class ReviewSetItem(BaseModel):
    subject_type: str
    subject_id: str
    revision: int
    label: str
    state: str
    blocks: list[int] = Field(default_factory=list)
    provisional: bool = Field(
        default=False,
        description="Imagem gerada (tentativa importada): no conjunto entra em USO PROVISÓRIO — a revisão audiovisual "
        "não é feita no conjunto e fica pendente.",
    )


class ReviewSetExcluded(BaseModel):
    label: str
    reason: str


class ReviewSetView(BaseModel):
    project_id: str
    block_ids: list[str]
    items: list[ReviewSetItem]
    excluded: list[ReviewSetExcluded]
    needs_note: bool = Field(
        default=False,
        description="O conjunto tem imagem que entra em uso provisório: aprovar exige uma nota.",
    )


class ReviewSetChoice(BaseModel):
    model_config = ConfigDict(extra="forbid")

    subject_type: str
    subject_id: str
    revision: int = Field(ge=1)


class ReviewSetApprove(BaseModel):
    model_config = ConfigDict(extra="forbid")

    block_ids: list[str] = Field(min_length=1, max_length=200)
    items: list[ReviewSetChoice] = Field(min_length=1, max_length=500)
    note: str | None = Field(
        default=None,
        max_length=1000,
        description="Nota do uso provisório (obrigatória com imagem gerada no conjunto).",
    )


class ReviewSetResult(BaseModel):
    review_set_id: str
    approved: list[str]
    failed: list[str]
    message: str


def _pending(state) -> bool:
    return (state.value if hasattr(state, "value") else state) != ReviewState.APPROVED.value


def build_review_set(db: Database, store: MediaStore, project_id: str, block_ids: list[str]) -> ReviewSetView:
    ws = get_workspace(db, store, project_id)
    board = {e.block_id: e for e in prompts_board(db, project_id).entries}
    positions = {b.id: b.position for b in ws.blocks}
    unknown = [b for b in block_ids if b not in positions]
    if unknown:
        raise InvalidOperation("Bloco inexistente neste projeto.", code="unknown_block", blocks=unknown)
    items: dict[tuple[str, str], ReviewSetItem] = {}
    excluded: list[ReviewSetExcluded] = []
    from ..library.asset_prompts import attempt_references, blocked_references  # noqa: PLC0415 - evita ciclo

    # imagem importada que a verificação técnica bloqueia: fica fora do conjunto, com o motivo
    blocked = blocked_references(db, store, project_id)
    # imagens geradas (tentativas importadas de um pacote): entram em uso provisório no conjunto
    attempts = attempt_references(db, project_id)
    shown_blocked: set[str] = set()

    def add(kind: str, subject_id: str, revision: int, label: str, state, position: int) -> None:
        item = items.setdefault(
            (kind, subject_id),
            ReviewSetItem(subject_type=kind, subject_id=subject_id, revision=revision, label=label,
                          state=state.value if hasattr(state, "value") else str(state)),
        )  # fmt: skip
        if position not in item.blocks:
            item.blocks.append(position)

    with db.read() as conn:
        ptitles = production_titles(conn, project_id, {b.id: b.title for b in ws.blocks})
    for block_id in block_ids:
        block = next(b for b in ws.blocks if b.id == block_id)
        pos = block.position
        if _pending(block.review.state):
            original = f" (título original: “{block.title}”)" if ptitles[block.id] != block.title else ""
            add(
                "storyboard_block",
                block.id,
                block.revision,
                f"Cena {pos:02d} — {ptitles[block.id]}{original}",
                block.review.state,
                pos,
            )
        entry = board.get(block_id)
        for member in entry.cast if entry else []:
            if _pending(member.entity_state):
                add(
                    "library_entity",
                    member.entity_id,
                    member.entity_revision,
                    f"Ficha: {member.name}",
                    member.entity_state,
                    pos,
                )
            if member.variant_id and member.variant_state and _pending(member.variant_state):
                add("library_variant", member.variant_id, member.variant_revision or 1,
                    f"Aparência “{member.variant_name}” de {member.name}", member.variant_state, pos)  # fmt: skip
            for ref in member.references:
                if _pending(ref.state) and ref.variant_id in (None, member.variant_id) and ref.id in blocked:
                    if ref.id not in shown_blocked:
                        shown_blocked.add(ref.id)
                        excluded.append(
                            ReviewSetExcluded(label=f"Imagem de {member.name}", reason=blocked[ref.id])
                        )
                elif _pending(ref.state) and ref.variant_id in (None, member.variant_id):
                    add("library_reference", ref.id, ref.revision, f"Imagem de {member.name}: {ref.caption[:60] or 'sem legenda'}",
                        ref.state, pos)  # fmt: skip
                    if ref.id in attempts:
                        items[("library_reference", ref.id)].provisional = True
        prompt = entry.prompt if entry else None
        if prompt is None:
            excluded.append(
                ReviewSetExcluded(label=f"Prompt da cena {pos:02d}", reason="a cena ainda não tem prompt")
            )
        elif _pending(prompt.review.state):
            other = [b.message for b in prompt.blockers if b.kind not in RESOLVED_BY_SET]
            if prompt.pending_proposals:
                excluded.append(ReviewSetExcluded(label=f"Prompt da cena {pos:02d}",
                                                  reason="há proposta pendente: aceite ou descarte antes"))  # fmt: skip
            elif other:
                excluded.append(ReviewSetExcluded(label=f"Prompt da cena {pos:02d}", reason=" ".join(other)))
            else:
                add("prompt", prompt.id, prompt.revision, f"Prompt da cena {pos:02d}",
                    prompt.review.state, pos)  # fmt: skip
    ordered = sorted(items.values(), key=lambda i: (ORDER[i.subject_type], i.label))
    return ReviewSetView(project_id=project_id, block_ids=block_ids, items=ordered, excluded=excluded,
                         needs_note=any(i.provisional for i in ordered))  # fmt: skip


def approve_review_set(
    db: Database, store: MediaStore, project_id: str, data: ReviewSetApprove, actor: str, actor_kind: str
) -> ReviewSetResult:
    current = build_review_set(db, store, project_id, data.block_ids)
    now_items = {(i.subject_type, i.subject_id): i for i in current.items}
    changed = [
        c for c in data.items
        if (c.subject_type, c.subject_id) not in now_items or now_items[(c.subject_type, c.subject_id)].revision != c.revision
    ]  # fmt: skip
    if changed:
        raise RevisionConflict(
            "Algo mudou desde que o conjunto foi aberto (ou já foi aprovado): nada foi aprovado. Abra o conjunto de novo.",
            current_revision=0,
            items=[f"{c.subject_type}:{c.subject_id}" for c in changed],
        )
    provisional = {
        c.subject_id for c in data.items
        if now_items[(c.subject_type, c.subject_id)].provisional
    }  # fmt: skip
    note = (data.note or "").strip()
    if provisional and not note:
        raise InvalidOperation(
            "O conjunto tem imagem gerada, que entra em uso provisório (a revisão audiovisual não é feita no conjunto): "
            "escreva uma nota.",
            code="note_required",
        )
    set_id = str(uuid.uuid4())
    approved: list[str] = []
    failed: list[str] = []
    approved_images: list[str] = []
    for choice in sorted(data.items, key=lambda c: ORDER.get(c.subject_type, 9)):
        item = now_items[(choice.subject_type, choice.subject_id)]
        try:
            if choice.subject_type == "prompt":
                outcome = record_prompt_decision(
                    db, choice.subject_id, choice.revision, Decision.APPROVED, actor
                )
            elif choice.subject_type == "storyboard_block":
                outcome = record_decision(
                    db,
                    SubjectType.STORYBOARD_BLOCK,
                    choice.subject_id,
                    choice.revision,
                    Decision.APPROVED,
                    actor,
                )
            else:
                outcome = record_library_decision(
                    db,
                    store,
                    SubjectType(choice.subject_type),
                    choice.subject_id,
                    choice.revision,
                    Decision.APPROVED,
                    actor,
                    f"Uso provisório (aprovada no conjunto): {note}"
                    if choice.subject_id in provisional
                    else None,
                )
                if choice.subject_id in provisional:
                    approved_images.append(choice.subject_id)
            with db.transaction() as conn:
                conn.execute(
                    "INSERT OR REPLACE INTO decision_actor_kinds (decision_id, actor_kind, review_set_id) VALUES (?, ?, ?)",
                    (outcome.decision.id, actor_kind, set_id),
                )
            approved.append(item.label)
        except DomainError as exc:
            failed.append(f"{item.label}: {exc}")
    from ..library.asset_prompts import mark_provisional  # noqa: PLC0415 - evita ciclo

    in_use = mark_provisional(db, approved_images, note) if approved_images else 0
    who = "agente" if actor_kind == "agent" else "usuário"
    message = (
        f"Conjunto aprovado por {actor} ({who}): {len(approved)} item(ns)"
        + (f"; {in_use} imagem(ns) em uso provisório (revisão audiovisual não concluída)" if in_use else "")
        + (f"; {len(failed)} não aprovado(s)." if failed else ".")
        + (f" Nota: {note}" if note else "")
    )
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO review_sets (id, project_id, actor, actor_kind, items_json, result_json, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (set_id, project_id, actor, actor_kind, dumps([c.model_dump() for c in data.items]),
             dumps({"approved": approved, "failed": failed}), utc_now()),
        )  # fmt: skip
        record_history(
            conn, project_id, "review_set_approved", message, actor,
            subject_type="review_set", subject_id=set_id,
            details={"actor_kind": actor_kind, "approved": approved, "failed": failed, "blocks": data.block_ids,
                     "note": note or None},
        )  # fmt: skip
    return ReviewSetResult(review_set_id=set_id, approved=approved, failed=failed, message=message)
