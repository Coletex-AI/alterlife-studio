// Aba Direção do Estúdio: instruções por voz (gravação curta, transcrição local pelo TVideo) ou digitadas.
// A transcrição só preenche um rascunho; você confere e edita o texto antes de confirmar. Só a instrução confirmada
// vale, e mesmo assim nada é gerado nem executado: ela fica disponível para leitura (aqui e pelo MCP).
import { Check, Mic, PenLine, RotateCcw, Save, Send, Square, Trash2, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api, ApiError, errorMessage, urls } from "../api/client";
import type { BlockView, DirectionNote } from "../api/types";
import { type MarkDirty, useDirtySet, useReportDirty } from "../lib/dirty";
import { formatDateTime } from "../lib/time";
import { useResource } from "../lib/useResource";
import { useToast } from "./feedback";
import { Button, Callout, cx } from "./ui";

const MAX_RECORDING_S = 180;
const POLL_MS = 1500;

interface Props {
  projectId: string;
  blocks: BlockView[];
  /** Texto digitado/editado ou gravação ainda não enviada: o Estúdio pede confirmação antes de trocar de aba ou sair. */
  onDirtyChange?: (dirty: boolean) => void;
}

const NO_DIRTY = () => {};

function blockLabel(blocks: BlockView[], blockId: string | null): string {
  if (!blockId) return "Projeto todo";
  const block = blocks.find((b) => b.id === blockId);
  return block ? `Bloco ${String(block.position).padStart(2, "0")} · ${block.title}` : "Bloco removido";
}

function BlockSelect({ blocks, value, onChange, label = "Vale para" }: { blocks: BlockView[]; value: string; onChange: (v: string) => void; label?: string }) {
  return (
    <label className="field field--inline">
      <span className="field__label">{label}</span>
      <select value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">Projeto todo</option>
        {blocks.map((b) => (
          <option key={b.id} value={b.id}>
            {`Bloco ${String(b.position).padStart(2, "0")} · ${b.title}`}
          </option>
        ))}
      </select>
    </label>
  );
}

export function DirectionNotes({ projectId, blocks, onDirtyChange }: Props) {
  const { mark } = useDirtySet(onDirtyChange ?? NO_DIRTY);
  const notes = useResource(() => api.listDirectionNotes(projectId), `${projectId}:direcao`);
  const [showDiscarded, setShowDiscarded] = useState(false);
  const list = notes.data ?? [];
  const pending = list.some((n) => n.transcription?.state === "pending");
  const reload = notes.reload;

  useEffect(() => {
    if (!pending) return;
    const timer = window.setInterval(() => void reload(), POLL_MS);
    return () => window.clearInterval(timer);
  }, [pending, reload]);

  const discarded = list.filter((n) => n.status === "discarded").length;
  const confirmed = list.filter((n) => n.status === "confirmed").length;
  const visible = list.filter((n) => showDiscarded || n.status !== "discarded");
  return (
    <div className="direction" data-testid="direction-notes">
      <p className="muted">
        Grave uma instrução curta (até 3 min) ou escreva. A gravação é transcrita <strong>no seu computador</strong> (TVideo) e vira
        um rascunho que você confere e corrige. Só depois de <strong>confirmar</strong> ela vale como instrução, e mesmo assim nada
        é gerado nem executado: a instrução fica guardada para você e para o agente ler pelo MCP.
      </p>
      <Recorder projectId={projectId} blocks={blocks} onSent={() => void reload()} mark={mark} />
      <WriteNote projectId={projectId} blocks={blocks} onSaved={() => void reload()} mark={mark} />
      {notes.loading && !notes.data ? (
        <p role="status">Carregando as notas…</p>
      ) : notes.error ? (
        <Callout tone="error" role="alert">
          <p>{errorMessage(notes.error)}</p>
        </Callout>
      ) : (
        <>
          <p className="small muted" role="status">
            {list.length === 0
              ? "Nenhuma nota de direção."
              : `${list.length - discarded} nota(s); ${confirmed} instrução(ões) confirmada(s)${discarded ? `, ${discarded} descartada(s)` : ""}.`}
          </p>
          {discarded > 0 && (
            <label className="check">
              <input type="checkbox" checked={showDiscarded} onChange={(e) => setShowDiscarded(e.target.checked)} /> Mostrar as
              descartadas
            </label>
          )}
          <ul className="note-list">
            {visible.map((note) => (
              <NoteItem key={`${note.id}:${note.revision}:${note.transcription?.state ?? ""}`} note={note} blocks={blocks} onChanged={() => void reload()} mark={mark} />
            ))}
          </ul>
        </>
      )}
    </div>
  );
}

type RecorderState = { kind: "idle" } | { kind: "recording"; seconds: number } | { kind: "ready"; blob: Blob; url: string };

