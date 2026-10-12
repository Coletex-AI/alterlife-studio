// Etapa 6 na página Produção: a linha do tempo canônica (áudio original inteiro + o clip aprovado de cada bloco),
// a prévia MP4, o pacote para montar no CapCut à mão e a marcação de final. Nada aqui gera mídia nova: só junta o
// que a pessoa aprovou. Fala nunca é esticada; áudio dos clips é mudo por padrão.
// Fase 2: na obra autoral (sem vídeo original) o som é o dos próprios clipes; cada bloco mostra a medição do som (por
// energia, não reconhece fala) e as decisões (congelar ou preto; “o som depois de X não é fala”; “conferido: a fala
// cabe”), com nota e autoria. Marcar final confirma as emendas novas; o MP4 final (720p) sai de uma marcação nova e
// atual, com progresso, conferência e histórico com a validade de cada saída.
import { Clapperboard, Download, Film, FileSearch, Flag, PackageOpen, Video } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api, ApiError, errorMessage, urls } from "../../api/client";
import type { AssemblyOutput, AudioPolicy, BlockDecisionBody, PackageCheck, PreviewAudioMode, TimelineClip, TimelineView } from "../../api/types";
import { useConfirm, useToast } from "../../components/feedback";
import { JobProgress } from "../../components/JobProgress";
import { Button, Callout, Section, cx } from "../../components/ui";
import { edgeSpeechNotes } from "../../lib/boundaries";
import { formatDateTime, formatSeconds } from "../../lib/time";
import type { Resource } from "../../lib/useResource";
import { ClipEditPanel } from "./ClipEditPanel";
import { ContinuationJunctions } from "./ContinuationJunctions";
import { SegmentFinalPanel } from "./SegmentFinalPanel";
import { VideoReviewPanel } from "./VideoReviewPanel";

function secs(us: number): string {
  return `${formatSeconds(us, 1)} s`;
}

const SEVERITY_LABEL = { conflict: "Conflito", warning: "Lacuna", info: "Aviso" } as const;

function latest(outputs: AssemblyOutput[], kind: AssemblyOutput["kind"]): AssemblyOutput | undefined {
  return outputs.find((o) => o.kind === kind);
}

function pad(position: number): string {
  return String(position).padStart(2, "0");
}

/** “1,5” ou “1.5” (segundos) → µs, no passo de 10 ms; null se não for um número ≥ 0. */
function parseSeconds(text: string): number | null {
  const value = Number(text.trim().replace(",", "."));
  if (!text.trim() || !Number.isFinite(value) || value < 0) return null;
  return Math.round(value * 100) * 10_000;
}

// Pedido de MP4 recusado sem arquivo (Contrato 5): a montagem mudou ou a marcação não serve.
const REFUSED_CODES = new Set(["stale_snapshot", "final_mark_legacy", "not_final", "audio_mode_mismatch", "input_changed"]);

