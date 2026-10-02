import { Check, Headphones, Pencil, Play, Plus, Save, Trash2, Undo2, X } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { api, ApiError, errorMessage } from "../api/client";
import type { Decision, ReviewState, SegmentPatch, SegmentView, Workspace } from "../api/types";
import { REVIEW_STATES, stateLabel } from "../lib/labels";
import { formatRange, formatSeconds, formatSecondsInput, parseTimeToUs, roundToMs } from "../lib/time";
import { useConfirm, useToast } from "./feedback";
import { usePlayer } from "./player";
import { RevisionHistory } from "./RevisionHistory";
import { decisionSentence, StatusBadge } from "./ReviewStatus";
import { Button, Callout, cx, IconButton } from "./ui";

const pad = (n: number) => String(n).padStart(2, "0");

type Filter = "all" | ReviewState;
/** Ordem dos filtros: primeiro o que ainda pede trabalho. */
const FILTER_ORDER: ReviewState[] = ["needs_review", "draft", "stale", "rejected", "approved"];
const FILTER_LABELS: Record<ReviewState, string> = {
  needs_review: "Precisam revisar",
  draft: "Rascunhos",
  stale: "Desatualizadas",
  rejected: "Rejeitadas",
  approved: "Aprovadas",
};

interface RowDraft {
  start: string;
  end: string;
  speaker: string;
  text: string;
}

function rowDraft(segment: SegmentView): RowDraft {
  return {
    start: formatSecondsInput(segment.start_us),
    end: formatSecondsInput(segment.end_us),
    speaker: segment.speaker_label ?? "",
    text: segment.text,
  };
}

function rowPatch(segment: SegmentView, draft: RowDraft): { patch: SegmentPatch; errors: string[] } {
  const patch: SegmentPatch = {};
  const errors: string[] = [];
  const start = parseTimeToUs(draft.start);
  const end = parseTimeToUs(draft.end);
  if (start === null) errors.push("Início inválido.");
  if (end === null) errors.push("Fim inválido.");
  if (start !== null && end !== null && start >= end) errors.push("O início precisa ser antes do fim.");
  if (start !== null && start !== segment.start_us) patch.start_us = start;
  if (end !== null && end !== segment.end_us) patch.end_us = end;
  const text = draft.text.trim();
  if (!text) errors.push("O texto não pode ficar vazio.");
  if (text && text !== segment.text) patch.text = text;
  const speaker = draft.speaker.trim();
  if (speaker !== (segment.speaker_label ?? "")) patch.speaker_label = speaker || null;
  return { patch, errors };
}

interface Props {
  workspace: Workspace;
  focusSegmentId: string | null;
  onDirtyChange: (dirty: boolean) => void;
  onChanged: () => Promise<void>;
}

