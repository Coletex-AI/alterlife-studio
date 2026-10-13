import { useEffect, useState } from "react";
import { ArrowRight, Clapperboard, Film, LoaderCircle, RefreshCw } from "lucide-react";
import { api, errorMessage, urls } from "../api/client";
import type { JobView, PackageView, ProjectSummary, PublicationView } from "../api/types";
import { JobProgress, isActive } from "../components/JobProgress";
import { NavLink, parseHash, paths } from "../navigation";
import { Button, Callout } from "../components/ui";
import { ArchiveButton } from "../components/ArchiveButton";
import { isAuthoredProject } from "../lib/nextStep";
import { episodeProgress, groupProjects, hasFinalVideo, publicationByProject, seriesCover, type ProjectGroup } from "../lib/projectSeries";
import { useResource } from "../lib/useResource";
import { NewEpisode } from "./newProject/NewEpisode";

interface Props {
  onOpen: (projectId: string) => void;
}

// Organização local (só deste navegador): ensaios e testes ficam recolhidos; "Mostrar nos Avulsos" devolve. Arquivar de
// verdade (T67) é no servidor: sai da lista em todo navegador e aparece em Mais → Arquivados.
const ARCHIVE_KEY = "alterlife.series.archive";

function readArchive(): Record<string, boolean> {
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(ARCHIVE_KEY) ?? "{}");
    if (saved && typeof saved === "object" && !Array.isArray(saved)) {
      return Object.fromEntries(Object.entries(saved).filter(([, value]) => typeof value === "boolean"));
    }
  } catch { /* Sem armazenamento: a organização funciona nesta aba. */ }
  return {};
}
export function Projects({ onOpen }: Props) {
  const projects = useResource(() => api.listProjects(), "projects");
  const packages = useResource(() => api.listPackages(), "packages");
  const jobs = useResource(() => api.listJobs({ limit: 20 }), "tarefas");
  const publication = useResource(() => api.publicationQueue(), "projects:publication");
  const [hash, setHash] = useState(window.location.hash);
  const [archive, setArchive] = useState(readArchive);
  const [showFailed, setShowFailed] = useState(false);
  useEffect(() => {
    const changed = () => setHash(window.location.hash);
    window.addEventListener("hashchange", changed);
    return () => window.removeEventListener("hashchange", changed);
  }, []);
  const list = projects.data ?? [];
  const groups = groupProjects(list, publication.data);
  const posts = publicationByProject(publication.data);
  const route = parseHash(hash);
  const seriesName = route.page === "projects" ? route.seriesName : undefined;
  const selected = groups.series.find(group => group.name.toLocaleLowerCase("pt-BR") === seriesName?.toLocaleLowerCase("pt-BR"));
  const singles = [...groups.singles.filter(project => !archive[project.id]), ...groups.trials.filter(project => archive[project.id] === false)];
  const archived = [...groups.trials.filter(project => archive[project.id] !== false), ...groups.singles.filter(project => archive[project.id])];
  function showInSingles(id: string) {
    const next = { ...archive, [id]: false };
    setArchive(next);
    try { localStorage.setItem(ARCHIVE_KEY, JSON.stringify(next)); } catch { /* Escolha em memória nesta aba. */ }
  }
  // Tarefas para acompanhar: em andamento ou interrompidas/falhas recentes que ainda não viraram projeto.
  // Só as tarefas que viram projeto (importar vídeo/link, analisar) e estão rodando. Tarefas do Laboratório, trocas e
  // renders vivem nas próprias páginas; falhas antigas viram uma linha só (Coletex, 12/10: "poluiu demais").
  const SERIES_JOBS = new Set(["import_url", "import_file", "analyze"]);
  const ofSeries = (jobs.data ?? []).filter((job) => SERIES_JOBS.has(job.kind));
  const pending = ofSeries.filter((job) => isActive(job));
  const failedImports = ofSeries.filter((job) => (job.status === "interrupted" || job.status === "failed") && !job.outputs.project_id);
  const runningByProject = new Map<string, JobView>(
    (jobs.data ?? []).filter((job) => isActive(job) && job.project_id).map((job) => [job.project_id!, job]),
  );

  return (
    <div className="page">
      {/* Foco por página (Coletex, 12/10): Séries mostra só séries. Decisões ficam em Para aprovar (número no topo);
          postar fica em Publicação; o estado do Flow fica no selo do topo. */}
      <section className="brand-hero" aria-label="Dramatika Studio">
        <img
          src="/dramatika-marca-240.png"
          srcSet="/dramatika-marca-240.png 1x, /dramatika-marca-480.png 2x"
          alt="Dramatika Studio — Crie a história. Dirija cada detalhe."
          width={190}
          height={190}
        />
      </section>
      <header className="page-header">
        <div>
          {seriesName && <NavLink to={paths.series} className="series-back">Voltar para Séries</NavLink>}
          <h1>{selected?.name ?? (seriesName ? "Série não encontrada" : "Séries")}</h1>
          <p className="page-header__lead">{seriesName ? "Escolha um episódio para continuar. Roteiro · cenas · pronto · postado." : "Uma capa por história. Abra uma série para ver seus episódios."}</p>
        </div>
      </header>
      {!seriesName && <NewEpisode />}

      {failedImports.length > 0 && pending.length === 0 && (
        <p className="ws-meta-note" data-testid="series-import-failures">
          {failedImports.length === 1 ? "1 importação de vídeo não terminou" : `${failedImports.length} importações de vídeo não terminaram`}.{" "}
          <button type="button" className="link-button" onClick={() => setShowFailed((v) => !v)}>{showFailed ? "Esconder" : "Ver"}</button>
        </p>
      )}
      {(pending.length > 0 || (showFailed && failedImports.length > 0)) && (
        <section className="tasks" aria-labelledby="tasks-title">
          <h2 id="tasks-title" className="tasks__title">
            Importando agora
          </h2>
          <div className="tasks__list">
            {[...pending, ...(showFailed ? failedImports : [])].map((job) => (
              <JobProgress
                key={job.id}
                jobId={job.id}
                initial={job}
                compact
                onOpenProject={onOpen}
                onSettled={() => void Promise.all([projects.reload(), jobs.reload()])}
              />
            ))}
          </div>
        </section>
      )}

      {projects.loading && !projects.data ? (
        <div className="project-grid" aria-busy="true">
          <p className="sr-only" role="status">
            Carregando projetos…
          </p>
          {[0, 1].map((key) => (
            <div key={key} className="project-card project-card--skeleton" aria-hidden="true" />
          ))}
        </div>
      ) : projects.error && !projects.data ? (
        <Callout tone="error" title="Não foi possível carregar os projetos." role="alert">
          <p>{errorMessage(projects.error)}</p>
          <Button size="sm" icon={RefreshCw} onClick={() => void projects.reload()}>
            Tentar de novo
          </Button>
        </Callout>
      ) : list.length === 0 ? (
        <Welcome packages={packages.data ?? []} />
      ) : (
        <div className="project-groups">
          {!!publication.error && (
            <Callout tone="warning" title="Não foi possível consultar as séries da Publicação.">
              <p>{errorMessage(publication.error)} Os projetos continuam disponíveis, agrupados pelo nome.</p>
              <Button size="sm" icon={RefreshCw} onClick={() => void publication.reload()}>Tentar de novo</Button>
            </Callout>
          )}
          {seriesName ? selected ? (
            <section className="project-group" aria-label={selected.name}>
              <p className="muted">{selected.projects.length} episódios · {publication.data ? `${selected.projects.filter(project => hasFinalVideo(posts.get(project.id))).length} com vídeo` : "vídeos não conferidos"}</p>
              <NewEpisode sourceProjectId={selected.projects.at(-1)?.id} />
              <ProjectCards projects={selected.projects} runningByProject={runningByProject} posts={posts} onArchived={() => void projects.reload()} />
            </section>
          ) : (
            <Callout tone="warning" title="Esta série não está na lista atual.">
              <p>{seriesName} — volte para Séries ou tente atualizar a lista no topo.</p>
            </Callout>
          ) : <>
            <ul className="series-grid">
              {groups.series.map(group => <SeriesCard key={group.name} group={group} posts={posts} publicationKnown={Boolean(publication.data)} />)}
            </ul>
            {!groups.series.length && <p className="muted">Nenhuma série identificada. Seus projetos estão abaixo.</p>}
            <section className="project-group" aria-labelledby="singles-title">
              <h2 id="singles-title">Avulsos <span className="project-group__count">{singles.length}</span></h2>
              {singles.length ? <ProjectCards projects={singles} runningByProject={runningByProject} posts={posts} onArchived={() => void projects.reload()} /> : <p className="muted">Nenhum projeto avulso.</p>}
            </section>
            <details className="project-group project-group--trials">
              <summary>Ensaios e testes <span className="project-group__count">{archived.length}</span></summary>
              <p className="muted">Recolhidos neste navegador. “Mostrar nos Avulsos” devolve aqui; “Arquivar” tira de todas as listas (Mais → Arquivados). Nada é apagado.</p>
              {archived.length ? <ProjectCards projects={archived} runningByProject={runningByProject} posts={posts} onArchived={() => void projects.reload()} onShowInSingles={showInSingles} /> : <p className="muted">Nenhum ensaio recolhido.</p>}
            </details>
          </>}
        </div>
      )}
    </div>
  );
}