function Recorder({ projectId, blocks, onSent, mark }: { projectId: string; blocks: BlockView[]; onSent: () => void; mark: MarkDirty }) {
  const notify = useToast();
  const [state, setState] = useState<RecorderState>({ kind: "idle" });
  const [blockId, setBlockId] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const recorder = useRef<MediaRecorder | null>(null);
  const timer = useRef<number | null>(null);
  const supported = typeof window !== "undefined" && "MediaRecorder" in window && !!navigator.mediaDevices?.getUserMedia;
  useReportDirty(mark, "gravacao", state.kind !== "idle");

  useEffect(
    () => () => {
      if (timer.current) window.clearInterval(timer.current);
      recorder.current?.stream.getTracks().forEach((t) => t.stop());
    },
    [],
  );

  function clear() {
    if (state.kind === "ready") URL.revokeObjectURL(state.url);
    setState({ kind: "idle" });
  }

  async function start() {
    setError(null);
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      setError("O navegador não liberou o microfone. Permita o acesso ao microfone para este endereço e tente de novo.");
      return;
    }
    const chunks: Blob[] = [];
    const media = new MediaRecorder(stream);
    recorder.current = media;
    media.ondataavailable = (event) => {
      if (event.data.size > 0) chunks.push(event.data);
    };
    media.onstop = () => {
      stream.getTracks().forEach((t) => t.stop());
      if (timer.current) window.clearInterval(timer.current);
      const blob = new Blob(chunks, { type: media.mimeType || "audio/webm" });
      setState({ kind: "ready", blob, url: URL.createObjectURL(blob) });
    };
    media.start();
    const began = Date.now();
    setState({ kind: "recording", seconds: 0 });
    timer.current = window.setInterval(() => {
      const seconds = Math.floor((Date.now() - began) / 1000);
      if (seconds >= MAX_RECORDING_S) media.stop();
      else setState({ kind: "recording", seconds });
    }, 250);
  }

  async function send() {
    if (state.kind !== "ready") return;
    setBusy(true);
    setError(null);
    try {
      await api.recordDirectionNote(projectId, state.blob, blockId || null);
      notify("Gravação enviada. A transcrição local vai virar um rascunho para você conferir.", "success");
      clear();
      onSent();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="recorder card" aria-label="Gravar instrução">
      <h3 className="recorder__title">Gravar instrução</h3>
      {!supported && <p className="small muted">Este navegador não grava áudio. Escreva a instrução abaixo.</p>}
      {supported && state.kind === "idle" && (
        <Button icon={Mic} onClick={() => void start()}>
          Gravar
        </Button>
      )}
      {state.kind === "recording" && (
        <div className="button-row">
          <span className="recorder__live" role="status">
            Gravando… {state.seconds} s de até {MAX_RECORDING_S} s
          </span>
          <Button variant="primary" icon={Square} onClick={() => recorder.current?.stop()}>
            Parar
          </Button>
        </div>
      )}
      {state.kind === "ready" && (
        <>
          <audio controls src={state.url} aria-label="Ouvir a gravação" />
          <div className="button-row">
            <BlockSelect blocks={blocks} value={blockId} onChange={setBlockId} />
            <Button variant="primary" icon={Send} disabled={busy} onClick={() => void send()}>
              Enviar para transcrever
            </Button>
            <Button variant="ghost" icon={X} disabled={busy} onClick={clear}>
              Descartar gravação
            </Button>
          </div>
        </>
      )}
      {error && <p className="field-error">{error}</p>}
    </section>
  );
}

