import { BadgeCheck, Check, ShieldCheck, TriangleAlert, Undo2, X } from "lucide-react";
import { useState, type ReactNode } from "react";
import { api, errorMessage } from "../api/client";
import type { AggregateReview, Decision, ReviewInfo, ReviewState, SubjectType } from "../api/types";
import { REVIEW_STATES, STATE_ORDER, stateLabel } from "../lib/labels";
import { formatDateTime } from "../lib/time";
import { useToast } from "./feedback";
import { Button, cx } from "./ui";
import { NavLink } from "../navigation";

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

const ACTOR_KIND: Record<string, string> = { human: " (pessoa)", agent: " (agente)", not_recorded: " (tipo de ator não registrado)" };

/** Quem aprovou e o tipo de ator, numa linha curta para cabeçalhos e listas (aprovado ou aprovação desatualizada). */
export function approvedBy(review: ReviewInfo, feminine = false): string | null {
  const last = review.last_decision;
  if (!last || last.decision !== "approved" || (review.state !== "approved" && review.state !== "stale")) return null;
  const head = review.state === "stale" ? "Aprovação desatualizada; aprovad" + (feminine ? "a" : "o") : feminine ? "Aprovada" : "Aprovado";
  return `${head} na revisão ${last.subject_revision} por ${last.actor_name}${ACTOR_KIND[last.actor_kind] ?? ""} em ${formatDateTime(last.created_at)}`;
}

const by = (last: ReviewInfo["last_decision"]) =>
  last && last.decision === "approved" ? ` por ${last.actor_name}${ACTOR_KIND[last.actor_kind] ?? ""}` : "";

