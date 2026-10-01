import { ChevronDown, History } from "lucide-react";
import { useState } from "react";
import { errorMessage } from "../api/client";
import type { RevisionEntry } from "../api/types";
import { CHANGE_KINDS, FIELD_LABELS, fieldList } from "../lib/labels";
import { formatDateTime, formatSeconds } from "../lib/time";
import { cx } from "./ui";

function snapshotValue(key: string, value: unknown): string {
  if (value === null || value === undefined || value === "") return "—";
  if (key.endsWith("_us") && typeof value === "number") return `${formatSeconds(value)} s`;
  if (Array.isArray(value)) return value.length ? `${value.length} item(ns)` : "nenhum";
  if (typeof value === "boolean") return value ? "sim" : "não";
  return String(value);
}

interface Props {
  title: string;
  load: () => Promise<RevisionEntry[]>;
  /** Muda quando o item ganha revisão nova: o histórico aberto é recarregado. */
  revision: number;
  /** Versão discreta, para usar dentro de linhas de tabela. */
  compact?: boolean;
  /** Rótulos de tipo de mudança próprios do item (ex.: biblioteca). */
  changeLabels?: Record<string, string>;
}

/** Revisões de um bloco ou fala, carregadas ao abrir. Cada revisão guarda o instantâneo completo. */
export function RevisionHistory({ title, load, revision, compact = false, changeLabels }: Props) {
  const kinds = changeLabels ? { ...CHANGE_KINDS, ...changeLabels } : CHANGE_KINDS;
  const [entries, setEntries] = useState<RevisionEntry[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loadedFor, setLoadedFor] = useState<number | null>(null);

  async function fetchEntries() {
    try {
      setEntries(await load());
      setLoadedFor(revision);
      setError(null);
    } catch (failure) {
      setError(errorMessage(failure));
    }
  }

  return (
    <details
      className={cx("history", compact && "history--compact")}
      onToggle={(event) => {
        if ((event.currentTarget as HTMLDetailsElement).open && loadedFor !== revision) void fetchEntries();
      }}
    >
      <summary className="history__summary">
        {!compact && <History aria-hidden="true" size={16} strokeWidth={2} />}
        <span>{title}</span>
        <ChevronDown className="history__chevron" aria-hidden="true" size={14} strokeWidth={2} />
      </summary>
      {error && <p className="history__error">{error}</p>}
      {!entries && !error && <p className="muted small">Carregando histórico…</p>}
      {entries && (
        <ol className="history__list">
          {[...entries].reverse().map((entry) => (
            <li key={entry.revision} className={cx("history__item", entry.revision === revision && "is-current")}>
              <div className="history__line">
                <span className="history__rev mono">rev {entry.revision}</span>
                <span>{kinds[entry.change_kind] ?? entry.change_kind}</span>
                {entry.changed_fields.length > 0 && !["imported", "created", "attached"].includes(entry.change_kind) && (
                  <span className="muted"> · {fieldList(entry.changed_fields)}</span>
                )}
              </div>
              <div className="history__meta">
                {formatDateTime(entry.created_at)} · {entry.actor}
                {entry.note ? ` · ${entry.note}` : ""}
              </div>
              <details className="history__snapshot">
                <summary>Ver conteúdo desta revisão</summary>
                <dl>
                  {Object.entries(entry.snapshot).map(([key, value]) => (
                    <div key={key} className="history__field">
                      <dt>{FIELD_LABELS[key] ?? key}</dt>
                      <dd>{snapshotValue(key, value)}</dd>
                    </div>
                  ))}
                </dl>
              </details>
            </li>
          ))}
        </ol>
      )}
    </details>
  );
}
