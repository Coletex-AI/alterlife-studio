import { api } from "../api/client";
import type { CatalogItem, FlowTurnOverview, InfluencerHub, ProjectSummary, PublicationQueue } from "../api/types";
import { paths } from "../navigation";
import { groupProjects } from "./projectSeries";
import { isAuthoredProject } from "./nextStep";

export interface GoToResult {
  id: string;
  label: string;
  trail: string;
  to?: string;
  query?: string;
  search: string;
}

/** Mesmo vocabulário para nomes, sinônimos e consulta; “ep. 4” também acha “episódio 4”. */
export function normalizeSearch(text: string): string {
  return text.normalize("NFD").replace(/\p{M}/gu, "").toLocaleLowerCase("pt-BR")
    .replace(/\b(?:ep|episodios?)\b/g, "episodio").replace(/\bimagens\b/g, "imagem")
    .replace(/[^\p{L}\p{N}]+/gu, " ").trim();
}

function entry(id: string, label: string, trail: string, to: string | undefined, synonyms = "", query?: string): GoToResult {
  return { id, label, trail, to, query, search: normalizeSearch(`${label} ${trail} ${synonyms}`) };
}

export function frequentResults(projectId?: string): GoToResult[] {
  return [
    entry("approve", "Para aprovar", "Para aprovar", paths.inbox, "aprovação pendências revisar conferir"),
    entry("episode-new", "Novo episódio", "Séries › Novo episódio", paths.series, "criar episodio"),
    entry("influencers", "Influencers", "Influencers", paths.influencers, "influenciadores personagens ficha cadastro"),
    entry("flow", "Fila do Flow", projectId ? "Projeto atual › Fila do Flow" : "Escolher projeto › Fila do Flow", projectId ? paths.queue(projectId) : undefined, "fila geração espera", "fila"),
    entry("publication", "Publicação", "Publicação", paths.publication(), "publicar postar tiktok agenda"),
  ];
}

const AREAS = [
  ["Biblioteca", paths.library, "acervo cadastro personagens cenários objetos imagens fotos referências"],
  ["Ficha de influencer", paths.influencer, "influenciador persona"],
  ["Fila do Flow", paths.queue, "geração espera filas"],
  ["Roteiro", paths.script, "cenas falas texto"],
  ["Cena", paths.scene, "dirigir elenco"],
  ["História", paths.story, "sinopse narrativa"],
  ["Prompts", paths.prompts, "instruções geração"],
  ["Análise", paths.analysis, "leitura relatório"],
  ["Produção", paths.production, "montagem edição vídeo"],
  ["Esteira", paths.pipeline, "etapas percurso"],
  ["Estúdio", paths.project, "vídeo player revisão"],
  ["Publicação", paths.projectPublication, "publicar postar"],
] as const;

