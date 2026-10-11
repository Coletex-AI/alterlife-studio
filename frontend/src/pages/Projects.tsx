import { ArrowRight, BadgeCheck, CircleCheck, Clapperboard, Film, LoaderCircle, Package, RefreshCw } from "lucide-react";
import { api, errorMessage, urls } from "../api/client";
import type { JobView, PackageView, ProjectSummary } from "../api/types";
import { JobProgress, isActive } from "../components/JobProgress";
import { NavLink, paths } from "../navigation";
import { ReviewMeter } from "../components/ReviewStatus";
import { Button, Callout } from "../components/ui";
import { isAuthoredProject, nextStep } from "../lib/nextStep";
import { groupProjects } from "../lib/projectSeries";
import { formatDateTime, formatSeconds } from "../lib/time";
import { useResource } from "../lib/useResource";
import { NewEpisode } from "./newProject/NewEpisode";

interface Props {
  onOpen: (projectId: string) => void;
}

export function Projects({ onOpen }: Props) {
  const projects = useResource(() => api.listProjects(), "projects");
  const packages = useResource(() => api.listPackages(), "packages");
  const jobs = useResource(() => api.listJobs({ limit: 20 }), "tarefas");
  const publication = useResource(() => api.publicationQueue(), "projects:publication");
  const list = projects.data ?? [];
  const groups = groupProjects(list, publication.data);
  // Tarefas para acompanhar: em andamento ou interrompidas/falhas recentes que ainda não viraram projeto.
  const pending = (jobs.data ?? []).filter(
    (job) => isActive(job) || ((job.status === "interrupted" || job.status === "failed") && !job.outputs.project_id),
  );
  const runningByProject = new Map<string, JobView>(
    (jobs.data ?? []).filter((job) => isActive(job) && job.project_id).map((job) => [job.project_id!, job]),
  );

  return (
    <div className="page">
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
          <h1>Séries</h1>
          <p className="page-header__lead">Episódios por série, projetos avulsos e ensaios separados. Continue de onde parou.</p>
        </div>
      </header>
      <NewEpisode />

      {pending.length > 0 && (
        <section className="tasks" aria-labelledby="tasks-title">
          <h2 id="tasks-title" className="tasks__title">
            Tarefas em andamento
          </h2>
          <div className="tasks__list">
            {pending.map((job) => (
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
          {groups.series.map((group) => (
            <section className="project-group" key={group.name} aria-label={group.name}>
              <h2>{group.name} <span className="project-group__count">{group.projects.length} episódio(s)</span></h2>
              <NewEpisode sourceProjectId={group.projects.at(-1)?.id} />
              <ProjectCards projects={group.projects} runningByProject={runningByProject} />
            </section>
          ))}
          <section className="project-group" aria-labelledby="singles-title">
            <h2 id="singles-title">Avulsos <span className="project-group__count">{groups.singles.length}</span></h2>
            {groups.singles.length ? <ProjectCards projects={groups.singles} runningByProject={runningByProject} /> : <p className="muted">Nenhum projeto avulso.</p>}
          </section>
          <details className="project-group project-group--trials">
            <summary>Ensaios e testes <span className="project-group__count">{groups.trials.length}</span></summary>
            {groups.trials.length ? <ProjectCards projects={groups.trials} runningByProject={runningByProject} /> : <p className="muted">Nenhum ensaio ou teste.</p>}
          </details>
        </div>
      )}
    </div>
  );
}

function packageSummary(pkg: PackageView): string {
  return [
    pkg.duration_us ? `${formatSeconds(pkg.duration_us, 1)} s` : null,
    pkg.scene_count != null ? `${pkg.scene_count} blocos` : null,
    pkg.segment_count != null ? `${pkg.segment_count} falas` : null,
    pkg.frame_count != null ? `${pkg.frame_count} frames` : null,
  ]
    .filter(Boolean)
    .join(" · ");
}

function Welcome({ packages }: { packages: PackageView[] }) {
  const pilot = packages.find((pkg) => pkg.readable && pkg.imported_projects.length === 0) ?? packages[0];
  return (
    <section className="welcome" aria-labelledby="welcome-title">
      <div className="welcome__intro">
        <h2 id="welcome-title">Comece pelo piloto</h2>
        <p>
          Nenhum projeto ainda. O pacote do piloto já está na pasta do estúdio: em três passos você revisa os
          blocos e as falas do vídeo de referência. Também dá para começar por um vídeo do computador ou por um link
          público, em “Novo projeto”.
        </p>
        {pilot?.readable && (
          <p className="welcome__package">
            <Package aria-hidden="true" size={16} strokeWidth={2} />
            <span>
              Pacote encontrado: <span className="mono">{packageSummary(pilot)}</span>
            </span>
          </p>
        )}
        <div className="welcome__actions">
          <NavLink to={paths.newProject({ packageId: pilot?.package_id })} className="btn btn--primary">
            <ArrowRight aria-hidden="true" size={16} strokeWidth={2} />
            <span>{pilot ? "Importar o piloto" : "Começar um projeto"}</span>
          </NavLink>
        </div>
      </div>
      <ol className="flow-steps">
        <li className="flow-step">
          <span className="flow-step__icon" aria-hidden="true">
            <Package size={20} strokeWidth={1.75} />
          </span>
          <span className="flow-step__n">1</span>
          <strong>Importar</strong>
          <span>Traga o pacote: vídeo, frames observados, blocos e falas automáticas.</span>
        </li>
        <li className="flow-step">
          <span className="flow-step__icon" aria-hidden="true">
            <Film size={20} strokeWidth={1.75} />
          </span>
          <span className="flow-step__n">2</span>
          <strong>Revisar</strong>
          <span>Assista, ajuste os limites dos blocos, corrija as falas e escolha os frames.</span>
        </li>
        <li className="flow-step">
          <span className="flow-step__icon" aria-hidden="true">
            <BadgeCheck size={20} strokeWidth={1.75} />
          </span>
          <span className="flow-step__n">3</span>
          <strong>Aprovar e exportar</strong>
          <span>Cada aprovação vale para a revisão exata. Exporte JSON, Markdown, SRT ou o pacote.</span>
        </li>
      </ol>
    </section>
  );
}

function ProjectCards({ projects, runningByProject }: { projects: ProjectSummary[]; runningByProject: Map<string, JobView> }) {
  return <ul className="project-grid">{projects.map((project) => (
    <ProjectCard key={project.id} project={project} running={runningByProject.get(project.id)} />
  ))}</ul>;
}

function ProjectCard({ project, running }: { project: ProjectSummary; running?: JobView }) {
  const step = nextStep(project);
  const authored = isAuthoredProject(project);
  const meta = [
    project.duration_us ? `${formatSeconds(project.duration_us, 1)} s` : "sem mídia",
    project.aspect_ratio,
    project.language,
  ].join(" · ");
  return (
    <li className="project-card" data-testid="project-card">
      <div className="project-card__cover" aria-hidden="true">
        {project.cover_frame_id ? (
          <img src={urls.asset(project.cover_frame_id)} alt="" width={96} height={170} />
        ) : (
          <Film size={28} strokeWidth={1.5} />
        )}
      </div>
      <div className="project-card__body">
        <h3 className="project-card__title">{project.name}</h3>
        <p className="project-card__meta">
          {meta} · atualizado em {formatDateTime(project.updated_at)}
        </p>
        {!authored && project.block_count > 0 && (
          <div className="project-card__progress">
            <span className="project-card__label">Storyboard</span>
            <ReviewMeter counts={project.storyboard_counts} total={project.block_count} itemLabel="blocos" />
          </div>
        )}
        {!authored && project.segment_count > 0 && (
          <div className="project-card__progress">
            <span className="project-card__label">Transcrição</span>
            <ReviewMeter counts={project.transcript_counts} total={project.segment_count} itemLabel="falas" feminine />
          </div>
        )}
        {running && (
          <p className="project-card__running">
            <LoaderCircle aria-hidden="true" size={14} strokeWidth={2.25} className="spin" /> Análise em andamento ·{" "}
            <span className="mono">{Math.round(running.progress * 100)}%</span>
          </p>
        )}
        <p className={`next-step${step.done ? " next-step--done" : ""}`}>
          {step.done ? (
            <CircleCheck aria-hidden="true" size={16} strokeWidth={2} />
          ) : (
            <ArrowRight aria-hidden="true" size={16} strokeWidth={2} />
          )}
          <span>
            <span className="next-step__label">Próximo passo: </span>
            {step.text}
          </span>
        </p>
        <div className="project-card__actions">
          <NavLink to={authored ? paths.script(project.id) : paths.project(project.id)} className="btn btn--primary">
            <Clapperboard aria-hidden="true" size={16} strokeWidth={2} />
            {authored ? "Abrir episódio" : "Abrir estúdio"}
          </NavLink>
        </div>
      </div>
    </li>
  );
}
