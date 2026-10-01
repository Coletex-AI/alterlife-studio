"""Revisões e aprovações.

O estado de revisão nunca é gravado como verdade própria: ele é derivado da revisão atual do
item e da sequência de decisões humanas (registros imutáveis, cada um ligado a uma revisão exata).
Assim uma edição torna uma aprovação anterior "desatualizada" sem precisar apagar nada.
"""

from __future__ import annotations

from collections.abc import Sequence

from .errors import InvalidOperation, RevisionConflict
from .models import AggregateReview, Decision, DecisionInfo, ReviewInfo, ReviewState, SubjectType

ITEM_SUBJECTS = (SubjectType.STORYBOARD_BLOCK, SubjectType.TRANSCRIPT_SEGMENT)
AGGREGATE_SUBJECTS = (SubjectType.STORYBOARD, SubjectType.TRANSCRIPT)


def _approved_revision(decisions: Sequence[DecisionInfo]) -> int | None:
    """Revisão da aprovação vigente (mesmo desatualizada); rejeição ou retirada posterior a anulam."""
    latest = decisions[-1] if decisions else None
    if latest is not None and latest.decision == Decision.APPROVED:
        return latest.subject_revision
    return None


def derive_item_review(
    current_revision: int, base_state: ReviewState, decisions: Sequence[DecisionInfo]
) -> ReviewInfo:
    """Estado de um bloco ou fala. `decisions` em ordem cronológica.

    - última decisão "aprovado" na revisão atual → approved; em revisão anterior → stale;
    - última decisão "rejeitado" na revisão atual → rejected;
    - caso contrário (sem decisão, aprovação retirada, rejeição de revisão antiga) → estado-base
      (`needs_review` para conteúdo automático intocado, `draft` após edição humana).
    """
    latest = decisions[-1] if decisions else None
    if latest is not None and latest.decision == Decision.APPROVED:
        state = ReviewState.APPROVED if latest.subject_revision == current_revision else ReviewState.STALE
    elif (
        latest is not None
        and latest.decision == Decision.REJECTED
        and latest.subject_revision == current_revision
    ):
        state = ReviewState.REJECTED
    else:
        state = base_state
    return ReviewInfo(state=state, last_decision=latest, approved_revision=_approved_revision(decisions))


def derive_aggregate_review(
    subject_type: SubjectType,
    subject_id: str,
    current_revision: int,
    item_states: Sequence[ReviewState],
    decisions: Sequence[DecisionInfo],
    problems: Sequence[str] = (),
) -> AggregateReview:
    """Estado do storyboard ou da transcrição inteiros.

    A aprovação do conjunto vale só para a revisão exata do conjunto, enquanto todos os itens
    continuarem aprovados e o conjunto não tiver `problems` (ex.: trecho do vídeo fora dos blocos);
    qualquer mudança posterior a deixa desatualizada.
    """
    counts = {state: 0 for state in ReviewState}
    for state in item_states:
        counts[state] += 1
    total = len(item_states)
    approvable = total > 0 and counts[ReviewState.APPROVED] == total and not problems
    latest = decisions[-1] if decisions else None
    if latest is not None and latest.decision == Decision.APPROVED:
        current = latest.subject_revision == current_revision and approvable
        state = ReviewState.APPROVED if current else ReviewState.STALE
    elif (
        latest is not None
        and latest.decision == Decision.REJECTED
        and latest.subject_revision == current_revision
    ):
        state = ReviewState.REJECTED
    else:
        state = ReviewState.NEEDS_REVIEW
    return AggregateReview(
        subject_type=subject_type,
        subject_id=subject_id,
        revision=current_revision,
        state=state,
        total=total,
        counts=counts,
        can_approve=approvable,
        problems=list(problems),
        last_decision=latest,
    )


def check_revision(subject_revision: int, current_revision: int, what: str) -> None:
    if subject_revision != current_revision:
        raise RevisionConflict(
            f"{what} está na revisão {current_revision}, não na {subject_revision}. "
            "Recarregue antes de decidir: nada foi gravado.",
            current_revision=current_revision,
        )


def check_item_decision(decision: Decision, current_state: ReviewState) -> None:
    if decision == Decision.REVOKED and current_state != ReviewState.APPROVED:
        raise InvalidOperation("Só é possível retirar uma aprovação vigente.", code="nothing_to_revoke")


def check_aggregate_decision(decision: Decision, review: AggregateReview, item_label: str) -> None:
    if decision == Decision.APPROVED and not review.can_approve:
        pending = review.total - review.counts[ReviewState.APPROVED]
        if review.total > 0 and review.problems:
            # Hoje só o storyboard tem problemas de conjunto: trechos do vídeo fora dos blocos.
            raise InvalidOperation(
                f"O storyboard não cobre o vídeo inteiro: {' '.join(review.problems)} "
                "Ajuste os limites dos blocos antes de aprovar o storyboard.",
                code="storyboard_coverage",
                problems=list(review.problems),
            )
        if review.total == 0:
            message = f"Não há {item_label} para aprovar."
        else:
            message = f"Aprove cada um dos {item_label} antes (faltam {pending} de {review.total})."
        raise InvalidOperation(message, code="items_pending", pending=pending)
    if decision == Decision.REVOKED and review.state != ReviewState.APPROVED:
        raise InvalidOperation("Só é possível retirar uma aprovação vigente.", code="nothing_to_revoke")


def is_repeated_decision(decision: Decision, subject_revision: int, latest: DecisionInfo | None) -> bool:
    """Clique repetido: mesma decisão sobre a mesma revisão já é a última registrada."""
    return (
        latest is not None
        and latest.decision == decision
        and latest.subject_revision == subject_revision
        and decision != Decision.REVOKED
    )
