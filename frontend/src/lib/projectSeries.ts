import type { ProjectSummary, PublicationQueue } from "../api/types";

export interface ProjectGroup {
  name: string;
  projects: ProjectSummary[];
}

const names = new Intl.Collator("pt-BR", { numeric: true, sensitivity: "base" });
const episodeName = /^(.+?)\s+—\s+Ep\.\s*(\d+)\b/i;
const trialName = /\b(?:ensaios?|testes?|tests?)\b|\bpiloto\s+\d{6,}\b/i;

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