export function AssemblySection({ projectId, timeline }: { projectId: string; timeline: Resource<TimelineView> }) {
  const notify = useToast();
  const confirm = useConfirm();
  const [jobId, setJobId] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [check, setCheck] = useState<PackageCheck | null>(null);
  const checkInput = useRef<HTMLInputElement>(null);
  const [audioMode, setAudioMode] = useState<PreviewAudioMode>("original");
  const [cleanVeoAudio, setCleanVeoAudio] = useState(true);
  const [fromBlock, setFromBlock] = useState<string>("");
  const [toBlock, setToBlock] = useState<string>("");
  const [finalJobId, setFinalJobId] = useState<string | null>(null);
  const [refused, setRefused] = useState<string | null>(null);
  const [junctionsOpen, setJunctionsOpen] = useState(false);
  // “Vi as emendas” vale só para a identidade vista (projeto, linha do tempo, snapshot, modo e emendas): C12-R1.
  const [junctionsAck, setJunctionsAck] = useState<string | null>(null);
  // O que está na tela AGORA, para conferir depois do diálogo (o closure do clique é do render de antes), e a trava
  // síncrona do envio (dois cliques antes do próximo render não enviam duas vezes). Mesmo padrão do painel do trecho.
  // `epoch` muda a cada render sem leitura atual confirmada (C12-R1-L1): uma confirmação capturada antes
  // disso não volta a valer quando a leitura se recupera — é preciso conferir de novo.
  const finalLive = useRef({ key: "", blocked: true, epoch: 0 });
  const sendingFinal = useRef(false);
  // O callback do diálogo vive no ConfirmProvider, fora desta seção: desmontada (troca de projeto pela key, saída da
  // seção), a confirmação antiga perde validade (`mounted`).
  const mounted = useRef(false);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false; // sem trocar a época: na remontagem do StrictMode o render atual continua valendo
    };
  }, []);
  // Montagem fina: a cena cujo painel de corte e volume está aberto (o painel fica logo depois da tabela).
  const [editing, setEditing] = useState<string | null>(null);
  const editBox = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (editing) editBox.current?.scrollIntoView?.({ block: "nearest" });
  }, [editing]);
  const data = timeline.data;
  // Leitura atual confirmada: sem dados, com erro, `confirmed=false` ou `stale=true` (campos opcionais: ausente = como
  // antes) o valor visível não confirma a revisão de agora e nenhuma marcação de final pode sair dele.
  const readCurrent = Boolean(data) && !timeline.error && timeline.confirmed !== false && timeline.stale !== true;
  if (!readCurrent) finalLive.current = { key: "", blocked: true, epoch: finalLive.current.epoch + 1 };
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
  const authored = data.origin_kind === "autoral";
  // C12: marcar e exportar seguem os bloqueios do modo de áudio da entrega (a ocorrência bruta continua em issues).
  const blockersFor = (mode: PreviewAudioMode) => data.final_blockers_by_mode?.[mode] ?? data.final_blockers;
  const markMode: PreviewAudioMode = authored ? "adaptation" : (data.default_audio_mode ?? "original");
  const markBlockers = blockersFor(markMode);
  const blockers = grouped ? [missingLine, ...markBlockers.filter((b) => !missingMessages.has(b))] : markBlockers;
  const pending = blocking.length + (grouped ? missing.length : 0);
  const junctions = data.new_junctions ?? [];
  const final = data.final;
  const exportMode: PreviewAudioMode = final?.audio_mode ?? data.default_audio_mode ?? "original";
  const snapshot = data.snapshots?.[exportMode];
  const mp4 = latest(data.outputs, "final_mp4");
  const exportBlockers = blockersFor(exportMode);
  const finalReady = Boolean(final && final.final_kind === "marcacao_nova" && final.current && exportBlockers.length === 0 && snapshot);
  const exportBlocked = !final
    ? "Marque a montagem como final antes de exportar o MP4."
    : final.final_kind !== "marcacao_nova"
      ? "A marcação de final é anterior à conferência completa: marque como final de novo para exportar o MP4 (as aprovações de agora são conferidas)."
      : !final.current
        ? "A montagem mudou depois da marcação de final (aprovação, vídeo, ordem, duração, áudio ou decisão): confira e marque como final de novo."
        : exportBlockers.length > 0
          ? "Ainda há bloqueios: resolva-os e marque como final de novo."
          : null;

  // C12-R1: identidade do que a pessoa confirma ao marcar o final inteiro.
  const finalSha = data.timeline_sha256;
  const finalKey = [projectId, data.timeline_sha256, data.snapshots?.[markMode] ?? "", markMode, junctions.map((j) => j.key).join(",")].join("|");
  const finalBlocked =
    !readCurrent || busy !== null || markBlockers.length > 0 || Boolean(data.final?.current && data.final.final_kind !== "marcacao_antiga");
  if (readCurrent) finalLive.current = { key: finalKey, blocked: finalBlocked, epoch: finalLive.current.epoch };
  // O que a pessoa confirma: a identidade E a época da leitura (uma invalidação no meio derruba a confirmação).
  const finalSeen = `${finalLive.current.epoch}#${finalKey}`;
  const junctionsSeen = readCurrent && junctionsAck === finalSeen;

  /** Envia a marcação só se a tela de AGORA é a que foi confirmada, sem bloqueio nem outra ação (C12-R1). */
  async function sendFinal(confirmedSeen: string, after?: () => void) {
    if (sendingFinal.current) return; // segundo clique do mesmo pedido: já está indo
    const live = finalLive.current;
    if (!mounted.current || live.key === "" || `${live.epoch}#${live.key}` !== confirmedSeen) {
      setError("A montagem mudou durante a confirmação (projeto, linha do tempo, modo ou emendas): nada foi marcado. Confira e marque de novo.");
      return;
    }
    if (live.blocked) {
      setError("Chegou um bloqueio ou havia outra ação em andamento quando você confirmou: nada foi marcado. Confira e marque de novo.");
      return;
    }
    sendingFinal.current = true;
    const [project, sha, options] = [projectId, finalSha, finalizeOptions()];
    try {
      await act("final", async () => {
        await api.finalizeAssembly(project, sha, options);
        after?.();
      });
    } finally {
      sendingFinal.current = false;
    }
  }

  function finalizeOptions() {
    return authored ? { acknowledged_junctions: junctions.map((j) => j.key), audio_mode: "adaptation" as const } : {};
  }

  // Montagem fina: a prévia da cena com as vizinhas é a referência do corte (mesma montagem do MP4).
  function previewAround(clip: TimelineClip) {
    const index = ordered.findIndex((c) => c.block_id === clip.block_id);
    const ids = ordered.slice(Math.max(0, index - 1), index + 2).map((c) => c.block_id);
    void act("preview", async () => {
      const started = await api.startPreview(projectId, { audio_mode: "adaptation", block_ids: ids });
      setJobId(started.job_id);
    });
  }

  function decide(clip: TimelineClip, body: Omit<BlockDecisionBody, "expected_timeline_sha256">) {
    void act(`decide:${clip.block_id}`, () => api.decideTimelineBlock(projectId, clip.block_id, { ...body, expected_timeline_sha256: data!.timeline_sha256 }));
  }

  async function startExport() {
    if (!snapshot) return;
    setBusy("mp4");
    setError(null);
    setRefused(null);
    try {
      const started = await api.startFinalExport(projectId, snapshot, exportMode, cleanVeoAudio);
      setFinalJobId(started.job_id);
    } catch (failure) {
      if (failure instanceof ApiError && REFUSED_CODES.has(failure.code)) setRefused(failure.message);
      else setError(errorMessage(failure));
    } finally {
      setBusy(null);
    }
  }

  return (
    <Section
      icon={Clapperboard}
      title="3. Montagem"
      hint={
        authored
          ? "Obra autoral, sem vídeo original: o som vem dos próprios clipes. Cada bloco usa o resultado aprovado; você decide como preencher o que falta e confere a fala onde a medição por energia não basta."
          : "O áudio original inteiro guia tudo: a fala nunca é cortada, acelerada ou esticada. Cada bloco usa o resultado aprovado; o áudio dos clips fica mudo, a não ser que você libere."
      }
    >
      <div className="assembly-summary" data-testid="assembly-summary">
        <span className={cx("badge", data.complete ? "badge--approved" : "badge--needs_review")}>{data.complete ? "linha do tempo completa" : data.label}</span>
        {authored ? (
          <span className="small">
            {secs(data.duration_us)} · {data.audio_source.label} · {data.clips.filter((c) => c.status === "ready" || c.status === "short").length} de {data.clips.length} blocos com cena
            · falas aprovadas {data.speech.approved} de {data.speech.total}
          </span>
        ) : (
          <span className="small">
            {secs(data.duration_us)} de áudio original ({data.audio_source.file_name}) · {data.clips.filter((c) => c.status === "ready").length} de {data.clips.length} blocos com cena
            · falas aprovadas {data.speech.approved} de {data.speech.total}
          </span>
        )}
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
        <Callout
          tone="warning"
          title={
            markBlockers.length > 0
              ? `${pending} pendência(s): a saída será uma prévia incompleta`
              : `${pending} ocorrência(s) na linha do tempo; nenhuma impede o final no modo de áudio da entrega`
          }
          testId="assembly-issues"
        >
          {markBlockers.length === 0 && (
            <p className="small" data-testid="assembly-issues-mode">
              As ocorrências abaixo continuam registradas na linha do tempo (valem para outro modo de áudio ou outra escolha de áudio do bloco). No modo de áudio desta entrega elas não bloqueiam a marcação de final; isso não aprova áudio nem sincronia.
            </p>
          )}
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
              {authored && <th scope="col">Decisões</th>}
            </tr>
          </thead>
          <tbody>
            {data.clips.map((clip) => (
              <ClipRow
                key={clip.block_id}
                clip={clip}
                authored={authored}
                busy={busy !== null}
                onAudio={(policy) => void act(`audio:${clip.block_id}`, () => api.setTimelineAudio(projectId, clip.block_id, policy))}
                onDecide={(body) => decide(clip, body)}
                editOpen={editing === clip.block_id}
                onToggleEdit={() => setEditing(editing === clip.block_id ? null : clip.block_id)}
              />
            ))}
          </tbody>
        </table>
      </div>

      {data.clips.some((c) => c.continues_from) && (
        <ContinuationJunctions projectId={projectId} timeline={data} disabled={busy !== null || !readCurrent} onChanged={() => void timeline.reload()} />
      )}

      {(() => {
        const target = authored && editing ? data.clips.find((c) => c.block_id === editing) : undefined;
        if (!target) return null;
        return (
          <div className="clip-edit-box" ref={editBox} data-testid="clip-edit-box">
            <h4 className="subhead">
              Corte e volume · cena {pad(target.block_position)} · {target.block_title}
            </h4>
            <ClipEditPanel
              key={`${target.block_id}:${target.edit?.id ?? "default"}`} // Cena ou revisão nova: reabre os valores salvos.
              projectId={projectId}
              clip={target}
              timelineSha256={data.timeline_sha256}
              onSaved={() => void timeline.reload()}
              onPreview={target.media_kind === "video" && (target.status === "ready" || target.status === "short") ? () => previewAround(target) : undefined}
            />
            <Button size="sm" variant="ghost" onClick={() => setEditing(null)}>
              Fechar corte e volume
            </Button>
          </div>
        );
      })()}

      {error && (
        <Callout tone="error" role="alert">
          <p>{error}</p>
        </Callout>
      )}

      <h4 className="subhead">Prévia MP4</h4>
      <p className="small muted">Junta o que já está aprovado para conferir sequência e sincronia. Cena faltando aparece cinza; trecho sem imagem, preto.</p>
      <div className="button-row" data-testid="preview-options">
        {authored ? (
          <span className="small">Áudio dos próprios clipes (obra autoral, sem áudio original)</span>
        ) : (
          <label className="field field--inline">
            <span className="field__label">Áudio</span>
            <select value={audioMode} onChange={(e) => setAudioMode(e.target.value as PreviewAudioMode)}>
              <option value="original">Original inteiro (padrão)</option>
              <option value="adaptation">Só o da adaptação (sem o original)</option>
            </select>
          </label>
        )}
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
      {!authored && audioMode === "adaptation" && (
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
              const started = await api.startPreview(projectId, { audio_mode: authored ? "adaptation" : audioMode, ...(segmentIds ? { block_ids: segmentIds } : {}) });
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
                {authored ? "Em silêncio (mudo ou sem áudio no clipe)" : "Sem áudio da adaptação (silêncio)"}: bloco(s) {preview.silent_blocks.map((p) => String(p).padStart(2, "0")).join(", ")}.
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
            <VideoReviewPanel targetId={preview.id} source="assembly" />
          </div>
        </div>
      )}

      {!authored && segmentIds && !badSegment && (
        <>
          <h4 className="subhead">Final do trecho (720p)</h4>
          <p className="small muted">
            Marcação final e MP4 só deste trecho: valem os blocos dele sem conflito e as falas ouvidas nele aprovadas. O final do projeto inteiro não muda.
          </p>
          <SegmentFinalPanel
            projectId={projectId}
            blockIds={segmentIds}
            audioMode={audioMode}
            timelineSha256={data.timeline_sha256}
            outputsKey={data.outputs.map((o) => `${o.id}:${o.current}`).join(",")}
            disabled={busy !== null}
            onChanged={() => void timeline.reload()}
          />
        </>
      )}

      <h4 className="subhead">Pacote para o CapCut</h4>
      <p className="small muted">
        {authored
          ? "Mídia na ordem (o som está nos próprios clipes; não há áudio original), falas do roteiro em SRT, tempos e manifesto para montar à mão num projeto novo. Não é um projeto (draft) do CapCut: o estúdio não abre nem altera o CapCut."
          : "Mídia na ordem, áudio original, falas em SRT, tempos e manifesto para montar à mão num projeto novo. Não é um projeto (draft) do CapCut: o estúdio não abre nem altera o CapCut."}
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
          {data.final.final_kind === "marcacao_antiga" && " · marcação anterior à conferência completa"}
          {data.final.current && latest(data.outputs, "final")?.id !== data.final.id && (
            <span data-testid="final-revived">
              {" "}
              · a marcação de {formatDateTime(data.final.created_at)} voltou a valer: a montagem de agora é a mesma
            </span>
          )}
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
          disabled={finalBlocked}
          onClick={() =>
            void (async () => {
              if (!mounted.current || finalLive.current.blocked || sendingFinal.current) return;
              if (junctions.length > 0) {
                setJunctionsAck(null);
                setJunctionsOpen(true);
                return;
              }
              const wanted = finalSeen;
              const ok = await confirm({
                title: "Marcar esta montagem como final?",
                body: "Todos os blocos têm cena aprovada e todas as falas estão revisadas. Fica registrado no histórico.",
                confirmLabel: "Marcar como final",
                tone: "approve",
              });
              if (ok) await sendFinal(wanted);
            })()
          }
        >
          Marcar como final
        </Button>
      </div>
      {junctionsOpen && junctions.length > 0 && (
        <Callout tone="warning" title="Emendas novas: confira antes de marcar como final" testId="final-junctions">
          <p className="small">Estes clipes ficam vizinhos agora e nunca foram aprovados vizinhos. Confira o corte entre eles na prévia.</p>
          <ul>
            {junctions.map((j) => (
              <li key={j.key}>{j.message}</li>
            ))}
          </ul>
          <label className="field field--inline">
            <input type="checkbox" checked={junctionsSeen} onChange={(e) => setJunctionsAck(e.target.checked && readCurrent ? finalSeen : null)} />
            <span>Vi as emendas novas e confirmo</span>
          </label>
          <div className="button-row">
            <Button
              variant="primary"
              icon={Flag}
              disabled={!junctionsSeen || busy !== null}
              onClick={() => {
                // A confirmação das emendas tem de ser da tela de agora; senão nada é enviado.
                if (!junctionsSeen || junctionsAck === null) return;
                void sendFinal(junctionsAck, () => setJunctionsOpen(false));
              }}
            >
              Confirmar e marcar como final
            </Button>
            <Button variant="ghost" onClick={() => setJunctionsOpen(false)}>
              Agora não
            </Button>
          </div>
        </Callout>
      )}

      <h4 className="subhead">MP4 final (720p)</h4>
      <p className="small muted">
        Sai da marcação de final atual, com os insumos congelados no pedido, e é conferido (tamanho, 30 fps, H.264 e AAC, duração) antes de entrar no histórico. Nada é gerado por modelo.
      </p>
      <label className="small">
        <input type="checkbox" checked={cleanVeoAudio} disabled={busy !== null || finalJobId !== null} onChange={(event) => setCleanVeoAudio(event.target.checked)} /> Limpar chiado nas falas VEO
      </label>
      <p className="small muted">Somente VEO com origem do áudio confirmada no recibo, nos tempos das falas do roteiro. Música e efeitos em trilhas separadas não recebem limpeza. Sons embutidos na mesma fala podem mudar; confira a escuta. Sem recibo ou tempos de fala, o clipe não recebe limpeza.</p>
      {finalReady ? (
        <div className="button-row">
          <Button variant="primary" icon={Video} disabled={busy !== null || finalJobId !== null} onClick={() => void startExport()}>
            Exportar MP4 final (720p)
          </Button>
        </div>
      ) : (
        exportBlocked && (
          <p className="small" data-testid="final-mp4-blocked">
            {exportBlocked}
          </p>
        )
      )}
      {refused && (
        <Callout tone="warning" title="Pedido recusado" testId="final-mp4-refused">
          <p>{refused}</p>
          <p className="small">Nenhum arquivo foi gerado.</p>
          <Button
            size="sm"
            onClick={() => {
              setRefused(null);
              void timeline.reload();
            }}
          >
            Recarregar e pedir de novo
          </Button>
        </Callout>
      )}
      {finalJobId && (
        <JobProgress
          jobId={finalJobId}
          title="MP4 final (720p)"
          onSettled={(job) => {
            if (job.status === "succeeded") {
              setFinalJobId(null);
              notify("MP4 final pronto e conferido. Nada foi gerado por modelo.", "success");
            } else if (job.status === "failed" && job.error_code && REFUSED_CODES.has(job.error_code)) {
              setFinalJobId(null);
              setRefused(job.error_detail ?? "A montagem mudou durante o pedido.");
            }
            void timeline.reload();
          }}
        />
      )}
      {mp4 && (
        <div className="small" data-testid="final-mp4">
          <p>
            <span className={cx("badge", mp4.current ? "badge--approved" : "badge--stale")}>{mp4.label}</span> {mp4.current ? "atual" : ""} · {formatDateTime(mp4.created_at)} · {mp4.actor}
          </p>
          {mp4.checks?.ok && (
            <p className="muted">
              conferido: {mp4.checks.width}×{mp4.checks.height}, {(mp4.checks.fps ?? "").replace("/1", "")} fps{mp4.checks.faststart ? ", pronto para tocar enquanto baixa" : ""}
            </p>
          )}
          {mp4.audio_cleanup && <p className="muted">Limpeza VEO: {!mp4.audio_cleanup.requested ? "desligada neste arquivo" : Object.keys(mp4.audio_cleanup.speech_intervals_us).length ? `${Object.keys(mp4.audio_cleanup.speech_intervals_us).length} clipe(s) com falas filtradas` : "nenhuma fala elegível; áudio sem limpeza"}.</p>}
          {(mp4.provisional_blocks ?? []).length > 0 && (
            <p className="result-card__warn">uso provisório: bloco(s) {(mp4.provisional_blocks ?? []).map(pad).join(", ")} (revisão audiovisual não concluída)</p>
          )}
          {mp4.file_state && mp4.file_state !== "ok" ? (
            <p className="result-card__warn" data-testid="final-mp4-file">
              {mp4.file_state === "ausente" ? "Arquivo ausente" : mp4.file_state === "alterado" ? "Arquivo alterado (os bytes não são os registrados)" : "Arquivo ilegível"}: não é oferecido.
            </p>
          ) : (
            <a className="link-button" href={urls.assemblyOutput(mp4.id, true)} download>
              <Download aria-hidden="true" size={14} /> Baixar MP4 final
            </a>
          )}
          <VideoReviewPanel targetId={mp4.id} source="assembly" />
        </div>
      )}

      {data.outputs.length > 0 && (
        <>
          <h4 className="subhead">Histórico de saídas</h4>
          <ul className="small assembly-history" data-testid="assembly-history">
            {data.outputs.map((o) => (
              <li key={o.id}>
                <span className={cx("badge", o.current ? "badge--approved" : "badge--stale")}>{o.label}</span> {o.current ? "atual" : o.snapshot_sha256 || o.final_kind ? "" : "feita antes da última mudança"} · {formatDateTime(o.created_at)} · {o.actor}
                {o.actor_kind === "agent" && !o.actor.includes("agente") ? " (agente)" : ""}
              </li>
            ))}
          </ul>
        </>
      )}
    </Section>
  );
}


