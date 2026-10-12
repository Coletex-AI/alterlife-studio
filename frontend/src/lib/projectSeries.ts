import type { ProjectSummary, PublicationQueue, PublicationView } from "../api/types";
import { isAuthoredProject, nextStep } from "./nextStep";
import { paths } from "../navigation";

export interface ProjectGroup {
  name: string;
  projects: ProjectSummary[];
}

const names = new Intl.Collator("pt-BR", { numeric: true, sensitivity: "base" });
const episodeName = /^(.+?)\s+—\s+Ep\.\s*(\d+)\b/i;
const trialName = /\b(?:ensaios?|testes?|tests?)\b|\bpiloto\s+\d{6,}\b/i;
const influencerHomeName = /^influencers?(?:\s*[—–-]\s*candidatos)?$/i;

/** A ficha da Publicação prevalece sobre o nome; sem ficha, o nome é só uma classificação de leitura. */
export function groupProjects(projects: ProjectSummary[], queue: PublicationQueue | null) {
  const publications = new Map<string, { series: string; episode: number }>();
  for (const group of queue?.series ?? []) {
    for (const post of group.episodes) {
      const series = post.draft.series.trim();
      if (series) publications.set(post.project_id, { series, episode: post.draft.episode });
    }
  }
  const series = new Map<string, { name: string; episodes: { project: ProjectSummary; number?: number }[] }>();
  const singles: ProjectSummary[] = [];
  const trials: ProjectSummary[] = [];
  for (const project of projects) {
    // O projeto de cadastro já tem destino próprio em Influencers; não é uma obra/episódio.
    if (influencerHomeName.test(project.name.trim())) continue;
    const post = publications.get(project.id);
    const match = episodeName.exec(project.name);
    const name = post?.series ?? match?.[1]?.trim();
    if (name) {
      const key = name.toLocaleLowerCase("pt-BR");
      let group = series.get(key);
      if (!group) {
        group = { name, episodes: [] };
        series.set(key, group);
      }
      group.episodes.push({ project, number: post?.episode ?? (match ? Number(match[2]) : undefined) });
    } else if (trialName.test(project.name)) {
      trials.push(project);
    } else {
      singles.push(project);
    }
  }
  return {
    series: [...series.values()].sort((a, b) => names.compare(a.name, b.name)).map((group): ProjectGroup => ({
      name: group.name,
      projects: group.episodes.sort((a, b) => (a.number ?? Infinity) - (b.number ?? Infinity) || names.compare(a.project.name, b.project.name)).map((entry) => entry.project),
    })),
    singles,
    trials,
  };
}

export function publicationByProject(queue: PublicationQueue | null) {
  return new Map((queue?.series ?? []).flatMap(group => group.episodes).map(post => [post.project_id, post]));
}

/** Vídeo de origem não comprova que o episódio tem um final exportado. */
export function hasFinalVideo(post?: PublicationView): boolean {
  return post?.file?.available === true;
}

export function seriesCover(group: ProjectGroup, posts: Map<string, PublicationView>): ProjectSummary | undefined {
  const covered = group.projects.filter(project => project.cover_frame_id);
  const finals = group.projects.filter(project => hasFinalVideo(posts.get(project.id)));
  return (finals.length ? finals : covered).reduce<ProjectSummary | undefined>((latest, project) => {
    const timestamp = finals.length ? posts.get(project.id)!.updated_at : project.updated_at;
    const previous = latest && (finals.length ? posts.get(latest.id)!.updated_at : latest.updated_at);
    return !previous || timestamp > previous ? project : latest;
  }, undefined);
}

export function episodeProgress(project: ProjectSummary, post?: PublicationView) {
  if (post?.status === "postado") return { status: "postado", text: "Acompanhar a publicação", to: paths.projectPublication(project.id) };
  if (post?.status === "pronto_para_postar") return {
    status: "pronto", text: hasFinalVideo(post) ? "Postar o episódio" : "Conferir o arquivo da publicação", to: paths.projectPublication(project.id),
  };
  if (hasFinalVideo(post)) return { status: "pronto", text: "Conferir e preparar a publicação", to: paths.projectPublication(project.id) };
  return {
    status: isAuthoredProject(project) && project.block_count > 0 ? "cenas" : "roteiro",
    text: nextStep(project).text,
    to: isAuthoredProject(project) ? paths.script(project.id) : paths.project(project.id),
  };
}
