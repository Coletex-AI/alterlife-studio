// F2-20: final de um trecho (projeto com vídeo), ao lado da prévia do trecho. Usa os mesmos blocos e o mesmo modo de
// áudio escolhidos para a prévia. Confere só o trecho (blocos dele sem conflito, falas ouvidas nele aprovadas, no modo
// de áudio escolhido); a fala que continua depois do fim pode ficar FORA DESTE TRECHO com o original em silêncio a
// partir do começo dela — com as falas que ficam fora confirmadas e o motivo. Com essa marcação atual, o trecho
// seguinte recupera as falas em pré-rolo sobre o primeiro quadro congelado. O final do projeto inteiro não muda.
//
// Identidade (revisão Codex, P2): toda conferência, escolha de silêncio, motivo, erro e tarefa pertence a uma escolha
// (projeto, blocos, modo; a conferência também ao silêncio pedido e à linha do tempo). O que é de outra escolha nunca é
// mostrado nem usado — desde o primeiro render da escolha nova, sem esperar um efeito limpar. Marcar confere de novo a
// escolha DEPOIS da confirmação e antes de gravar: se ela mudou com o diálogo aberto, nada é gravado.
import { Download, Flag, Video } from "lucide-react";
import { useEffect, useRef, useState } from "react";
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

/** Escolha da pessoa para um trecho (projeto + blocos + modo): silêncio, motivo e a sugestão vinda do servidor. */
interface Choice {
  context: string;
  silence: boolean;
  note: string;
  touched: boolean;
  suggested: number | null;
}

/** Algo que vale só para uma escolha: a conferência (por pedido) ou mensagens e tarefa (por trecho). */
interface Scoped<T> {
  key: string;
  value: T;
}

