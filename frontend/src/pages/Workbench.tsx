import { useCallback, useEffect, useRef, useState, type KeyboardEvent as ReactKeyboardEvent } from "react";
import { api, errorMessage, urls } from "../api/client";
import type { Decision, Diagnostics, Workspace } from "../api/types";
import { PackageImport, DiagnosticList } from "../components/PackageImport";
import { PlayerProvider, usePlayer } from "../components/player";
import { AggregateStatus } from "../components/ReviewStatus";
import { BlockDetails, BlockList } from "../components/StoryboardEditor";
import { TranscriptEditor } from "../components/TranscriptEditor";
import { FrameStrip, Timeline, VideoReview } from "../components/VideoReview";
import { formatDateTime, formatSeconds } from "../lib/time";
import { useResource } from "../lib/useResource";

type Tab = "storyboard" | "transcricao" | "historico";
const TABS: { id: Tab; label: string }[] = [
  { id: "storyboard", label: "Storyboard" },
  { id: "transcricao", label: "Transcrição" },
  { id: "historico", label: "Histórico do projeto" },
];

interface Props {
  projectId: string;
  onBack: () => void;
  onOpenProject: (projectId: string) => void;
}

export function Workbench(props: Props) {
  return (
    <PlayerProvider>
      <WorkbenchScreen {...props} />
    </PlayerProvider>
  );
}

function WorkbenchScreen({ projectId, onBack, onOpenProject }: Props) {
  const resource = useResource(() => api.getProject(projectId), projectId);
  const diagnostics = useResource(() => api.diagnostics(), "diagnostics");
  const workspace = resource.data;

  if (resource.loading && !workspace) {
    return (
      <div className="page-state" role="status" aria-busy="true">
        Carregando projeto…
      </div>
    );
  }
  if (!workspace) {
    return (
      <div className="page-state" role="alert">
        <p>
          <strong>Não foi possível abrir o projeto.</strong> {errorMessage(resource.error)}
        </p>
        <div className="button-row">
          <button type="button" className="button" onClick={() => void resource.reload()}>
            Tentar de novo
          </button>
          <button type="button" className="button button--quiet" onClick={onBack}>
            Voltar aos projetos
          </button>
        </div>
      </div>
    );
  }
  if (workspace.blocks.length === 0 && workspace.media.length === 0) {
    return <EmptyProject workspace={workspace} onBack={onBack} onReload={resource.reload} onOpenProject={onOpenProject} />;
  }
  return (
    <ReviewScreen
      workspace={workspace}
      reloading={resource.loading}
      reload={resource.reload}
      diagnostics={diagnostics.data}
      onBack={onBack}
    />
  );
}

function EmptyProject({
  workspace,
  onBack,
  onReload,
  onOpenProject,
}: {
  workspace: Workspace;
  onBack: () => void;
  onReload: () => Promise<void>;
  onOpenProject: (projectId: string) => void;
}) {
  const packages = useResource(() => api.listPackages(), "packages");
  return (
    <div className="page">
      <button type="button" className="link-button" onClick={onBack}>
        ← Projetos
      </button>
      <h1>{workspace.project.name}</h1>
      <div className="empty-state" role="status">
        <p>
          <strong>Projeto vazio.</strong> Ainda não há vídeo, blocos nem falas. Na etapa 1 o conteúdo entra pela
          importação de um pacote; importação de vídeo local e de URL chegam na etapa 3.
        </p>
      </div>
      <h2>Importar um pacote neste projeto</h2>
      {packages.loading && !packages.data ? (
        <p role="status">Procurando pacotes…</p>
      ) : packages.error ? (
        <p className="note note--error">{errorMessage(packages.error)}</p>
      ) : (
        <PackageImport
          packages={packages.data ?? []}
          targetProjectId={workspace.project.id}
          onImported={async () => {
            await onReload();
          }}
          onOpen={onOpenProject}
        />
      )}
    </div>
  );
}

interface ReviewProps {
  workspace: Workspace;
  reloading: boolean;
  reload: () => Promise<void>;
  diagnostics: Diagnostics | null;
  onBack: () => void;
}

