import {
  ArrowRight,
  Check,
  CircleCheck,
  Combine,
  Crosshair,
  Eye,
  FileText,
  Images,
  Lightbulb,
  MessageSquareText,
  Play,
  Save,
  Scissors,
  ShieldCheck,
  Star,
  Timer,
  TriangleAlert,
  Undo2,
  X,
} from "lucide-react";
import { useEffect, useId, useMemo, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { api, ApiError, errorMessage, urls } from "../api/client";
import type { BlockPatch, BlockView, Decision, Workspace } from "../api/types";
import { crossings, describeRelation, speechRelation } from "../lib/boundaries";
import { BOUNDARY_LABELS } from "../lib/labels";
import { revealInContainer } from "../lib/scroll";
import { formatRange, formatSeconds, formatSecondsInput, parseTimeToUs, roundToMs } from "../lib/time";
import { useConfirm, useToast } from "./feedback";
import { BoundaryEditor } from "./BoundaryEditor";
import { usePlayer } from "./player";
import { RevisionHistory } from "./RevisionHistory";
import { decisionSentence, StatusBadge } from "./ReviewStatus";
import { Button, Callout, cx, Kbd, Section } from "./ui";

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
        const playing = playingBlock?.id === block.id;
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
            className={cx("block-item", `block-item--${block.review.state}`, selected && "is-selected", playing && "is-playing")}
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
                <span className="block-item__number mono">{pad(block.position)}</span>
                <span className="block-item__range mono">{formatRange(block.source_start_us, block.source_end_us)}</span>
                {playing && (
                  <span className="block-item__live" aria-hidden="true" title="O vídeo está neste bloco">
                    <Play size={10} strokeWidth={2.5} />
                  </span>
                )}
              </div>
              <div className="block-item__title">{block.title}</div>
              <div className="block-item__meta">
                <StatusBadge state={block.review.state} />
                <span className="block-item__counts">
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

// ------------------------------------------------------------------ campos

interface TimeFieldProps {
  label: string;
  value: string;
  onChange: (value: string) => void;
  /** Instante atual do vídeo (µs), oferecido como atalho. */
  nowUs: number;
}

/** Campo de tempo em segundos com o atalho "Usar o instante atual do vídeo". */
function TimeField({ label, value, onChange, nowUs }: TimeFieldProps) {
  const id = useId();
  return (
    <div className="field time-field">
      <label className="field__label" htmlFor={id}>
        {label}
      </label>
      <div className="input-group">
        <input id={id} className="mono" value={value} onChange={(event) => onChange(event.target.value)} inputMode="decimal" />
        <button
          type="button"
          className="input-group__btn"
          title="Usar o instante atual do vídeo"
          onClick={() => onChange(formatSecondsInput(nowUs))}
        >
          <Crosshair aria-hidden="true" size={14} strokeWidth={2} />
          Usar {formatSeconds(nowUs)} s
        </button>
      </div>
    </div>
  );
}

// ------------------------------------------------------------------ detalhes

interface Draft {
  title: string;
  observed: string;
  narrative: string;
  uncertainty: string;
  frames: string[];
}

function draftFrom(block: BlockView): Draft {
  return {
    title: block.title,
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
  /** Próximo bloco ainda não aprovado (procura depois deste e volta ao início). */
  nextPending?: BlockView | null;
  onGoToBlock?: (blockId: string) => void;
}

/**
 * Painel do bloco: a decisão humana vem primeiro; depois intervalo, descrição, frame candidato
 * (um formulário só, com barra de salvar fixa), falas do intervalo, dividir/unir e histórico.
 */
export function BlockDetails({
  workspace,
  block,
  onDirtyChange,
  onChanged,
  onOpenSegment,
  nextPending = null,
  onGoToBlock,
}: BlockDetailsProps) {
  const player = usePlayer();
  const notify = useToast();
  const confirm = useConfirm();
  const [draft, setDraft] = useState<Draft>(() => draftFrom(block));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [conflict, setConflict] = useState<string | null>(null);
  const [splitAt, setSplitAt] = useState("");
  const [rejecting, setRejecting] = useState(false);
  const [rejectNote, setRejectNote] = useState("");
  const [adjusting, setAdjusting] = useState(false);

  const index = workspace.blocks.findIndex((b) => b.id === block.id);
  const previous = index > 0 ? workspace.blocks[index - 1] : undefined;
  const next = workspace.blocks[index + 1];
  const { patch, errors } = buildPatch(block, draft);
  const dirty = Object.keys(patch).length > 0 || errors.length > 0;
  const label = `Bloco ${pad(block.position)}`;

  useEffect(() => {
    setDraft(draftFrom(block));
    setError(null);
    setConflict(null);
    setRejecting(false);
    setRejectNote("");
    setAdjusting(false);
    const inside = player.currentUs > block.source_start_us && player.currentUs < block.source_end_us;
    setSplitAt(formatSecondsInput(inside ? roundToMs(player.currentUs) : roundToMs((block.source_start_us + block.source_end_us) / 2)));
    // A posição do player é lida só quando o bloco ou sua revisão mudam.
  }, [block.id, block.revision]);

  useEffect(() => onDirtyChange(dirty), [dirty, onDirtyChange]);

  const set = (field: keyof Draft) => (value: string) => setDraft((current) => ({ ...current, [field]: value }));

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
      notify(`${label} salvo na revisão ${saved.revision}.`);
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
      notify(`${label} ${words[decision]} (revisão ${result.decision.subject_revision}).`, decision === "rejected" ? "info" : "success");
      setRejecting(false);
      setRejectNote("");
      await onChanged();
    } catch (failure) {
      handleFailure(failure);
    } finally {
      setBusy(false);
    }
  }

  async function split(event?: FormEvent) {
    event?.preventDefault();
    const at = parseTimeToUs(splitAt);
    if (at === null) {
      setError("Ponto de divisão inválido: use segundos, ex.: 12,35.");
      return;
    }
    if (at <= block.source_start_us || at >= block.source_end_us) {
      setError(`O ponto de divisão precisa ficar dentro do bloco (entre ${formatRange(block.source_start_us, block.source_end_us)}).`);
      return;
    }
    setError(null);
    const ok = await confirm({
      title: `Dividir o ${label.toLowerCase()} em ${formatSeconds(at)} s?`,
      body: (
        <ul className="dialog__list">
          <li>Este bloco fica com {formatRange(block.source_start_us, at)}.</li>
          <li>
            Um novo bloco “{block.title} (parte 2)” nasce como rascunho com {formatRange(at, block.source_end_us)}.
          </li>
          {block.review.state === "approved" && <li>A aprovação atual ficará desatualizada.</li>}
          <li>Nada é apagado: o histórico guarda a versão anterior.</li>
        </ul>
      ),
      confirmLabel: "Dividir bloco",
    });
    if (!ok) return;
    setBusy(true);
    try {
      const result = await api.splitBlock(block.id, block.revision, at);
      notify(`${label} dividido em ${formatSeconds(at)} s.`);
      await onChanged(result.first.id);
    } catch (failure) {
      handleFailure(failure);
    } finally {
      setBusy(false);
    }
  }

  async function merge() {
    if (!next) return;
    const ok = await confirm({
      title: `Unir o ${label.toLowerCase()} ao bloco ${pad(next.position)}?`,
      body: (
        <ul className="dialog__list">
          <li>O resultado cobre {formatRange(block.source_start_us, next.source_end_us)} e combina os textos.</li>
          <li>O bloco {pad(next.position)} sai do storyboard, mas continua no histórico.</li>
          <li>Aprovações dos dois blocos ficarão desatualizadas.</li>
        </ul>
      ),
      confirmLabel: "Unir blocos",
    });
    if (!ok) return;
    setBusy(true);
    setError(null);
    try {
      await api.mergeWithNext(block.id, block.revision, next.id, next.revision);
      notify(`Blocos ${pad(block.position)} e ${pad(next.position)} unidos.`);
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
  const approved = block.review.state === "approved";
  const allApproved = workspace.blocks.every((b) => b.review.state === "approved");

  return (
    <section className="block-panel" aria-label={label}>
      <header className="block-panel__header">
        <div className="block-panel__heading">
          <p className="eyebrow">
            {label} de {pad(workspace.blocks.length)} · <span className="mono">{formatRange(block.source_start_us, block.source_end_us)}</span>
          </p>
          <h2 className="block-panel__title">
            {block.title} <span className="block-panel__rev mono">revisão {block.revision}</span>
          </h2>
          <p className="block-panel__origin">
            {BOUNDARY_LABELS[block.boundary_kind]}
            {block.original_label ? ` · origem: bloco ${block.original_label} do pacote` : " · criado no estúdio"}
          </p>
        </div>
      </header>

      <section className={cx("review-card", `review-card--${block.review.state}`)} aria-label="Revisão humana">
        <div className="review-card__head">
          <h3 className="review-card__title">
            <ShieldCheck aria-hidden="true" size={16} strokeWidth={2} />
            Revisão humana
          </h3>
          <StatusBadge state={block.review.state} />
        </div>
        <p className="review-card__sentence">{decisionSentence(block.review, block.revision)}</p>
        {dirty ? (
          <p className="review-card__hint">
            <TriangleAlert aria-hidden="true" size={15} strokeWidth={2} />
            Salve ou descarte as alterações antes de decidir: a decisão vale para a revisão salva.
          </p>
        ) : rejecting ? (
          <div className="reject-box">
            <label className="field">
              <span className="field__label">Motivo da rejeição (opcional)</span>
              <input value={rejectNote} onChange={(e) => setRejectNote(e.target.value)} maxLength={500} autoFocus />
            </label>
            <div className="button-row">
              <Button variant="danger" icon={X} disabled={busy} onClick={() => void decide("rejected", rejectNote)}>
                Confirmar rejeição da revisão {block.revision}
              </Button>
              <Button variant="ghost" onClick={() => setRejecting(false)}>
                Cancelar
              </Button>
            </div>
          </div>
        ) : (
          <div className="review-card__actions">
            {approved ? (
              <Button icon={Undo2} disabled={busy} onClick={() => void decide("revoked")}>
                Retirar aprovação
              </Button>
            ) : (
              <Button variant="approve" icon={Check} disabled={busy} onClick={() => void decide("approved")}>
                Aprovar revisão {block.revision}
              </Button>
            )}
            {block.review.state !== "rejected" && (
              <Button variant="ghost" icon={X} disabled={busy} onClick={() => setRejecting(true)}>
                Rejeitar…
              </Button>
            )}
            {nextPending && onGoToBlock && (
              <Button
                variant={approved ? "primary" : "ghost"}
                trailingIcon={ArrowRight}
                className="review-card__next"
                onClick={() => onGoToBlock(nextPending.id)}
              >
                Próximo pendente: bloco {pad(nextPending.position)}
              </Button>
            )}
          </div>
        )}
        {allApproved && workspace.storyboard_review.state !== "approved" && (
          (workspace.storyboard_review.problems?.length ?? 0) > 0 ? (
            <p className="review-card__hint">
              <TriangleAlert aria-hidden="true" size={15} strokeWidth={2} />
              Todos os blocos estão aprovados, mas há trecho do vídeo fora dos blocos: veja a barra acima da lista.
            </p>
          ) : (
            <p className="review-card__done">
              <CircleCheck aria-hidden="true" size={15} strokeWidth={2} />
              Todos os blocos estão aprovados. Falta aprovar o storyboard inteiro, na barra acima da lista.
            </p>
          )
        )}
      </section>

      {conflict && (
        <Callout tone="error" title="Conflito de revisão." role="alert">
          <p>{conflict}</p>
          <Button size="sm" onClick={() => void onChanged()}>
            Recarregar o bloco (descarta o que não foi salvo)
          </Button>
        </Callout>
      )}
      {error && (
        <Callout tone="error" role="alert">
          <p>{error}</p>
        </Callout>
      )}

      {adjusting ? (
        <BoundaryEditor
          workspace={workspace}
          block={block}
          onClose={() => setAdjusting(false)}
          onSaved={() => onChanged()}
          onOpenSegment={onOpenSegment}
          onDirtyChange={onDirtyChange}
        />
      ) : (
      <>
      <form className="block-form" onSubmit={(event) => void save(event)} onKeyDown={onKeyDown} aria-label={`Editar ${label.toLowerCase()}`}>
        <Section
          icon={Timer}
          title="Intervalo"
          hint="Início e fim são compartilhados com os blocos vizinhos: mover um limite ajusta o vizinho, sem deixar trecho de fora."
          actions={
            <Button
              size="sm"
              icon={Timer}
              disabled={dirty}
              title={dirty ? "Salve ou descarte as alterações do bloco antes de ajustar os limites." : undefined}
              onClick={() => setAdjusting(true)}
            >
              Ajustar início e fim
            </Button>
          }
        >
          <p className="interval-summary">
            <span className="mono">{formatRange(block.source_start_us, block.source_end_us)}</span>
            <span className="muted">
              {" "}
              · {formatSeconds(block.source_end_us - block.source_start_us)} s
              {previous ? ` · começa no fim do bloco ${pad(previous.position)}` : " · começa no início do vídeo"}
              {next ? ` · termina no começo do bloco ${pad(next.position)}` : " · termina no fim do vídeo"}
            </span>
          </p>
          {dirty && <p className="muted small">Salve ou descarte as alterações do bloco antes de ajustar os limites.</p>}
        </Section>

        <Section icon={FileText} title="Descrição">
          <label className="field">
            <span className="field__label">Título</span>
            <input value={draft.title} onChange={(e) => set("title")(e.target.value)} maxLength={200} />
          </label>
          <label className="field field--observed">
            <span className="field__label">
              <Eye aria-hidden="true" size={15} strokeWidth={2} />
              Visual observado <span className="field__hint">— o que aparece nos frames</span>
            </span>
            <textarea value={draft.observed} onChange={(e) => set("observed")(e.target.value)} rows={4} />
          </label>
          <label className="field field--inference">
            <span className="field__label">
              <Lightbulb aria-hidden="true" size={15} strokeWidth={2} />
              Leitura narrativa <span className="field__hint">— interpretação, não observação</span>
            </span>
            <textarea value={draft.narrative} onChange={(e) => set("narrative")(e.target.value)} rows={3} />
          </label>
          <label className="field field--uncertainty">
            <span className="field__label">
              <TriangleAlert aria-hidden="true" size={15} strokeWidth={2} />
              Incertezas / pontos a revisar
            </span>
            <textarea value={draft.uncertainty} onChange={(e) => set("uncertainty")(e.target.value)} rows={3} />
          </label>
        </Section>

        <Section
          icon={Images}
          title="Frame de referência"
          hint="O frame que representa o bloco (guia de enquadramento nos prompts). Numa transição gradual, escolha um frame nítido mais para dentro do bloco: o limite não muda. São frames observados no vídeo final, não imagens-âncora de geração."
        >
          {framesInRange.length === 0 ? (
            <p className="muted small">Nenhum frame amostrado dentro deste intervalo.</p>
          ) : (
            <fieldset className="frame-choices">
              <legend className="sr-only">Frames observados neste intervalo (marque o candidato)</legend>
              {framesInRange.map((frame) => {
                const checked = draft.frames.includes(frame.id);
                return (
                  <label key={frame.id} className={cx("frame-choice", checked && "is-checked")}>
                    {frame.availability === "available" ? (
                      <img src={urls.asset(frame.id)} alt="" loading="lazy" width={63} height={112} />
                    ) : (
                      <span className="frames__missing">arquivo ausente</span>
                    )}
                    <span className="frame-choice__meta">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() =>
                          setDraft((current) => ({
                            ...current,
                            frames: checked ? current.frames.filter((id) => id !== frame.id) : [...current.frames, frame.id],
                          }))
                        }
                      />
                      <span className="mono">{formatSeconds(frame.time_us)} s</span>
                    </span>
                    {checked && (
                      <span className="frame-choice__star" aria-hidden="true">
                        <Star size={11} strokeWidth={2.5} />
                      </span>
                    )}
                  </label>
                );
              })}
            </fieldset>
          )}
          {outsideCandidates.length > 0 && (
            <Callout tone="warning" className="callout--compact">
              <p>
                {outsideCandidates.length} frame candidato fica fora do intervalo atual.{" "}
                <button
                  type="button"
                  className="link-button"
                  onClick={() =>
                    setDraft((current) => ({ ...current, frames: current.frames.filter((id) => !outsideCandidates.includes(id)) }))
                  }
                >
                  Remover da seleção
                </button>
              </p>
            </Callout>
          )}
        </Section>

        <div className={cx("savebar", dirty && "savebar--dirty")}>
          <span className="savebar__status" aria-live="polite">
            {dirty ? (
              <>
                <span className="savebar__dot" aria-hidden="true" />
                Alterações não salvas
              </>
            ) : (
              <>
                <Check aria-hidden="true" size={15} strokeWidth={2.25} />
                Tudo salvo.
              </>
            )}
          </span>
          <div className="savebar__actions">
            <Button variant="ghost" disabled={busy || !dirty} onClick={() => setDraft(draftFrom(block))}>
              Descartar
            </Button>
            <Button type="submit" variant="primary" icon={Save} disabled={busy || !dirty || errors.length > 0}>
              Salvar <Kbd>Ctrl+S</Kbd>
            </Button>
          </div>
          {errors.length > 0 && (
            <ul className="savebar__errors">
              {errors.map((message) => (
                <li key={message}>{message}</li>
              ))}
            </ul>
          )}
        </div>
      </form>

      <Section
        icon={MessageSquareText}
        title={`Falas neste intervalo (${segments.length})`}
        hint="Cada fala existe uma vez na transcrição; o bloco apenas a referencia."
      >
        {segments.length === 0 ? (
          <p className="muted small">Nenhuma fala se sobrepõe a este bloco.</p>
        ) : (
          <ul className="linked-segments">
            {segments.map((segment) => {
              const others = segment.block_ids
                .filter((id) => id !== block.id)
                .map((id) => workspace.blocks.find((b) => b.id === id)?.position)
                .filter((n): n is number => n !== undefined);
              const limits = crossings(segment, workspace.blocks).filter((c) => c.left.id === block.id || c.right.id === block.id);
              return (
                <li key={segment.id} className={cx("linked-segment", others.length > 0 && "is-crossing")}>
                  <button
                    type="button"
                    className="linked-segment__time mono"
                    title="Levar o vídeo ao início desta fala"
                    onClick={() => player.seekTo(segment.start_us)}
                  >
                    {formatRange(segment.start_us, segment.end_us)}
                  </button>
                  <p className="linked-segment__text">
                    {segment.speaker_label ? <strong>{segment.speaker_label}: </strong> : null}
                    {segment.text}
                  </p>
                  <div className="linked-segment__meta">
                    <StatusBadge state={segment.review.state} feminine />
                    {others.length > 0 && (
                      <span className="crossing-note">
                        <span className="crossing-swatch" aria-hidden="true" />
                        {limits.length > 0
                          ? `${limits.map((c) => describeRelation(speechRelation(segment, c.limitUs), c.limitUs)).join(" ")} É a mesma fala no bloco ${others.map(pad).join(", ")}.`
                          : `também no bloco ${others.map(pad).join(", ")} (mesma fala)`}
                      </span>
                    )}
                    <button type="button" className="link-button" onClick={() => onOpenSegment(segment.id)}>
                      Revisar a fala (texto e tempos)
                    </button>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </Section>

      <Section icon={Scissors} title="Dividir ou unir" hint="Nada é apagado: o histórico guarda a versão anterior.">
        {dirty ? (
          <p className="muted small">Salve ou descarte as alterações antes de dividir ou unir.</p>
        ) : (
          <div className="structure">
            <form className="structure__split" onSubmit={(event) => void split(event)} aria-label="Dividir bloco">
              <TimeField label="Dividir em (s)" value={splitAt} onChange={setSplitAt} nowUs={playerTime} />
              <Button type="submit" icon={Scissors} disabled={busy}>
                Dividir bloco
              </Button>
            </form>
            <Button icon={Combine} disabled={busy || !next} onClick={() => void merge()}>
              {next ? `Unir com o bloco ${pad(next.position)}` : "Último bloco: não há seguinte para unir"}
            </Button>
          </div>
        )}
      </Section>

      <RevisionHistory title="Histórico deste bloco" revision={block.revision} load={() => api.blockRevisions(block.id)} />
      </>
      )}
    </section>
  );
}
