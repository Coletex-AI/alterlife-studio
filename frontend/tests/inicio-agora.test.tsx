import { act, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, afterEach, describe, expect, it, vi } from "vitest";
import { api, type EpisodeView } from "../src/api/client";
import type { AgentRequest } from "../src/api/agentRequests";
import type { BridgeStatus, HubInfluencer, InfluencerHub, ProjectSummary, PublicationQueue, PublicationView } from "../src/api/types";
import { NowActions } from "../src/components/NowActions";
import { ShowDestination, showDestination } from "../src/components/ShowDestination";
import { paths } from "../src/navigation";
import { workspace } from "./fixtures";
import { renderApp } from "./render";

const project = { ...workspace().project, name: "Herança — Ep. 7", origin_kind: "autoral" as const };
const online: BridgeStatus = { available: true, flow_open: true, requests: [], links: [{ id: "link", label: "Teste", origin: "local", created_at: "2026-10-11", last_seen_at: null, online: true, flow_open: true, extension_version: null }] };
const hub: InfluencerHub = { influencers: [], characters: [], motions: [], projects: [], requests: [], home_project_id: null };
const influencer: HubInfluencer = { project_id: project.id, project_name: project.name, entity_id: "22222222-2222-4222-8222-222222222222", entity_name: "Jonny", niche: "dança", signature_trait: "sorriso", master: null, ready: true, profile_status: "approved", revision: 1, approved_revision: 1, missing: [], videos: 0, to_review: 0 };
const episode: EpisodeView = { revision: 1, stage: "roteiro", completed: [], status: "em_andamento", waiting: null, config: null, credits: { spent: 0, read: null }, steps: [], scenes: {}, redos: [] };
const queue: PublicationQueue = { series: [], goal: { start_date: "2026-10-01", end_date: "2026-10-30", followers: null, followers_date: null, followers_target: 10000, views_30_days: 0, views_target: 100000, incomplete: true, notes: [] } };
const post: PublicationView = { project_id: project.id, project_name: project.name, revision: 1, draft: { series: "Herança", episode: 7, hook: "", caption: "", tags: [], suggested_time: "11:00", cover: "", cover_seconds: 0 }, status: "pronto_para_postar", file: null, ready_by: null, ready_at: null, posted_url: null, posted_at: null, actor: "Teste", actor_kind: "human", updated_at: "2026-10-11", readings: [], warnings: [] };
function renderNow(publication = queue, projects: ProjectSummary[] = [project]) {
  return renderApp(<><ShowDestination /><NowActions projects={{ data: projects, loading: false, error: null, reload: async () => {} }} publication={{ data: publication, loading: false, error: null, reload: async () => {} }} /></>);
}
beforeEach(() => {
  vi.spyOn(api, "bridgeStatus").mockResolvedValue(online);
  vi.spyOn(api, "pendingDecisions").mockResolvedValue({ today: "2026-10-11", total: 0, items: [], by_decider: {}, notes: [], decided_today: [] });
  vi.spyOn(api, "influencerHub").mockResolvedValue(hub);
  vi.spyOn(api, "getEpisode").mockResolvedValue(episode);
  vi.spyOn(api, "agentRequests").mockResolvedValue([]);
});
afterEach(() => vi.useRealTimers());

