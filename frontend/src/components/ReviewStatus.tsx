import { BadgeCheck, Undo2 } from "lucide-react";
import type { ReactNode } from "react";
import type { AggregateReview, ReviewInfo, ReviewState } from "../api/types";
import { REVIEW_STATES, STATE_ORDER, stateLabel } from "../lib/labels";
import { formatDateTime } from "../lib/time";
import { Button } from "./ui";

interface BadgeProps {
  state: ReviewState;
  feminine?: boolean;
  /** Versão compacta: só o ícone fica visível; o texto continua para leitores de tela. */
  compact?: boolean;
}

/** Estado de revisão com ícone e texto (a cor é só reforço). */
export function StatusBadge({ state, feminine = false, compact = false }: BadgeProps) {
  const info = REVIEW_STATES[state];
  const label = stateLabel(state, feminine);
  return (
    <span className={`badge badge--${state}${compact ? " badge--compact" : ""}`} title={info.description} data-state={state}>
      <info.Icon aria-hidden="true" size={13} strokeWidth={2.25} />
      <span className={compact ? "sr-only" : "badge__text"}>{label}</span>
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

interface MeterProps {
  counts: Record<ReviewState, number>;
  total: number;
  itemLabel: string;
  feminine?: boolean;
}

/** Barra empilhada por estado de revisão, com resumo legível. */
export function ReviewMeter({ counts, total, itemLabel, feminine = false }: MeterProps) {
  const approved = counts.approved ?? 0;
  const summary = `${approved} de ${total} ${itemLabel} aprovad${feminine ? "as" : "os"}`;
  return (
    <div className="meter-wrap">
      <div className="meter" role="img" aria-label={summary}>
        {total === 0 ? (
          <span className="meter__seg meter__seg--empty" />
        ) : (
          STATE_ORDER.map((state) =>
            counts[state] ? (
              <span
                key={state}
                className={`meter__seg meter__seg--${state}`}
                style={{ flexGrow: counts[state] }}
                title={`${stateLabel(state, feminine)}: ${counts[state]}`}
              />
            ) : null,
          )
        )}
      </div>
      <span className="meter__text">{summary}</span>
    </div>
  );
}

interface AggregateProps {
  label: string;
  itemLabel: string;
  review: AggregateReview;
  busy?: boolean;
  onApprove: () => void;
  onRevoke: () => void;
  extra?: ReactNode;
}

/** Barra do storyboard ou da transcrição inteiros: progresso e aprovação da revisão exata. */
export function AggregateStatus({ label, itemLabel, review, busy = false, onApprove, onRevoke, extra }: AggregateProps) {
  const approved = review.counts.approved ?? 0;
  const pending = review.total - approved;
  const feminine = review.subject_type === "transcript";
  const problems = review.problems ?? [];
  const blockedReason =
    problems.length > 0
      ? `Resolva antes: ${problems.join(" ")}`
      : `Aprove cada um dos ${itemLabel} antes (faltam ${pending}).`;
  return (
    <div className="aggregate" aria-label={`${label}: situação da revisão`}>
      <div className="aggregate__title">
        <strong>{label}</strong>
        <span className="aggregate__rev mono">rev {review.revision}</span>
        <StatusBadge state={review.state} feminine={feminine} />
      </div>
      <ReviewMeter counts={review.counts} total={review.total} itemLabel={itemLabel} feminine={feminine} />
      <div className="aggregate__actions">
        {extra}
        {review.state === "approved" ? (
          <Button size="sm" icon={Undo2} onClick={onRevoke} disabled={busy}>
            Retirar aprovação
          </Button>
        ) : (
          <Button
            size="sm"
            variant="approve"
            icon={BadgeCheck}
            onClick={onApprove}
            disabled={busy || !review.can_approve}
            title={review.can_approve ? undefined : blockedReason}
          >
            Aprovar {label.toLowerCase()} (rev {review.revision})
          </Button>
        )}
      </div>
      {problems.length > 0 && (
        <div className="aggregate__problems" data-testid="aggregate-problems">
          <p>
            <strong>{feminine ? "A transcrição" : "O storyboard"} não pode ser {feminine ? "aprovada" : "aprovado"} assim:</strong>
          </p>
          <ul>
            {problems.map((problem) => (
              <li key={problem}>{problem}</li>
            ))}
          </ul>
          {!feminine && (
            <p>Ajuste os limites: o primeiro bloco começa em 0, o último termina no fim do vídeo e cada bloco começa onde o anterior termina.</p>
          )}
        </div>
      )}
      {!review.can_approve && pending > 0 && (
        <p className="aggregate__hint">
          Faltam {pending} {itemLabel} para liberar a aprovação {feminine ? "da transcrição inteira" : "do storyboard inteiro"}.
        </p>
      )}
    </div>
  );
}