function Welcome({ packages }: { packages: PackageView[] }) {
  const pilot = packages.find((pkg) => pkg.readable && pkg.imported_projects.length === 0) ?? packages[0];
  return <section className="welcome" aria-labelledby="welcome-title">
    <div className="welcome__intro">
      <h2 id="welcome-title">Comece sua história</h2>
      <p>Você ainda não tem projetos. {pilot ? "Abra o piloto para conferir suas cenas e falas, ou comece com um vídeo do computador ou um link público." : "Comece sua história, traga um vídeo do computador ou use um link público."}</p>
      <div className="welcome__actions">
        <NavLink to={paths.newProject({ packageId: pilot?.package_id })} className="btn btn--primary">
          <ArrowRight aria-hidden="true" size={16} strokeWidth={2} />
          <span>{pilot ? "Importar o piloto" : "Começar um projeto"}</span>
        </NavLink>
      </div>
    </div>
  </section>;
}

function Cover({ project, post }: { project?: ProjectSummary; post?: PublicationView }) {
  const [failed, setFailed] = useState(false);
  useEffect(() => setFailed(false), [project?.cover_frame_id]);
  return <div className="series-cover" aria-hidden="true">
    {project?.cover_frame_id && !failed
      ? <img src={urls.asset(project.cover_frame_id)} alt="" loading="lazy" onError={() => setFailed(true)} />
      : project && post && hasFinalVideo(post)
        ? <FinalCover key={`${project.id}:${post.revision}:${post.file?.path}`} projectId={project.id} post={post} />
        : <><Film size={28} strokeWidth={1.5} /><span>Sem capa</span></>}
  </div>;
}

