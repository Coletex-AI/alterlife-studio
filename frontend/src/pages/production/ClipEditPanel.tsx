// Montagem fina (obra autoral): corte de entrada/saída e volume de uma cena, sobre o clipe aprovado. O painel mostra
// o que o servidor confere — trecho em quadros de 30 fps, três durações, limite do ganho pelo pico medido, riscos de
// fala/som e avisos — e só deixa salvar a proposta conferida AGORA (MF-P1): cada conferência leva a impressão local da
// proposta; resposta de outra impressão é descartada; mudar a proposta limpa as confirmações (a nota fica como
// rascunho). “Voltar ao padrão” tem caminho próprio e funciona mesmo sem vídeo utilizável (MF-P2). A escuta no
// navegador é aproximação; a referência é a prévia da cena.
import { Play, RotateCcw, Save, Scissors } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { api, ApiError, errorMessage, urls } from "../../api/client";
import type { ClipEdit, ClipEditBody, ClipEditCheck, TimelineClip } from "../../api/types";
import { Button, Callout, cx } from "../../components/ui";
import { dbText, frameOf, maxFrame, parseSecondsUs, secondsText, usOf } from "../../lib/frames";
import { formatDateTime } from "../../lib/time";

import { LipSyncPanel } from "./LipSyncPanel";
const GAINS: number[] = Array.from({ length: 73 }, (_, i) => -24 + i * 0.5);
const DEBOUNCE_MS = 300;

function usable(clip: TimelineClip): boolean {
  return clip.media_kind === "video" && (clip.status === "ready" || clip.status === "short") && Boolean(clip.edit_limits?.max_out_us);
}

function vigente(clip: TimelineClip): ClipEdit | null {
  const first = clip.edits?.[0];
  return first && first.superseded_at === null ? first : null;
}

function describe(edit: ClipEdit): string {
  if (edit.action === "restore") return "volta ao padrão";
  const cut = edit.source_in_us !== null && edit.source_out_us !== null ? `corte ${secondsText(edit.source_in_us)}–${secondsText(edit.source_out_us)} s` : "sem corte";
  return `${cut} · ganho ${dbText(edit.gain_db ?? 0)} · sincronia ${(edit.audio_shift_us ?? 0) / 1000} ms`;
}

function status(edit: ClipEdit): { text: string; warn: boolean } {
  if (edit.applied) return { text: "vale", warn: false };
  if (edit.superseded_at) return { text: "substituído", warn: false };
  if (edit.action === "restore") return { text: "vigente (padrão)", warn: false };
  return { text: `não aplicado: ${edit.not_applied_reason ?? "os insumos mudaram"}`, warn: true };
}

