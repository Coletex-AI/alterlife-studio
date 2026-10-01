import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { api, ApiError, errorMessage } from "../api/client";
import type { Decision, SegmentPatch, SegmentView, Workspace } from "../api/types";
import { formatRange, formatSeconds, formatSecondsInput, parseTimeToUs, roundToMs } from "../lib/time";
import { usePlayer } from "./player";
import { RevisionHistory } from "./RevisionHistory";
import { decisionSentence, StatusBadge } from "./ReviewStatus";

const pad = (n: number) => String(n).padStart(2, "0");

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
  announce: (message: string) => void;
}

export function TranscriptEditor({ workspace, focusSegmentId, onDirtyChange, onChanged, announce }: Props) {
  const player = usePlayer();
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
    const row = rows.current.get(focusSegmentId);
    row?.scrollIntoView?.({ block: "center" });
    row?.focus();
  }, [focusSegmentId]);

  const blockNumbers = (segment: SegmentView) =>
    segment.block_ids
      .map((id) => workspace.blocks.find((b) => b.id === id)?.position)
      .filter((n): n is number => n !== undefined)
      .map(pad)
      .join(", ");

  function startEditing(segment: SegmentView) {
    if (dirty && !window.confirm("Há alterações não salvas em outra fala. Descartar?")) return;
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
      announce(`Fala ${pad(editing.position)} salva na revisão ${saved.revision}.`);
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
    try {
      await api.decide({
        subject_type: "transcript_segment",
        subject_id: segment.id,
        subject_revision: segment.revision,
        decision,
      });
      const words = { approved: "aprovada", rejected: "rejeitada", revoked: "com aprovação retirada" } as const;
      announce(`Fala ${pad(segment.position)} ${words[decision]}.`);
      await onChanged();
    } catch (error) {
      failure(error);
    } finally {
      setBusyId(null);
    }
  }

  async function remove(segment: SegmentView) {
    if (!window.confirm(`Excluir a fala ${pad(segment.position)} (“${segment.text}”)? Ela sai da transcrição e do SRT, mas fica no histórico.`)) {
      return;
    }
    setBusyId(segment.id);
    try {
      await api.deleteSegment(segment.id, segment.revision);
      announce(`Fala ${pad(segment.position)} excluída.`);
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

  return (
    <div className="transcript">
      <p className="note note--info">
        Falas automáticas ({[...new Set(workspace.segments.map((s) => s.source_method))].join(", ") || "—"}) ainda sem
        revisão auditiva: toque cada trecho (▶) antes de aprovar. Cada fala existe uma vez; os blocos apenas a
        referenciam.
      </p>
      {message && (
        <div className={`note ${message.kind === "conflict" ? "note--error" : "note--error"}`} role="alert">
          {message.kind === "conflict" && <strong>Conflito de revisão. </strong>}
          {message.text}
          {message.kind === "conflict" && (
            <button
              type="button"
              className="button button--small"
              onClick={() => {
                stopEditing();
                setMessage(null);
                void onChanged();
              }}
            >
              Recarregar
            </button>
          )}
        </div>
      )}

      <table className="transcript__table">
        <caption className="sr-only">Falas do vídeo, em ordem de tempo</caption>
        <thead>
          <tr>
            <th scope="col">#</th>
            <th scope="col">Tempo</th>
            <th scope="col">Quem fala</th>
            <th scope="col">Texto</th>
            <th scope="col">Blocos</th>
            <th scope="col">Estado</th>
            <th scope="col">Ações</th>
          </tr>
        </thead>
        <tbody>
          {workspace.segments.map((segment) => {
            const isEditing = segment.id === editingId && draft !== null;
            const isCurrent = current.some((s) => s.id === segment.id);
            const busy = busyId === segment.id;
            return (
              <tr
                key={segment.id}
                ref={(element) => {
                  if (element) rows.current.set(segment.id, element);
                  else rows.current.delete(segment.id);
                }}
                tabIndex={-1}
                className={`${isCurrent ? "is-current " : ""}${segment.id === focusSegmentId ? "is-focused" : ""}`}
                data-testid={`segment-row-${segment.position}`}
              >
                <td className="mono">{pad(segment.position)}</td>
                {isEditing && draft ? (
                  <>
                    <td>
                      <div className="time-pair" onKeyDown={rowKeys}>
                        <input aria-label="Início (s)" value={draft.start} onChange={(e) => setDraft({ ...draft, start: e.target.value })} />
                        <input aria-label="Fim (s)" value={draft.end} onChange={(e) => setDraft({ ...draft, end: e.target.value })} />
                      </div>
                    </td>
                    <td>
                      <input
                        aria-label="Quem fala"
                        value={draft.speaker}
                        placeholder="ex.: 6, 7"
                        onChange={(e) => setDraft({ ...draft, speaker: e.target.value })}
                        onKeyDown={rowKeys}
                        maxLength={80}
                      />
                    </td>
                    <td>
                      <textarea
                        aria-label="Texto da fala"
                        value={draft.text}
                        onChange={(e) => setDraft({ ...draft, text: e.target.value })}
                        onKeyDown={rowKeys}
                        rows={2}
                        autoFocus
                      />
                      {pending && pending.errors.length > 0 && <p className="note note--error small">{pending.errors.join(" ")}</p>}
                    </td>
                  </>
                ) : (
                  <>
                    <td className="mono nowrap">{formatRange(segment.start_us, segment.end_us)}</td>
                    <td>{segment.speaker_label ?? <span className="muted">—</span>}</td>
                    <td>
                      <span className="segment-text">{segment.text}</span>
                      {segment.source_method === "manual" && <span className="muted small"> (digitada)</span>}
                      <div className="row-meta">
                        <span className="muted small">{decisionSentence(segment.review, segment.revision, true)}</span>
                        <RevisionHistory
                          title={`Histórico (rev ${segment.revision})`}
                          revision={segment.revision}
                          load={() => api.segmentRevisions(segment.id)}
                        />
                      </div>
                    </td>
                  </>
                )}
                <td className="nowrap">
                  {blockNumbers(segment)}
                  {segment.crosses_boundary && (
                    <span className="crossing" title="Atravessa um limite entre blocos: continua sendo uma única fala.">
                      {" "}
                      ↔
                    </span>
                  )}
                </td>
                <td>
                  <StatusBadge state={segment.review.state} feminine />
                </td>
                <td className="actions">
                  <button
                    type="button"
                    className="icon-button"
                    disabled={!player.ready}
                    onClick={() => player.playRange(segment.start_us, segment.end_us)}
                    aria-label={`Tocar fala ${pad(segment.position)}`}
                    title="Tocar este trecho"
                  >
                    ▶
                  </button>
                  {isEditing ? (
                    <>
                      <button type="button" className="button button--small" disabled={busy || !dirty || (pending?.errors.length ?? 0) > 0} onClick={() => void save()}>
                        Salvar
                      </button>
                      <button type="button" className="button button--small button--quiet" onClick={stopEditing}>
                        Cancelar
                      </button>
                    </>
                  ) : (
                    <>
                      <button type="button" className="button button--small button--quiet" disabled={busy} onClick={() => startEditing(segment)}>
                        Editar
                      </button>
                      {segment.review.state === "approved" ? (
                        <button type="button" className="button button--small button--quiet" disabled={busy} onClick={() => void decide(segment, "revoked")}>
                          Retirar
                        </button>
                      ) : (
                        <button
                          type="button"
                          className="button button--small button--approve"
                          disabled={busy}
                          onClick={() => void decide(segment, "approved")}
                          aria-label={`Aprovar fala ${pad(segment.position)} (revisão ${segment.revision})`}
                        >
                          ✓ Aprovar
                        </button>
                      )}
                      {segment.review.state !== "rejected" && (
                        <button
                          type="button"
                          className="button button--small button--quiet"
                          disabled={busy}
                          onClick={() => void decide(segment, "rejected")}
                          aria-label={`Rejeitar fala ${pad(segment.position)}`}
                        >
                          ✕
                        </button>
                      )}
                      <button
                        type="button"
                        className="button button--small button--quiet"
                        disabled={busy}
                        onClick={() => void remove(segment)}
                        aria-label={`Excluir fala ${pad(segment.position)}`}
                        title="Excluir (fica no histórico)"
                      >
                        Excluir
                      </button>
                    </>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>

      <AddSegment workspace={workspace} onChanged={onChanged} announce={announce} />
    </div>
  );
}

function AddSegment({ workspace, onChanged, announce }: Pick<Props, "workspace" | "onChanged" | "announce">) {
  const player = usePlayer();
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
      announce(`Fala acrescentada em ${formatSeconds(startUs)} s.`);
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
      <button
        type="button"
        className="button button--quiet"
        onClick={() => {
          const now = roundToMs(player.currentUs);
          setStart(formatSecondsInput(now));
          setEnd(formatSecondsInput(now + 1_000_000));
          setOpen(true);
        }}
      >
        + Acrescentar fala que o ASR não transcreveu
      </button>
    );
  }
  return (
    <form className="add-segment" onSubmit={(event) => void submit(event)}>
      <h3>Acrescentar fala (digitada pelo revisor)</h3>
      <div className="field-row">
        <label className="field">
          <span>Início (s)</span>
          <input value={start} onChange={(e) => setStart(e.target.value)} />
        </label>
        <label className="field">
          <span>Fim (s)</span>
          <input value={end} onChange={(e) => setEnd(e.target.value)} />
        </label>
        <label className="field">
          <span>Quem fala</span>
          <input value={speaker} onChange={(e) => setSpeaker(e.target.value)} maxLength={80} />
        </label>
      </div>
      <label className="field">
        <span>Texto</span>
        <input value={text} onChange={(e) => setText(e.target.value)} placeholder="ex.: [risos]" maxLength={5000} />
      </label>
      {error && <p className="note note--error">{error}</p>}
      <div className="button-row">
        <button type="submit" className="button" disabled={busy}>
          Acrescentar
        </button>
        <button type="button" className="button button--quiet" onClick={() => setOpen(false)}>
          Fechar
        </button>
      </div>
    </form>
  );
}