function FinalCover({ projectId, post }: { projectId: string; post: PublicationView }) {
  const [failed, setFailed] = useState(false);
  const [ready, setReady] = useState(false);
  const file = post.file!;
  const source = useResource(async () => {
    const name = file.path.split(/[\\/]/).at(-1);
    if (file.kind === "edicao_pro") {
      const editing = await api.editing(projectId);
      const render = editing.renders.find(item => item.file_ok && item.file_name === name && (!file.sha256 || item.sha256 === file.sha256));
      if (render) return urls.editRenderFile(render.id, "video");
    } else {
      const timeline = await api.getTimeline(projectId);
      const output = timeline.outputs.find(item => (item.kind === "final_mp4" || item.kind === "segment_final_mp4") && item.file_name === name && (!file.sha256 || item.sha256 === file.sha256));
      if (output) return urls.assemblyOutput(output.id);
    }
    // Finais importados prontos têm uma URL própria; nenhum caminho local vai para o navegador.
    return post.status === "pronto_para_postar"
      ? `/api/projects/${encodeURIComponent(projectId)}/publicacao/arquivo?expected_revision=${post.revision}`
      : null;
  }, `${projectId}:cover:${post.revision}`);
  if (failed || source.error || (!source.loading && !source.data)) return <><Film size={28} strokeWidth={1.5} /><span>Sem capa</span></>;
  return <>
    {!ready && <span>Carregando capa…</span>}
    {source.data && <video src={source.data} preload="metadata" muted playsInline tabIndex={-1} disablePictureInPicture
      style={{ visibility: ready ? "visible" : "hidden" }}
      onLoadedMetadata={event => {
        const video = event.currentTarget;
        video.currentTime = Math.min(Math.max(0.001, post.draft.cover_seconds), Math.max(0.001, video.duration - 0.05));
      }}
      onSeeked={() => setReady(true)} onError={() => setFailed(true)} />}
  </>;
}

