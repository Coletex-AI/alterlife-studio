// Progresso de uma tarefa (job) do estúdio: passos previstos e feitos, cancelar, retomar e abrir o projeto.
// Consulta o servidor enquanto a tarefa está na fila ou rodando; para sozinho quando ela termina.
import { Ban, CircleAlert, CircleCheck, CircleDashed, CircleMinus, CirclePause, FolderOpen, LoaderCircle, Play, Wifi, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api, errorMessage } from "../api/client";
import type { JobStepView, JobView } from "../api/types";
import { Button, Callout, cx } from "./ui";

/** Passos de cada tipo de tarefa, na ordem em que rodam (para mostrar o que ainda vem). */
const PLANNED: Record<string, { step: string; label: string }[]> = {
  import_url: [
    { step: "download", label: "Baixar o vídeo pelo vTower" },
    { step: "register", label: "Registrar o vídeo no projeto" },
  ],
  analyze: [],
  laboratory_link_analysis: [
    { step: "lab_download", label: "Baixar pelo vTower + proxy" },
    { step: "lab_material", label: "Quadros 0,2 s e Whisper local" },
    { step: "lab_proposal", label: "Inspecionar evidências e salvar proposta" },
  ],
  render_final: [
    { step: "prepare", label: "Conferir a marcação de final e congelar os insumos" },
    { step: "render", label: "Montar o MP4 final (720p, FFmpeg)" },
    { step: "verify", label: "Conferir o MP4 (ffprobe e hash)" },
    { step: "publish", label: "Publicar o arquivo conferido" },
    { step: "register", label: "Registrar o MP4 final (nada é aprovado)" },
  ],
  render_edicao: [
    { step: "prepare", label: "Conferir o plano, a fonte e a trilha (hash) e congelar" },
    { step: "render", label: "Editar (FFmpeg: legendas, zoom, clarões, trilha, efeitos, volume)" },
    { step: "register", label: "Registrar o MP4 editado (nada é publicado)" },
  ],
};
// Os passos da análise só valem para as tarefas que analisam vídeo (e as de tipo sem passos previstos, como antes).
const WITH_ANALYSIS = new Set(["import_url", "analyze"]);
const ANALYSIS: { step: string; label: string }[] = [
  { step: "prepare", label: "Preparar a mídia (identificar e extrair o áudio)" },
  { step: "audio", label: "Medir o áudio (pausas e volume)" },
  { step: "transcribe", label: "Transcrever as falas (TVideo)" },
  { step: "scan", label: "Ler as imagens (mudanças, exposição, nitidez)" },
  { step: "blocks", label: "Sugerir blocos (limites com evidência)" },
  { step: "frames", label: "Escolher e extrair os frames" },
  { step: "points", label: "Listar os pontos de atenção" },
  { step: "save", label: "Gravar para revisão (nada é aprovado)" },
  { step: "compare", label: "Comparar com a referência do projeto" },
];

export const KIND_LABELS: Record<string, string> = {
  import_url: "Baixar o link e analisar",
  analyze: "Análise do vídeo",
  laboratory_link_analysis: "Análise do link do Laboratório",
  render_preview: "Prévia da montagem",
  render_final: "MP4 final (720p)",
  render_edicao: "MP4 editado (TikTok)",
};

export const STATUS_TEXT: Record<JobView["status"], string> = {
  queued: "Na fila",
  running: "Em andamento",
  succeeded: "Concluída",
  failed: "Falhou",
  cancelled: "Cancelada",
  interrupted: "Interrompida",
};

export function isActive(job: JobView): boolean {
  return job.status === "queued" || job.status === "running";
}

function seconds(ms: number | null): string {
  if (ms === null) return "";
  return `${(ms / 1000).toFixed(ms < 10_000 ? 1 : 0).replace(".", ",")} s`;
}

const STEP_ICONS: Record<JobStepView["status"] | "todo", typeof CircleCheck> = {
  done: CircleCheck,
  running: LoaderCircle,
  failed: CircleAlert,
  unavailable: CircleMinus,
  interrupted: CirclePause,
  cancelled: Ban,
  todo: CircleDashed,
};

const STEP_TEXT: Record<JobStepView["status"], string> = {
  done: "feito",
  running: "agora",
  failed: "falhou",
  unavailable: "indisponível",
  interrupted: "interrompido",
  cancelled: "cancelado",
};

interface Props {
  jobId: string;
  initial?: JobView | null;
  /** Chamado uma vez quando a tarefa termina (concluída, falhou, cancelada ou interrompida). */
  onSettled?: (job: JobView) => void;
  onOpenProject?: (projectId: string) => void;
  compact?: boolean;
  title?: string;
}

