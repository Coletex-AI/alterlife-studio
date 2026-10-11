// Página Análise do projeto: tarefa em andamento, "Analisar de novo" e as execuções da análise automática.
// A análise sugere; o Estúdio continua o lugar de corrigir e aprovar.
import { History, Play, RefreshCw, ScanSearch } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { api, errorMessage } from "../../api/client";
import type { AnalysisRunSummary, JobView, Workspace } from "../../api/types";
import { AnalysisOptions, DEFAULT_CHOICE, adjustChoice, choiceToParams, type AnalysisChoice } from "../../components/AnalysisOptions";
import { JobProgress, isActive } from "../../components/JobProgress";
import { ProjectCrumbs, ProjectNav } from "../../components/ProjectNav";
import { useToast } from "../../components/feedback";
import { Button, Callout, EmptyState, cx } from "../../components/ui";
import { paths, replaceHash, useNavigation } from "../../navigation";
import { formatDateTime } from "../../lib/time";
import { useResource } from "../../lib/useResource";
import { isAuthoredProject } from "../../lib/nextStep";
import { ReportSection } from "./ReportSection";
import { RunDetail } from "./RunDetail";

interface Props {
  projectId: string;
  runId?: string;
}

export function AnalysisPage({ projectId, runId }: Props) {
  const workspace = useResource(() => api.getProject(projectId), `${projectId}:analise`);
  const runs = useResource(() => api.listAnalyses(projectId), `${projectId}:execucoes`);
  const jobs = useResource(() => api.listJobs({ projectId, limit: 10 }), `${projectId}:tarefas`);
  const [selected, setSelected] = useState<string | null>(runId ?? null);
  const notify = useToast();
  const list = runs.data ?? [];
  const current = list.find((r) => r.id === selected) ?? list[0] ?? null;

  useEffect(() => {
    if (current) replaceHash(paths.analysis(projectId, current.id));
  }, [current, projectId]);

  const latestJob = jobs.data?.[0] ?? null;
  const showJob = latestJob && latestJob.status !== "succeeded" && latestJob.status !== "cancelled" ? latestJob : null;

  const reloadAll = async () => {
    await Promise.all([runs.reload(), workspace.reload(), jobs.reload()]);
  };

  if (!workspace.data) {
    return (
      <div className="page" role="status" aria-busy={workspace.loading}>
        {workspace.error ? (
          <Callout tone="error" title="Não foi possível abrir o projeto." role="alert">
            <p>{errorMessage(workspace.error)}</p>
          </Callout>
        ) : (
          <p className="page-loading">Carregando…</p>
        )}
      </div>
    );
  }
  const ws = workspace.data;
  return (
    <div className="page analysis-page">
      <ProjectCrumbs projectId={projectId} authored={isAuthoredProject(ws.project)} name={ws.project.name} page="Análise" />
      <header className="page-header">
        <div>
          <h1>Análise do vídeo</h1>
          <p className="page-header__lead">
            O que a análise automática encontrou: limites sugeridos com a evidência de cada um, frames observados com as
            medidas e pontos que merecem atenção. Nada aqui é aprovado; corrija e aprove no Estúdio.
          </p>
        </div>
      </header>
      <ProjectNav projectId={projectId} area="analise" authored={isAuthoredProject(ws.project)} analysis={{ running: !!latestJob && isActive(latestJob), attention: list[0]?.counts.attention }} />

      {showJob && (
        <JobProgress
          key={showJob.id}
          jobId={showJob.id}
          initial={showJob}
          title="Análise em andamento"
          onSettled={(finished) => {
            if (finished.status === "succeeded") {
              notify("Análise concluída: o resultado está abaixo.", "success");
              setSelected(finished.outputs.analysis_id ?? null);
            }
            void reloadAll();
          }}
        />
      )}

      <Reanalyze workspace={ws} hasRuns={list.length > 0} lastRun={list[0] ?? null} busyJob={latestJob && isActive(latestJob) ? latestJob : null} onStarted={() => void jobs.reload()} />

      {runs.loading && !runs.data ? (
        <p role="status">Carregando as análises…</p>
      ) : list.length === 0 ? (
        !showJob && (
          <EmptyState icon={ScanSearch} title="Ainda não há análise deste vídeo.">
            <p>
              {ws.blocks.length > 0
                ? "Este projeto já tem blocos e falas (por exemplo, do pacote do piloto). Uma análise nova vira uma proposta para comparar, sem mudar nada no Estúdio."
                : "Use “Analisar de novo” acima para sugerir blocos, falas e frames."}
            </p>
          </EmptyState>
        )
      ) : (
        <>
          {list.length > 1 && (
            <nav className="run-list" aria-label="Análises deste projeto">
              <History aria-hidden="true" size={16} strokeWidth={2} />
              {list.map((run) => (
                <button
                  key={run.id}
                  type="button"
                  className={cx("run-list__item", run.id === current?.id && "is-current")}
                  aria-current={run.id === current?.id ? "true" : undefined}
                  onClick={() => setSelected(run.id)}
                >
                  {formatDateTime(run.created_at)} · {run.mode === "initial" ? "rascunho no projeto" : "proposta"}
                </button>
              ))}
            </nav>
          )}
          {current && <RunView key={current.id} summary={current} workspace={ws} onChanged={reloadAll} />}
          <ReportSection
            projectId={projectId}
            stamp={`${list.length}-${ws.project.storyboard_revision}-${ws.project.transcript_revision}-${ws.project.updated_at}`}
          />
        </>
      )}
    </div>
  );
}