function SeriesCard({ group, posts, publicationKnown }: { group: ProjectGroup; posts: Map<string, PublicationView>; publicationKnown: boolean }) {
  const latest = group.projects.at(-1)!;
  const latestPost = posts.get(latest.id);
  const number = latestPost?.draft.episode ?? /^.+?\s+—\s+Ep\.\s*(\d+)\b/i.exec(latest.name)?.[1];
  const cover = seriesCover(group, posts);
  return <li data-testid="series-card">
    <NavLink to={paths.seriesDetail(group.name)} className="series-card">
      <Cover project={cover} post={cover && posts.get(cover.id)} />
      <div className="series-card__body">
        <h2>{group.name}</h2>
        <p>{group.projects.length} episódios · {publicationKnown ? `${group.projects.filter(project => hasFinalVideo(posts.get(project.id))).length} com vídeo` : "vídeos não conferidos"}</p>
        <p className="muted">Último: {number ? `ep. ${number} · ` : ""}{latest.name}</p>
        <span className="series-card__open">Ver episódios <ArrowRight aria-hidden="true" size={16} /></span>
      </div>
    </NavLink>
  </li>;
}

function ProjectCards({ projects, runningByProject, posts, onArchived, onShowInSingles }: {
  projects: ProjectSummary[]; runningByProject: Map<string, JobView>; posts: Map<string, PublicationView>;
  onArchived: () => void; onShowInSingles?: (id: string) => void;
}) {
  return <ul className="episode-grid">{projects.map(project => (
    <ProjectCard key={project.id} project={project} running={runningByProject.get(project.id)} post={posts.get(project.id)} onArchived={onArchived} onShowInSingles={onShowInSingles} />
  ))}</ul>;
}

function ProjectCard({ project, running, post, onArchived, onShowInSingles }: {
  project: ProjectSummary; running?: JobView; post?: PublicationView;
  onArchived: () => void; onShowInSingles?: (id: string) => void;
}) {
  const step = episodeProgress(project, post);
  const authored = isAuthoredProject(project);
  return <li className="episode-card" data-testid="project-card">
    <NavLink to={authored ? paths.script(project.id) : paths.project(project.id)} className="episode-card__open">
      <Cover project={project} post={post} />
      <h3>{project.name}</h3>
      <span className={`episode-status episode-status--${step.status}`}>{step.status}</span>
      <span className="episode-card__destination"><Clapperboard aria-hidden="true" size={16} />{authored ? "Abrir episódio" : "Abrir estúdio"}</span>
    </NavLink>
    {running && <p className="project-card__running"><LoaderCircle aria-hidden="true" size={14} className="spin" /> Análise em andamento · {Math.round(running.progress * 100)}%</p>}
    <NavLink to={step.to} className="next-step"><ArrowRight aria-hidden="true" size={16} /><span><span className="next-step__label">Próximo passo: </span>{step.text}</span></NavLink>
    <div className="episode-card__actions">
      {onShowInSingles && <Button size="sm" variant="ghost" aria-label={`Mostrar ${project.name} nos Avulsos`} onClick={() => onShowInSingles(project.id)}>Mostrar nos Avulsos</Button>}
      <ArchiveButton kind="projeto" itemId={project.id} name={project.name} onArchived={onArchived} />
    </div>
  </li>;
}