export function JobProgress({ jobId, initial, onSettled, onOpenProject, compact = false, title }: Props) {
  const [job, setJob] = useState<JobView | null>(initial ?? null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const settled = useRef<string | null>(null);
  const onSettledRef = useRef(onSettled);
  onSettledRef.current = onSettled;

  useEffect(() => {
    let alive = true;
    let timer: number | undefined;
    const tick = async () => {
      try {
        const next = await api.getJob(jobId);
        if (!alive) return;
        setJob(next);
        setError(null);
        if (isActive(next)) {
          timer = window.setTimeout(() => void tick(), 1000);
        } else if (settled.current !== `${next.id}:${next.status}:${next.attempt}`) {
          settled.current = `${next.id}:${next.status}:${next.attempt}`;
          onSettledRef.current?.(next);
        }
      } catch (failure) {
        if (!alive) return;
        setError(errorMessage(failure));
        timer = window.setTimeout(() => void tick(), 3000);
      }
    };
    void tick();
    return () => {
      alive = false;
      window.clearTimeout(timer);
    };
  }, [jobId, job?.attempt, job?.status === "queued"]);

  if (!job) {
    return (
      <p className="muted" role="status">
        {error ?? "Carregando a tarefa…"}
      </p>
    );
  }

  async function act(action: "cancel" | "retry") {
    setBusy(true);
    try {
      setJob(action === "cancel" ? await api.cancelJob(jobId) : await api.retryJob(jobId));
      setError(null);
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  const planned = [...(PLANNED[job.kind] ?? []), ...(WITH_ANALYSIS.has(job.kind) || !PLANNED[job.kind] ? ANALYSIS : [])];
  const byStep = new Map(job.steps.map((s) => [s.step, s]));
  const rows = planned.map((p) => ({ ...p, view: byStep.get(p.step) }));
  for (const s of job.steps) if (!planned.some((p) => p.step === s.step)) rows.push({ step: s.step, label: s.label, view: s });
  const percent = Math.round(job.progress * 100);
  const projectId = job.outputs.project_id ?? job.project_id;
  const active = isActive(job);

  return (
    <section className={cx("job", `job--${job.status}`, compact && "job--compact")} aria-label={title ?? KIND_LABELS[job.kind] ?? "Tarefa"} data-testid="job-progress">
      <header className="job__head">
        <strong className="job__title">{title ?? KIND_LABELS[job.kind] ?? "Tarefa"}</strong>
        <span className={cx("job__status", `job__status--${job.status}`)} data-testid="job-status">
          {STATUS_TEXT[job.status]}
          {job.attempt > 1 ? ` · tentativa ${job.attempt}` : ""}
        </span>
      </header>
      <div
        className="job__bar"
        role="progressbar"
        aria-label="Progresso"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={percent}
        aria-valuetext={`${percent}%${job.step_label && active ? ` — ${job.step_label}` : ""}`}
      >
        <span className="job__fill" style={{ width: `${percent}%` }} />
      </div>
      <p className="job__now small" aria-live="polite">
        <span className="mono">{percent}%</span>
        {active && job.step_label ? ` · ${job.step_label}` : ""}
        {job.message ? ` · ${job.message}` : ""}
      </p>
      {!compact && (
        <ol className="job__steps">
          {rows.map(({ step, label, view }) => {
            const state = view?.status ?? "todo";
            const Icon = STEP_ICONS[state];
            return (
              <li key={step} className={cx("job-step", `job-step--${state}`)}>
                <Icon aria-hidden="true" size={15} strokeWidth={2} className={state === "running" ? "spin" : undefined} />
                <span className="job-step__label">
                  {label}
                  {view?.network && (
                    <span className="job-step__net" title="Este passo usa a internet">
                      <Wifi aria-hidden="true" size={12} strokeWidth={2} /> <span className="sr-only">usa a internet</span>
                    </span>
                  )}
                </span>
                <span className="job-step__state small">
                  {view ? STEP_TEXT[view.status] : "a seguir"}
                  {view?.status === "done" && view.duration_ms !== null ? ` · ${seconds(view.duration_ms)}` : ""}
                  {view?.status === "done" && view.output && (view.output as { skipped?: unknown }).skipped ? " · pulado" : ""}
                </span>
                {view?.message && view.status !== "done" && <span className="job-step__message small">{view.message}</span>}
              </li>
            );
          })}
        </ol>
      )}
      {job.status === "failed" && (
        <Callout tone="error" title="A tarefa falhou." role="alert">
          <p>{job.error_detail}</p>
          <p className="small">{job.error_code === "laboratory_link_unavailable"
            ? "Post apagado, privado ou indisponível definitivamente: não tentar novamente."
            : "O que já estava pronto foi guardado: ao retomar, só o que falta roda de novo."}</p>
        </Callout>
      )}
      {job.status === "interrupted" && job.needs_confirmation && (
        <Callout tone="warning" title={job.kind === "render_final" ? "Interrompida: a montagem final não é repetida sozinha." : "Interrompida num passo que usa a internet."}>
          <p>{job.message}</p>
        </Callout>
      )}
      {error && <p className="field__error" role="alert">{error}</p>}
      <div className="job__actions">
        {active && !job.cancel_requested && (
          <Button size="sm" variant="ghost" icon={X} disabled={busy} onClick={() => void act("cancel")}>
            Cancelar
          </Button>
        )}
        {job.error_code !== "laboratory_link_unavailable" && (job.status === "failed" || job.status === "cancelled" || job.status === "interrupted") && (
          <Button size="sm" icon={Play} disabled={busy} onClick={() => void act("retry")}>
            Retomar
          </Button>
        )}
        {projectId && onOpenProject && (
          <Button size="sm" variant={job.status === "succeeded" ? "primary" : "secondary"} icon={FolderOpen} onClick={() => onOpenProject(projectId)}>
            Abrir o projeto
          </Button>
        )}
      </div>
    </section>
  );
}