function ReviewScreen({ workspace, reloading, reload, diagnostics, onBack }: ReviewProps) {
  const player = usePlayer();
  const [selectedId, setSelectedId] = useState<string | null>(workspace.blocks[0]?.id ?? null);
  const [tab, setTab] = useState<Tab>("storyboard");
  const [dirty, setDirty] = useState(false);
  const [focusSegmentId, setFocusSegmentId] = useState<string | null>(null);
  const [announcement, setAnnouncement] = useState("");
  const [aggregateBusy, setAggregateBusy] = useState(false);
  const [aggregateError, setAggregateError] = useState<string | null>(null);

  const selected = workspace.blocks.find((b) => b.id === selectedId) ?? workspace.blocks[0] ?? null;

  useEffect(() => {
    if (!workspace.blocks.some((b) => b.id === selectedId)) setSelectedId(workspace.blocks[0]?.id ?? null);
  }, [workspace.blocks, selectedId]);

  useEffect(() => {
    if (!dirty) return;
    const warn = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  const confirmDiscard = useCallback(
    () => !dirty || window.confirm("Há alterações não salvas. Descartar e continuar?"),
    [dirty],
  );

  const selectBlock = useCallback(
    (blockId: string) => {
      if (blockId === selected?.id) return;
      if (!confirmDiscard()) return;
      setDirty(false);
      setSelectedId(blockId);
      const block = workspace.blocks.find((b) => b.id === blockId);
      if (block) player.seekTo(block.source_start_us);
    },
    [confirmDiscard, player, selected?.id, workspace.blocks],
  );

  const changeTab = (next: Tab) => {
    if (next === tab || !confirmDiscard()) return;
    setDirty(false);
    setTab(next);
  };

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      const target = event.target as HTMLElement | null;
      const typing = target?.closest("input, textarea, select, [contenteditable='true']") != null;
      if (event.altKey && (event.key === "ArrowDown" || event.key === "ArrowUp") && tab === "storyboard") {
        const index = workspace.blocks.findIndex((b) => b.id === selected?.id);
        const next = workspace.blocks[index + (event.key === "ArrowDown" ? 1 : -1)];
        if (next) {
          event.preventDefault();
          selectBlock(next.id);
        }
      } else if (event.key === " " && !typing && !target?.closest("button, a, video, [role='option'], summary, label")) {
        event.preventDefault();
        player.togglePlay();
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [player, selectBlock, selected?.id, tab, workspace.blocks]);

  const toastTimer = useRef<number | undefined>(undefined);
  const announce = useCallback((message: string) => {
    setAnnouncement("");
    window.clearTimeout(toastTimer.current);
    window.setTimeout(() => setAnnouncement(message), 30);
    toastTimer.current = window.setTimeout(() => setAnnouncement(""), 4500);
  }, []);
  useEffect(() => () => window.clearTimeout(toastTimer.current), []);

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
      announce(`${what}: decisão registrada na revisão ${review.revision}.`);
      await reload();
    } catch (failure) {
      setAggregateError(errorMessage(failure));
    } finally {
      setAggregateBusy(false);
    }
  }

  function onTabKey(event: ReactKeyboardEvent<HTMLDivElement>) {
    const index = TABS.findIndex((t) => t.id === tab);
    const delta = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
    if (!delta) return;
    const next = TABS[(index + delta + TABS.length) % TABS.length];
    if (next) {
      changeTab(next.id);
      document.getElementById(`tab-${next.id}`)?.focus();
    }
  }

  const project = workspace.project;
  const notes = workspace.imports.flatMap((item) => item.notes);
  const importDiagnostics = workspace.imports.flatMap((item) => item.diagnostics).filter((d) => d.level !== "info");

  return (
    <div className="workbench">
      <header className="wb-header">
        <div className="wb-header__title">
          <button type="button" className="link-button" onClick={() => confirmDiscard() && onBack()}>
            ← Projetos
          </button>
          <h1>{project.name}</h1>
          <span className="muted small">
            {project.language} · {project.aspect_ratio}
            {project.duration_us ? ` · ${formatSeconds(project.duration_us, 1)} s` : ""} · {project.block_count} blocos ·{" "}
            {project.segment_count} falas · {project.frame_count} frames
          </span>
          {reloading && <span className="muted small" role="status"> · atualizando…</span>}
        </div>
        <div className="wb-header__actions">
          {diagnostics && <span className="muted small">Revisor: {diagnostics.reviewer_name}</span>}
          <details className="menu">
            <summary className="button button--quiet">Exportar ▾</summary>
            <div className="menu__panel">
              {dirty && <p className="note note--warning small">Há alterações não salvas: elas não entram na exportação.</p>}
              <a href={urls.export(project.id, "storyboard.json")} download>
                Storyboard (JSON, IDs e µs)
              </a>
              <a href={urls.export(project.id, "storyboard.md")} download>
                Storyboard (Markdown)
              </a>
              <a href={urls.export(project.id, "transcript.srt")} download>
                Transcrição (SRT, cada fala uma vez)
              </a>
              <a href={urls.export(project.id, "review-package.zip")} download>
                Pacote de revisão (.zip com frames e vídeo)
              </a>
            </div>
          </details>
        </div>
      </header>

      {notes.length > 0 && (
        <details className="provenance">
          <summary>
            <span aria-hidden="true">ⓘ </span>
            Origem e incertezas: {workspace.blocks.length} blocos aproximados · {workspace.segments.length} falas
            automáticas · {workspace.frames.length} frames observados (não são imagens-âncora)
          </summary>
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
        </details>
      )}

      <Timeline workspace={workspace} selectedBlockId={selected?.id ?? null} onSelectBlock={selectBlock} />

      <div className="wb-grid">
        <aside className="wb-player">
          <VideoReview workspace={workspace} diagnostics={diagnostics} selectedBlock={selected} onReload={reload} />
          <h2 className="section-title">Frames observados</h2>
          <FrameStrip frames={workspace.frames} selectedBlock={selected} />
          <ShortcutHelp />
        </aside>

        <main className="wb-main">
          <div className="tabs" role="tablist" aria-label="Áreas de revisão" onKeyDown={onTabKey}>
            {TABS.map((item) => (
              <button
                key={item.id}
                id={`tab-${item.id}`}
                type="button"
                role="tab"
                aria-selected={tab === item.id}
                aria-controls={`panel-${item.id}`}
                tabIndex={tab === item.id ? 0 : -1}
                className={`tabs__tab${tab === item.id ? " is-active" : ""}`}
                onClick={() => changeTab(item.id)}
              >
                {item.label}
              </button>
            ))}
          </div>
          {aggregateError && (
            <p className="note note--error" role="alert">
              {aggregateError}
            </p>
          )}

          {tab === "storyboard" && (
            <section id="panel-storyboard" role="tabpanel" aria-labelledby="tab-storyboard" className="panel">
              <AggregateStatus
                label="Storyboard"
                itemLabel="blocos"
                review={workspace.storyboard_review}
                busy={aggregateBusy}
                onApprove={() => void decideAggregate("storyboard", "approved")}
                onRevoke={() => void decideAggregate("storyboard", "revoked")}
              />
              <div className="wb-split">
                <BlockList workspace={workspace} selectedId={selected?.id ?? null} onSelect={selectBlock} />
                {selected ? (
                  <BlockDetails
                    key={selected.id}
                    workspace={workspace}
                    block={selected}
                    onDirtyChange={setDirty}
                    onChanged={onChanged}
                    onOpenSegment={(segmentId) => {
                      if (!confirmDiscard()) return;
                      setDirty(false);
                      setFocusSegmentId(segmentId);
                      setTab("transcricao");
                    }}
                    announce={announce}
                  />
                ) : (
                  <p className="muted">Selecione um bloco.</p>
                )}
              </div>
            </section>
          )}

          {tab === "transcricao" && (
            <section id="panel-transcricao" role="tabpanel" aria-labelledby="tab-transcricao" className="panel">
              <AggregateStatus
                label="Transcrição"
                itemLabel="falas"
                review={workspace.transcript_review}
                busy={aggregateBusy}
                onApprove={() => void decideAggregate("transcript", "approved")}
                onRevoke={() => void decideAggregate("transcript", "revoked")}
              />
              {workspace.segments.length === 0 ? (
                <p className="empty-state" role="status">
                  <strong>Transcrição pendente.</strong> O pacote não trouxe falas; acrescente manualmente abaixo ou
                  aguarde a etapa 3 (transcrição local com TVideo).
                </p>
              ) : null}
              <TranscriptEditor
                workspace={workspace}
                focusSegmentId={focusSegmentId}
                onDirtyChange={setDirty}
                onChanged={() => onChanged()}
                announce={announce}
              />
            </section>
          )}

          {tab === "historico" && (
            <section id="panel-historico" role="tabpanel" aria-labelledby="tab-historico" className="panel">
              <ProjectHistory
                projectId={project.id}
                stamp={`${project.storyboard_revision}-${project.transcript_revision}-${workspace.media.length}`}
              />
            </section>
          )}
        </main>
      </div>
      <div className="sr-only" aria-live="polite" data-testid="announcer">
        {announcement}
      </div>
      {announcement && (
        <div className="toast" role="status">
          {announcement}
        </div>
      )}
    </div>
  );
}

