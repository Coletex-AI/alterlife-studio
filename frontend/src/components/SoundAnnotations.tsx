// Aba Sons do Estúdio: riso, música, aplauso e outros sons sem fala, numa camada separada da transcrição.
// Marcar à mão entra conferido. Sugestões da análise mostram de onde vieram e o que não se sabe, e esperam a pessoa
// confirmar (escolhendo o tipo) ou descartar. Nada daqui vira fala nem entra no SRT padrão.
import { Check, Download, Headphones, ListPlus, Pencil, Plus, RotateCcw, Save, Trash2, X } from "lucide-react";
import { useState, type FormEvent } from "react";
import { api, ApiError, errorMessage, urls } from "../api/client";
import type { SoundAnnotation, SoundKind, SoundPatch } from "../api/types";
import { formatRange, formatSecondsInput, parseTimeToUs, roundToMs } from "../lib/time";
import { useResource } from "../lib/useResource";
import { useConfirm, useToast } from "./feedback";
import { usePlayer } from "./player";
import { Button, Callout, cx } from "./ui";

type ChosenKind = Exclude<SoundKind, "unknown">;

export const SOUND_KINDS: { id: ChosenKind; label: string }[] = [
  { id: "laugh", label: "Riso" },
  { id: "music", label: "Música" },
  { id: "applause", label: "Aplauso" },
  { id: "noise", label: "Ruído" },
  { id: "other", label: "Outro som" },
];

interface Props {
  projectId: string;
  durationUs: number | null;
}

export function SoundAnnotations({ projectId, durationUs }: Props) {
  const sounds = useResource(() => api.listSounds(projectId), `${projectId}:sons`);
  const runs = useResource(() => api.listAnalyses(projectId), `${projectId}:sons-analises`);
  const notify = useToast();
  const [showDismissed, setShowDismissed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const list = sounds.data ?? [];
  const visible = list.filter((s) => showDismissed || s.status !== "dismissed");
  const dismissed = list.filter((s) => s.status === "dismissed").length;
  const pending = list.filter((s) => s.status === "suggested").length;
  const latestRun = runs.data?.[0] ?? null;

  async function suggest() {
    if (!latestRun) return;
    setBusy(true);
    setError(null);
    try {
      const result = await api.suggestSounds(latestRun.id);
      notify(
        result.created > 0
          ? `${result.created} sugestão(ões) de som para conferir. Nada foi confirmado nem entrou nas falas.`
          : result.already_present > 0
            ? "As sugestões desta análise já estão na lista."
            : "A análise não encontrou pista de som sem fala.",
        "success",
      );
      await sounds.reload();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="sounds" data-testid="sounds">
      <p className="muted">
        Riso, música, aplauso e outros sons sem fala ficam aqui, <strong>separados da transcrição</strong>: não viram fala e não
        entram no SRT padrão. Marcar à mão já conta como conferido; sugestões da análise dizem de onde vieram e esperam você
        confirmar ou descartar.
      </p>
      <div className="button-row">
        {latestRun && (
          <Button icon={ListPlus} disabled={busy} onClick={() => void suggest()}>
            Trazer sugestões da última análise
          </Button>
        )}
        <a className="btn btn--ghost btn--sm" href={urls.export(projectId, "transcript.srt?include_sounds=true")} download>
          <Download aria-hidden="true" size={15} strokeWidth={2} /> SRT com os sons conferidos
        </a>
      </div>
      {error && (
        <Callout tone="error" role="alert">
          <p>{error}</p>
        </Callout>
      )}
      <AddSound projectId={projectId} durationUs={durationUs} onAdded={() => void sounds.reload()} />
      {sounds.loading && !sounds.data ? (
        <p role="status">Carregando os sons…</p>
      ) : sounds.error ? (
        <Callout tone="error" role="alert">
          <p>{errorMessage(sounds.error)}</p>
        </Callout>
      ) : (
        <>
          <p className="small muted" role="status">
            {list.length === 0
              ? "Nenhum som anotado."
              : `${list.length - dismissed} som(ns) anotado(s)${pending ? `, ${pending} sugestão(ões) a conferir` : ""}${dismissed ? `, ${dismissed} descartada(s)` : ""}.`}
          </p>
          {dismissed > 0 && (
            <label className="check">
              <input type="checkbox" checked={showDismissed} onChange={(e) => setShowDismissed(e.target.checked)} /> Mostrar as
              descartadas
            </label>
          )}
          <ul className="sound-list">
            {visible.map((sound) => (
              <SoundItem key={`${sound.id}:${sound.revision}`} sound={sound} onChanged={() => void sounds.reload()} />
            ))}
          </ul>
        </>
      )}
    </div>
  );
}

function AddSound({ projectId, durationUs, onAdded }: { projectId: string; durationUs: number | null; onAdded: () => void }) {
  const player = usePlayer();
  const notify = useToast();
  const [open, setOpen] = useState(false);
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [kind, setKind] = useState<ChosenKind>("laugh");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const startUs = parseTimeToUs(start);
    const endUs = parseTimeToUs(end);
    if (startUs === null || endUs === null || startUs >= endUs) {
      setError("Informe início e fim válidos, com o início antes do fim.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await api.createSound(projectId, { start_us: startUs, end_us: endUs, kind, note });
      notify("Som marcado, fora das falas.", "success");
      setNote("");
      setOpen(false);
      onAdded();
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
            const later = durationUs ? Math.min(durationUs, now + 1_000_000) : now + 1_000_000;
            setStart(formatSecondsInput(Math.min(now, Math.max(0, later - 10_000))));
            setEnd(formatSecondsInput(later));
            setOpen(true);
          }}
        >
          Marcar um som
        </Button>
      </div>
    );
  }
  return (
    <form className="add-segment card" onSubmit={(event) => void submit(event)} aria-label="Marcar um som">
      <h3 className="add-segment__title">Marcar um som (fora das falas)</h3>
      <p className="muted small">Começa no instante atual do vídeo; ajuste início e fim ouvindo.</p>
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
          <span className="field__label">Tipo</span>
          <select value={kind} onChange={(e) => setKind(e.target.value as ChosenKind)}>
            {SOUND_KINDS.map((k) => (
              <option key={k.id} value={k.id}>
                {k.label}
              </option>
            ))}
          </select>
        </label>
      </div>
      <label className="field">
        <span className="field__label">Nota (opcional)</span>
        <input value={note} onChange={(e) => setNote(e.target.value)} maxLength={500} placeholder="ex.: riso de quem filma" />
      </label>
      {error && <p className="field-error">{error}</p>}
      <div className="button-row">
        <Button type="submit" variant="primary" icon={Plus} disabled={busy}>
          Marcar
        </Button>
        <Button variant="ghost" onClick={() => setOpen(false)}>
          Fechar
        </Button>
      </div>
    </form>
  );
}

