import {
  ArrowLeft,
  BookOpenText,
  ChevronDown,
  ChevronRight,
  CircleCheck,
  Download,
  FileJson,
  FileText,
  FileArchive,
  Captions,
  History as HistoryIcon,
  Info,
  Keyboard,
  ListChecks,
  RefreshCw,
  ScanSearch,
  Scissors,
  TriangleAlert,
  X,
  type LucideIcon,
} from "lucide-react";
import { useCallback, useEffect, useId, useRef, useState, type KeyboardEvent as ReactKeyboardEvent } from "react";
import { api, errorMessage, urls } from "../api/client";
import type { AdaptationOverview, Decision, Diagnostics, HistoryEntry, Workspace } from "../api/types";
import { DiagnosticList } from "../components/Diagnostics";
import { JobProgress } from "../components/JobProgress";
import { useConfirm, useToast } from "../components/feedback";
import { FrameStrip } from "../components/FrameStrip";
import { PlayerProvider, usePlayer } from "../components/player";
import { AggregateStatus, ReviewMeter } from "../components/ReviewStatus";
import { BlockDetails, BlockList } from "../components/StoryboardEditor";
import { Timeline } from "../components/Timeline";
import { DirectionNotes } from "../components/DirectionNotes";
import { SoundAnnotations } from "../components/SoundAnnotations";
import { TranscriptEditor } from "../components/TranscriptEditor";
import { Button, Callout, cx, EmptyState, Kbd } from "../components/ui";
import { VideoReview } from "../components/VideoReview";
import { isAuthoredProject } from "../lib/nextStep";
import { ProjectNav } from "../components/ProjectNav";
import { NavLink, paths, replaceHash, useLeaveGuard, useNavigation } from "../navigation";
import { formatDateTime, formatRange, formatSeconds } from "../lib/time";
import { useResource } from "../lib/useResource";
import { NewEpisode } from "./newProject/NewEpisode";

type Tab = "storyboard" | "transcricao" | "sons" | "direcao" | "historico";

const GUIDE_KEY = "alterlife.guia-estudio";

function readGuideHidden(): boolean {
  try {
    return window.localStorage.getItem(GUIDE_KEY) === "oculto";
  } catch {
    return false;
  }
}

interface Props {
  projectId: string;
  /** Bloco a abrir (vem do endereço: ao voltar dos Prompts, ou ao recarregar). */
  initialBlockId?: string;
  /** Instante (µs) para levar o vídeo ao abrir ("Ir ao trecho" da Análise). */
  initialTimeUs?: number;
}

export function Workbench(props: Props) {
  return (
    <PlayerProvider>
      <WorkbenchScreen {...props} />
    </PlayerProvider>
  );
}

function WorkbenchScreen({ projectId, initialBlockId, initialTimeUs }: Props) {
  const resource = useResource(() => api.getProject(projectId), projectId);
  const diagnostics = useResource(() => api.diagnostics(), "diagnostics");
  const { navigate } = useNavigation();
  const workspace = resource.data;

  if (resource.loading && !workspace) {
    return (
      <div className="page" role="status" aria-busy="true">
        <p className="page-loading">Carregando projeto…</p>
      </div>
    );
  }
  if (!workspace) {
    return (
      <div className="page page--narrow">
        <Callout tone="error" title="Não foi possível abrir o projeto." role="alert">
          <p>{errorMessage(resource.error)}</p>
          <div className="callout__actions">
            <Button size="sm" icon={RefreshCw} onClick={() => void resource.reload()}>
              Tentar de novo
            </Button>
            <Button size="sm" variant="ghost" icon={ArrowLeft} onClick={() => void navigate(paths.projects)}>
              Voltar aos projetos
            </Button>
          </div>
        </Callout>
      </div>
    );
  }
  if (workspace.project.origin_kind === "autoral") {
    return <AuthoredStudio workspace={workspace} />;
  }
  if (workspace.blocks.length === 0 && workspace.media.length === 0) {
    return <EmptyProject workspace={workspace} />;
  }
  if (workspace.blocks.length === 0) {
    return <UnanalyzedProject workspace={workspace} reload={resource.reload} />;
  }
  return (
    <ReviewScreen
      workspace={workspace}
      initialBlockId={initialBlockId}
      initialTimeUs={initialTimeUs}
      reloading={resource.loading}
      reload={resource.reload}
      diagnostics={diagnostics.data}
    />
  );
}