export function ClipEditPanel({
  projectId,
  clip,
  timelineSha256,
  onSaved,
  onPreview,
}: {
  projectId: string;
  clip: TimelineClip;
  timelineSha256: string;
  onSaved: () => void;
  onPreview?: () => void;
}) {
  const applied = clip.edit ?? null;
  const [inText, setInText] = useState(applied?.source_in_us != null ? secondsText(applied.source_in_us) : "");
  const [outText, setOutText] = useState(applied?.source_out_us != null ? secondsText(applied.source_out_us) : "");
  const [gain, setGain] = useState<number>(applied?.gain_db ?? 0);
  const [shiftUs, setShiftUs] = useState(applied?.audio_shift_us ?? 0);
  const [note, setNote] = useState("");
  const [check, setCheck] = useState<{ key: string; data: ClipEditCheck } | null>(null);
  const [checkError, setCheckError] = useState<string | null>(null);
  const [acks, setAcks] = useState<{ key: string; keys: string[] }>({ key: "", keys: [] });
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const videoRef = useRef<HTMLVideoElement>(null);
  const audioRef = useRef<{ context: AudioContext; gain: GainNode } | null>(null);
  const stopAt = useRef<number | null>(null);

  const ok = usable(clip);
  const base = vigente(clip);
  const baseId = base?.id ?? null;
  const limits = clip.edit_limits ?? {};
  const inUs = inText.trim() ? parseSecondsUs(inText) : undefined;
  const outUs = outText.trim() ? parseSecondsUs(outText) : undefined;
  const localInvalid = inUs === null || outUs === null;
  const neutral = inUs === undefined && outUs === undefined && gain === 0 && shiftUs === 0;
  // Impressão local da proposta: valores normalizados + insumos vistos. Muda → a conferência anterior não vale.
  const key = useMemo(
    () =>
      JSON.stringify([
        inUs === undefined || inUs === null ? null : frameOf(inUs),
        outUs === undefined || outUs === null ? null : frameOf(outUs),
        Math.round(gain * 10),
        shiftUs,
        clip.block_id,
        clip.result_id,
        clip.result_sha256,
        timelineSha256,
        baseId,
      ]),
    [inUs, outUs, gain, shiftUs, clip.block_id, clip.result_id, clip.result_sha256, timelineSha256, baseId],
  );
  const keyRef = useRef(key);
  keyRef.current = key;

  // Qualquer mudança da proposta ou dos insumos zera a conferência e as confirmações (mesmo voltando a valores já
  // vistos: confirma-se de novo). A nota fica como rascunho.
  useEffect(() => {
    setCheck(null);
    setAcks({ key, keys: [] });
  }, [key]);

  useEffect(() => {
    setCheckError(null);
    if (!ok || localInvalid || neutral) return;
    const requested = key;
    const timer = window.setTimeout(() => {
      const proposal = { gain_db: gain, audio_shift_us: shiftUs, ...(inUs !== undefined && inUs !== null ? { source_in_us: inUs } : {}), ...(outUs !== undefined && outUs !== null ? { source_out_us: outUs } : {}) };
      api
        .checkClipEdit(projectId, clip.block_id, proposal)
        .then((data) => {
          if (keyRef.current === requested) setCheck({ key: requested, data });
        })
        .catch((failure) => {
          if (keyRef.current === requested) setCheckError(errorMessage(failure));
        });
    }, DEBOUNCE_MS);
    return () => window.clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, ok, localInvalid, neutral]);

  const current = check && check.key === key ? check.data : null;
  const acked = acks.key === key ? acks.keys : [];
  const risks = current?.risks ?? [];
  const allAcked = risks.every((r) => acked.includes(r.key));
  const noteOk = note.trim().length > 0 && note.trim().length <= 500;
  const canSave = ok && !neutral && !localInvalid && current !== null && current.ok && allAcked && (risks.length === 0 || noteOk) && !saving;

  function toggle(riskKey: string) {
    const keys = acked.includes(riskKey) ? acked.filter((k) => k !== riskKey) : [...acked, riskKey];
    setAcks({ key, keys });
  }

  function use(edit: ClipEdit) {
    setInText(edit.source_in_us != null ? secondsText(edit.source_in_us) : "");
    setOutText(edit.source_out_us != null ? secondsText(edit.source_out_us) : "");
    setGain(edit.gain_db ?? 0);
    setShiftUs(edit.audio_shift_us ?? 0);
    setMessage("Valores carregados: confira de novo antes de salvar (vale para o vídeo de agora).");
  }

  function step(which: "in" | "out", delta: number) {
    const text = which === "in" ? inText : outText;
    const fallback = which === "in" ? 0 : (limits.default_out_us ?? 0);
    const us = text.trim() ? (parseSecondsUs(text) ?? fallback) : fallback;
    const top = limits.max_out_us !== undefined ? maxFrame(limits.max_out_us) : Number.POSITIVE_INFINITY;
    const frame = Math.min(top, Math.max(0, frameOf(us) + delta));
    (which === "in" ? setInText : setOutText)(secondsText(usOf(frame)));
  }

  function mark(which: "in" | "out") {
    const video = videoRef.current;
    if (!video) return;
    const us = usOf(frameOf(Math.round(video.currentTime * 1_000_000)));
    (which === "in" ? setInText : setOutText)(secondsText(us));
  }

  function play(fromUs: number, toUs: number, db: number) {
    const video = videoRef.current;
    if (!video) return;
    try {
      const Context = window.AudioContext;
      if (Context && !audioRef.current) {
        const context = new Context();
        const node = context.createGain();
        context.createMediaElementSource(video).connect(node).connect(context.destination);
        audioRef.current = { context, gain: node };
      }
      if (audioRef.current) audioRef.current.gain.gain.value = 10 ** (db / 20);
      video.currentTime = fromUs / 1_000_000;
      stopAt.current = toUs / 1_000_000;
      void video.play();
    } catch {
      setMessage("Este navegador não tocou o trecho; use a prévia da cena.");
    }
  }

  async function send(body: ClipEditBody) {
    setSaving(true);
    setMessage(null);
    try {
      await api.editTimelineClip(projectId, clip.block_id, body);
      setNote("");
      onSaved();
    } catch (failure) {
      if (failure instanceof ApiError && failure.isConflict) setMessage("A montagem mudou em outra janela. Nada foi gravado; confira de novo.");
      else setMessage(errorMessage(failure));
      onSaved();
    } finally {
      setSaving(false);
    }
  }

  function save() {
    if (!current?.proposal_sha256) return;
    void send({
      action: "set",
      gain_db: gain,
      audio_shift_us: shiftUs,
      ...(inUs !== undefined && inUs !== null ? { source_in_us: inUs } : {}),
      ...(outUs !== undefined && outUs !== null ? { source_out_us: outUs } : {}),
      ...(note.trim() ? { note: note.trim() } : {}),
      acknowledged_risks: risks.map((r) => r.key),
      expected_timeline_sha256: timelineSha256,
      base_edit_id: baseId,
      expected_proposal_sha256: current.proposal_sha256,
    });
  }

  function restore() {
    void send({ action: "restore", gain_db: 0, expected_timeline_sha256: timelineSha256, base_edit_id: baseId });
  }

  const planned = clip.planned_duration_us ?? 0;
  const source = clip.clip_duration_us ?? 0;
  const montage = current && !neutral ? current.montage_duration_us : (clip.montage_duration_us ?? planned);
  const label = `cena ${String(clip.block_position).padStart(2, "0")}`;

  return (
    <div className="clip-edit" data-testid="clip-edit-panel">
      <p className="small" data-testid="clip-edit-durations">
        Planejada {secondsText(planned)} s · Clipe {secondsText(source)} s · Montada {secondsText(montage)} s
      </p>
      {ok && clip.result_id && (
        <div className="clip-edit__player">
          <video
            ref={videoRef}
            src={urls.result(clip.result_id)}
            controls
            preload="metadata"
            data-testid="clip-edit-video"
            onTimeUpdate={(e) => {
              const video = e.currentTarget;
              if (stopAt.current !== null && video.currentTime >= stopAt.current) {
                video.pause();
                stopAt.current = null;
              }
            }}
          />
          <p className="small muted">Escuta no navegador: aproximação. A referência é a prévia da cena.</p>
        </div>
      )}
      {ok && clip.has_generated_audio && clip.audio_policy === "preserve" && (
        <LipSyncPanel key={`${clip.block_id}:${timelineSha256}`} projectId={projectId} clip={clip} timelineSha256={timelineSha256}
          disabled={saving || inText !== (applied?.source_in_us != null ? secondsText(applied.source_in_us) : "") || outText !== (applied?.source_out_us != null ? secondsText(applied.source_out_us) : "") || gain !== (applied?.gain_db ?? 0) || shiftUs !== (applied?.audio_shift_us ?? 0)}
          onSaved={onSaved} />
      )}
      {ok && (
        <>
          <div className="clip-edit__fields">
            <div className="field">
              <label className="field__label" htmlFor={`in-${clip.block_id}`}>
                Entrada (s) da {label}
              </label>
              <input id={`in-${clip.block_id}`} type="text" inputMode="decimal" size={6} value={inText} onChange={(e) => setInText(e.target.value)} placeholder="0,00" />
              <div className="button-row">
                <Button size="sm" variant="ghost" onClick={() => step("in", -1)} aria-label={`Entrada −1 quadro (${label})`}>
                  −1 quadro
                </Button>
                <Button size="sm" variant="ghost" onClick={() => step("in", 1)} aria-label={`Entrada +1 quadro (${label})`}>
                  +1 quadro
                </Button>
                <Button size="sm" variant="secondary" onClick={() => mark("in")}>
                  Marcar entrada aqui
                </Button>
              </div>
            </div>
            <div className="field">
              <label className="field__label" htmlFor={`out-${clip.block_id}`}>
                Saída (s) da {label}
              </label>
              <input id={`out-${clip.block_id}`} type="text" inputMode="decimal" size={6} value={outText} onChange={(e) => setOutText(e.target.value)} placeholder={secondsText(limits.default_out_us ?? 0)} />
              <div className="button-row">
                <Button size="sm" variant="ghost" onClick={() => step("out", -1)} aria-label={`Saída −1 quadro (${label})`}>
                  −1 quadro
                </Button>
                <Button size="sm" variant="ghost" onClick={() => step("out", 1)} aria-label={`Saída +1 quadro (${label})`}>
                  +1 quadro
                </Button>
                <Button size="sm" variant="secondary" onClick={() => mark("out")}>
                  Marcar saída aqui
                </Button>
              </div>
            </div>
            <div className="field">
              <label className="field__label" htmlFor={`gain-${clip.block_id}`}>
                Volume do clipe da {label}
              </label>
              <select id={`gain-${clip.block_id}`} value={String(gain)} onChange={(e) => setGain(Number(e.target.value))} disabled={!clip.has_generated_audio && gain === 0}>
                {GAINS.map((g) => (
                  <option key={g} value={String(g)}>
                    {g === 0 ? "0 dB (neutro)" : dbText(g)}
                  </option>
                ))}
              </select>
              {current?.gain_max_by_peak_db != null && (
                <p className="small muted" data-testid="gain-limit">
                  Limite pelo pico medido: {dbText(current.gain_max_by_peak_db)} (pico de amostra; não garante ausência de saturação depois da codificação).
                </p>
              )}
            </div>
          </div>
          {localInvalid && <p className="small result-card__warn">Entrada e saída são segundos, como 0,40.</p>}
          {current && !neutral && (
            <p className="small mono" data-testid="clip-edit-range">
              {current.in_frame !== null ? `quadros ${current.in_frame}–${current.out_frame} · ` : ""}trecho {secondsText(current.source_in_us)}–{secondsText(current.source_out_us)} s · retira{" "}
              {secondsText(current.removed_head_us)} s do começo e {secondsText(current.removed_tail_us)} s do fim
            </p>
          )}
          {current && current.problems.length > 0 && (
            <Callout tone="warning" title="Ainda não dá para salvar" testId="clip-edit-problems">
              <ul className="small">
                {current.problems.map((p) => (
                  <li key={p}>{p}</li>
                ))}
              </ul>
            </Callout>
          )}
          {current && current.notices.length > 0 && (
            <ul className="small muted" data-testid="clip-edit-notices">
              {current.notices.map((n) => (
                <li key={n}>{n}</li>
              ))}
            </ul>
          )}
          {risks.length > 0 && (
            <fieldset className="clip-edit__risks" data-testid="clip-edit-risks">
              <legend className="small">Riscos desta proposta: confirme cada um, com uma nota do que você conferiu</legend>
              {risks.map((r) => (
                <label key={r.key} className="field field--inline small">
                  <input type="checkbox" checked={acked.includes(r.key)} onChange={() => toggle(r.key)} /> {r.message}
                </label>
              ))}
            </fieldset>
          )}
          <label className="field">
            <span className="field__label">Nota do ajuste da {label}{risks.length > 0 ? " (obrigatória)" : " (opcional)"}</span>
            <textarea rows={2} maxLength={500} value={note} onChange={(e) => setNote(e.target.value)} />
          </label>
          {checkError && <p className="small result-card__warn">{checkError}</p>}
          <div className="button-row">
            <Button size="sm" icon={Play} variant="ghost" disabled={!current} onClick={() => current && play(current.source_in_us, current.source_out_us, gain)}>
              Tocar o trecho
            </Button>
            <Button size="sm" icon={Play} variant="ghost" onClick={() => play(0, limits.default_out_us ?? source, 0)}>
              Tocar o padrão
            </Button>
            <Button size="sm" icon={Save} variant="primary" disabled={!canSave} onClick={save}>
              Salvar o ajuste
            </Button>
            {onPreview && (
              <Button size="sm" icon={Scissors} variant="secondary" disabled={saving} onClick={onPreview}>
                Prévia desta cena com as vizinhas
              </Button>
            )}
          </div>
        </>
      )}
      {base?.action === "set" && (
        <div className="button-row">
          <Button size="sm" icon={RotateCcw} variant="secondary" disabled={saving} onClick={restore}>
            Voltar ao padrão
          </Button>
        </div>
      )}
      {message && (
        <Callout tone="warning" role="alert">
          <p className="small">{message}</p>
        </Callout>
      )}
      {(clip.edits ?? []).length > 0 && (
        <details open={Boolean(base && !base.applied && base.action === "set")}>
          <summary className="small">Histórico de ajustes da {label}</summary>
          <ul className="small" data-testid="clip-edit-history">
            {(clip.edits ?? []).map((edit) => {
              const s = status(edit);
              return (
                <li key={edit.id}>
                  <strong>{describe(edit)}</strong>
                  {edit.note && ` — “${edit.note}”`} · {edit.actor}
                  {edit.actor_kind === "agent" && !edit.actor.includes("agente") ? " (agente)" : ""} · {formatDateTime(edit.created_at)} ·{" "}
                  <span className={cx(s.warn && "result-card__warn")}>{s.text}</span>
                  {edit.action === "set" && ok && (
                    <Button size="sm" variant="ghost" onClick={() => use(edit)}>
                      Usar estes valores
                    </Button>
                  )}
                </li>
              );
            })}
          </ul>
        </details>
      )}
    </div>
  );
}
