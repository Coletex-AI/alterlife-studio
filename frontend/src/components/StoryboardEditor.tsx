import { useEffect, useMemo, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { api, ApiError, errorMessage, urls } from "../api/client";
import type { BlockPatch, BlockView, Decision, Workspace } from "../api/types";
import { BOUNDARY_LABELS } from "../lib/labels";
import {
  formatRange,
  formatSeconds,
  formatSecondsInput,
  parseTimeToUs,
  roundToMs,
} from "../lib/time";
import { revealInContainer } from "../lib/scroll";
import { usePlayer } from "./player";
import { RevisionHistory } from "./RevisionHistory";
import { decisionSentence, StatusBadge } from "./ReviewStatus";

const pad = (n: number) => String(n).padStart(2, "0");

// ------------------------------------------------------------------ lista

interface BlockListProps {
  workspace: Workspace;
  selectedId: string | null;
  onSelect: (blockId: string) => void;
}

/** Lista de blocos (listbox): ↑/↓, Home/End navegam; a seleção busca o início do bloco no vídeo. */
export function BlockList({ workspace, selectedId, onSelect }: BlockListProps) {
  const player = usePlayer();
  const refs = useRef(new Map<string, HTMLLIElement>());
  const frames = useMemo(() => new Map(workspace.frames.map((f) => [f.id, f])), [workspace.frames]);
  const playingBlock = workspace.blocks.find(
    (b) => b.source_start_us <= player.currentUs && player.currentUs < b.source_end_us,
  );

  function move(event: KeyboardEvent<HTMLOListElement>) {
    const index = workspace.blocks.findIndex((b) => b.id === selectedId);
    let next = index;
    if (event.key === "ArrowDown") next = Math.min(workspace.blocks.length - 1, index + 1);
    else if (event.key === "ArrowUp") next = Math.max(0, index - 1);
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = workspace.blocks.length - 1;
    else return;
    event.preventDefault();
    const block = workspace.blocks[next];
    if (block && block.id !== selectedId) onSelect(block.id);
  }

  useEffect(() => {
    if (!selectedId) return;
    const element = refs.current.get(selectedId);
    revealInContainer(element, "y");
    if (element && element.parentElement?.contains(document.activeElement)) element.focus({ preventScroll: true });
  }, [selectedId]);

  if (workspace.blocks.length === 0) {
    return <p className="muted">Nenhum bloco no storyboard.</p>;
  }
  return (
    <ol className="block-list" role="listbox" aria-label="Blocos do storyboard" onKeyDown={move}>
      {workspace.blocks.map((block) => {
        const selected = block.id === selectedId;
        const frame = block.frame_asset_ids[0] ? frames.get(block.frame_asset_ids[0]) : undefined;
        return (
          <li
            key={block.id}
            ref={(element) => {
              if (element) refs.current.set(block.id, element);
              else refs.current.delete(block.id);
            }}
            role="option"
            aria-selected={selected}
            tabIndex={selected || (!selectedId && block.position === 1) ? 0 : -1}
            className={`block-item${selected ? " is-selected" : ""}${playingBlock?.id === block.id ? " is-playing" : ""}`}
            onClick={() => onSelect(block.id)}
            data-testid={`block-item-${block.position}`}
          >
            <div className="block-item__thumb" aria-hidden="true">
              {frame && frame.availability === "available" ? (
                <img src={urls.asset(frame.id)} alt="" loading="lazy" width={45} height={80} />
              ) : (
                <span>{frame ? "ausente" : "—"}</span>
              )}
            </div>
            <div className="block-item__body">
              <div className="block-item__head">
                <span className="block-item__number">{pad(block.position)}</span>
                <span className="block-item__range">{formatRange(block.source_start_us, block.source_end_us)}</span>
              </div>
              <div className="block-item__title">{block.title}</div>
              <div className="block-item__meta">
                <StatusBadge state={block.review.state} />
                <span className="muted small">
                  rev {block.revision} · {block.transcript_segment_ids.length} falas
                </span>
              </div>
            </div>
          </li>
        );
      })}
    </ol>
  );
}

// ------------------------------------------------------------------ detalhes

interface Draft {
  title: string;
  start: string;
  end: string;
  observed: string;
  narrative: string;
  uncertainty: string;
  frames: string[];
}

function draftFrom(block: BlockView): Draft {
  return {
    title: block.title,
    start: formatSecondsInput(block.source_start_us),
    end: formatSecondsInput(block.source_end_us),
    observed: block.observed_visual,
    narrative: block.narrative_inference,
    uncertainty: block.uncertainty_notes,
    frames: [...block.frame_asset_ids],
  };
}

function sameList(a: string[], b: string[]): boolean {
  return a.length === b.length && a.every((value, index) => value === b[index]);
}

interface PatchResult {
  patch: BlockPatch;
  errors: string[];
}

function buildPatch(block: BlockView, draft: Draft): PatchResult {
  const patch: BlockPatch = {};
  const errors: string[] = [];
  const start = parseTimeToUs(draft.start);
  const end = parseTimeToUs(draft.end);
  if (start === null) errors.push("Início: use segundos, ex.: 12,5 ou 0:12,5.");
  if (end === null) errors.push("Fim: use segundos, ex.: 16,5 ou 0:16,5.");
  if (start !== null && start !== block.source_start_us) patch.source_start_us = start;
  if (end !== null && end !== block.source_end_us) patch.source_end_us = end;
  if (start !== null && end !== null && start >= end) errors.push("O início precisa ser antes do fim.");
  const title = draft.title.trim();
  if (!title) errors.push("O título não pode ficar vazio.");
  if (title && title !== block.title) patch.title = title;
  if (draft.observed.trim() !== block.observed_visual) patch.observed_visual = draft.observed.trim();
  if (draft.narrative.trim() !== block.narrative_inference) patch.narrative_inference = draft.narrative.trim();
  if (draft.uncertainty.trim() !== block.uncertainty_notes) patch.uncertainty_notes = draft.uncertainty.trim();
  if (!sameList(draft.frames, block.frame_asset_ids)) patch.frame_asset_ids = draft.frames;
  return { patch, errors };
}

interface BlockDetailsProps {
  workspace: Workspace;
  block: BlockView;
  onDirtyChange: (dirty: boolean) => void;
  onChanged: (selectBlockId?: string) => Promise<void>;
  onOpenSegment: (segmentId: string) => void;
  announce: (message: string) => void;
}

export function BlockDetails({ workspace, block, onDirtyChange, onChanged, onOpenSegment, announce }: BlockDetailsProps) {
  const player = usePlayer();
  const [draft, setDraft] = useState<Draft>(() => draftFrom(block));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [conflict, setConflict] = useState<string | null>(null);
  const [splitAt, setSplitAt] = useState("");
  const [rejecting, setRejecting] = useState(false);
  const [rejectNote, setRejectNote] = useState("");

  const index = workspace.blocks.findIndex((b) => b.id === block.id);
  const previous = index > 0 ? workspace.blocks[index - 1] : undefined;
  const next = workspace.blocks[index + 1];
  const { patch, errors } = buildPatch(block, draft);
  const dirty = Object.keys(patch).length > 0 || errors.length > 0;

  useEffect(() => {
    setDraft(draftFrom(block));
    setError(null);
    setConflict(null);
    setRejecting(false);
    setRejectNote("");
    const inside = player.currentUs > block.source_start_us && player.currentUs < block.source_end_us;
    setSplitAt(formatSecondsInput(inside ? roundToMs(player.currentUs) : roundToMs((block.source_start_us + block.source_end_us) / 2)));
    // A posição do player é lida só quando o bloco ou sua revisão mudam.
  }, [block.id, block.revision]);

  useEffect(() => onDirtyChange(dirty), [dirty, onDirtyChange]);

  const set = (field: keyof Draft) => (value: string) => setDraft((current) => ({ ...current, [field]: value }));

  const neighborEffects: string[] = [];
  if (patch.source_start_us !== undefined && previous) {
    neighborEffects.push(
      `o fim do bloco ${pad(previous.position)} passa a ${formatSeconds(patch.source_start_us)} s` +
        (previous.review.state === "approved" ? " (a aprovação dele ficará desatualizada)" : ""),
    );
  }
  if (patch.source_end_us !== undefined && next) {
    neighborEffects.push(
      `o início do bloco ${pad(next.position)} passa a ${formatSeconds(patch.source_end_us)} s` +
        (next.review.state === "approved" ? " (a aprovação dele ficará desatualizada)" : ""),
    );
  }

  function handleFailure(failure: unknown) {
    if (failure instanceof ApiError && failure.isConflict) {
      setConflict(failure.message);
    } else {
      setError(errorMessage(failure));
    }
  }

  async function save(event?: FormEvent) {
    event?.preventDefault();
    if (errors.length > 0 || Object.keys(patch).length === 0) return;
    setBusy(true);
    setError(null);
    try {
      const saved = await api.updateBlock(block.id, block.revision, patch);
      announce(`Bloco ${pad(block.position)} salvo na revisão ${saved.revision}.`);
      await onChanged();
    } catch (failure) {
      handleFailure(failure);
    } finally {
      setBusy(false);
    }
  }

  async function decide(decision: Decision, note?: string) {
    setBusy(true);
    setError(null);
    try {
      const result = await api.decide({
        subject_type: "storyboard_block",
        subject_id: block.id,
        subject_revision: block.revision,
        decision,
        note: note?.trim() || undefined,
      });
      const words = { approved: "aprovado", rejected: "rejeitado", revoked: "com aprovação retirada" } as const;
      announce(`Bloco ${pad(block.position)} ${words[decision]} (revisão ${result.decision.subject_revision}).`);
      setRejecting(false);
      setRejectNote("");
      await onChanged();
    } catch (failure) {
      handleFailure(failure);
    } finally {
      setBusy(false);
    }
  }

  async function split() {
    const at = parseTimeToUs(splitAt);
    if (at === null) {
      setError("Ponto de divisão inválido: use segundos, ex.: 12,35.");
      return;
    }
    const message =
      `Dividir o bloco ${pad(block.position)} em ${formatSeconds(at)} s?\n\n` +
      `• Este bloco fica com ${formatRange(block.source_start_us, at)}.\n` +
      `• Um novo bloco “${block.title} (parte 2)” nasce como rascunho com ${formatRange(at, block.source_end_us)}.\n` +
      (block.review.state === "approved" ? "• A aprovação atual ficará desatualizada.\n" : "") +
      "Nada é apagado: o histórico guarda a versão anterior.";
    if (!window.confirm(message)) return;
    setBusy(true);
    setError(null);
    try {
      const result = await api.splitBlock(block.id, block.revision, at);
      announce(`Bloco ${pad(block.position)} dividido em ${formatSeconds(at)} s.`);
      await onChanged(result.first.id);
    } catch (failure) {
      handleFailure(failure);
    } finally {
      setBusy(false);
    }
  }

  async function merge() {
    if (!next) return;
    const message =
      `Unir o bloco ${pad(block.position)} ao bloco ${pad(next.position)}?\n\n` +
      `• O resultado cobre ${formatRange(block.source_start_us, next.source_end_us)} e combina os textos.\n` +
      `• O bloco ${pad(next.position)} sai do storyboard, mas continua no histórico.\n` +
      "• Aprovações dos dois blocos ficarão desatualizadas.";
    if (!window.confirm(message)) return;
    setBusy(true);
    setError(null);
    try {
      await api.mergeWithNext(block.id, block.revision, next.id, next.revision);
      announce(`Blocos ${pad(block.position)} e ${pad(next.position)} unidos.`);
      await onChanged(block.id);
    } catch (failure) {
      handleFailure(failure);
    } finally {
      setBusy(false);
    }
  }

  function onKeyDown(event: KeyboardEvent<HTMLFormElement>) {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s") {
      event.preventDefault();
      void save();
    }
  }

  const framesInRange = workspace.frames.filter(
    (f) => f.time_us >= block.source_start_us && f.time_us < block.source_end_us,
  );
  const outsideCandidates = draft.frames.filter((id) => !framesInRange.some((f) => f.id === id));
  const segments = workspace.segments.filter((s) => block.transcript_segment_ids.includes(s.id));
  const playerTime = roundToMs(player.currentUs);

  return (
    <form className="details" onSubmit={(event) => void save(event)} onKeyDown={onKeyDown} aria-label={`Bloco ${pad(block.position)}`}>
      <header className="details__header">
        <div>
          <h2>
            Bloco {pad(block.position)} <span className="muted">· revisão {block.revision}</span>
          </h2>
          <p className="muted small">
            {BOUNDARY_LABELS[block.boundary_kind]}
            {block.original_label ? ` · origem: bloco ${block.original_label} do pacote` : " · criado no estúdio"}
          </p>
        </div>
        <StatusBadge state={block.review.state} />
      </header>

      {conflict && (
        <div className="note note--error" role="alert">
          <p>
            <strong>Conflito de revisão.</strong> {conflict}
          </p>
          <button type="button" className="button button--small" onClick={() => void onChanged()}>
            Recarregar o bloco (descarta o que não foi salvo)
          </button>
        </div>
      )}
      {error && (
        <p className="note note--error" role="alert">
          {error}
        </p>
      )}

      <div className="field-row">
        <label className="field">
          <span>Início (s)</span>
          <input value={draft.start} onChange={(e) => set("start")(e.target.value)} inputMode="decimal" />
        </label>
        <button type="button" className="button button--small button--quiet" onClick={() => set("start")(formatSecondsInput(playerTime))}>
          Usar {formatSeconds(playerTime)} s
        </button>
        <label className="field">
          <span>Fim (s)</span>
          <input value={draft.end} onChange={(e) => set("end")(e.target.value)} inputMode="decimal" />
        </label>
        <button type="button" className="button button--small button--quiet" onClick={() => set("end")(formatSecondsInput(playerTime))}>
          Usar {formatSeconds(playerTime)} s
        </button>
      </div>
      {neighborEffects.length > 0 && (
        <p className="note note--warning">Ao salvar, {neighborEffects.join("; ")}.</p>
      )}

      <label className="field">
        <span>Título</span>
        <input value={draft.title} onChange={(e) => set("title")(e.target.value)} maxLength={200} />
      </label>

      <label className="field field--observed">
        <span>
          <span aria-hidden="true">👁 </span>Visual observado <em className="muted">— o que aparece nos frames</em>
        </span>
        <textarea value={draft.observed} onChange={(e) => set("observed")(e.target.value)} rows={4} />
      </label>

      <label className="field field--inference">
        <span>
          <span aria-hidden="true">💭 </span>Leitura narrativa <em className="muted">— interpretação, não observação</em>
        </span>
        <textarea value={draft.narrative} onChange={(e) => set("narrative")(e.target.value)} rows={3} />
      </label>

      <label className="field field--uncertainty">
        <span>
          <span aria-hidden="true">⚠ </span>Incertezas / pontos a revisar
        </span>
        <textarea value={draft.uncertainty} onChange={(e) => set("uncertainty")(e.target.value)} rows={3} />
      </label>

      <fieldset className="details__frames">
        <legend>Frames observados neste intervalo (marque o candidato)</legend>
        {framesInRange.length === 0 && <p className="muted">Nenhum frame amostrado dentro deste intervalo.</p>}
        <div className="frame-choices">
          {framesInRange.map((frame) => {
            const checked = draft.frames.includes(frame.id);
            return (
              <label key={frame.id} className={`frame-choice${checked ? " is-checked" : ""}`}>
                {frame.availability === "available" ? (
                  <img src={urls.asset(frame.id)} alt="" loading="lazy" width={63} height={112} />
                ) : (
                  <span className="frames__missing">arquivo ausente</span>
                )}
                <span>
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() =>
                      setDraft((current) => ({
                        ...current,
                        frames: checked ? current.frames.filter((id) => id !== frame.id) : [...current.frames, frame.id],
                      }))
                    }
                  />{" "}
                  {formatSeconds(frame.time_us)} s
                </span>
              </label>
            );
          })}
        </div>
        {outsideCandidates.length > 0 && (
          <p className="note note--warning">
            {outsideCandidates.length} frame candidato fica fora do intervalo atual.{" "}
            <button
              type="button"
              className="link-button"
              onClick={() => setDraft((current) => ({ ...current, frames: current.frames.filter((id) => !outsideCandidates.includes(id)) }))}
            >
              Remover da seleção
            </button>
          </p>
        )}
        <p className="muted small">Frames extraídos do vídeo final: não são imagens-âncora originais de geração.</p>
      </fieldset>

      <div className="details__save" aria-live="polite">
        {dirty ? <span className="unsaved">● Alterações não salvas</span> : <span className="muted small">Tudo salvo.</span>}
        <button type="submit" className="button" disabled={busy || !dirty || errors.length > 0}>
          Salvar (Ctrl+S)
        </button>
        <button type="button" className="button button--quiet" disabled={busy || !dirty} onClick={() => setDraft(draftFrom(block))}>
          Descartar
        </button>
      </div>
      {errors.length > 0 && (
        <ul className="note note--error">
          {errors.map((message) => (
            <li key={message}>{message}</li>
          ))}
        </ul>
      )}

      <section className="details__section" aria-label="Decisão humana">
        <h3>Revisão humana</h3>
        <p className="small">{decisionSentence(block.review, block.revision)}</p>
        {dirty ? (
          <p className="note note--info">Salve ou descarte as alterações antes de decidir: a decisão vale para a revisão salva.</p>
        ) : (
          <div className="button-row">
            {block.review.state === "approved" ? (
              <button type="button" className="button button--quiet" disabled={busy} onClick={() => void decide("revoked")}>
                Retirar aprovação
              </button>
            ) : (
              <button type="button" className="button button--approve" disabled={busy} onClick={() => void decide("approved")}>
                ✓ Aprovar revisão {block.revision}
              </button>
            )}
            {block.review.state !== "rejected" && !rejecting && (
              <button type="button" className="button button--quiet" disabled={busy} onClick={() => setRejecting(true)}>
                ✕ Rejeitar…
              </button>
            )}
          </div>
        )}
        {rejecting && !dirty && (
          <div className="reject-box">
            <label className="field">
              <span>Motivo da rejeição (opcional)</span>
              <input value={rejectNote} onChange={(e) => setRejectNote(e.target.value)} maxLength={500} />
            </label>
            <div className="button-row">
              <button type="button" className="button button--danger" disabled={busy} onClick={() => void decide("rejected", rejectNote)}>
                Confirmar rejeição da revisão {block.revision}
              </button>
              <button type="button" className="button button--quiet" onClick={() => setRejecting(false)}>
                Cancelar
              </button>
            </div>
          </div>
        )}
      </section>

      <section className="details__section" aria-label="Falas no intervalo">
        <h3>Falas neste intervalo ({segments.length})</h3>
        {segments.length === 0 && <p className="muted">Nenhuma fala se sobrepõe a este bloco.</p>}
        <ul className="linked-segments">
          {segments.map((segment) => {
            const others = segment.block_ids
              .filter((id) => id !== block.id)
              .map((id) => workspace.blocks.find((b) => b.id === id)?.position)
              .filter((n): n is number => n !== undefined);
            return (
              <li key={segment.id}>
                <button type="button" className="link-button" onClick={() => player.seekTo(segment.start_us)}>
                  {formatRange(segment.start_us, segment.end_us)}
                </button>{" "}
                <span className="segment-text">
                  {segment.speaker_label ? <strong>{segment.speaker_label}: </strong> : null}
                  {segment.text}
                </span>{" "}
                <StatusBadge state={segment.review.state} feminine />
                {others.length > 0 && <span className="muted small"> · também no bloco {others.map(pad).join(", ")} (mesma fala)</span>}{" "}
                <button type="button" className="link-button small" onClick={() => onOpenSegment(segment.id)}>
                  editar na transcrição
                </button>
              </li>
            );
          })}
        </ul>
      </section>

      <section className="details__section" aria-label="Estrutura do storyboard">
        <h3>Dividir ou unir</h3>
        {dirty ? (
          <p className="muted small">Salve ou descarte as alterações antes de dividir ou unir.</p>
        ) : (
          <>
            <div className="field-row">
              <label className="field">
                <span>Dividir em (s)</span>
                <input value={splitAt} onChange={(e) => setSplitAt(e.target.value)} inputMode="decimal" />
              </label>
              <button
                type="button"
                className="button button--small button--quiet"
                onClick={() => setSplitAt(formatSecondsInput(playerTime))}
              >
                Usar {formatSeconds(playerTime)} s
              </button>
              <button type="button" className="button button--small" disabled={busy} onClick={() => void split()}>
                Dividir bloco
              </button>
            </div>
            <button type="button" className="button button--small button--quiet" disabled={busy || !next} onClick={() => void merge()}>
              {next ? `Unir com o bloco ${pad(next.position)}` : "Último bloco: não há seguinte para unir"}
            </button>
          </>
        )}
      </section>

      <RevisionHistory
        title="Histórico deste bloco"
        revision={block.revision}
        load={() => api.blockRevisions(block.id)}
      />
    </form>
  );
}
