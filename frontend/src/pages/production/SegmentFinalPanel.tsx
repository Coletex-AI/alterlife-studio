// F2-20: final de um trecho (projeto com vídeo), ao lado da prévia do trecho. Usa os mesmos blocos e o mesmo modo de
// áudio escolhidos para a prévia. Confere só o trecho (blocos dele sem conflito, falas ouvidas nele aprovadas); a
// fala que continua depois do fim pode ficar para o trecho seguinte com o original em silêncio a partir do começo
// dela — com as falas que ficam fora confirmadas e o motivo. A marcação libera o MP4 do trecho em 720p. O final do
// projeto inteiro não muda.
import { Download, Flag, Video } from "lucide-react";
import { useEffect, useState } from "react";
import { api, ApiError, errorMessage, urls } from "../../api/client";
import type { PreviewAudioMode, SegmentFinalCheck } from "../../api/types";
import { useConfirm, useToast } from "../../components/feedback";
import { JobProgress } from "../../components/JobProgress";
import { Button, Callout, cx } from "../../components/ui";
import { formatDateTime, formatSeconds } from "../../lib/time";

const REFUSED_CODES: Record<string, true> = { stale_snapshot: true, not_final: true, input_changed: true };

function secs(us: number): string {
  return `${formatSeconds(us, 2)} s`;
}

function range(positions: number[]): string {
  const first = String(positions[0] ?? 0).padStart(2, "0");
  const last = String(positions[positions.length - 1] ?? 0).padStart(2, "0");
  return first === last ? `bloco ${first}` : `blocos ${first}–${last}`;
}