function RunView({ summary, workspace, onChanged }: { summary: AnalysisRunSummary; workspace: Workspace; onChanged: () => Promise<void> }) {
  const run = useResource(() => api.getAnalysis(summary.id), summary.id);
  if (!run.data) {
    return run.error ? (
      <Callout tone="error" title="Não foi possível abrir a análise." role="alert">
        <p>{errorMessage(run.error)}</p>
      </Callout>
    ) : (
      <p role="status">Carregando a análise…</p>
    );
  }
  return (
    <RunDetail
      run={run.data}
      workspace={workspace}
      onChanged={async () => {
        await Promise.all([run.reload(), onChanged()]);
      }}
    />
  );
}

function Reanalyze({
  workspace,
  hasRuns,
  lastRun,
  busyJob,
  onStarted,
}: {
  workspace: Workspace;
  hasRuns: boolean;
  lastRun: AnalysisRunSummary | null;
  busyJob: JobView | null;
  onStarted: () => void;
}) {
  const tools = useResource(() => api.tools(), "ferramentas");
  const notify = useToast();
  const { navigate } = useNavigation();
  const [choice, setChoice] = useState<AnalysisChoice>(() => ({
    ...DEFAULT_CHOICE,
    transcription: workspace.segments.length > 0 ? "keep" : DEFAULT_CHOICE.transcription,
  }));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [repeated, setRepeated] = useState<JobView | null>(null);
  const toolsReport = tools.data;
  useEffect(() => {
    // Ao saber das ferramentas: sem o perfil básico disponível, a escolha inicial vira "Sem transcrição".
    if (toolsReport) setChoice((current) => adjustChoice(current, toolsReport));
  }, [toolsReport]);
  const original = workspace.media.find((m) => m.role === "original");
  const tracks = useMemo(() => {
    const probe = (original?.provenance as { probe?: { audio_tracks?: { position: number; language: string | null; codec: string | null }[] } } | undefined)?.probe;
    return (probe?.audio_tracks ?? []).map((t) => ({
      position: t.position,
      label: `Trilha ${t.position + 1}${t.language && t.language !== "und" ? ` · ${t.language}` : ""}${t.codec ? ` · ${t.codec}` : ""}`,
    }));
  }, [original]);
  const proposal = workspace.blocks.length > 0 || workspace.segments.length > 0;

  async function start(force = false) {
    setBusy(true);
    setError(null);
    setRepeated(null);
    try {
      const job = await api.analyzeProject(workspace.project.id, choiceToParams(choice), force);
      if (job.status === "succeeded") {
        setRepeated(job);
      } else {
        notify("Análise posta na fila.", "success");
        onStarted();
      }
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  if (!original) {
    return (
      <Callout tone="info" title="Este projeto ainda não tem vídeo.">
        <p>Traga um vídeo pelo assistente de novo projeto (arquivo do computador ou link público).</p>
      </Callout>
    );
  }
  return (
    <details className="reanalyze card" open={!hasRuns && !busyJob}>
      <summary>
        <RefreshCw aria-hidden="true" size={16} strokeWidth={2} />
        <strong>{hasRuns ? "Analisar de novo" : "Analisar o vídeo"}</strong>
        <span className="muted small">
          {proposal
            ? "— o resultado vira uma proposta para comparar; nada no Estúdio muda"
            : "— os blocos, falas e frames sugeridos entram no Estúdio como “Precisa revisar”"}
        </span>
      </summary>
      <div className="reanalyze__body">
        <AnalysisOptions value={choice} onChange={setChoice} tools={tools.data} canKeep={workspace.segments.length > 0} audioTracks={tracks} idPrefix="reanalise" />
        {repeated && (
          <Callout tone="info" title="Esta análise já foi feita com o mesmo vídeo e as mesmas opções.">
            <p>O resultado está guardado{lastRun ? " na lista abaixo" : ""}. Analisar de novo produz o mesmo resultado, a menos que as ferramentas tenham mudado.</p>
            <div className="callout__actions">
              {repeated.outputs.analysis_id && (
                <Button size="sm" onClick={() => void navigate(paths.analysis(workspace.project.id, repeated.outputs.analysis_id))}>
                  Ver o resultado
                </Button>
              )}
              <Button size="sm" icon={Play} onClick={() => void start(true)}>
                Analisar de novo mesmo assim
              </Button>
            </div>
          </Callout>
        )}
        {error && (
          <Callout tone="error" title="A análise não começou." role="alert">
            <p>{error}</p>
          </Callout>
        )}
        <div className="button-row">
          <Button variant="primary" icon={Play} disabled={busy || !!busyJob} onClick={() => void start()}>
            {busyJob ? "Há uma análise em andamento" : busy ? "Começando…" : "Analisar"}
          </Button>
        </div>
      </div>
    </details>
  );
}
