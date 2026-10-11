"""Herança não é decisão nova: somente aprovação anterior com arquivos idênticos conferidos."""

from ..domain.models import Decision, SubjectType
from ..storage.approvals import insert_decision


def inherit_verified(conn, copied, entity_approved, approved_variants, approved_references, verified, note, actor, now):
    decisions = []
    if entity_approved and copied.references and all(r.id in verified for r in copied.references):
        decisions.append((SubjectType.LIBRARY_ENTITY, copied))
    for variant in copied.variants:
        refs = [r for r in copied.references if r.variant_id == variant.id]
        if variant.id in approved_variants and refs and all(r.id in verified for r in refs):
            decisions.append((SubjectType.LIBRARY_VARIANT, variant))
    decisions.extend((SubjectType.LIBRARY_REFERENCE, r) for r in copied.references
                     if r.id in approved_references and r.id in verified)
    for subject_type, item in decisions:
        decision_id = insert_decision(
            conn, project_id=copied.project_id, subject_type=subject_type.value, subject_id=item.id,
            subject_revision=item.revision, decision=Decision.APPROVED, actor=actor, note=note,
            summary=f"“{item.id}”: aprovação {note}.", now=now,
        )
        conn.execute("INSERT INTO decision_actor_kinds (decision_id, actor_kind) VALUES (?, 'agent')", (decision_id,))
