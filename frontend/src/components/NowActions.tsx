import { api, type EpisodeView } from "../api/client";
import type { AgentRequest } from "../api/agentRequests";
import type { PendingDecisions } from "../api/caixa";
import type { BridgeStatus, InfluencerHub, ProjectSummary, PublicationQueue } from "../api/types";
import { groupProjects } from "../lib/projectSeries";
import { isAuthoredProject } from "../lib/nextStep";
import { useResource, type Resource } from "../lib/useResource";
import { NavLink, paths, useNavigation } from "../navigation";
import { Button } from "./ui";
import { showDestination, type DestinationTarget } from "./ShowDestination";

export interface NowCard {
  id: string;
  title: string;
  reason: string;
  action: string;
  to: string;
  target: DestinationTarget;
  steps?: string[];
}
export interface NowSnapshot {
  bridge: BridgeStatus | null;
  pending: PendingDecisions | null;
  hub: InfluencerHub | null;
  episodes: { project: ProjectSummary; state: EpisodeView }[];
  requests: { entityId: string; requests: AgentRequest[] }[];
  unavailable: string[];
}
const STAGES: Record<string, string> = {
  preparo: "preparar o episódio", roteiro: "conferir o roteiro", objetos: "conferir personagens e cenários",
  quadros: "preparar as imagens", identidade: "conferir a aparência", videos: "preparar os vídeos",
  revisao: "conferir os vídeos", final: "montar o vídeo", edicao: "editar o vídeo",
};
const GATES: Record<string, string> = {
  quadros: "Confirmar aprovação dos quadros A", videos: "Confirmar aprovação dos vídeos", postar: "Confirmar pronto para postar",
};

export function nowCards(snapshot: NowSnapshot, projects: ProjectSummary[], publication: PublicationQueue | null): NowCard[] {
  const cards: NowCard[] = [];
  // U04 não está nesta base: a conexão existente fica na fila de um projeto.
  const flowTo = projects[0] ? paths.queue(projects[0].id) : paths.flowProjects;
  const flowTarget = (text: string, scopeText?: string): DestinationTarget => projects[0]
    ? { selector: ".flow-connection button", text, scopeText }
    : { selector: ".app-content a.btn", text: "Ver séries e projetos" };
  for (const request of snapshot.bridge?.requests ?? []) cards.push({
    id: `authorization:${request.id}`, title: `A extensão do Flow pede autorização (código ${request.check_code})`,
    reason: "Você só deve autorizar se pediu a conexão e vê o mesmo código na extensão.", action: "Autorizar", to: flowTo,
    target: flowTarget("Autorizar esta extensão", request.check_code),
  });
  if (snapshot.bridge && !snapshot.bridge.links.some(link => link.online && link.role !== "gemini") && !snapshot.bridge.requests.length) cards.push({
    id: "connection", title: "Flow desconectado", reason: "Você precisa conectar a extensão para acompanhar os vídeos no Estúdio.",
    action: "Como conectar", to: flowTo, target: flowTarget("Vincular por código"),
    steps: ["Abra a extensão AlterLife Flow no navegador.", "Clique em Conectar ao Estúdio.", "Confira o código e autorize no Estúdio."],
  });
  if (snapshot.pending && snapshot.pending.total > 0) cards.push({
    id: "approval", title: `${snapshot.pending.total} ${snapshot.pending.total === 1 ? "coisa para aprovar" : "coisas para aprovar"}`,
    reason: "Você pode conferir as decisões pendentes em um só lugar.", action: "Para aprovar", to: paths.inbox,
    target: { selector: ".inbox-groups a.btn", text: "Abrir" },
  });
  const posts = publication?.series.flatMap(series => series.episodes) ?? [];
  const published = new Set(posts.filter(post => post.status === "postado").map(post => post.project_id));
  const ready = new Map(posts.filter(post => post.status === "pronto_para_postar").map(post => [post.project_id, post.project_name]));
  for (const { project, state } of snapshot.episodes) {
    if (published.has(project.id) || ready.has(project.id)) continue;
    if (state.status === "pronto_para_postar") { ready.set(project.id, project.name); continue; }
    if (!state.waiting) continue;
    cards.push({ id: `episode:${project.id}`, title: `${project.name} está parado em ${STAGES[state.stage] ?? "continuar a preparação"}`,
      reason: "Você precisa conferir o próximo passo antes de continuar.", action: "Continuar",
      to: state.waiting.code === "roteiro_nao_aprovado" ? paths.script(project.id) : paths.production(project.id),
      target: state.waiting.code === "roteiro_nao_aprovado"
        ? { selector: '[data-testid="authored-script"] button', text: "Aprovar a revisão" }
        : { selector: ".app-content button", text: GATES[state.waiting.gate ?? ""] ?? "Registrar teto no projeto" },
    });
  }
  for (const [id, name] of ready) cards.push({ id: `publication:${id}`, title: `${name} pronto para postar`,
    reason: "Você pode abrir o registro e conferir o que falta para publicar.", action: "Publicação", to: paths.projectPublication(id),
    target: { selector: ".app-content button", text: "Registrar como postado no TikTok" },
  });
  for (const influencer of snapshot.hub?.influencers ?? []) {
    const requests = snapshot.requests.find(item => item.entityId === influencer.entity_id)?.requests ?? [];
    if (!influencer.ready && requests.some(request => request.state === "respondido")) cards.push({
      id: `response:${influencer.entity_id}`, title: `A ficha de ${influencer.entity_name} recebeu uma resposta`,
      reason: "Você pode conferir a ficha preparada pelo assistente antes de aprovar.", action: "Ver ficha",
      to: paths.influencer(influencer.project_id, influencer.entity_id), target: { selector: ".app-content button", text: "Aprovar ficha" },
    });
    if (influencer.ready && influencer.videos === 0) cards.push({ id: `video:${influencer.entity_id}`, title: `${influencer.entity_name} pronto para o 1º vídeo`,
      reason: "Você já tem a ficha aprovada; agora pode escolher um vídeo de movimento.", action: "Novo vídeo",
      to: paths.influencerVideo({ projectId: influencer.project_id, entityId: influencer.entity_id }), target: { selector: '[data-testid="video-next-2"]' },
    });
  }
  return cards.slice(0, 5);
}