function Breadcrumbs({ name }: { name: string }) {
  return (
    <nav className="crumbs" aria-label="Você está em">
      <NavLink to={paths.projects}>Projetos</NavLink>
      <ChevronRight aria-hidden="true" size={14} strokeWidth={2} />
      <span aria-current="page">{name}</span>
    </nav>
  );
}

/** Obra autoral (sem vídeo de origem): o Estúdio não tem player; mostra as cenas planejadas e leva ao Roteiro
 * autoral, onde a estrutura muda (D-P3). Dividir também é uma revisão do roteiro. */
function AuthoredStudio({ workspace }: { workspace: Workspace }) {
  const { navigate } = useNavigation();
  const overview = useResource<AdaptationOverview>(() => api.adaptationOverview(workspace.project.id), `${workspace.project.id}:resumo`);
  const id = workspace.project.id;
  const lines = (blockId: string) => workspace.segments.filter((s) => s.block_ids.includes(blockId)).length;
  return (
    <div className="page" data-testid="authored-studio">
      <Breadcrumbs name={workspace.project.name} />
      <header className="page-header">
        <div>
          <h1>{workspace.project.name}</h1>
          <p className="page-header__lead">
            Obra autoral, sem vídeo de origem · {workspace.blocks.length} cenas · {formatSeconds(workspace.project.duration_us ?? 0)} s planejados ·{" "}
            {workspace.project.aspect_ratio}
          </p>
        </div>
      </header>
      <NewEpisode sourceProjectId={id} />
      <ProjectNav projectId={id} area="estudio" authored={true} overview={overview.data} />
      <Callout tone="info" title="As cenas vêm do Roteiro autoral aprovado.">
        <p>
          Não há vídeo para tocar. Para mudar uma cena, uma fala, a ordem ou a duração, ou para dividir e unir cenas, proponha uma revisão no Roteiro
          autoral.
        </p>
        <div className="callout__actions">
          <Button size="sm" variant="primary" icon={BookOpenText} onClick={() => void navigate(paths.script(id))}>
            Abrir o Roteiro autoral
          </Button>
        </div>
      </Callout>
      <div className="ws-table-wrap">
        <table className="ws-table" aria-label="Cenas planejadas">
          <thead>
            <tr>
              <th style={{ width: 60 }}>Cena</th>
              <th>Título</th>
              <th style={{ width: 130 }}>Na obra</th>
              <th style={{ width: 80 }}>Duração</th>
              <th style={{ width: 60 }}>Falas</th>
              <th style={{ textAlign: "right" }}>Ação</th>
            </tr>
          </thead>
          <tbody>
            {workspace.blocks.map((block) => (
              <tr key={block.id} data-testid="authored-studio-scene">
                <td>
                  <strong>{String(block.position).padStart(2, "0")}</strong>
                  <span className="ws-table__sub">{block.scene_key}</span>
                </td>
                <td>{block.title}</td>
                <td className="mono">{formatRange(block.source_start_us, block.source_end_us)}</td>
                <td className="mono">{formatSeconds(block.source_end_us - block.source_start_us)} s</td>
                <td>{lines(block.id)}</td>
                <td style={{ textAlign: "right" }}>
                  <Button size="sm" onClick={() => void navigate(paths.scene(id, block.id))}>
                    Abrir área
                  </Button>{" "}
                  <Button size="sm" icon={Scissors} onClick={() => void navigate(paths.script(id, block.scene_key ?? undefined))}>
                    Dividir no Roteiro autoral
                  </Button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function EmptyProject({ workspace }: { workspace: Workspace }) {
  const { navigate } = useNavigation();
  const overview = useResource<AdaptationOverview>(() => api.adaptationOverview(workspace.project.id), `${workspace.project.id}:resumo`);
  return (
    <div className="page page--narrow">
      <Breadcrumbs name={workspace.project.name} />
      <header className="page-header">
        <div>
          <h1>{workspace.project.name}</h1>
          <p className="page-header__lead">
            {workspace.project.language} · {workspace.project.aspect_ratio}
          </p>
        </div>
      </header>
      <NewEpisode sourceProjectId={workspace.project.id} />
      <ProjectNav projectId={workspace.project.id} area="estudio" authored={isAuthoredProject(workspace.project)} overview={overview.data} />
      <EmptyState
        icon={Download}
        title="Projeto vazio."
        actions={
          <>
            <Button variant="primary" icon={BookOpenText} onClick={() => void navigate(paths.script(workspace.project.id))}>
              Começar o roteiro autoral
            </Button>
            <Button icon={Download} onClick={() => void navigate(paths.newProject({ targetProjectId: workspace.project.id }))}>
              Importar um pacote neste projeto
            </Button>
          </>
        }
      >
        <p>
          Ainda não há vídeo, cenas nem falas. Para uma obra autoral, cadastre o elenco na Biblioteca e escreva o roteiro autoral; para partir de um
          vídeo, importe um pacote neste projeto (ou crie um <NavLink to={paths.newProject()}>novo projeto</NavLink> a partir de um vídeo ou link).
        </p>
      </EmptyState>
    </div>
  );
}

/** Projeto com vídeo e ainda sem blocos: a análise está rodando, falhou ou ainda não foi pedida. */
function UnanalyzedProject({ workspace, reload }: { workspace: Workspace; reload: () => Promise<void> }) {
  const { navigate } = useNavigation();
  const jobs = useResource(() => api.listJobs({ projectId: workspace.project.id, limit: 1 }), `${workspace.project.id}:tarefa`);
  const job = jobs.data?.[0] ?? null;
  return (
    <div className="page page--narrow">
      <Breadcrumbs name={workspace.project.name} />
      <header className="page-header">
        <div>
          <h1>{workspace.project.name}</h1>
          <p className="page-header__lead">O vídeo está no projeto; os blocos, as falas e os frames vêm da análise.</p>
        </div>
      </header>
      <NewEpisode sourceProjectId={workspace.project.id} />
      <ProjectNav projectId={workspace.project.id} area="estudio" authored={false} analysis={{ running: !!job && (job.status === "queued" || job.status === "running") }} />
      {job && job.status !== "succeeded" ? (
        <JobProgress jobId={job.id} initial={job} title="Análise do vídeo" onSettled={() => void reload()} />
      ) : jobs.loading && !jobs.data ? (
        <p role="status">Carregando…</p>
      ) : (
        <EmptyState
          icon={ScanSearch}
          title="O vídeo ainda não foi analisado."
          actions={
            <Button variant="primary" icon={ScanSearch} onClick={() => void navigate(paths.analysis(workspace.project.id))}>
              Ir para a Análise
            </Button>
          }
        >
          <p>Na página Análise você escolhe as opções e acompanha o progresso. Nada é aprovado automaticamente.</p>
        </EmptyState>
      )}
    </div>
  );
}

// ------------------------------------------------------------------ exportar

const EXPORTS: { file: "storyboard.json" | "storyboard.md" | "transcript.srt" | "review-package.zip"; label: string; detail: string; Icon: LucideIcon }[] = [
  { file: "storyboard.json", label: "Storyboard (JSON)", detail: "IDs estáveis e tempos em µs", Icon: FileJson },
  { file: "storyboard.md", label: "Storyboard (Markdown)", detail: "Para ler e compartilhar", Icon: FileText },
  { file: "transcript.srt", label: "Transcrição (SRT)", detail: "Cada fala uma vez", Icon: Captions },
  { file: "review-package.zip", label: "Pacote de revisão (.zip)", detail: "Tudo acima + frames e vídeo", Icon: FileArchive },
];

function ExportMenu({ projectId, dirty }: { projectId: string; dirty: boolean }) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const panelId = useId();

  useEffect(() => {
    if (!open) return;
    const onPointer = (event: MouseEvent) => {
      if (!root.current?.contains(event.target as Node)) setOpen(false);
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false);
        root.current?.querySelector<HTMLButtonElement>("button")?.focus();
      }
    };
    document.addEventListener("mousedown", onPointer);
    document.addEventListener("keydown", onKey);
    root.current?.querySelector<HTMLAnchorElement>(".menu__item")?.focus();
    return () => {
      document.removeEventListener("mousedown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  return (
    <div className="menu" ref={root}>
      <Button icon={Download} trailingIcon={ChevronDown} aria-expanded={open} aria-controls={panelId} onClick={() => setOpen(!open)}>
        Exportar
      </Button>
      {open && (
        <div className="menu__panel" id={panelId}>
          {dirty && <p className="menu__warning">Há alterações não salvas: elas não entram na exportação.</p>}
          {EXPORTS.map(({ file, label, detail, Icon }) => (
            <a key={file} className="menu__item" href={urls.export(projectId, file)} download onClick={() => setOpen(false)}>
              <Icon aria-hidden="true" size={18} strokeWidth={1.75} />
              <span>
                <span className="menu__label">{label}</span>
                <span className="menu__detail">{detail}</span>
              </span>
            </a>
          ))}
        </div>
      )}
    </div>
  );
}

// ------------------------------------------------------------------ guia rápido

function QuickGuide() {
  const [hidden, setHidden] = useState(readGuideHidden);
  if (hidden) return null;
  const hide = () => {
    setHidden(true);
    try {
      window.localStorage.setItem(GUIDE_KEY, "oculto");
    } catch {
      // sem persistência: volta a aparecer na próxima abertura
    }
  };
  return (
    <section className="guide" aria-label="Como revisar">
      <ListChecks className="guide__icon" aria-hidden="true" size={18} strokeWidth={2} />
      <ol className="guide__steps">
        <li>
          <strong>Escolha</strong> um bloco na lista ou na linha do tempo
        </li>
        <li>
          <strong>Assista e ajuste</strong>; salve
        </li>
        <li>
          <strong>Aprove</strong> e siga para o próximo pendente
        </li>
        <li>
          <strong>Repita nas falas</strong> e aprove o conjunto
        </li>
      </ol>
      <button type="button" className="guide__close" onClick={hide} aria-label="Ocultar o guia" title="Ocultar o guia">
        <X aria-hidden="true" size={16} strokeWidth={2} />
      </button>
    </section>
  );
}

// ------------------------------------------------------------------ revisão

interface ReviewProps {
  workspace: Workspace;
  initialBlockId?: string;
  initialTimeUs?: number;
  reloading: boolean;
  reload: () => Promise<void>;
  diagnostics: Diagnostics | null;
}

function ReviewScreen({ workspace, initialBlockId, initialTimeUs, reloading, reload: reloadWorkspace, diagnostics }: ReviewProps) {
  const player = usePlayer();
  const overview = useResource<AdaptationOverview>(() => api.adaptationOverview(workspace.project.id), workspace.project.id);
  const reloadOverview = overview.reload;
  // Mudanças no storyboard podem desatualizar prompts: o resumo da adaptação acompanha.
  const reload = useCallback(async () => {
    await Promise.all([reloadWorkspace(), reloadOverview()]);
  }, [reloadWorkspace, reloadOverview]);
  const notify = useToast();
  const confirm = useConfirm();
  const [selectedId, setSelectedId] = useState<string | null>(
    workspace.blocks.find((b) => b.id === initialBlockId)?.id ??
      (initialTimeUs !== undefined
        ? workspace.blocks.find((b) => b.source_start_us <= initialTimeUs && initialTimeUs < b.source_end_us)?.id
        : undefined) ??
      workspace.blocks[0]?.id ??
      null,
  );
  const [tab, setTab] = useState<Tab>("storyboard");
  const [dirty, setDirty] = useState(false);
  const [focusSegmentId, setFocusSegmentId] = useState<string | null>(null);
  const [aggregateBusy, setAggregateBusy] = useState(false);
  const [aggregateError, setAggregateError] = useState<string | null>(null);

  const selected = workspace.blocks.find((b) => b.id === selectedId) ?? workspace.blocks[0] ?? null;
  const selectedIndex = selected ? workspace.blocks.indexOf(selected) : -1;
  const nextPending =
    selectedIndex < 0
      ? null
      : ([...workspace.blocks.slice(selectedIndex + 1), ...workspace.blocks.slice(0, selectedIndex)].find(
          (b) => b.review.state !== "approved",
        ) ?? null);

  useEffect(() => {
    if (!workspace.blocks.some((b) => b.id === selectedId)) setSelectedId(workspace.blocks[0]?.id ?? null);
  }, [workspace.blocks, selectedId]);

  // Alterações não salvas: avisa ao fechar a aba e ao navegar para outra tela do app.
  useLeaveGuard(dirty);

  // O bloco escolhido fica no endereço: recarregar ou ir aos Prompts e voltar mantém a cena.
  useEffect(() => {
    if (selected) replaceHash(paths.project(workspace.project.id, selected.id));
  }, [selected, workspace.project.id]);

  // A primeira busca do vídeo vai ao bloco aberto pelo endereço (ex.: voltando dos Prompts).
  const firstSeek = useRef(false);
  useEffect(() => {
    if (firstSeek.current || !selected || (selected.id !== initialBlockId && initialTimeUs === undefined)) return;
    firstSeek.current = true;
    player.seekTo(initialTimeUs ?? selected.source_start_us);
  }, [initialBlockId, initialTimeUs, player, selected]);

  const confirmDiscard = useCallback(async () => {
    if (!dirty) return true;
    return confirm({
      title: "Descartar alterações não salvas?",
      body: "O item em edição tem alterações que ainda não foram salvas. Se continuar, elas serão perdidas.",
      confirmLabel: "Descartar e continuar",
      cancelLabel: "Continuar editando",
      tone: "danger",
    });
  }, [confirm, dirty]);

  const selectBlock = useCallback(
    async (blockId: string) => {
      if (blockId === selected?.id) return;
      if (!(await confirmDiscard())) return;
      setDirty(false);
      setSelectedId(blockId);
      const block = workspace.blocks.find((b) => b.id === blockId);
      if (block) player.seekTo(block.source_start_us);
    },
    [confirmDiscard, player, selected?.id, workspace.blocks],
  );

  const changeTab = async (next: Tab) => {
    if (next === tab || !(await confirmDiscard())) return;
    setDirty(false);
    setTab(next);
  };

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      const target = event.target as HTMLElement | null;
      if (target?.closest("dialog")) return;
      const typing = target?.closest("input, textarea, select, [contenteditable='true']") != null;
      if (event.altKey && (event.key === "ArrowDown" || event.key === "ArrowUp") && tab === "storyboard") {
        const index = workspace.blocks.findIndex((b) => b.id === selected?.id);
        const next = workspace.blocks[index + (event.key === "ArrowDown" ? 1 : -1)];
        if (next) {
          event.preventDefault();
          void selectBlock(next.id);
        }
      } else if (event.key === " " && !typing && !target?.closest("button, a, video, [role='option'], summary, label")) {
        event.preventDefault();
        player.togglePlay();
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [player, selectBlock, selected?.id, tab, workspace.blocks]);

  const onChanged = useCallback(
    async (selectBlockId?: string) => {
      setDirty(false);
      await reload();
      if (selectBlockId) setSelectedId(selectBlockId);
    },
    [reload],
  );

  async function decideAggregate(subject: "storyboard" | "transcript", decision: Decision) {
    const review = subject === "storyboard" ? workspace.storyboard_review : workspace.transcript_review;
    setAggregateBusy(true);
    setAggregateError(null);
    try {
      await api.decide({ subject_type: subject, subject_id: workspace.project.id, subject_revision: review.revision, decision });
      const what = subject === "storyboard" ? "Storyboard" : "Transcrição";
      const done = decision === "approved" ? (subject === "storyboard" ? "aprovado" : "aprovada") : "com aprovação retirada";
      notify(`${what} ${done} na revisão ${review.revision}.`);
      await reload();
    } catch (failure) {
      setAggregateError(errorMessage(failure));
    } finally {
      setAggregateBusy(false);
    }
  }

  const project = workspace.project;
  const storyboardPending = workspace.storyboard_review.total - (workspace.storyboard_review.counts.approved ?? 0);
  const transcriptPending = workspace.transcript_review.total - (workspace.transcript_review.counts.approved ?? 0);
  // srSuffix: parte do nome que só o leitor de tela lê (a faixa de abas precisa caber em 1280 px).
  const tabs: { id: Tab; label: string; srSuffix?: string; pending?: number; blocked?: boolean }[] = [
    {
      id: "storyboard",
      label: "Storyboard",
      pending: storyboardPending,
      blocked: (workspace.storyboard_review.problems?.length ?? 0) > 0,
    },
    { id: "transcricao", label: "Transcrição", pending: transcriptPending },
    { id: "sons", label: "Sons", srSuffix: "fora das falas" },
    { id: "direcao", label: "Direção", srSuffix: "notas por voz ou texto" },
    { id: "historico", label: "Histórico", srSuffix: "do projeto" },
  ];

  function onTabKey(event: ReactKeyboardEvent<HTMLDivElement>) {
    const index = tabs.findIndex((t) => t.id === tab);
    const delta = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
    if (!delta) return;
    const next = tabs[(index + delta + tabs.length) % tabs.length];
    if (next) {
      void changeTab(next.id).then(() => document.getElementById(`tab-${next.id}`)?.focus());
    }
  }

  const notes = workspace.imports.flatMap((item) => item.notes);
  const importDiagnostics = workspace.imports.flatMap((item) => item.diagnostics).filter((d) => d.level !== "info");
  const meta = [
    project.duration_us ? `${formatSeconds(project.duration_us, 1)} s` : null,
    project.aspect_ratio,
    project.language,
    `${project.block_count} blocos`,
    `${project.segment_count} falas`,
    `${project.frame_count} frames`,
  ]
    .filter(Boolean)
    .join(" · ");

  return (
    <div className="studio">
      <header className="studio-head">
        <div className="studio-head__main">
          <Breadcrumbs name={project.name} />
          <h1 className="studio-head__title">{project.name}</h1>
          <p className="studio-head__meta">
            <span className="mono">{meta}</span>
            {diagnostics && <span> · Revisor: {diagnostics.reviewer_name}</span>}
            {reloading && (
              <span className="studio-head__sync" role="status">
                {" "}
                · atualizando…
              </span>
            )}
          </p>
        </div>
        <div className="studio-head__progress" aria-label="Progresso da revisão">
          <div className="studio-head__meter">
            <span className="studio-head__label">Storyboard</span>
            <ReviewMeter counts={workspace.storyboard_review.counts} total={workspace.storyboard_review.total} itemLabel="blocos" />
          </div>
          <div className="studio-head__meter">
            <span className="studio-head__label">Transcrição</span>
            <ReviewMeter counts={workspace.transcript_review.counts} total={workspace.transcript_review.total} itemLabel="falas" feminine />
          </div>
        </div>
        <div className="studio-head__actions">
          <ExportMenu projectId={project.id} dirty={dirty} />
        </div>
        <div className="studio-head__nav">
          <ProjectNav projectId={project.id} area="estudio" authored={isAuthoredProject(project)} blockId={selected?.id} overview={overview.data} />
        </div>
      </header>
      <NewEpisode sourceProjectId={project.id} />

      {notes.length > 0 && (
        <details className="provenance">
          <summary>
            <Info aria-hidden="true" size={16} strokeWidth={2} />
            <span>
              <strong>Origem e incertezas:</strong> {workspace.blocks.length} blocos aproximados · {workspace.segments.length} falas
              automáticas · {workspace.frames.length} frames observados (não são imagens-âncora)
            </span>
            <ChevronDown className="provenance__chevron" aria-hidden="true" size={16} strokeWidth={2} />
          </summary>
          <div className="provenance__body">
            <ul>
              {notes.map((note) => (
                <li key={note}>{note}</li>
              ))}
            </ul>
            {workspace.imports.map((item) => (
              <p key={item.id} className="muted small">
                Importado em {formatDateTime(item.created_at)} por {item.mode === "copy" ? "cópia" : "vínculo somente leitura"} de{" "}
                <span className="mono break">{item.package_root}</span>
                {item.method ? `. Método do pacote: ${item.method}.` : "."}
              </p>
            ))}
            <DiagnosticList diagnostics={importDiagnostics} />
          </div>
        </details>
      )}

      <div className="studio-grid">
        <aside className="studio-side" aria-label="Vídeo e frames">
          <VideoReview workspace={workspace} diagnostics={diagnostics} selectedBlock={selected} onReload={reload} />
          <FrameStrip frames={workspace.frames} selectedBlock={selected} />
          <ShortcutHelp />
        </aside>

        <main className="studio-main">
          <QuickGuide />
          <Timeline workspace={workspace} selectedBlockId={selected?.id ?? null} onSelectBlock={(id) => void selectBlock(id)} />
          <div className="tabs" role="tablist" aria-label="Áreas de revisão" onKeyDown={onTabKey}>
            {tabs.map((item) => (
              <button
                key={item.id}
                id={`tab-${item.id}`}
                type="button"
                role="tab"
                aria-selected={tab === item.id}
                aria-controls={`panel-${item.id}`}
                tabIndex={tab === item.id ? 0 : -1}
                className={cx("tabs__tab", tab === item.id && "is-active")}
                onClick={() => void changeTab(item.id)}
              >
                {item.id === "historico" && <HistoryIcon aria-hidden="true" size={15} strokeWidth={2} />}
                {item.label}
                {item.srSuffix && (
                  <>
                    {" "}
                    <span className="sr-only">{item.srSuffix}</span>
                  </>
                )}{" "}
                {item.pending !== undefined &&
                  (item.pending > 0 ? (
                    <span className="tabs__count" title={`${item.pending} ${item.pending === 1 ? "pendente" : "pendentes"}`}>
                      <span className="mono">{item.pending}</span>{" "}
                      <span className="tabs__count-word">{item.pending === 1 ? "pendente" : "pendentes"}</span>
                    </span>
                  ) : item.blocked ? (
                    <span className="tabs__blocked" title="Há trecho do vídeo fora dos blocos">
                      <TriangleAlert aria-hidden="true" size={14} strokeWidth={2.25} />
                      <span className="sr-only">precisa de ajuste</span>
                    </span>
                  ) : (
                    <span className="tabs__done" title="Tudo aprovado">
                      <CircleCheck aria-hidden="true" size={14} strokeWidth={2.25} />
                      <span className="sr-only">tudo aprovado</span>
                    </span>
                  ))}
              </button>
            ))}
          </div>
          {aggregateError && (
            <Callout tone="error" role="alert">
              <p>{aggregateError}</p>
            </Callout>
          )}

          {tab === "storyboard" && (
            <section id="panel-storyboard" role="tabpanel" aria-labelledby="tab-storyboard" className="tabpanel">
              <AggregateStatus
                label="Storyboard"
                itemLabel="blocos"
                review={workspace.storyboard_review}
                busy={aggregateBusy}
                onApprove={() => void decideAggregate("storyboard", "approved")}
                onRevoke={() => void decideAggregate("storyboard", "revoked")}
              />
              <div className="studio-split">
                <BlockList workspace={workspace} selectedId={selected?.id ?? null} onSelect={(id) => void selectBlock(id)} />
                {selected ? (
                  <BlockDetails
                    key={selected.id}
                    workspace={workspace}
                    block={selected}
                    onDirtyChange={setDirty}
                    onChanged={onChanged}
                    nextPending={nextPending}
                    onGoToBlock={(id) => void selectBlock(id)}
                    onOpenSegment={(segmentId) => {
                      void confirmDiscard().then((ok) => {
                        if (!ok) return;
                        setDirty(false);
                        setFocusSegmentId(segmentId);
                        setTab("transcricao");
                      });
                    }}
                  />
                ) : (
                  <p className="muted">Selecione um bloco.</p>
                )}
              </div>
            </section>
          )}

          {tab === "transcricao" && (
            <section id="panel-transcricao" role="tabpanel" aria-labelledby="tab-transcricao" className="tabpanel">
              <AggregateStatus
                label="Transcrição"
                itemLabel="falas"
                review={workspace.transcript_review}
                busy={aggregateBusy}
                onApprove={() => void decideAggregate("transcript", "approved")}
                onRevoke={() => void decideAggregate("transcript", "revoked")}
              />
              {workspace.segments.length === 0 && (
                <EmptyState icon={Captions} title="Transcrição pendente.">
                  <p>O pacote não trouxe falas. Acrescente manualmente abaixo ou aguarde a etapa 3 (transcrição local).</p>
                </EmptyState>
              )}
              <TranscriptEditor workspace={workspace} focusSegmentId={focusSegmentId} onDirtyChange={setDirty} onChanged={() => onChanged()} />
            </section>
          )}

          {tab === "sons" && (
            <section id="panel-sons" role="tabpanel" aria-labelledby="tab-sons" className="tabpanel">
              <SoundAnnotations projectId={project.id} durationUs={project.duration_us ?? null} />
            </section>
          )}

          {tab === "direcao" && (
            <section id="panel-direcao" role="tabpanel" aria-labelledby="tab-direcao" className="tabpanel">
              <DirectionNotes projectId={project.id} blocks={workspace.blocks} onDirtyChange={setDirty} />
            </section>
          )}

          {tab === "historico" && (
            <section id="panel-historico" role="tabpanel" aria-labelledby="tab-historico" className="tabpanel">
              <ProjectHistory
                projectId={project.id}
                stamp={`${project.storyboard_revision}-${project.transcript_revision}-${workspace.media.length}-${project.updated_at}-${JSON.stringify(overview.data ?? {})}`}
              />
            </section>
          )}
        </main>
      </div>
    </div>
  );
}

// ------------------------------------------------------------------ histórico do projeto

const EVENT_GROUPS: Record<string, { label: string; tone: string }> = {
  project_created: { label: "Projeto", tone: "neutral" },
  project_updated: { label: "Projeto", tone: "neutral" },
  pilot_imported: { label: "Importação", tone: "accent" },
  media_imported: { label: "Importação", tone: "accent" },
  analysis_saved: { label: "Análise", tone: "accent" },
  analysis_proposal: { label: "Análise", tone: "neutral" },
  analysis_frames_adopted: { label: "Análise", tone: "draft" },
  block_updated: { label: "Edição", tone: "draft" },
  block_boundary_moved: { label: "Edição", tone: "draft" },
  block_split: { label: "Estrutura", tone: "draft" },
  blocks_merged: { label: "Estrutura", tone: "draft" },
  segment_updated: { label: "Edição", tone: "draft" },
  segment_created: { label: "Edição", tone: "draft" },
  segment_deleted: { label: "Exclusão", tone: "rejected" },
  sound_annotation_created: { label: "Sons", tone: "accent" },
  sound_annotation_edited: { label: "Sons", tone: "draft" },
  sound_annotation_confirmed: { label: "Sons", tone: "approved" },
  sound_annotation_dismissed: { label: "Sons", tone: "rejected" },
  sound_annotation_reopened: { label: "Sons", tone: "draft" },
  sound_annotation_deleted: { label: "Sons", tone: "rejected" },
  sound_annotations_suggested: { label: "Sons", tone: "neutral" },
  direction_note_created: { label: "Direção", tone: "draft" },
  direction_note_recorded: { label: "Direção", tone: "accent" },
  direction_note_transcribed: { label: "Direção", tone: "neutral" },
  direction_note_edited: { label: "Direção", tone: "draft" },
  direction_note_confirmed: { label: "Direção", tone: "approved" },
  direction_note_discarded: { label: "Direção", tone: "rejected" },
  direction_note_reopened: { label: "Direção", tone: "draft" },
  compat_copy_created: { label: "Mídia", tone: "accent" },
  library_entity_created: { label: "Biblioteca", tone: "accent" },
  library_entity_updated: { label: "Biblioteca", tone: "draft" },
  library_entity_deleted: { label: "Biblioteca", tone: "rejected" },
  library_variant_created: { label: "Biblioteca", tone: "accent" },
  library_variant_updated: { label: "Biblioteca", tone: "draft" },
  library_variant_deleted: { label: "Biblioteca", tone: "rejected" },
  library_reference_attached: { label: "Imagem", tone: "accent" },
  library_reference_updated: { label: "Imagem", tone: "draft" },
  library_reference_detached: { label: "Imagem", tone: "rejected" },
  reference_image_uploaded: { label: "Imagem", tone: "accent" },
  block_cast_updated: { label: "Elenco", tone: "draft" },
  entity_blocks_updated: { label: "Elenco", tone: "draft" },
  prompt_created: { label: "Prompt", tone: "accent" },
  prompt_updated: { label: "Prompt", tone: "draft" },
  prompt_refreshed: { label: "Prompt", tone: "draft" },
  prompt_proposals_imported: { label: "Proposta", tone: "accent" },
  prompt_proposal_accepted: { label: "Proposta", tone: "draft" },
  prompt_proposal_discarded: { label: "Proposta", tone: "neutral" },
};

function eventGroup(entry: HistoryEntry): { label: string; tone: string } {
  if (entry.event_kind === "decision_recorded") {
    const decision = entry.details.decision;
    if (decision === "approved") return { label: "Aprovação", tone: "approved" };
    if (decision === "rejected") return { label: "Rejeição", tone: "rejected" };
    return { label: "Aprovação retirada", tone: "stale" };
  }
  return EVENT_GROUPS[entry.event_kind] ?? { label: "Evento", tone: "neutral" };
}

function ProjectHistory({ projectId, stamp }: { projectId: string; stamp: string }) {
  const history = useResource(() => api.projectHistory(projectId), `${projectId}:${stamp}`);
  if (history.loading && !history.data) return <p role="status">Carregando histórico…</p>;
  if (history.error)
    return (
      <Callout tone="error" role="alert">
        <p>{errorMessage(history.error)}</p>
      </Callout>
    );
  const entries = history.data ?? [];
  if (entries.length === 0) return <p className="muted">Sem eventos registrados.</p>;
  return (
    <ol className="project-history">
      {entries.map((entry) => {
        const group = eventGroup(entry);
        return (
          <li key={entry.id} className={`event event--${group.tone}`}>
            <span className="event__dot" aria-hidden="true" />
            <div className="event__body">
              <p className="event__summary">
                <span className="event__tag">{group.label}</span> {entry.summary}
              </p>
              <p className="event__meta">
                <span className="mono">{formatDateTime(entry.created_at)}</span> · {entry.actor}
              </p>
            </div>
          </li>
        );
      })}
    </ol>
  );
}

function ShortcutHelp() {
  return (
    <details className="shortcuts">
      <summary>
        <Keyboard aria-hidden="true" size={15} strokeWidth={2} />
        Atalhos de teclado
        <ChevronDown className="shortcuts__chevron" aria-hidden="true" size={14} strokeWidth={2} />
      </summary>
      <ul>
        <li>
          <Kbd>↑</Kbd> <Kbd>↓</Kbd> na lista de blocos: anterior/próximo (busca o início no vídeo)
        </li>
        <li>
          <Kbd>Alt</Kbd>+<Kbd>↑</Kbd>/<Kbd>↓</Kbd>: trocar de bloco de qualquer lugar
        </li>
        <li>
          <Kbd>Espaço</Kbd> fora de campos: tocar/pausar
        </li>
        <li>
          <Kbd>Ctrl</Kbd>+<Kbd>S</Kbd>: salvar o bloco ou a fala em edição
        </li>
        <li>
          <Kbd>←</Kbd> <Kbd>→</Kbd> nos frames e nas abas: navegar
        </li>
      </ul>
    </details>
  );
}