function blank(context: string): Choice {
  return { context, silence: false, note: "", touched: false, suggested: null };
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
  const blocks = blockIds.join(",");
  const context = `${projectId}|${blocks}|${audioMode}`;
  const [choiceState, setChoiceState] = useState<Choice>(() => blank(context));
  const choice = choiceState.context === context ? choiceState : blank(context);
  const tail = audioMode === "original" && choice.silence ? choice.suggested : null;
  const [nonce, setNonce] = useState(0);
  const requestKey = `${context}|${tail ?? ""}|${timelineSha256}|${outputsKey}|${nonce}`;
  const [result, setResult] = useState<Scoped<{ check: SegmentFinalCheck | null; error: string | null }> | null>(null);
  const current = result?.key === requestKey ? result.value : null;
  const check = current?.check ?? null;
  const [actionError, setActionError] = useState<Scoped<string> | null>(null);
  const [refused, setRefused] = useState<Scoped<string> | null>(null);
  const [job, setJob] = useState<Scoped<string> | null>(null);
  const [busy, setBusy] = useState(false);
  const [cleanVeoAudio, setCleanVeoAudio] = useState(true);
  // O que está na tela AGORA, para conferir depois de um diálogo (o closure do clique é da escolha de antes). `blocked`
  // é a trava de agora: `disabled` vindo de fora (outra ação da Montagem) ou um envio deste painel ainda em curso.
  const sending = useRef(false);
  const live = useRef({ context, requestKey, ready: false, note: "", blocked: false });
  live.current = { context, requestKey, ready: check !== null, note: choice.note.trim(), blocked: disabled || busy };

  function updateChoice(patch: Partial<Choice>) {
    setChoiceState((prev) => ({ ...(prev.context === context ? prev : blank(context)), ...patch }));
  }

  useEffect(() => {
    let alive = true;
    const [project, ids, mode] = [projectId, blocks.split(","), audioMode];
    api
      .checkSegmentFinal(project, { block_ids: ids, audio_mode: mode, ...(tail != null ? { tail_silence_from_us: tail } : {}) })
      .then((answer) => {
        if (!alive) return;
        setResult({ key: requestKey, value: { check: answer, error: null } });
        if (tail != null) return;
        // A sugestão vem da conferência sem silêncio; marcação atual com o silêncio sugerido reabre a mesma escolha.
        setChoiceState((prev) => {
          const base = prev.context === context ? prev : blank(context);
          const marked = answer.final?.segment;
          const adopt = !base.touched && marked?.tail_silence_from_us != null && marked.tail_silence_from_us === answer.suggested_tail_silence_from_us;
          return adopt ? { ...base, suggested: answer.suggested_tail_silence_from_us, silence: true, note: marked.note ?? "" } : { ...base, suggested: answer.suggested_tail_silence_from_us };
        });
      })
      .catch((failure) => {
        if (alive) setResult({ key: requestKey, value: { check: null, error: errorMessage(failure) } });
      });
    return () => {
      alive = false;
    };
    // requestKey resume projeto, blocos, modo, silêncio, linha do tempo, saídas e o “conferir de novo”.
  }, [requestKey]);

  if (current?.error) {
    return (
      <div className="small" data-testid="segment-final">
        <p className="result-card__warn" data-testid="segment-final-error">
          Não foi possível conferir o trecho: {current.error}
        </p>
        <Button size="sm" onClick={() => setNonce((n) => n + 1)}>
          Conferir de novo
        </Button>
      </div>
    );
  }

  const mark = check?.final ?? null;
  const markIsNow = Boolean(check && mark && mark.current && mark.snapshot_sha256 === check.snapshot_sha256);
  const exportReady = Boolean(check?.ok) && markIsNow;
  const mp4 = check?.mp4 ?? null;
  const needsNote = tail != null && !choice.note.trim();
  const shownError = actionError?.key === context ? actionError.value : null;
  const shownRefused = refused?.key === context ? refused.value : null;
  const jobId = job?.key === context ? job.value : null;

  async function markFinal() {
    if (!check || live.current.blocked || sending.current) return;
    const wanted = requestKey;
    const sent = check;
    const sentNote = choice.note.trim();
    const sentTail = tail;
    const sentContext = context;
    const ok = await confirm({
      title: `Marcar o trecho (${range(sent.block_positions)}) como final?`,
      body:
        sentTail != null
          ? `Os blocos do trecho têm cena aprovada e as falas ouvidas nele estão revisadas. O áudio original fica em silêncio a partir de ${secs(sentTail)}; ${sent.silenced_speech.length} fala(s) ficam para o trecho imediatamente seguinte, que as recupera em pré-rolo no modo original enquanto esta marcação estiver atual. Fica registrado com o motivo.`
          : `Os blocos do trecho têm cena aprovada e as falas ouvidas nele estão revisadas.${sent.pre_roll_us > 0 ? ` Inclui ${secs(sent.pre_roll_us)} de pré-rolo do original com o primeiro quadro do primeiro bloco congelado, recuperando ${sent.recovered_speech.length} fala(s) do trecho anterior.` : ""} Fica registrado no histórico. O final do projeto inteiro não muda.`,
      confirmLabel: "Marcar trecho como final",
      tone: "approve",
    });
    if (!ok) return;
    // A escolha (blocos, modo, silêncio, motivo) pode ter mudado com o diálogo aberto: só grava a que foi confirmada.
    if (live.current.requestKey !== wanted || !live.current.ready || live.current.note !== sentNote) {
      setActionError({ key: live.current.context, value: "O trecho mudou durante a confirmação: nada foi gravado. Confira e marque de novo." });
      return;
    }
    // Uma trava chegou com o diálogo aberto (ou outro envio começou): nada é gravado.
    if (live.current.blocked || sending.current) {
      setActionError({ key: live.current.context, value: "Havia outra ação em andamento na Montagem quando você confirmou: nada foi gravado. Marque de novo quando ela terminar." });
      return;
    }
    sending.current = true;
    setBusy(true);
    setActionError(null);
    try {
      await api.finalizeSegment(projectId, {
        block_ids: sent.block_ids,
        audio_mode: sent.audio_mode,
        ...(sentTail != null ? { tail_silence_from_us: sentTail, note: sentNote } : {}),
        expected_timeline_sha256: sent.timeline_sha256,
        acknowledged_silenced_speech: sent.silenced_speech.map((s) => s.id),
      });
      notify("Trecho marcado como final. Nada foi gerado.", "success");
    } catch (failure) {
      setActionError({
        key: sentContext,
        value: failure instanceof ApiError && failure.isConflict ? "A linha do tempo mudou em outra janela. Nada foi gravado; confira de novo." : errorMessage(failure),
      });
    } finally {
      sending.current = false;
      setBusy(false);
      onChanged();
    }
  }

  async function startExport() {
    if (!exportReady || !mark?.snapshot_sha256 || live.current.blocked || sending.current) return;
    const sentContext = context;
    sending.current = true;
    setBusy(true);
    setRefused(null);
    try {
      const started = await api.startSegmentFinalExport(projectId, mark.id, mark.snapshot_sha256, cleanVeoAudio);
      setJob({ key: sentContext, value: started.job_id });
    } catch (failure) {
      if (failure instanceof ApiError && REFUSED_CODES[failure.code]) setRefused({ key: sentContext, value: failure.message });
      else setActionError({ key: sentContext, value: errorMessage(failure) });
    } finally {
      sending.current = false;
      setBusy(false);
    }
  }

  return (
    <div className="small" data-testid="segment-final">
      <p className="muted">
        {check
          ? `${range(check.block_positions)} · ${secs(check.start_us)}–${secs(check.end_us)} (${secs(check.duration_us)}) · falas do trecho aprovadas ${check.speech.approved} de ${check.speech.total}`
          : "Conferindo o trecho…"}
      </p>
      {check && check.pre_roll_us > 0 && (
        <div data-testid="segment-final-preroll">
          <p>Pré-rolo: {secs(check.pre_roll_us)} do áudio original a partir de {secs(check.audio_start_us)}, com o primeiro quadro do primeiro bloco congelado. A sincronização dos blocos não muda.</p>
          <ul>{check.recovered_speech.map((s) => (
            <li key={s.id}>Recuperada do trecho anterior: “{s.text}” ({secs(s.start_us)}–{secs(s.end_us)})</li>
          ))}</ul>
        </div>
      )}
      {audioMode === "original" && choice.suggested != null && (
        <div data-testid="segment-final-silence">
          <label className="field field--inline">
            <input type="checkbox" checked={choice.silence} onChange={(e) => updateChoice({ touched: true, silence: e.target.checked })} />
            <span>
              Silenciar o áudio original a partir de {secs(choice.suggested)} (a fala fica para o trecho imediatamente seguinte, recuperada em pré-rolo no modo original com esta marcação atual)
            </span>
          </label>
          {tail != null && (
            <>
              {check && check.silenced_speech.length > 0 && (
                <ul data-testid="segment-final-silenced">
                  {check.silenced_speech.map((s) => (
                    <li key={s.id}>
                      Fica fora deste trecho: “{s.text}” ({secs(s.start_us)}–{secs(s.end_us)})
                    </li>
                  ))}
                </ul>
              )}
              <label className="field">
                <span className="field__label">Motivo (fica registrado com quem marcou)</span>
                <textarea value={choice.note} maxLength={500} rows={2} onChange={(e) => updateChoice({ note: e.target.value })} />
              </label>
            </>
          )}
        </div>
      )}
      {check && check.blockers.length > 0 && (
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
      <label className="small">
        <input type="checkbox" checked={cleanVeoAudio} disabled={disabled || busy || jobId !== null} onChange={(event) => setCleanVeoAudio(event.target.checked)} /> Limpar chiado nas falas VEO do trecho
      </label>
      <p className="small muted">Recibo VEO com áudio do modelo e tempos de fala necessários. Sem limpeza em trilhas separadas; sons embutidos na fala podem mudar.</p>
      <div className="button-row">
        <Button icon={Flag} disabled={disabled || busy || !check || !check.ok || markIsNow || needsNote} onClick={() => void markFinal()}>
          Marcar trecho como final
        </Button>
        {exportReady && (
          <Button variant="primary" icon={Video} disabled={disabled || busy || jobId !== null} onClick={() => void startExport()}>
            Exportar MP4 final do trecho (720p)
          </Button>
        )}
      </div>
      {shownError && (
        <Callout tone="error" role="alert" testId="segment-final-action-error">
          <p>{shownError}</p>
        </Callout>
      )}
      {shownRefused && (
        <Callout tone="warning" title="Pedido recusado" testId="segment-final-refused">
          <p>{shownRefused}</p>
          <p className="small">Nenhum arquivo foi gerado.</p>
        </Callout>
      )}
      {jobId && (
        <JobProgress
          jobId={jobId}
          title="MP4 final do trecho (720p)"
          onSettled={(settled) => {
            setJob((prev) => (prev?.value === settled.id ? null : prev));
            if (settled.status === "succeeded") notify("MP4 final do trecho pronto e conferido. Nada foi gerado por modelo.", "success");
            else if (settled.status === "failed" && settled.error_code && REFUSED_CODES[settled.error_code]) setRefused({ key: context, value: settled.error_detail ?? "O trecho mudou durante o pedido." });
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
          {mp4.audio_cleanup && <p className="muted">Limpeza VEO: {!mp4.audio_cleanup.requested ? "desligada neste arquivo" : Object.keys(mp4.audio_cleanup.speech_intervals_us).length ? `${Object.keys(mp4.audio_cleanup.speech_intervals_us).length} clipe(s) com falas filtradas` : "nenhuma fala elegível; áudio sem limpeza"}.</p>}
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