async function loadSnapshot(projects: ProjectSummary[], publication: PublicationQueue | null): Promise<NowSnapshot> {
  const unavailable: string[] = [];
  async function read<T>(name: string, load: () => Promise<T>): Promise<T | null> {
    try { return await load(); } catch { unavailable.push(name); return null; }
  }
  const groups = groupProjects(projects, publication);
  const candidates = groups.series.flatMap(group => group.projects).filter(isAuthoredProject);
  const [bridge, pending, hub, episodes] = await Promise.all([
    read("conexão do Flow", api.bridgeStatus), read("aprovações", api.pendingDecisions), read("influencers", api.influencerHub),
    Promise.all(candidates.map(async project => ({ project, state: await read(project.name, () => api.getEpisode(project.id)) }))),
  ]);
  const requests = await Promise.all((hub?.influencers.filter(item => !item.ready) ?? []).map(async item => ({
    entityId: item.entity_id, requests: await read(`ficha de ${item.entity_name}`, () => api.agentRequests(item.entity_id)) ?? [],
  })));
  return { bridge, pending, hub, episodes: episodes.filter((item): item is { project: ProjectSummary; state: EpisodeView } => item.state !== null), requests, unavailable };
}

export function NowActions({ projects, publication }: { projects: Resource<ProjectSummary[]>; publication: Resource<PublicationQueue> }) {
  const key = JSON.stringify([projects.data, publication.data]);
  const snapshot = useResource(() => loadSnapshot(projects.data ?? [], publication.data), `now:${key}`);
  const { navigate } = useNavigation();
  const cards = snapshot.confirmed && snapshot.data ? nowCards(snapshot.data, projects.data ?? [], publication.data) : [];
  const incomplete = Boolean(projects.error || publication.error || snapshot.error || (snapshot.confirmed && snapshot.data?.unavailable.length));
  const loading = projects.loading || publication.loading || snapshot.loading || (!snapshot.confirmed && !snapshot.error);
  const hasProjects = Boolean(projects.data?.length);
  const suggestion: NowCard = { id: "suggestion", title: "Escolha sua próxima história", reason: "Você pode preparar sua próxima história quando quiser.",
    action: hasProjects ? "Novo episódio" : "Novo projeto", to: hasProjects ? paths.newEpisode : paths.newProject(),
    target: hasProjects ? { selector: ".app-content button", text: "Preparar episódio" } : { selector: ".app-content button", text: "Continuar" } };
  async function show(card: NowCard) {
    await navigate(card.to);
    if (window.location.hash === card.to) showDestination(card.to, card.target);
  }
  return <section className="now-actions" aria-labelledby="now-title">
    <header className="now-actions__header"><div><h1 id="now-title">O que fazer agora</h1><p>Veja o que precisa de você. Abra uma coisa por vez.</p></div>
      <Button size="sm" variant="ghost" disabled={loading} onClick={() => void Promise.all([snapshot.reload(), projects.reload(), publication.reload()])}>Atualizar</Button>
    </header>
    {loading && <p role="status">Conferindo seus próximos passos…</p>}
    {incomplete && <p role="status">Não foi possível conferir tudo agora. Você pode abrir as páginas ou clicar em Atualizar.</p>}
    {!loading && !incomplete && cards.length === 0 && <p className="now-actions__clear" role="status">Tudo em dia</p>}
    <ol className="now-actions__cards">{(cards.length ? cards : !loading ? [suggestion] : []).map(card => <li className="now-card" key={card.id} data-testid="now-card">
      <h2>{card.title}</h2><p>{card.reason}</p>
      {card.steps && <ol className="now-card__steps">{card.steps.map(step => <li key={step}>{step}</li>)}</ol>}
      <div className="now-card__actions"><NavLink to={card.to} className="btn btn--primary btn--sm">{card.action}</NavLink>
        <Button size="sm" variant="ghost" onClick={() => void show(card)}>Mostrar onde<span className="sr-only">: {card.title}</span></Button>
      </div>
    </li>)}</ol>
  </section>;
}