/** Frase sobre a última decisão, ligada à revisão exata. */
export function decisionSentence(review: ReviewInfo, currentRevision: number, feminine = false): string {
  const last = review.last_decision;
  const word = (masc: string, fem: string) => (feminine ? fem : masc);
  if (review.state === "approved" && last) {
    return `${word("Aprovado", "Aprovada")} na revisão ${last.subject_revision} por ${last.actor_name}${ACTOR_KIND[last.actor_kind] ?? ""} em ${formatDateTime(last.created_at)}.`;
  }
  if (review.state === "stale") {
    // Prompts também ficam desatualizados sem nova revisão, quando muda algo que usam (bloco, elenco, imagens).
    if (review.approved_revision === currentRevision) {
      return `Aprovação desatualizada: a revisão ${currentRevision} foi aprovada${by(last)}, mas algo que ela usa mudou depois.`;
    }
    return `Aprovação desatualizada: a revisão ${review.approved_revision ?? "?"} foi aprovada${by(last)}, mas o conteúdo agora está na revisão ${currentRevision}.`;
  }
  if (review.state === "rejected" && last) {
    const note = last.note ? ` Motivo: ${last.note}` : "";
    return `${word("Rejeitado", "Rejeitada")} na revisão ${last.subject_revision} por ${last.actor_name}${ACTOR_KIND[last.actor_kind] ?? ""}.${note}`;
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

// ------------------------------------------------------------------ cartão de revisão (etapa 2)

interface ReviewCardProps {
  subjectType: SubjectType;
  subjectId: string;
  revision: number;
  review: ReviewInfo;
  /** Nome do que está sendo revisado, para os avisos (ex.: “Personagem “6 verde””). */
  label: string;
  title?: string;
  feminine?: boolean;
  /** Há alterações não salvas: a decisão vale para a revisão salva. */
  dirty?: boolean;
  /** Motivos que impedem a aprovação (vazio = pode aprovar). */
  blockers?: string[];
  compact?: boolean;
  children?: ReactNode;
  /** Decidir só em Para aprovar (Coletex, 12/10): com o endereço, aprovar e rejeitar viram um link para lá. Retirar
   * uma aprovação continua aqui (desfaz, não aprova). */
  decideIn?: string;
  onDecided: () => Promise<void> | void;
}

/** Decisão humana (aprovar, rejeitar, retirar) sobre a revisão exata de qualquer item. */
export function ReviewCard({
  subjectType,
  subjectId,
  revision,
  review,
  label,
  title = "Revisão humana",
  feminine = false,
  dirty = false,
  blockers = [],
  compact = false,
  children,
  decideIn,
  onDecided,
}: ReviewCardProps) {
  const notify = useToast();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [rejecting, setRejecting] = useState(false);
  const [note, setNote] = useState("");
  const approved = review.state === "approved";

  async function decide(decision: Decision, reason?: string) {
    setBusy(true);
    setError(null);
    try {
      const result = await api.decide({
        subject_type: subjectType,
        subject_id: subjectId,
        subject_revision: revision,
        decision,
        note: reason?.trim() || undefined,
      });
      const a = feminine ? "a" : "o";
      const words = { approved: `aprovad${a}`, rejected: `rejeitad${a}`, revoked: "com aprovação retirada" } as const;
      notify(`${label} ${words[decision]} (revisão ${result.decision.subject_revision}).`, decision === "rejected" ? "info" : "success");
      setRejecting(false);
      setNote("");
      await onDecided();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className={cx("review-card", `review-card--${review.state}`, compact && "review-card--compact")} aria-label={title.includes(label) ? title : `${title}: ${label}`}>
      <div className="review-card__head">
        <h3 className="review-card__title">
          <ShieldCheck aria-hidden="true" size={16} strokeWidth={2} />
          {title}
        </h3>
        <StatusBadge state={review.state} feminine={feminine} />
      </div>
      <p className="review-card__sentence">{decisionSentence(review, revision, feminine)}</p>
      {children}
      {blockers.length > 0 && !approved && (
        <div className="review-card__blockers" data-testid="review-blockers">
          <p>
            <strong>Ainda não pode ser aprovad{feminine ? "a" : "o"}:</strong>
          </p>
          <ul>
            {blockers.map((message) => (
              <li key={message}>{message}</li>
            ))}
          </ul>
        </div>
      )}
      {error && (
        <p className="review-card__error" role="alert">
          {error}
        </p>
      )}
      {dirty ? (
        <p className="review-card__hint">
          <TriangleAlert aria-hidden="true" size={15} strokeWidth={2} />
          Salve ou descarte as alterações antes de decidir: a decisão vale para a revisão salva.
        </p>
      ) : decideIn && !approved && review.state !== "rejected" && blockers.length > 0 ? (
        <p className="review-card__hint" data-testid="review-decide-later">
          Resolva o que falta acima; depois a decisão aparece em Para aprovar.
        </p>
      ) : decideIn && !approved && review.state !== "rejected" ? (
        <div className="review-card__actions">
          <NavLink className={cx("btn", "btn--approve", compact && "btn--sm")} to={decideIn} title={blockers.length > 0 ? blockers.join(" ") : undefined}>
            <Check aria-hidden="true" size={compact ? 14 : 16} /> Decidir em Para aprovar (revisão {revision})
          </NavLink>
        </div>
      ) : rejecting ? (
        <div className="reject-box">
          <label className="field">
            <span className="field__label">Motivo da rejeição (opcional)</span>
            <input value={note} onChange={(e) => setNote(e.target.value)} maxLength={500} autoFocus />
          </label>
          <div className="button-row">
            <Button variant="danger" icon={X} disabled={busy} onClick={() => void decide("rejected", note)}>
              Confirmar rejeição da revisão {revision}
            </Button>
            <Button variant="ghost" onClick={() => setRejecting(false)}>
              Cancelar
            </Button>
          </div>
        </div>
      ) : (
        <div className="review-card__actions">
          {approved ? (
            <Button size={compact ? "sm" : "md"} icon={Undo2} disabled={busy} onClick={() => void decide("revoked")}>
              Retirar aprovação
            </Button>
          ) : (
            <Button
              size={compact ? "sm" : "md"}
              variant="approve"
              icon={Check}
              disabled={busy || blockers.length > 0}
              title={blockers.length > 0 ? blockers.join(" ") : undefined}
              onClick={() => void decide("approved")}
            >
              Aprovar revisão {revision}
            </Button>
          )}
          {review.state !== "rejected" && (
            <Button size={compact ? "sm" : "md"} variant="ghost" icon={X} disabled={busy} onClick={() => setRejecting(true)}>
              Rejeitar…
            </Button>
          )}
        </div>
      )}
    </section>
  );
}