function SoundItem({ sound, onChanged }: { sound: SoundAnnotation; onChanged: () => void }) {
  const player = usePlayer();
  const notify = useToast();
  const confirm = useConfirm();
  const [editing, setEditing] = useState(false);
  const [kind, setKind] = useState<ChosenKind | "">(sound.kind === "unknown" ? "" : sound.kind);
  const [start, setStart] = useState(formatSecondsInput(sound.start_us));
  const [end, setEnd] = useState(formatSecondsInput(sound.end_us));
  const [note, setNote] = useState(sound.note);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const suggestion = sound.origin === "analysis";

  async function save(patch: SoundPatch, done: string) {
    setBusy(true);
    setError(null);
    try {
      await api.updateSound(sound.id, sound.revision, patch);
      notify(done, "success");
      onChanged();
    } catch (failure) {
      setError(
        failure instanceof ApiError && failure.isConflict
          ? "Este som foi alterado em outra janela. Nada foi gravado; recarregue a página."
          : errorMessage(failure),
      );
      setBusy(false);
    }
  }

  async function saveEdit() {
    const startUs = parseTimeToUs(start);
    const endUs = parseTimeToUs(end);
    if (startUs === null || endUs === null || startUs >= endUs) {
      setError("Informe início e fim válidos, com o início antes do fim.");
      return;
    }
    const patch: SoundPatch = {};
    if (startUs !== sound.start_us) patch.start_us = startUs;
    if (endUs !== sound.end_us) patch.end_us = endUs;
    if (kind && kind !== sound.kind) patch.kind = kind;
    if (note.trim() !== sound.note) patch.note = note.trim();
    if (Object.keys(patch).length === 0) {
      setEditing(false);
      return;
    }
    await save(patch, "Som atualizado.");
  }

  async function remove() {
    const ok = await confirm({
      title: "Remover este som?",
      body: "A marcação sai da lista; o histórico do projeto guarda que ela existiu.",
      confirmLabel: "Remover",
      tone: "danger",
    });
    if (!ok) return;
    setBusy(true);
    try {
      await api.deleteSound(sound.id, sound.revision);
      notify("Som removido.", "success");
      onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
      setBusy(false);
    }
  }

  const kindSelect = (
    <label className="field field--inline">
      <span className="field__label">Tipo</span>
      <select value={kind} onChange={(e) => setKind(e.target.value as ChosenKind | "")}>
        {sound.kind === "unknown" && <option value="">Escolha o tipo…</option>}
        {SOUND_KINDS.map((k) => (
          <option key={k.id} value={k.id}>
            {k.label}
          </option>
        ))}
      </select>
    </label>
  );

  return (
    <li className={cx("sound-item card", `sound-item--${sound.status}`)} data-testid="sound-item">
      <div className="sound-item__head">
        <button
          type="button"
          className="link-button mono"
          onClick={() => player.playRange(sound.start_us, sound.end_us, sound.kind_label)}
          title="Ouvir este trecho"
        >
          <Headphones aria-hidden="true" size={15} strokeWidth={2} /> {formatRange(sound.start_us, sound.end_us)}
        </button>
        <strong>{sound.kind_label}</strong>
        <span className={cx("badge", sound.status === "confirmed" ? "badge--approved" : sound.status === "suggested" ? "badge--needs_review" : "badge--rejected")}>
          {sound.status_label}
        </span>
        <span className="small muted">{suggestion ? "sugerido pela análise" : "marcado à mão"}</span>
      </div>
      {sound.note && !editing && <p className="small">{sound.note}</p>}
      {suggestion && (
        <dl className="sound-item__provenance small">
          <div>
            <dt>Origem</dt>
            <dd>{sound.method}</dd>
          </div>
          <div>
            <dt>Incerteza</dt>
            <dd>{sound.uncertainty}</dd>
          </div>
        </dl>
      )}
      {editing && (
        <div className="field-row">
          <label className="field">
            <span className="field__label">Início (s)</span>
            <input className="mono" value={start} onChange={(e) => setStart(e.target.value)} />
          </label>
          <label className="field">
            <span className="field__label">Fim (s)</span>
            <input className="mono" value={end} onChange={(e) => setEnd(e.target.value)} />
          </label>
          {kindSelect}
          <label className="field">
            <span className="field__label">Nota</span>
            <input value={note} onChange={(e) => setNote(e.target.value)} maxLength={500} />
          </label>
        </div>
      )}
      {sound.status === "suggested" && !editing && <div className="field-row">{kindSelect}</div>}
      {error && <p className="field-error">{error}</p>}
      <div className="button-row">
        {editing ? (
          <>
            <Button size="sm" variant="primary" icon={Save} disabled={busy} onClick={() => void saveEdit()}>
              Salvar
            </Button>
            <Button size="sm" variant="ghost" icon={X} disabled={busy} onClick={() => setEditing(false)}>
              Cancelar
            </Button>
          </>
        ) : (
          <>
            {sound.status === "suggested" && (
              <>
                <Button
                  size="sm"
                  variant="primary"
                  icon={Check}
                  disabled={busy || !kind}
                  title={!kind ? "Escolha o tipo do som antes de confirmar" : undefined}
                  onClick={() => void save({ status: "confirmed", ...(kind && kind !== sound.kind ? { kind } : {}) }, "Som confirmado.")}
                >
                  Confirmar
                </Button>
                <Button size="sm" variant="ghost" icon={X} disabled={busy} onClick={() => void save({ status: "dismissed" }, "Sugestão descartada.")}>
                  Descartar
                </Button>
              </>
            )}
            {sound.status === "confirmed" && suggestion && (
              <Button size="sm" variant="ghost" icon={X} disabled={busy} onClick={() => void save({ status: "dismissed" }, "Som descartado.")}>
                Descartar
              </Button>
            )}
            {sound.status === "dismissed" && (
              <Button size="sm" variant="ghost" icon={RotateCcw} disabled={busy} onClick={() => void save({ status: "suggested" }, "Sugestão devolvida para conferir.")}>
                Conferir de novo
              </Button>
            )}
            {sound.status !== "dismissed" && (
              <Button size="sm" variant="ghost" icon={Pencil} disabled={busy} onClick={() => setEditing(true)}>
                Editar
              </Button>
            )}
            {!suggestion && (
              <Button size="sm" variant="ghost" icon={Trash2} disabled={busy} onClick={() => void remove()}>
                Remover
              </Button>
            )}
          </>
        )}
      </div>
    </li>
  );
}