function WriteNote({ projectId, blocks, onSaved, mark }: { projectId: string; blocks: BlockView[]; onSaved: () => void; mark: MarkDirty }) {
  const notify = useToast();
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const [blockId, setBlockId] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useReportDirty(mark, "nova-instrucao", open && text.trim() !== "");

  async function save() {
    if (!text.trim()) {
      setError("Escreva a instrução.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await api.createDirectionNote(projectId, { text, block_id: blockId || null });
      notify("Rascunho salvo. Confira e confirme para valer como instrução.", "success");
      setText("");
      setOpen(false);
      onSaved();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  if (!open) {
    return (
      <div className="add-segment__open">
        <Button icon={PenLine} onClick={() => setOpen(true)}>
          Escrever instrução
        </Button>
      </div>
    );
  }
  return (
    <section className="card add-segment" aria-label="Escrever instrução">
      <label className="field">
        <span className="field__label">Instrução</span>
        <textarea rows={3} value={text} maxLength={4000} onChange={(e) => setText(e.target.value)} />
      </label>
      <div className="button-row">
        <BlockSelect blocks={blocks} value={blockId} onChange={setBlockId} />
        <Button variant="primary" icon={Save} disabled={busy} onClick={() => void save()}>
          Salvar rascunho
        </Button>
        <Button variant="ghost" onClick={() => setOpen(false)}>
          Fechar
        </Button>
      </div>
      {error && <p className="field-error">{error}</p>}
    </section>
  );
}

function transcriptionText(note: DirectionNote): string | null {
  const t = note.transcription;
  if (!t) return null;
  switch (t.state) {
    case "pending":
      return "Transcrevendo no seu computador…";
    case "done":
      return t.message ?? "Transcrição local concluída: confira o texto antes de confirmar.";
    default:
      return `Sem transcrição: ${t.message ?? "não foi possível transcrever"}. Escreva o texto, se quiser.`;
  }
}

function NoteItem({ note, blocks, onChanged, mark }: { note: DirectionNote; blocks: BlockView[]; onChanged: () => void; mark: MarkDirty }) {
  const notify = useToast();
  const [text, setText] = useState(note.text);
  const [blockId, setBlockId] = useState(note.block_id ?? "");
  const [editing, setEditing] = useState(note.status === "draft");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const transcribing = note.transcription?.state === "pending";
  const dirty = text.trim() !== note.text || blockId !== (note.block_id ?? "");
  useReportDirty(mark, `nota:${note.id}`, editing && dirty);

  async function run(action: () => Promise<unknown>, done: string) {
    setBusy(true);
    setError(null);
    try {
      await action();
      notify(done, "success");
      onChanged();
    } catch (failure) {
      setError(
        failure instanceof ApiError && failure.isConflict
          ? "Esta nota mudou (talvez a transcrição tenha terminado). Nada foi gravado; confira o texto atual."
          : errorMessage(failure),
      );
      setBusy(false);
    }
  }

  const save = () =>
    run(
      () =>
        api.updateDirectionNote(
          note.id,
          note.revision,
          blockId ? { text: text.trim(), block_id: blockId } : { text: text.trim(), clear_block: true },
        ),
      note.status === "confirmed" ? "Instrução editada: voltou para rascunho." : "Rascunho salvo.",
    );

  return (
    <li className={cx("note-item card", `note-item--${note.status}`)} data-testid="direction-note">
      <div className="note-item__head">
        <span className={cx("badge", note.status === "confirmed" ? "badge--approved" : note.status === "draft" ? "badge--draft" : "badge--rejected")}>
          {note.status_label}
        </span>
        <span className="small muted">
          {note.origin === "voice" ? "por voz" : "digitada"} · {blockLabel(blocks, note.block_id)} · {formatDateTime(note.created_at)}
        </span>
      </div>
      {note.has_audio && <audio controls preload="none" src={urls.directionAudio(note.id)} aria-label="Ouvir a gravação original" />}
      {transcriptionText(note) && (
        <p className={cx("small", note.transcription?.state === "done" ? "muted" : "note-item__warn")} role={transcribing ? "status" : undefined}>
          {transcriptionText(note)}
        </p>
      )}
      {editing && note.status !== "discarded" ? (
        <>
          <label className="field">
            <span className="field__label">Texto da instrução (edite à vontade)</span>
            <textarea rows={3} value={text} maxLength={4000} disabled={transcribing} onChange={(e) => setText(e.target.value)} />
          </label>
          <BlockSelect blocks={blocks} value={blockId} onChange={setBlockId} />
        </>
      ) : (
        <p className="note-item__text">{note.text || <span className="muted">(sem texto)</span>}</p>
      )}
      {note.edited_from_machine && note.machine_text && (
        <p className="small muted">
          Transcrição original: “{note.machine_text}”
        </p>
      )}
      {note.status === "confirmed" && (
        <p className="small muted">
          Confirmada por {note.confirmed_by} em {note.confirmed_at ? formatDateTime(note.confirmed_at) : "—"}. Nada foi gerado.
        </p>
      )}
      <div className="button-row">
        {note.status === "draft" && (
          <>
            <Button icon={Save} disabled={busy || transcribing || !dirty} onClick={() => void save()}>
              Salvar texto
            </Button>
            <Button
              variant="primary"
              icon={Check}
              disabled={busy || transcribing || dirty || !note.text.trim()}
              title={dirty ? "Salve o texto antes de confirmar" : undefined}
              onClick={() => void run(() => api.confirmDirectionNote(note.id, note.revision), "Instrução confirmada. Nada foi gerado.")}
            >
              Confirmar como instrução
            </Button>
          </>
        )}
        {note.status === "confirmed" &&
          (editing ? (
            <Button icon={Save} disabled={busy || !dirty} onClick={() => void save()}>
              Salvar (volta para rascunho)
            </Button>
          ) : (
            <Button icon={PenLine} onClick={() => setEditing(true)}>
              Editar
            </Button>
          ))}
        {note.status !== "discarded" ? (
          <Button variant="ghost" icon={Trash2} disabled={busy || transcribing} onClick={() => void run(() => api.discardDirectionNote(note.id, note.revision), "Nota descartada (continua no histórico).")}>
            Descartar
          </Button>
        ) : (
          <Button variant="ghost" icon={RotateCcw} disabled={busy} onClick={() => void run(() => api.reopenDirectionNote(note.id, note.revision), "Nota reaberta como rascunho.")}>
            Reabrir
          </Button>
        )}
      </div>
      {error && <p className="field-error">{error}</p>}
    </li>
  );
}