function ProjectHistory({ projectId, stamp }: { projectId: string; stamp: string }) {
  const history = useResource(() => api.projectHistory(projectId), `${projectId}:${stamp}`);
  if (history.loading && !history.data) return <p role="status">Carregando histórico…</p>;
  if (history.error) return <p className="note note--error">{errorMessage(history.error)}</p>;
  const entries = history.data ?? [];
  if (entries.length === 0) return <p className="muted">Sem eventos registrados.</p>;
  return (
    <ol className="project-history">
      {entries.map((entry) => (
        <li key={entry.id}>
          <span className="muted small mono">{formatDateTime(entry.created_at)}</span> · <span>{entry.summary}</span>{" "}
          <span className="muted small">({entry.actor})</span>
        </li>
      ))}
    </ol>
  );
}

function ShortcutHelp() {
  return (
    <details className="shortcuts">
      <summary>Atalhos de teclado</summary>
      <ul>
        <li>
          <kbd>↑</kbd>/<kbd>↓</kbd> na lista de blocos: anterior/próximo (busca o início no vídeo)
        </li>
        <li>
          <kbd>Alt</kbd>+<kbd>↑</kbd>/<kbd>↓</kbd>: trocar de bloco de qualquer lugar
        </li>
        <li>
          <kbd>Espaço</kbd> fora de campos: tocar/pausar
        </li>
        <li>
          <kbd>Ctrl</kbd>+<kbd>S</kbd>: salvar o bloco ou a fala em edição
        </li>
        <li>
          <kbd>←</kbd>/<kbd>→</kbd> nos frames e nas abas: navegar
        </li>
      </ul>
    </details>
  );
}