describe("O que fazer agora", () => {
  it("mostra autorização com código sem aprovar ao navegar", async () => {
    vi.mocked(api.bridgeStatus).mockResolvedValue({ ...online, requests: [{ id: "request", check_code: "8372", label: "Teste", origin: "local", extension_id: "ext", created_at: "2026-10-11", expires_at: "2026-10-12" }] });
    const approve = vi.spyOn(api, "bridgeApprove");
    renderNow();
    const card = (await screen.findByRole("heading", { name: /código 8372/ })).closest("li")!;
    await userEvent.setup().click(within(card).getByRole("link", { name: "Autorizar" }));
    expect(window.location.hash).toBe(paths.queue(project.id));
    expect(approve).not.toHaveBeenCalled();
  });
  it("desconectado explica três passos, sem duplicar cartão quando há autorização", async () => {
    vi.mocked(api.bridgeStatus).mockResolvedValue({ ...online, links: [], available: false });
    renderNow();
    const card = (await screen.findByRole("heading", { name: "Flow desconectado" })).closest("li")!;
    expect(within(card).getAllByRole("listitem").map(item => item.textContent)).toEqual(["Abra a extensão AlterLife Flow no navegador.", "Clique em Conectar ao Estúdio.", "Confira o código e autorize no Estúdio."]);
    expect(within(card).getByRole("link", { name: "Como conectar" })).toHaveAttribute("href", paths.queue(project.id));
  });
  it("reúne as decisões pendentes no destino existente", async () => {
    vi.mocked(api.pendingDecisions).mockResolvedValue({ today: "2026-10-11", total: 3, items: [], by_decider: {}, notes: [], decided_today: [] });
    renderNow();
    const card = (await screen.findByRole("heading", { name: "3 coisas para aprovar" })).closest("li")!;
    expect(within(card).getByRole("link", { name: "Para aprovar" })).toHaveAttribute("href", paths.inbox);
  });
  it("só chama um episódio de parado se há espera; ignora ensaios", async () => {
    vi.mocked(api.getEpisode).mockResolvedValue({ ...episode, status: "espera", waiting: { code: "roteiro_nao_aprovado", message: "termo técnico não exibido" } });
    renderNow(queue, [{ ...project, origin_kind: "vazio" }, { ...project, id: "33333333-3333-4333-8333-333333333333", name: "Ensaio técnico" }]);
    const card = (await screen.findByRole("heading", { name: /está parado em conferir o roteiro/ })).closest("li")!;
    expect(within(card).getByRole("link", { name: "Continuar" })).toHaveAttribute("href", paths.script(project.id));
    expect(screen.queryByText(/termo técnico/)).not.toBeInTheDocument();
    expect(api.getEpisode).toHaveBeenCalledTimes(1);
  });
  it("ficha aprovada sem vídeo abre com a pessoa certa escolhida; vídeo existente não sugere primeiro vídeo", async () => {
    vi.mocked(api.influencerHub).mockResolvedValue({ ...hub, influencers: [influencer, { ...influencer, entity_id: "other", entity_name: "Já fez", videos: 1 }] });
    renderNow();
    const card = (await screen.findByRole("heading", { name: "Jonny pronto para o 1º vídeo" })).closest("li")!;
    expect(within(card).getByRole("link", { name: "Novo vídeo" })).toHaveAttribute("href", paths.influencerVideo({ projectId: project.id, entityId: influencer.entity_id }));
    expect(screen.queryByRole("heading", { name: /Já fez pronto/ })).not.toBeInTheDocument();
  });
  it("publicação pronta não reaparece como episódio parado", async () => {
    vi.mocked(api.getEpisode).mockResolvedValue({ ...episode, status: "espera", waiting: { code: "old", message: "antigo" } });
    renderNow({ ...queue, series: [{ series: "Herança", next_project_id: project.id, episodes: [post] }] });
    const card = (await screen.findByRole("heading", { name: /pronto para postar/ })).closest("li")!;
    expect(within(card).getByRole("link", { name: "Publicação" })).toHaveAttribute("href", paths.projectPublication(project.id));
    expect(screen.queryByText(/está parado/)).not.toBeInTheDocument();
  });
  it("postado não pede publicação nem retoma espera antiga", async () => {
    vi.mocked(api.getEpisode).mockResolvedValue({ ...episode, waiting: { code: "old", message: "antigo" } });
    renderNow({ ...queue, series: [{ series: "Herança", next_project_id: null, episodes: [{ ...post, status: "postado" }] }] });
    expect(await screen.findByText("Tudo em dia")).toBeInTheDocument();
    expect(screen.queryByText(/pronto para postar|está parado/)).not.toBeInTheDocument();
  });
  it("resposta à ficha pendente pede conferir", async () => {
    vi.mocked(api.influencerHub).mockResolvedValue({ ...hub, influencers: [{ ...influencer, ready: false }] });
    const request: AgentRequest = { id: "request", target_id: influencer.entity_id, type: "influencer_profile", state: "respondido", instruction: "", requested_by: "Teste", claimed_by: null, created_at: "2026-10-11", claimed_at: null, finished_at: "2026-10-11", result_ref: null, baseline_revision: 0, reference_id: null };
    vi.mocked(api.agentRequests).mockResolvedValue([request]);
    renderNow();
    const card = (await screen.findByRole("heading", { name: /ficha de Jonny recebeu/ })).closest("li")!;
    expect(within(card).getByRole("link", { name: "Ver ficha" })).toHaveAttribute("href", paths.influencer(project.id, influencer.entity_id));
  });
  it("pedido ainda em andamento não finge resposta pronta", async () => {
    vi.mocked(api.influencerHub).mockResolvedValue({ ...hub, influencers: [{ ...influencer, ready: false }] });
    vi.mocked(api.agentRequests).mockResolvedValue([{ id: "request", target_id: influencer.entity_id, type: "influencer_profile", state: "em_andamento", instruction: "", requested_by: "Teste", claimed_by: "Assistente", created_at: "2026-10-11", claimed_at: "2026-10-11", finished_at: null, result_ref: null, baseline_revision: 0, reference_id: null }]);
    renderNow();
    expect(await screen.findByText("Tudo em dia")).toBeInTheDocument();
    expect(screen.queryByText(/recebeu uma resposta|pronto para o 1º/)).not.toBeInTheDocument();
  });
  it("limita a cinco e mantém conexão e decisões antes dos episódios e sugestões", async () => {
    vi.mocked(api.bridgeStatus).mockResolvedValue({ ...online, links: [] });
    vi.mocked(api.pendingDecisions).mockResolvedValue({ today: "2026-10-11", total: 2, items: [], by_decider: {}, notes: [], decided_today: [] });
    vi.mocked(api.getEpisode).mockResolvedValue({ ...episode, waiting: { code: "pause", message: "parado" } });
    vi.mocked(api.influencerHub).mockResolvedValue({ ...hub, influencers: [influencer] });
    renderNow(queue, [project, ...[2, 3, 4, 5].map(n => ({ ...project, id: String(n), name: `Herança — Ep. ${n}` }))]);
    await screen.findByRole("heading", { name: /Herança — Ep. 3 está parado/ });
    const titles = screen.getAllByTestId("now-card").map(card => within(card).getByRole("heading").textContent);
    expect(titles).toHaveLength(5);
    expect(titles.slice(0, 2)).toEqual(["Flow desconectado", "2 coisas para aprovar"]);
    expect(screen.queryByText("Jonny pronto para o 1º vídeo")).not.toBeInTheDocument();
  });
  it("Tudo em dia oferece próxima história e não confunde episódio em andamento com parada", async () => {
    renderNow();
    expect(await screen.findByText("Tudo em dia")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Novo episódio" })).toHaveAttribute("href", paths.newEpisode);
    expect(screen.queryByText(/está parado/)).not.toBeInTheDocument();
  });
  it("sem projetos oferece criar o primeiro, não preparar a partir de episódio inexistente", async () => {
    renderNow(queue, []);
    expect(await screen.findByText("Tudo em dia")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Novo projeto" })).toHaveAttribute("href", paths.newProject());
  });
  it("falha parcial nunca diz Tudo em dia e preserva decisões confirmadas", async () => {
    vi.mocked(api.bridgeStatus).mockRejectedValue(new Error("indisponível"));
    vi.mocked(api.pendingDecisions).mockResolvedValue({ today: "2026-10-11", total: 1, items: [], by_decider: {}, notes: [], decided_today: [] });
    renderNow();
    expect(await screen.findByRole("heading", { name: "1 coisa para aprovar" })).toBeInTheDocument();
    expect(screen.getByText(/Não foi possível conferir tudo/)).toBeInTheDocument();
    expect(screen.queryByText("Tudo em dia")).not.toBeInTheDocument();
  });
});

describe("Mostrar onde", () => {
  it("espera o botão real, destaca o pedido correto por cinco segundos e nunca o aciona", async () => {
    vi.useFakeTimers();
    window.location.hash = paths.queue(project.id);
    renderApp(<ShowDestination />);
    act(() => showDestination(window.location.hash, { selector: ".callout button", text: "Autorizar", scopeText: "8372" }));
    const first = document.createElement("div"); first.className = "callout"; first.innerHTML = "9999<button>Autorizar</button>";
    const correct = document.createElement("div"); correct.className = "callout"; correct.innerHTML = "8372<button>Autorizar</button>";
    const button = correct.querySelector("button")!;
    const click = vi.fn(); button.onclick = click; button.scrollIntoView = vi.fn();
    await act(async () => { document.body.append(first, correct); });
    expect(button).toHaveClass("show-destination");
    expect(first.querySelector("button")).not.toHaveClass("show-destination");
    expect(document.activeElement).toBe(button);
    expect(click).not.toHaveBeenCalled();
    await act(async () => { await vi.advanceTimersByTimeAsync(5100); });
    expect(button).not.toHaveClass("show-destination");
    first.remove(); correct.remove();
  });
});
