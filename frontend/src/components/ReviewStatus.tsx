import type { AggregateReview, ReviewInfo, ReviewState } from "../api/types";
import { REVIEW_STATES, stateLabel } from "../lib/labels";
import { formatDateTime } from "../lib/time";

interface BadgeProps {
  state: ReviewState;
  feminine?: boolean;
}

/** Estado de revisão com ícone e texto (a cor é só reforço). */
export function StatusBadge({ state, feminine = false }: BadgeProps) {
  const info = REVIEW_STATES[state];
  return (
    <span className={`badge badge--${state}`} title={info.description} data-state={state}>
      <span className="badge__icon" aria-hidden="true">
        {info.icon}
      </span>
      <span className="badge__text">{stateLabel(state, feminine)}</span>
    </span>
  );
}

/** Frase sobre a última decisão humana, ligada à revisão exata. */
export function decisionSentence(review: ReviewInfo, currentRevision: number, feminine = false): string {
  const last = review.last_decision;
  const word = (masc: string, fem: string) => (feminine ? fem : masc);
  if (review.state === "approved" && last) {
    return `${word("Aprovado", "Aprovada")} na revisão ${last.subject_revision} por ${last.actor_name} em ${formatDateTime(last.created_at)}.`;
  }
  if (review.state === "stale") {
    return `Aprovação desatualizada: a revisão ${review.approved_revision ?? "?"} foi aprovada, mas o conteúdo agora está na revisão ${currentRevision}.`;
  }
  if (review.state === "rejected" && last) {
    const note = last.note ? ` Motivo: ${last.note}` : "";
    return `${word("Rejeitado", "Rejeitada")} na revisão ${last.subject_revision} por ${last.actor_name}.${note}`;
  }
  if (review.state === "draft") {
    return "Editado no estúdio, sem decisão humana nesta revisão.";
  }
  return "Ainda sem revisão humana.";
}

interface AggregateProps {
  label: string;
  itemLabel: string;
  review: AggregateReview;
  busy?: boolean;
  onApprove: () => void;
  onRevoke: () => void;
}

/** Barra do storyboard ou da transcrição inteiros: progresso e aprovação da revisão exata. */
export function AggregateStatus({ label, itemLabel, review, busy = false, onApprove, onRevoke }: AggregateProps) {
  const approved = review.counts.approved ?? 0;
  const pending = review.total - approved;
  const feminine = review.subject_type === "transcript";
  return (
    <div className="aggregate" aria-label={`${label}: situação da revisão`}>
      <div className="aggregate__summary">
        <strong>{label}</strong>
        <span className="aggregate__meta">revisão {review.revision}</span>
        <StatusBadge state={review.state} feminine={feminine} />
        <span className="aggregate__count">
          {approved} de {review.total} {itemLabel} aprovad{feminine ? "as" : "os"}
        </span>
      </div>
      <div className="aggregate__actions">
        {review.state === "approved" ? (
          <button type="button" className="button button--quiet" onClick={onRevoke} disabled={busy}>
            Retirar aprovação
          </button>
        ) : (
          <button
            type="button"
            className="button"
            onClick={onApprove}
            disabled={busy || !review.can_approve}
            title={review.can_approve ? undefined : `Aprove cada um dos ${itemLabel} antes (faltam ${pending}).`}
          >
            Aprovar {label.toLowerCase()} (rev {review.revision})
          </button>
        )}
        {!review.can_approve && review.total > 0 && (
          <span className="aggregate__hint">
            Faltam {pending} {itemLabel} para liberar a aprovação.
          </span>
        )}
      </div>
    </div>
  );
}