type DecideFn = (body: Omit<BlockDecisionBody, "expected_timeline_sha256">) => void;

function ClipRow({
  clip,
  authored,
  busy,
  onAudio,
  onDecide,
  editOpen,
  onToggleEdit,
}: {
  clip: TimelineClip;
  authored: boolean;
  busy: boolean;
  onAudio: (policy: AudioPolicy | "default") => void;
  onDecide: DecideFn;
  editOpen: boolean;
  onToggleEdit: () => void;
}) {
  if (authored)
    return <AuthoredClipRow clip={clip} busy={busy} onAudio={onAudio} onDecide={onDecide} editOpen={editOpen} onToggleEdit={onToggleEdit} />;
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

// Medição em que a energia não separa fala de fundo (som contínuo, não medido ou resultado anterior à medição).
const UNSURE_SOUND = new Set(["continuo", "nao_medido"]);

function AuthoredClipRow({
  clip,
  busy,
  onAudio,
  onDecide,
  editOpen,
  onToggleEdit,
}: {
  clip: TimelineClip;
  busy: boolean;
  onAudio: (policy: AudioPolicy | "default") => void;
  onDecide: DecideFn;
  editOpen: boolean;
  onToggleEdit: () => void;
}) {
  const tone = clip.status === "ready" ? "badge--approved" : clip.status === "missing" || clip.status === "unusable" ? "badge--rejected" : "badge--stale";
  const used = clip.status === "ready" || clip.status === "short";
  const video = clip.media_kind === "video" && used;
  const vigente = clip.edits?.[0] && clip.edits[0].superseded_at === null ? clip.edits[0] : null;
  // O painel abre para vídeo utilizável e, sem ele, quando ainda há um ajuste a desfazer (MF-P2).
  const editable = (video && Boolean(clip.edit_limits?.max_out_us)) || vigente?.action === "set";
  return (
    <tr data-testid="assembly-row">
      <th scope="row">
        {pad(clip.block_position)} · {clip.block_title}
      </th>
      <td className="mono small">
        {secs(clip.timeline_start_us)}–{secs(clip.timeline_end_us)}
      </td>
      <td>
        <span className={cx("badge", tone)}>{clip.status_label}</span>{" "}
        {clip.result_name && <span className="small mono">{clip.result_name}</span>}
        {video && (
          <span className="small muted">
            {" "}
            · usa {clip.source_in_us > 0 ? `${secs(clip.source_in_us)}–` : ""}
            {secs(clip.source_out_us)}
            {clip.fill_us > 0 && `, faltam ${secs(clip.fill_us)}`}
            {clip.trimmed_us > 0 && `, sobram ${secs(clip.trimmed_us)}`}
          </span>
        )}
        {clip.review_mode === "provisorio" && <span className="small result-card__warn"> · uso provisório</span>}
        {clip.planned_duration_us != null && (
          <p className="small" data-testid="clip-durations">
            planejada {secs(clip.planned_duration_us)} · clipe {clip.clip_duration_us != null ? secs(clip.clip_duration_us) : "—"} · montada {secs(clip.montage_duration_us ?? clip.planned_duration_us)}
            {clip.edit && (clip.edit.gain_db ?? 0) !== 0 && ` · volume ${clip.gain_applied ? "" : "(sem efeito) "}${(clip.edit.gain_db ?? 0) > 0 ? "+" : ""}${String(clip.edit.gain_db).replace(".", ",")} dB`}
            {clip.edit?.audio_shift_us !== undefined && clip.edit.audio_shift_us !== 0 && ` · sincronia ${clip.edit.audio_shift_us / 1000} ms`}
          </p>
        )}
        {video && (
          <p className="small" data-testid="sound-label">
            {clip.sound_label ?? "não medido (resultado anterior)"}
          </p>
        )}
      </td>
      <td>
        {clip.has_generated_audio ? (
          <label className="field field--inline">
            <span className="sr-only">Áudio do clip do bloco {clip.block_position}</span>
            <select className="assembly-authored-audio" value={clip.audio_policy === "mute" ? "mute" : "preserve"} disabled={busy} onChange={(e) => onAudio(e.target.value as AudioPolicy)}>
              <option value="preserve">Usar o áudio do clipe</option>
              <option value="mute">Mudo</option>
            </select>
          </label>
        ) : (
          <span className="small muted">{video ? "clipe sem áudio" : "—"}</span>
        )}
      </td>
      <td>
        {video ? <BlockDecisions clip={clip} busy={busy} onDecide={onDecide} /> : <span className="small muted">—</span>}
        {editable && (
          <Button size="sm" variant={editOpen ? "primary" : "secondary"} aria-expanded={editOpen} onClick={onToggleEdit}>
            {editOpen ? "Corte e volume abertos abaixo da tabela" : "Ajustar corte e volume"}
          </Button>
        )}
      </td>
    </tr>
  );
}

function BlockDecisions({ clip, busy, onDecide }: { clip: TimelineClip; busy: boolean; onDecide: DecideFn }) {
  const [seconds, setSeconds] = useState("");
  const [note, setNote] = useState("");
  const decisions = clip.decisions ?? [];
  const unsure = clip.sound_status == null || UNSURE_SOUND.has(clip.sound_status);
  const speech = clip.has_generated_audio && clip.sound_status !== "muda" && clip.sound_status !== "sem_trilha";
  // Aberto só quando a medição não basta ou há som além do trecho usado; nos outros blocos fica recolhido.
  const needed = unsure || (clip.sound_status === "som_ate" && clip.sound_end_us != null && clip.sound_end_us > clip.source_out_us + 40_000);
  const x = parseSeconds(seconds);
  const xOk = x !== null && (clip.clip_duration_us == null || x <= clip.clip_duration_us);
  const noteOk = note.trim().length > 0 && note.trim().length <= 500;
  return (
    <div className="block-decisions">
      {clip.fill_us > 0 && (
        <div className="button-row" role="group" aria-label={`Preencher o fim do bloco ${clip.block_position}`}>
          <Button size="sm" variant={clip.fill_mode === "freeze" ? "primary" : "secondary"} aria-pressed={clip.fill_mode === "freeze"} disabled={busy} onClick={() => onDecide({ kind: "fill_freeze" })}>
            Congelar o último quadro
          </Button>
          <Button size="sm" variant={clip.fill_mode === "black" ? "primary" : "secondary"} aria-pressed={clip.fill_mode === "black"} disabled={busy} onClick={() => onDecide({ kind: "fill_black" })}>
            Deixar preto
          </Button>
        </div>
      )}
      {speech && (
        <details open={needed}>
          <summary className="small">{needed ? "Decisão sobre a fala" : "Decisão sobre a fala (só se precisar)"}</summary>
          {unsure && (
            <p className="small result-card__warn" data-testid="sound-limit">
              a medição por energia não separa fala de fundo: confira se a fala cabe.
            </p>
          )}
          <label className="field">
            <span className="field__label">Nota da decisão do bloco {clip.block_position} (obrigatória)</span>
            <textarea rows={2} maxLength={500} value={note} onChange={(e) => setNote(e.target.value)} />
          </label>
          <div className="button-row">
            <label className="field field--inline">
              <span className="field__label">O som depois de (s)</span>
              <input type="text" inputMode="decimal" size={5} value={seconds} onChange={(e) => setSeconds(e.target.value)} />
            </label>
            <Button
              size="sm"
              disabled={busy || !xOk || !noteOk}
              onClick={() => {
                onDecide({ kind: "not_speech_after", value_us: x!, note: note.trim() });
                setNote("");
                setSeconds("");
              }}
            >
              Registrar: o som depois de X não é fala
            </Button>
            <Button
              size="sm"
              disabled={busy || !noteOk}
              onClick={() => {
                onDecide({ kind: "speech_checked", note: note.trim() });
                setNote("");
              }}
            >
              Conferido: a fala cabe
            </Button>
          </div>
          {seconds && !xOk && <p className="small result-card__warn">X tem de ser um número de segundos entre 0 e a duração do clipe.</p>}
        </details>
      )}
      {decisions.length > 0 && (
        <ul className="small" data-testid="block-decisions">
          {decisions.map((d) => (
            <li key={d.id}>
              <strong>{d.label}</strong>
              {d.value_us != null && ` (X = ${secs(d.value_us)})`}
              {d.note && ` — “${d.note}”`} · {d.actor}
              {d.actor_kind === "agent" && !d.actor.includes("agente") ? " (agente)" : ""} · {formatDateTime(d.created_at)} ·{" "}
              {d.valid ? (
                <span>vale</span>
              ) : d.superseded_at ? (
                <span className="muted">substituída</span>
              ) : (
                <span className="result-card__warn">deixou de valer: {d.invalid_reason ?? "os insumos mudaram"} — decida de novo</span>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
