// Etapa 6 na página Produção: a linha do tempo canônica (áudio original inteiro + o clip aprovado de cada bloco),
// a prévia MP4, o pacote para montar no CapCut à mão e a marcação de final. Nada aqui gera mídia nova: só junta o
// que a pessoa aprovou. Fala nunca é esticada; áudio dos clips é mudo por padrão.
import { Clapperboard, Download, Film, FileSearch, Flag, PackageOpen } from "lucide-react";
import { useRef, useState } from "react";
import { api, ApiError, errorMessage, urls } from "../../api/client";
import type { AssemblyOutput, AudioPolicy, PackageCheck, PreviewAudioMode, TimelineClip, TimelineView } from "../../api/types";
import { useConfirm, useToast } from "../../components/feedback";
import { JobProgress } from "../../components/JobProgress";
import { Button, Callout, Section, cx } from "../../components/ui";
import { edgeSpeechNotes } from "../../lib/boundaries";
import { formatDateTime, formatSeconds } from "../../lib/time";
import type { Resource } from "../../lib/useResource";

function secs(us: number): string {
  return `${formatSeconds(us, 1)} s`;
}

const SEVERITY_LABEL = { conflict: "Conflito", warning: "Lacuna", info: "Aviso" } as const;

function latest(outputs: AssemblyOutput[], kind: AssemblyOutput["kind"]): AssemblyOutput | undefined {
  return outputs.find((o) => o.kind === kind);
}