export function TranscriptEditor({ workspace, focusSegmentId, onDirtyChange, onChanged }: Props) {
  const player = usePlayer();
  const notify = useToast();
  const confirm = useConfirm();
  const [filter, setFilter] = useState<Filter>("all");
  // Falas mexidas com um filtro ativo continuam visíveis até o filtro mudar (não "somem" ao aprovar).
  const [pinned, setPinned] = useState<Set<string>>(() => new Set());
  const [editingId, setEditingId] = useState<string | null>(null);
  const [draft, setDraft] = useState<RowDraft | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [message, setMessage] = useState<{ kind: "error" | "conflict"; text: string } | null>(null);
  const rows = useRef(new Map<string, HTMLTableRowElement>());
  const editing = workspace.segments.find((s) => s.id === editingId) ?? null;
  const pending = editing && draft ? rowPatch(editing, draft) : null;
  const dirty = pending !== null && (Object.keys(pending.patch).length > 0 || pending.errors.length > 0);

  useEffect(() => onDirtyChange(dirty), [dirty, onDirtyChange]);

  useEffect(() => {
    if (!focusSegmentId) return;
    const target = workspace.segments.find((s) => s.id === focusSegmentId);
    if (!target) return;
    setFilter("all");
    setEditingId(target.id);
    setDraft(rowDraft(target));
    window.requestAnimationFrame(() => rows.current.get(target.id)?.scrollIntoView?.({ block: "center" }));
    // Só reage quando outra fala é pedida pelo painel do bloco.
  }, [focusSegmentId]);

  const counts = FILTER_ORDER.reduce(
    (acc, state) => ({ ...acc, [state]: workspace.segments.filter((s) => s.review.state === state).length }),
    {} as Record<ReviewState, number>,
  );
  const visible = workspace.segments.filter(
    (s) => filter === "all" || s.review.state === filter || pinned.has(s.id) || s.id === editingId,
  );

  const pin = (segmentId: string) => {
    if (filter !== "all") setPinned((current) => new Set(current).add(segmentId));
  };

  const chooseFilter = (next: Filter) => {
    setFilter(next);
    setPinned(new Set());
  };

  const blockNumbers = (segment: SegmentView) =>
    segment.block_ids
      .map((id) => workspace.blocks.find((b) => b.id === id)?.position)
      .filter((n): n is number => n !== undefined)
      .map(pad)
      .join(", ");

  async function startEditing(segment: SegmentView) {
    if (dirty && editing) {
      const discard = await confirm({
        title: `Descartar a edição da fala ${pad(editing.position)}?`,
        body: "Ela tem alterações não salvas. Se continuar, elas serão perdidas.",
        confirmLabel: "Descartar e editar outra",
        cancelLabel: "Continuar editando",
        tone: "danger",
      });
      if (!discard) return;
    }
    pin(segment.id);
    setEditingId(segment.id);
    setDraft(rowDraft(segment));
    setMessage(null);
  }

  function stopEditing() {
    setEditingId(null);
    setDraft(null);
  }

  function failure(error: unknown) {
    if (error instanceof ApiError && error.isConflict) setMessage({ kind: "conflict", text: error.message });
    else setMessage({ kind: "error", text: errorMessage(error) });
  }

  async function save(event?: FormEvent) {
    event?.preventDefault();
    if (!editing || !pending || pending.errors.length > 0) return;
    if (Object.keys(pending.patch).length === 0) {
      stopEditing();
      return;
    }
    setBusyId(editing.id);
    try {
      const saved = await api.updateSegment(editing.id, editing.revision, pending.patch);
      notify(`Fala ${pad(editing.position)} salva na revisão ${saved.revision}.`);
      stopEditing();
      await onChanged();
    } catch (error) {
      failure(error);
    } finally {
      setBusyId(null);
    }
  }

  async function decide(segment: SegmentView, decision: Decision) {
    setBusyId(segment.id);
    setMessage(null);
    pin(segment.id);
    try {
      await api.decide({
        subject_type: "transcript_segment",
        subject_id: segment.id,
        subject_revision: segment.revision,
        decision,
      });
      const words = { approved: "aprovada", rejected: "rejeitada", revoked: "com aprovação retirada" } as const;
      notify(`Fala ${pad(segment.position)} ${words[decision]} (revisão ${segment.revision}).`, decision === "rejected" ? "info" : "success");
      await onChanged();
    } catch (error) {
      failure(error);
    } finally {
      setBusyId(null);
    }
  }

  async function remove(segment: SegmentView) {
    const ok = await confirm({
      title: `Excluir a fala ${pad(segment.position)}?`,
      body: (
        <p>
          “{segment.text}” sai da transcrição e do SRT, mas continua registrada no histórico.
        </p>
      ),
      confirmLabel: "Excluir fala",
      tone: "danger",
    });
    if (!ok) return;
    setBusyId(segment.id);
    try {
      await api.deleteSegment(segment.id, segment.revision);
      notify(`Fala ${pad(segment.position)} excluída.`, "info");
      if (editingId === segment.id) stopEditing();
      await onChanged();
    } catch (error) {
      failure(error);
    } finally {
      setBusyId(null);
    }
  }

  function rowKeys(event: KeyboardEvent<HTMLElement>) {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s") {
      event.preventDefault();
      void save();
    } else if (event.key === "Escape") {
      stopEditing();
    }
  }

  const current = workspace.segments.filter((s) => s.start_us <= player.currentUs && player.currentUs < s.end_us);
  const methods = [...new Set(workspace.segments.map((s) => s.source_method))].join(", ") || "—";

  return (
    <div className="transcript">
      {workspace.segments.length > 0 && (
        <Callout tone="info" className="callout--compact">
          <p>
            <Headphones aria-hidden="true" size={14} strokeWidth={2} className="inline-icon" /> Falas automáticas ({methods}) ainda
            sem revisão auditiva: toque cada trecho antes de aprovar. Cada fala existe uma vez; os blocos apenas a
            referenciam. A marca <span className="crossing-swatch" aria-hidden="true" /> indica fala que atravessa o
            limite entre dois blocos (continua sendo uma fala só).
          </p>
        </Callout>
      )}

      {workspace.segments.length > 0 && (
        <div className="filters" role="group" aria-label="Filtrar falas por estado">
          <button type="button" className={cx("filter-chip", filter === "all" && "is-active")} aria-pressed={filter === "all"} onClick={() => chooseFilter("all")}>
            Todas <span className="filter-chip__count mono">{workspace.segments.length}</span>
          </button>
          {FILTER_ORDER.filter((state) => counts[state] > 0 || filter === state).map((state) => {
            const Icon = REVIEW_STATES[state].Icon;
            return (
              <button
                key={state}
                type="button"
                className={cx("filter-chip", `filter-chip--${state}`, filter === state && "is-active")}
                aria-pressed={filter === state}
                onClick={() => chooseFilter(state)}
              >
                <Icon aria-hidden="true" size={13} strokeWidth={2.25} />
                {FILTER_LABELS[state]} <span className="filter-chip__count mono">{counts[state]}</span>
              </button>
            );
          })}
        </div>
      )}

      {message && (
        <Callout tone="error" title={message.kind === "conflict" ? "Conflito de revisão." : undefined} role="alert">
          <p>{message.text}</p>
          {message.kind === "conflict" && (
            <Button
              size="sm"
              onClick={() => {
                stopEditing();
                setMessage(null);
                void onChanged();
              }}
            >
              Recarregar
            </Button>
          )}
        </Callout>
      )}

      {workspace.segments.length > 0 && (
        <div className="table-wrap">
          <table className="transcript__table">
            <caption className="sr-only">Falas do vídeo, em ordem de tempo</caption>
            <thead>
              <tr>
                <th scope="col">#</th>
                <th scope="col">Tempo</th>
                <th scope="col">Quem fala</th>
                <th scope="col">Fala</th>
                <th scope="col">Blocos</th>
                <th scope="col">Estado</th>
                <th scope="col">
                  <span className="sr-only">Ações</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {visible.map((segment) => {
                const isEditing = segment.id === editingId && draft !== null;
                const isCurrent = current.some((s) => s.id === segment.id);
                const busy = busyId === segment.id;
                const n = pad(segment.position);
                const showDecision = segment.review.state !== "needs_review" && segment.review.state !== "draft";
                return (
                  <tr
                    key={segment.id}
                    ref={(element) => {
                      if (element) rows.current.set(segment.id, element);
                      else rows.current.delete(segment.id);
                    }}
                    tabIndex={-1}
                    className={cx(
                      `seg-row seg-row--${segment.review.state}`,
                      isCurrent && "is-current",
                      isEditing && "is-editing",
                      segment.id === focusSegmentId && "is-focused",
                    )}
                    data-testid={`segment-row-${segment.position}`}
                  >
                    <td className="seg-row__n mono">{n}</td>
                    {isEditing && draft ? (
                      <>
                        <td className="seg-row__time">
                          <div className="time-pair" onKeyDown={rowKeys}>
                            <input aria-label="Início (s)" className="mono" value={draft.start} onChange={(e) => setDraft({ ...draft, start: e.target.value })} />
                            <input aria-label="Fim (s)" className="mono" value={draft.end} onChange={(e) => setDraft({ ...draft, end: e.target.value })} />
                          </div>
                        </td>
                        <td className="seg-row__speaker">
                          <input
                            aria-label="Quem fala"
                            value={draft.speaker}
                            placeholder="ex.: 6, 7"
                            onChange={(e) => setDraft({ ...draft, speaker: e.target.value })}
                            onKeyDown={rowKeys}
                            maxLength={80}
                          />
                        </td>
                        <td className="seg-row__text">
                          <textarea
                            aria-label="Texto da fala"
                            value={draft.text}
                            onChange={(e) => setDraft({ ...draft, text: e.target.value })}
                            onKeyDown={rowKeys}
                            rows={2}
                            autoFocus
                          />
                          {pending && pending.errors.length > 0 && <p className="field-error">{pending.errors.join(" ")}</p>}
                          <p className="seg-row__keys">Ctrl+S salva · Esc cancela</p>
                        </td>
                      </>
                    ) : (
                      <>
                        <td className="seg-row__time mono">{formatRange(segment.start_us, segment.end_us)}</td>
                        <td className="seg-row__speaker">{segment.speaker_label ?? <span className="muted">—</span>}</td>
                        <td className="seg-row__text">
                          <span className="segment-text">{segment.text}</span>
                          {segment.source_method === "manual" && <span className="muted small"> (digitada)</span>}
                          {showDecision && <p className="seg-row__decision">{decisionSentence(segment.review, segment.revision, true)}</p>}
                          <RevisionHistory
                            compact
                            title={`Histórico (rev ${segment.revision})`}
                            revision={segment.revision}
                            load={() => api.segmentRevisions(segment.id)}
                          />
                        </td>
                      </>
                    )}
                    <td className="seg-row__blocks mono">
                      {blockNumbers(segment)}
                      {segment.crosses_boundary && (
                        <span className="crossing-mark" title="Atravessa o limite entre blocos: continua sendo uma única fala.">
                          <span className="crossing-swatch" aria-hidden="true" />
                          <span className="sr-only">atravessa o limite entre blocos</span>
                        </span>
                      )}
                    </td>
                    <td className="seg-row__state">
                      <StatusBadge state={segment.review.state} feminine />
                    </td>
                    <td className="seg-row__actions">
                      <div className="row-actions">
                        <IconButton
                          icon={Play}
                          label={`Tocar fala ${n}`}
                          disabled={!player.ready}
                          onClick={() => player.playRange(segment.start_us, segment.end_us)}
                        />
                        {isEditing ? (
                          <>
                            <Button
                              size="sm"
                              variant="primary"
                              icon={Save}
                              disabled={busy || !dirty || (pending?.errors.length ?? 0) > 0}
                              onClick={() => void save()}
                            >
                              Salvar
                            </Button>
                            <Button size="sm" variant="ghost" onClick={stopEditing}>
                              Cancelar
                            </Button>
                          </>
                        ) : (
                          <>
                            <IconButton icon={Pencil} label={`Editar fala ${n}`} disabled={busy} onClick={() => void startEditing(segment)} />
                            {segment.review.state === "approved" ? (
                              <Button
                                size="sm"
                                variant="ghost"
                                icon={Undo2}
                                disabled={busy}
                                onClick={() => void decide(segment, "revoked")}
                                aria-label={`Retirar aprovação da fala ${n}`}
                              >
                                Retirar
                              </Button>
                            ) : (
                              <Button
                                size="sm"
                                variant="approve"
                                icon={Check}
                                disabled={busy}
                                onClick={() => void decide(segment, "approved")}
                                aria-label={`Aprovar fala ${n} (revisão ${segment.revision})`}
                              >
                                Aprovar
                              </Button>
                            )}
                            {segment.review.state !== "rejected" && (
                              <IconButton icon={X} label={`Rejeitar fala ${n}`} tone="danger" disabled={busy} onClick={() => void decide(segment, "rejected")} />
                            )}
                            <IconButton icon={Trash2} label={`Excluir fala ${n}`} tone="danger" disabled={busy} onClick={() => void remove(segment)} />
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          {visible.length === 0 && (
            <p className="filters__empty" role="status">
              Nenhuma fala com o estado “{filter === "all" ? "" : stateLabel(filter, true).toLowerCase()}”.{" "}
              <button type="button" className="link-button" onClick={() => chooseFilter("all")}>
                Mostrar todas
              </button>
            </p>
          )}
        </div>
      )}

      <AddSegment workspace={workspace} onChanged={onChanged} />
    </div>
  );
}

function AddSegment({ workspace, onChanged }: Pick<Props, "workspace" | "onChanged">) {
  const player = usePlayer();
  const notify = useToast();
  const [open, setOpen] = useState(false);
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [text, setText] = useState("");
  const [speaker, setSpeaker] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const startUs = parseTimeToUs(start);
    const endUs = parseTimeToUs(end);
    if (startUs === null || endUs === null || startUs >= endUs) {
      setError("Informe início e fim válidos (início antes do fim).");
      return;
    }
    if (!text.trim()) {
      setError("Digite o texto da fala.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await api.createSegment(workspace.project.id, {
        expected_transcript_revision: workspace.transcript_review.revision,
        start_us: startUs,
        end_us: endUs,
        text: text.trim(),
        speaker_label: speaker.trim() || undefined,
      });
      notify(`Fala acrescentada em ${formatSeconds(startUs)} s.`);
      setText("");
      setSpeaker("");
      await onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  if (!open) {
    return (
      <div className="add-segment__open">
        <Button
          icon={Plus}
          onClick={() => {
            const now = roundToMs(player.currentUs);
            setStart(formatSecondsInput(now));
            setEnd(formatSecondsInput(now + 1_000_000));
            setOpen(true);
          }}
        >
          Acrescentar fala que o ASR não transcreveu
        </Button>
      </div>
    );
  }
  return (
    <form className="add-segment card" onSubmit={(event) => void submit(event)}>
      <h3 className="add-segment__title">Acrescentar fala (digitada pelo revisor)</h3>
      <p className="muted small">
        Começa no instante atual do vídeo; ajuste início e fim se precisar. Riso, música e outros sons sem fala vão na aba
        Sons, fora da transcrição.
      </p>
      <div className="field-row">
        <label className="field">
          <span className="field__label">Início (s)</span>
          <input className="mono" value={start} onChange={(e) => setStart(e.target.value)} />
        </label>
        <label className="field">
          <span className="field__label">Fim (s)</span>
          <input className="mono" value={end} onChange={(e) => setEnd(e.target.value)} />
        </label>
        <label className="field">
          <span className="field__label">Quem fala</span>
          <input value={speaker} onChange={(e) => setSpeaker(e.target.value)} maxLength={80} />
        </label>
      </div>
      <label className="field">
        <span className="field__label">Texto</span>
        <input value={text} onChange={(e) => setText(e.target.value)} placeholder="o que foi falado" maxLength={5000} />
      </label>
      {error && <p className="field-error">{error}</p>}
      <div className="button-row">
        <Button type="submit" variant="primary" icon={Plus} disabled={busy}>
          Acrescentar
        </Button>
        <Button variant="ghost" onClick={() => setOpen(false)}>
          Fechar
        </Button>
      </div>
    </form>
  );
}