export function buildGoToIndex(projects: ProjectSummary[], publication: PublicationQueue | null, hub: InfluencerHub | null, catalog: CatalogItem[], turn: FlowTurnOverview | null): GoToResult[] {
  const results: GoToResult[] = [
    entry("series", "Séries", "Séries", paths.series, "projetos episódios"),
    entry("new", "Novo projeto", "Séries › Novo projeto", paths.newProject(), "criar história adaptação"),
    entry("settings", "Ajustes", "Ajustes", paths.environment, "configurações ambiente conexão"),
    entry("lab", "Laboratório", "Laboratório", paths.laboratory(), "ideias acervo mecanismos oficina"),
    entry("influencer-new", "Criar influencer", "Influencers › Criar influencer", paths.createInfluencer(), "cadastro novo influenciador"),
    entry("influencer-video", "Novo vídeo do influencer", "Influencers › Novo vídeo", paths.influencerVideo(), "movimentos"),
  ];
  for (const influencer of hub?.influencers ?? []) {
    const trail = `Influencers › ${influencer.entity_name}`;
    const keywords = `${influencer.project_name} ${influencer.niche}`;
    results.push(
      entry(`profile:${influencer.entity_id}`, `${influencer.entity_name} — Ficha`, `${trail} › Ficha`, paths.influencer(influencer.project_id, influencer.entity_id), keywords),
      entry(`register:${influencer.entity_id}`, `${influencer.entity_name} — Cadastro`, `${trail} › Cadastro`, paths.libraryItem(influencer.project_id, influencer.entity_id, "quem"), keywords),
      entry(`images:${influencer.entity_id}`, `${influencer.entity_name} — Imagens`, `${trail} › Imagens na Biblioteca`, paths.libraryItem(influencer.project_id, influencer.entity_id, "imagens"), `${keywords} foto rosto referência`),
    );
  }
  const groups = groupProjects(projects, publication);
  const trails = new Map<string, string>();
  for (const group of groups.series) {
    results.push(entry(`series:${group.name}`, group.name, `Séries › ${group.name}`, paths.seriesDetail(group.name), "série episódios"));
    for (const project of group.projects) trails.set(project.id, `Séries › ${group.name} › ${project.name}`);
  }
  const posts = new Map((publication?.series ?? []).flatMap(group => group.episodes.map(post => [post.project_id, post] as const)));
  for (const project of projects) {
    const trail = trails.get(project.id) ?? `Projetos › ${project.name}`;
    const post = posts.get(project.id);
    // A ficha da Publicação tem precedência; o nome continua pesquisável, como na página Séries.
    const episode = post ? `episodio ${post.draft.episode} ${post.draft.series}` : "";
    results.push(entry(`project:${project.id}`, project.name, trail, isAuthoredProject(project) ? paths.script(project.id) : paths.project(project.id), `projeto ${episode}`));
    for (const [label, path, synonyms] of AREAS) {
      results.push(entry(`area:${project.id}:${label}`, label, `${trail} › ${label}`, path(project.id), `${synonyms} ${episode}`));
    }
  }
  for (const item of catalog) {
    const trail = `${item.project_name} › Biblioteca › ${item.name}`;
    const kind = { character: "personagem cadastro ficha", setting: "cenário ambiente local", prop: "objeto acessório" }[item.kind];
    results.push(
      entry(`entity:${item.entity_id}`, item.name, trail, paths.libraryItem(item.project_id, item.entity_id, "quem"), `${kind} ${item.variants.join(" ")}`),
      entry(`library-images:${item.entity_id}`, `${item.name} — Imagens`, `${trail} › Imagens`, paths.libraryItem(item.project_id, item.entity_id, "imagens"), "fotos referências aparência"),
    );
  }
  for (const queue of [turn?.active, ...(turn?.waiting ?? [])]) {
    if (!queue) continue;
    results.push(entry(`queue:${queue.run_id}`, `${queue.export_code} — ${queue.status_label}`, `${queue.project_name} › Fila do Flow › ${queue.export_code}`, paths.queue(queue.project_id), `fila ${queue.source_label}`));
  }
  return results;
}

export function searchGoTo(index: GoToResult[], query: string): GoToResult[] {
  const normalized = normalizeSearch(query);
  const words = normalized.split(" ").filter(Boolean);
  if (!words.length) return index;
  return index.filter(result => words.every(word => /^\d+$/.test(word)
    ? result.search.split(" ").includes(word) : result.search.includes(word)))
    .map((result, order) => ({ result, order, score: normalizeSearch(result.label) === normalized ? 0 : normalizeSearch(result.label).startsWith(normalized) ? 1 : 2 }))
    .sort((a, b) => a.score - b.score || a.order - b.order).map(({ result }) => result);
}

/** Cinco GET existentes, uma vez por abertura, nunca por tecla. Falha parcial não esconde o restante. */
export async function loadGoToIndex(): Promise<{ results: GoToResult[]; unavailable: string[] }> {
  const [projects, publication, hub, catalog, turn] = await Promise.allSettled([
    api.listProjects(), api.publicationQueue(), api.influencerHub(), api.libraryCatalog(), api.flowTurn(),
  ]);
  const sources = ["Projetos", "Séries da Publicação", "Influencers", "Biblioteca", "Filas"];
  return {
    results: buildGoToIndex(projects.status === "fulfilled" ? projects.value : [], publication.status === "fulfilled" ? publication.value : null,
      hub.status === "fulfilled" ? hub.value : null, catalog.status === "fulfilled" ? catalog.value : [], turn.status === "fulfilled" ? turn.value : null),
    unavailable: [projects, publication, hub, catalog, turn].flatMap((result, i) => result.status === "rejected" ? [sources[i]!] : []),
  };
}