export function AssemblySection({ projectId, timeline }: { projectId: string; timeline: Resource<TimelineView> }) {
  const notify = useToast();
  const confirm = useConfirm();
  const [jobId, setJobId] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [check, setCheck] = useState<PackageCheck | null>(null);
  const checkInput = useRef<HTMLInputElement>(null);
  const [audioMode, setAudioMode] = useState<PreviewAudioMode>("original");
  const [fromBlock, setFromBlock] = useState<string>("");
  const [toBlock, setToBlock] = useState<string>("");
  const data = timeline.data;
  if (!data) {
    return (
      <Section icon={Clapperboard} title="3. Montagem">
        {timeline.error ? (
          <Callout tone="error" role="alert" title="Não foi possível montar a linha do tempo.">
            <p>{errorMessage(timeline.error)}</p>
          </Callout>
        ) : (
          <p className="small muted">Carregando…</p>
        )}
      </Section>
    );
  }

  async function act(name: string, action: () => Promise<unknown>) {
    setBusy(name);
    setError(null);
    try {
      await action();
    } catch (failure) {
      setError(failure instanceof ApiError && failure.isConflict ? "A linha do tempo mudou em outra janela. Nada foi gravado; confira de novo." : errorMessage(failure));
    } finally {
      setBusy(null);
      void timeline.reload();
    }
  }

  const preview = latest(data.outputs, "preview");
  const ordered = [...data.clips].sort((a, b) => a.timeline_start_us - b.timeline_start_us);
  const fromIndex = ordered.findIndex((c) => c.block_id === fromBlock);
  const toIndex = ordered.findIndex((c) => c.block_id === (toBlock || fromBlock));
  const segmentIds = fromIndex >= 0 && toIndex >= fromIndex ? ordered.slice(fromIndex, toIndex + 1).map((c) => c.block_id) : undefined;
  const badSegment = fromIndex >= 0 && toIndex < fromIndex;
  const segmentNotes =
    segmentIds && !badSegment
      ? edgeSpeechNotes(data.speech_items, ordered[fromIndex]!.timeline_start_us, ordered[toIndex]!.timeline_end_us, audioMode)
      : [];
  const capcut = latest(data.outputs, "capcut");
  const infos = data.issues.filter((i) => i.severity === "info");
  // Muitos blocos sem cena viram uma linha só (a lista por bloco está na tabela abaixo).
  const missing = data.issues.filter((i) => i.kind === "missing");
  const grouped = missing.length > 2;
  const missingLine = `${missing.length} blocos sem resultado aprovado (${missing.map((i) => String(i.block_position).padStart(2, "0")).join(", ")}): as cenas faltam.`;
  const blocking = data.issues.filter((i) => i.severity !== "info" && !(grouped && i.kind === "missing"));
  const missingMessages = new Set(missing.map((i) => i.message));
  const blockers = grouped ? [missingLine, ...data.final_blockers.filter((b) => !missingMessages.has(b))] : data.final_blockers;
  const pending = blocking.length + (grouped ? missing.length : 0);

  return (
    <Section
      icon={Clapperboard}
      title="3. Montagem"
      hint="O áudio original inteiro guia tudo: a fala nunca é cortada, acelerada ou esticada. Cada bloco usa o resultado aprovado; o áudio dos clips fica mudo, a não ser que você libere."
    >
      <div className="assembly-summary" data-testid="assembly-summary">
        <span className={cx("badge", data.complete ? "badge--approved" : "badge--needs_review")}>{data.complete ? "linha do tempo completa" : data.label}</span>
        <span className="small">
          {secs(data.duration_us)} de áudio original ({data.audio_source.file_name}) · {data.clips.filter((c) => c.status === "ready").length} de {data.clips.length} blocos com cena
          · falas aprovadas {data.speech.approved} de {data.speech.total}
        </span>
      </div>

      <ol className="timeline-strip" aria-label="Linha do tempo por bloco">
        {data.clips.map((clip) => (
          <li
            key={clip.block_id}
            className={cx("timeline-strip__block", `timeline-strip__block--${clip.status}`)}
            style={{ flexGrow: clip.timeline_end_us - clip.timeline_start_us }}
            title={`Bloco ${clip.block_position}: ${clip.status_label}`}
          >
            <span>{String(clip.block_position).padStart(2, "0")}</span>
            <span className="sr-only">{clip.status_label}</span>
          </li>
        ))}
      </ol>

      {pending > 0 && (
        <Callout tone="warning" title={`${pending} pendência(s): a saída será uma prévia incompleta`} testId="assembly-issues">
          <ul className="assembly-issues">
            {grouped && (
              <li>
                <strong>Conflito:</strong> {missingLine}
                {missing[0]!.options.length > 0 && <span className="small muted"> Saídas: {missing[0]!.options.join("; ")}.</span>}
              </li>
            )}
            {blocking.map((issue, n) => (
              <li key={`${issue.kind}:${issue.block_id ?? n}`}>
                <strong>{SEVERITY_LABEL[issue.severity]}:</strong> {issue.message}
                {issue.options.length > 0 && <span className="small muted"> Saídas: {issue.options.join("; ")}.</span>}
              </li>
            ))}
          </ul>
        </Callout>
      )}
      {infos.length > 0 && (
        <ul className="small muted assembly-infos">
          {infos.map((issue, n) => (
            <li key={`${issue.kind}:${issue.block_id ?? n}`}>{issue.message}</li>
          ))}
        </ul>
      )}

      <div className="table-wrap">
        <table className="data-table assembly-table">
          <caption className="sr-only">Blocos da montagem</caption>
          <thead>
            <tr>
              <th scope="col">Bloco</th>
              <th scope="col">Tempo</th>
              <th scope="col">Cena</th>
              <th scope="col">Áudio do clip</th>
            </tr>
          </thead>
          <tbody>
            {data.clips.map((clip) => (
              <ClipRow key={clip.block_id} clip={clip} busy={busy !== null} onAudio={(policy) => void act(`audio:${clip.block_id}`, () => api.setTimelineAudio(projectId, clip.block_id, policy))} />
            ))}
          </tbody>
        </table>
      </div>

      {error && (
        <Callout tone="error" role="alert">
          <p>{error}</p>
        </Callout>
      )}

      <h4 className="subhead">Prévia MP4</h4>
      <p className="small muted">Junta o que já está aprovado para conferir sequência e sincronia. Cena faltando aparece cinza; trecho sem imagem, preto.</p>
      <div className="button-row" data-testid="preview-options">
        <label className="field field--inline">
          <span className="field__label">Áudio</span>
          <select value={audioMode} onChange={(e) => setAudioMode(e.target.value as PreviewAudioMode)}>
            <option value="original">Original inteiro (padrão)</option>
            <option value="adaptation">Só o da adaptação (sem o original)</option>
          </select>
        </label>
        <label className="field field--inline">
          <span className="field__label">Trecho: do bloco</span>
          <select value={fromBlock} onChange={(e) => setFromBlock(e.target.value)}>
            <option value="">Vídeo inteiro</option>
            {ordered.map((c) => (
              <option key={c.block_id} value={c.block_id}>
                {String(c.block_position).padStart(2, "0")} · {c.block_title}
              </option>
            ))}
          </select>
        </label>
        {fromBlock && (
          <label className="field field--inline">
            <span className="field__label">até o bloco</span>
            <select value={toBlock || fromBlock} onChange={(e) => setToBlock(e.target.value)}>
              {ordered.map((c) => (
                <option key={c.block_id} value={c.block_id}>
                  {String(c.block_position).padStart(2, "0")} · {c.block_title}
                </option>
              ))}
            </select>
          </label>
        )}
      </div>
      {audioMode === "adaptation" && (
        <p className="small muted">Sem o áudio original: entra a fala gerada em cada vídeo aprovado; bloco sem vídeo com áudio fica em silêncio (e a prévia sai incompleta).</p>
      )}
      {badSegment && <p className="small result-card__warn">O bloco final do trecho vem antes do inicial.</p>}
      {segmentNotes.length > 0 && (
        <ul className="small" data-testid="preview-speech-notes">
          {segmentNotes.map((n) => (
            <li key={n}>{n}</li>
          ))}
        </ul>
      )}
      <div className="button-row">
        <Button
          variant="primary"
          icon={Film}
          disabled={busy !== null || jobId !== null || badSegment}
          onClick={() =>
            void act("preview", async () => {
              const started = await api.startPreview(projectId, { audio_mode: audioMode, ...(segmentIds ? { block_ids: segmentIds } : {}) });
              setJobId(started.job_id);
            })
          }
        >
          {segmentIds ? "Montar prévia do trecho" : data.complete ? "Montar prévia" : "Montar prévia incompleta"}
        </Button>
      </div>
      {jobId && (
        <JobProgress
          jobId={jobId}
          title="Prévia da montagem"
          compact
          onSettled={(job) => {
            setJobId(null);
            if (job.status === "succeeded") notify("Prévia pronta. Nada foi gerado: só o que já estava aprovado.", "success");
            void timeline.reload();
          }}
        />
      )}
      {preview && (
        <div className="assembly-output" data-testid="assembly-preview">
          <video src={urls.assemblyOutput(preview.id)} controls preload="metadata" aria-label={`Prévia: ${preview.label}`} />
          <div>
            <p>
              <span className={cx("badge", preview.complete ? "badge--approved" : "badge--needs_review")}>{preview.label}</span>{" "}
              {!preview.current && <span className="small result-card__warn">feita antes da última mudança</span>}
            </p>
            <p className="small muted">
              {formatDateTime(preview.created_at)}
              {preview.measured.audio_us != null && ` · áudio ${secs(preview.measured.audio_us)}`}
              {preview.measured.video_us != null && ` · vídeo ${secs(preview.measured.video_us)}`}
            </p>
            {preview.silent_blocks && preview.silent_blocks.length > 0 && (
              <p className="small result-card__warn">
                Sem áudio da adaptação (silêncio): bloco(s) {preview.silent_blocks.map((p) => String(p).padStart(2, "0")).join(", ")}.
              </p>
            )}
            {(preview.speech_notes ?? []).map((n) => (
              <p key={n} className="small" data-testid="preview-output-speech-note">
                {n}
              </p>
            ))}
            <a className="link-button" href={urls.assemblyOutput(preview.id, true)} download>
              <Download aria-hidden="true" size={14} /> Baixar prévia
            </a>
          </div>
        </div>
      )}

      <h4 className="subhead">Pacote para o CapCut</h4>
      <p className="small muted">
        Mídia na ordem, áudio original, falas em SRT, tempos e manifesto para montar à mão num projeto novo. Não é um projeto (draft) do CapCut: o estúdio não abre nem altera o CapCut.
      </p>
      <div className="button-row">
        <Button
          icon={PackageOpen}
          disabled={busy !== null}
          onClick={() =>
            void act("capcut", async () => {
              const output = await api.createCapcutPackage(projectId);
              notify(`Pacote montado (${output.label}).`, "success");
            })
          }
        >
          {busy === "capcut" ? "Montando…" : "Montar pacote CapCut"}
        </Button>
        <input
          ref={checkInput}
          type="file"
          accept=".zip,application/zip"
          className="sr-only"
          aria-label="Pacote CapCut para conferir"
          tabIndex={-1}
          data-testid="capcut-check-input"
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (!file) return;
            void act("check", async () => setCheck(await api.verifyCapcutPackage(projectId, file)));
            e.target.value = "";
          }}
        />
        <Button icon={FileSearch} disabled={busy !== null} onClick={() => checkInput.current?.click()}>
          Conferir pacote
        </Button>
      </div>
      {capcut && (
        <p className="small" data-testid="assembly-capcut">
          <span className={cx("badge", capcut.complete ? "badge--approved" : "badge--needs_review")}>{capcut.label}</span>{" "}
          <a className="link-button" href={urls.assemblyOutput(capcut.id)} download>
            <Download aria-hidden="true" size={14} /> Baixar {capcut.file_name}
          </a>{" "}
          <span className="muted">{formatDateTime(capcut.created_at)}{!capcut.current && " · feito antes da última mudança"}</span>
        </p>
      )}
      {check && (
        <Callout tone={check.same_timeline && check.files_ok ? "success" : "warning"} title={check.same_timeline && check.files_ok ? "O pacote bate com o projeto." : "O pacote não bate com o projeto agora."} testId="capcut-check">
          {check.differences.length > 0 && (
            <ul>
              {check.differences.map((d) => (
                <li key={d}>{d}</li>
              ))}
            </ul>
          )}
          <p className="small muted">{check.clips_checked} bloco(s) conferido(s).</p>
        </Callout>
      )}

      <h4 className="subhead">Montagem final</h4>
      {data.final ? (
        <p className="small" data-testid="assembly-final">
          <span className="badge badge--approved">montagem final</span> marcada por {data.final.actor} em {formatDateTime(data.final.created_at)}
          {!data.final.current && " (a linha do tempo ou as falas mudaram depois)"}
        </p>
      ) : null}
      {blockers.length > 0 ? (
        <div className="small">
          <p>Ainda não dá para marcar como final:</p>
          <ul className="assembly-blockers">
            {blockers.slice(0, 6).map((b) => (
              <li key={b}>{b}</li>
            ))}
            {blockers.length > 6 && <li>… e mais {blockers.length - 6}.</li>}
          </ul>
        </div>
      ) : null}
      <div className="button-row">
        <Button
          icon={Flag}
          disabled={busy !== null || data.final_blockers.length > 0 || Boolean(data.final?.current)}
          onClick={() =>
            void (async () => {
              const ok = await confirm({
                title: "Marcar esta montagem como final?",
                body: "Todos os blocos têm cena aprovada e todas as falas estão revisadas. Fica registrado no histórico.",
                confirmLabel: "Marcar como final",
                tone: "approve",
              });
              if (ok) await act("final", () => api.finalizeAssembly(projectId, data.timeline_sha256));
            })()
          }
        >
          Marcar como final
        </Button>
      </div>
    </Section>
  );
}