export function SegmentFinalPanel({
  projectId,
  blockIds,
  audioMode,
  timelineSha256,
  outputsKey,
  disabled,
  onChanged,
}: {
  projectId: string;
  blockIds: string[];
  audioMode: PreviewAudioMode;
  timelineSha256: string;
  /** Muda quando entra uma saída nova (recarrega a conferência). */
  outputsKey: string;
  disabled: boolean;
  onChanged: () => void;
}) {
  const notify = useToast();
  const confirm = useConfirm();
  const [check, setCheck] = useState<SegmentFinalCheck | null>(null);
  const [checkError, setCheckError] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [touched, setTouched] = useState(false);
  const [silence, setSilence] = useState(false);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [jobId, setJobId] = useState<string | null>(null);
  const [refused, setRefused] = useState<string | null>(null);
  const [suggested, setSuggested] = useState<number | null>(null);
  const key = blockIds.join(",");
  const tail = audioMode === "original" && silence ? suggested : null;

  // Trecho ou modo novo: a escolha de silêncio recomeça (vale só para a fala que atravessa ESTE fim).
  useEffect(() => {
    setSilence(false);
    setTouched(false);
    setNote("");
    setSuggested(null);
  }, [key, audioMode]);

  useEffect(() => {
    let alive = true;
    setCheckError(null);
    api
      .checkSegmentFinal(projectId, { block_ids: key.split(","), audio_mode: audioMode, ...(tail != null ? { tail_silence_from_us: tail } : {}) })
      .then((result) => {
        if (!alive) return;
        setCheck(result);
        if (tail != null) return;
        setSuggested(result.suggested_tail_silence_from_us);
        // Já marcado com o silêncio sugerido: a tela abre com a mesma escolha (e o motivo gravado).
        const marked = result.final?.segment;
        if (!touched && marked?.tail_silence_from_us != null && marked.tail_silence_from_us === result.suggested_tail_silence_from_us) {
          setSilence(true);
          setNote(marked.note ?? "");
        }
      })
      .catch((failure) => {
        if (!alive) return;
        setCheck(null);
        setCheckError(errorMessage(failure));
      });
    return () => {
      alive = false;
    };
    // `touched` fica de fora de propósito: só a escolha de silêncio (tail) pede conferência nova.
  }, [projectId, key, audioMode, tail, timelineSha256, outputsKey]);

  if (checkError) {
    return (
      <p className="small result-card__warn" data-testid="segment-final-error">
        {checkError}
      </p>
    );
  }
  if (!check) return <p className="small muted">Conferindo o trecho…</p>;

  const mark = check.final;
  const markIsNow = Boolean(mark && mark.current && mark.snapshot_sha256 === check.snapshot_sha256);
  const exportReady = markIsNow && check.ok;
  const mp4 = check.mp4;
  const needsNote = tail != null && !note.trim();

  async function markFinal() {
    const ok = await confirm({
      title: `Marcar o trecho (${range(check!.block_positions)}) como final?`,
      body:
        tail != null
          ? `Os blocos do trecho têm cena aprovada e as falas ouvidas nele estão revisadas. O áudio original fica em silêncio a partir de ${secs(tail)}; ${check!.silenced_speech.length} fala(s) ficam para o trecho seguinte. Fica registrado com o motivo.`
          : "Os blocos do trecho têm cena aprovada e as falas ouvidas nele estão revisadas. Fica registrado no histórico. O final do projeto inteiro não muda.",
      confirmLabel: "Marcar trecho como final",
      tone: "approve",
    });
    if (!ok) return;
    setBusy(true);
    setError(null);
    try {
      await api.finalizeSegment(projectId, {
        block_ids: check!.block_ids,
        audio_mode: audioMode,
        ...(tail != null ? { tail_silence_from_us: tail, note: note.trim() } : {}),
        expected_timeline_sha256: timelineSha256,
        acknowledged_silenced_speech: check!.silenced_speech.map((s) => s.id),
      });
      notify("Trecho marcado como final. Nada foi gerado.", "success");
    } catch (failure) {
      setError(failure instanceof ApiError && failure.isConflict ? "A linha do tempo mudou em outra janela. Nada foi gravado; confira de novo." : errorMessage(failure));
    } finally {
      setBusy(false);
      onChanged();
    }
  }

  async function startExport() {
    if (!mark?.snapshot_sha256) return;
    setBusy(true);
    setRefused(null);
    try {
      const started = await api.startSegmentFinalExport(projectId, mark.id, mark.snapshot_sha256);
      setJobId(started.job_id);
    } catch (failure) {
      if (failure instanceof ApiError && REFUSED_CODES[failure.code]) setRefused(failure.message);
      else setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="small" data-testid="segment-final">
      <p className="muted">
        {range(check.block_positions)} · {secs(check.start_us)}–{secs(check.end_us)} ({secs(check.duration_us)}) · falas do trecho aprovadas {check.speech.approved} de {check.speech.total}
      </p>
      {audioMode === "original" && suggested != null && (
        <div data-testid="segment-final-silence">
          <label className="field field--inline">
            <input
              type="checkbox"
              checked={silence}
              onChange={(e) => {
                setTouched(true);
                setSilence(e.target.checked);
              }}
            />
            <span>
              Silenciar o áudio original a partir de {secs(suggested)} (a fala que atravessa o fim fica inteira para o trecho seguinte)
            </span>
          </label>
          {tail != null && (
            <>
              {check.silenced_speech.length > 0 && (
                <ul data-testid="segment-final-silenced">
                  {check.silenced_speech.map((s) => (
                    <li key={s.id}>
                      Fica fora: “{s.text}” ({secs(s.start_us)}–{secs(s.end_us)})
                    </li>
                  ))}
                </ul>
              )}
              <label className="field">
                <span className="field__label">Motivo (fica registrado com quem marcou)</span>
                <textarea value={note} maxLength={500} rows={2} onChange={(e) => setNote(e.target.value)} />
              </label>
            </>
          )}
        </div>
      )}
      {check.blockers.length > 0 && (
        <div data-testid="segment-final-blockers">
          <p>Ainda não dá para marcar o trecho como final:</p>
          <ul className="assembly-blockers">
            {check.blockers.slice(0, 6).map((b) => (
              <li key={b}>{b}</li>
            ))}
            {check.blockers.length > 6 && <li>… e mais {check.blockers.length - 6}.</li>}
          </ul>
        </div>
      )}
      {mark && (
        <p data-testid="segment-final-mark">
          <span className={cx("badge", markIsNow ? "badge--approved" : "badge--stale")}>{mark.label}</span> marcado por {mark.actor} em {formatDateTime(mark.created_at)}
          {!markIsNow && " · o trecho mudou depois (ou a escolha de silêncio é outra): marque de novo"}
          {mark.segment?.note ? ` · motivo: ${mark.segment.note}` : ""}
        </p>
      )}
      <div className="button-row">
        <Button icon={Flag} disabled={disabled || busy || !check.ok || markIsNow || needsNote} onClick={() => void markFinal()}>
          Marcar trecho como final
        </Button>
        {exportReady && (
          <Button variant="primary" icon={Video} disabled={disabled || busy || jobId !== null} onClick={() => void startExport()}>
            Exportar MP4 final do trecho (720p)
          </Button>
        )}
      </div>
      {error && (
        <Callout tone="error" role="alert" testId="segment-final-action-error">
          <p>{error}</p>
        </Callout>
      )}
      {refused && (
        <Callout tone="warning" title="Pedido recusado" testId="segment-final-refused">
          <p>{refused}</p>
          <p className="small">Nenhum arquivo foi gerado.</p>
        </Callout>
      )}
      {jobId && (
        <JobProgress
          jobId={jobId}
          title="MP4 final do trecho (720p)"
          onSettled={(job) => {
            setJobId(null);
            if (job.status === "succeeded") notify("MP4 final do trecho pronto e conferido. Nada foi gerado por modelo.", "success");
            else if (job.status === "failed" && job.error_code && REFUSED_CODES[job.error_code]) setRefused(job.error_detail ?? "O trecho mudou durante o pedido.");
            onChanged();
          }}
        />
      )}
      {mp4 && (
        <div data-testid="segment-final-mp4">
          <p>
            <span className={cx("badge", mp4.current ? "badge--approved" : "badge--stale")}>{mp4.label}</span> {mp4.current ? "atual" : ""} · {formatDateTime(mp4.created_at)} · {mp4.actor}
          </p>
          {mp4.checks?.ok && (
            <p className="muted">
              conferido: {mp4.checks.width}×{mp4.checks.height}, {(mp4.checks.fps ?? "").replace("/1", "")} fps{mp4.checks.faststart ? ", pronto para tocar enquanto baixa" : ""}
            </p>
          )}
          {mp4.file_state && mp4.file_state !== "ok" ? (
            <p className="result-card__warn">
              {mp4.file_state === "ausente" ? "Arquivo ausente" : mp4.file_state === "alterado" ? "Arquivo alterado (os bytes não são os registrados)" : "Arquivo ilegível"}: não é oferecido.
            </p>
          ) : (
            <a className="link-button" href={urls.assemblyOutput(mp4.id, true)} download>
              <Download aria-hidden="true" size={14} /> Baixar MP4 final do trecho
            </a>
          )}
        </div>
      )}
    </div>
  );
}