function ClipRow({ clip, busy, onAudio }: { clip: TimelineClip; busy: boolean; onAudio: (policy: AudioPolicy | "default") => void }) {
  const tone = clip.status === "ready" ? "badge--approved" : clip.status === "missing" || clip.status === "unusable" ? "badge--rejected" : "badge--stale";
  const used = clip.status === "ready" || clip.status === "short";
  return (
    <tr data-testid="assembly-row">
      <th scope="row">
        {String(clip.block_position).padStart(2, "0")} · {clip.block_title}
      </th>
      <td className="mono small">
        {secs(clip.timeline_start_us)}–{secs(clip.timeline_end_us)}
      </td>
      <td>
        <span className={cx("badge", tone)}>{clip.status_label}</span>{" "}
        {clip.result_name && <span className="small mono">{clip.result_name}</span>}
        {clip.media_kind === "video" && used && (
          <span className="small muted">
            {" "}
            · usa {secs(clip.source_out_us)}
            {clip.fill_us > 0 && `, faltam ${secs(clip.fill_us)}`}
            {clip.trimmed_us > 0 && `, sobram ${secs(clip.trimmed_us)}`}
          </span>
        )}
      </td>
      <td>
        {clip.has_generated_audio ? (
          <>
          <label className="field field--inline">
            <span className="sr-only">Áudio do clip do bloco {clip.block_position}</span>
            <select value={clip.audio_policy} disabled={busy} onChange={(e) => onAudio(e.target.value as AudioPolicy)}>
              <option value="preserve">Preservar o áudio aprovado (no lugar do original)</option>
              <option value="mute">Mudo (fica o áudio original)</option>
              <option value="generated">Somar ao original (risco de dupla voz)</option>
            </select>
          </label>
          <span className="small muted" data-testid="audio-policy-reason">
            {" "}
            {clip.audio_policy_is_default ? "padrão" : "escolha"}: {clip.audio_policy_reason ?? clip.audio_policy_label}
            {clip.audio_origin && ` · origem: ${clip.audio_origin} · tratamento: ${clip.audio_treatment ?? "desconhecido"}`}
          </span>
          {!clip.audio_policy_is_default && (
            <Button size="sm" variant="ghost" disabled={busy} onClick={() => onAudio("default")}>
              Voltar ao padrão
            </Button>
          )}
          </>
        ) : (
          <span className="small muted">{clip.media_kind === "video" ? "clip sem áudio" : "—"}</span>
        )}
      </td>
    </tr>
  );
}
