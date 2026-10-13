import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { ProjectSummary, PublicationQueue, PublicationView } from "../src/api/types";
import { ProjectCrumbs, ProjectNav } from "../src/components/ProjectNav";
import { Projects } from "../src/pages/Projects";
import { parseHash, paths } from "../src/navigation";
import { seriesCover } from "../src/lib/projectSeries";
import { workspace } from "./fixtures";
import { answerDialog, renderApp, toastText } from "./render";

const P = workspace().project.id;
const project = (n: number, name: string, extra: Partial<ProjectSummary> = {}): ProjectSummary => ({
  ...workspace().project, id: `${String(n).padStart(8, "0")}-1111-4111-8111-111111111111`, name, cover_frame_id: null, ...extra,
});
const queue: PublicationQueue = {
  series: [], goal: { start_date: "2026-10-01", end_date: "2026-10-30", followers: null, followers_date: null, followers_target: 10000, views_30_days: 0, views_target: 100000, incomplete: true, notes: [] },
};
function post(p: ProjectSummary, series: string, episode: number): PublicationView {
  return {
    project_id: p.id, project_name: p.name, revision: 1,
    draft: { series, episode, hook: "", caption: "", tags: [], suggested_time: "11:00", cover: "", cover_seconds: 0 },
    status: "rascunho", file: null, ready_by: null, ready_at: null, posted_url: null, posted_at: null,
    actor: "Temporário", actor_kind: "human", updated_at: p.updated_at, readings: [], warnings: [],
  };
}

beforeEach(() => {
  window.location.hash = "#/";
  localStorage.removeItem("alterlife.series.archive");
  vi.spyOn(api, "listPackages").mockResolvedValue([]);
  vi.spyOn(api, "listJobs").mockResolvedValue([]);
  vi.spyOn(api, "publicationQueue").mockResolvedValue(queue);
});

describe("séries com capas", () => {
  it("um final sem cover_frame_id continua sendo a capa; sem final usa o quadro mais recente", () => {
    const old = project(1, "Família — Ep. 1", { cover_frame_id: "old", updated_at: "2026-10-01T12:00:00Z" });
    const final = project(2, "Família — Ep. 2", { cover_frame_id: null });
    const source = project(3, "Família — Ep. 3", { cover_frame_id: "source", updated_at: "2026-10-03T12:00:00Z", has_media: true });
    const publication = post(final, "Família", 2);
    publication.file = { path: "final.mp4", kind: "final", sha256: "final", available: true, duration_seconds: 10 };
    const group = { name: "Família", projects: [old, final, source] };
    expect(seriesCover(group, new Map([[final.id, publication]]))?.id).toBe(final.id);
    publication.file.available = false;
    expect(seriesCover(group, new Map([[final.id, publication]]))?.id).toBe(source.id);
    expect(seriesCover({ ...group, projects: [final] }, new Map())).toBeUndefined();
  });

  it("a Publicação prevalece sobre o nome; um cartão abre episódios em ordem numérica sem duplicar", async () => {
    const named = project(1, "Herança — Ep. 10 — Segredo");
    const early = project(2, "Herança — Ep. 2 — Volta");
    const renamed = project(3, "Outra série — Ep. 99 — Teste");
    vi.spyOn(api, "listProjects").mockResolvedValue([named, renamed, early]);
    vi.mocked(api.publicationQueue).mockResolvedValue({ ...queue, series: [{ series: "Herança", next_project_id: renamed.id, episodes: [post(renamed, "Herança", 3)] }] });
    renderApp(<Projects onOpen={vi.fn()} />);
    const card = await screen.findByTestId("series-card");
    await waitFor(() => expect(screen.getAllByTestId("series-card")).toHaveLength(1));
    expect(within(card).getByRole("heading", { name: "Herança" })).toBeInTheDocument();
    expect(card).toHaveTextContent("3 episódios · 0 com vídeo");
    expect(card).toHaveTextContent("Último: ep. 10");
    expect(screen.queryByTestId("project-card")).not.toBeInTheDocument();
    await userEvent.setup().click(within(card).getByRole("link"));
    const group = await screen.findByRole("region", { name: "Herança" });
    expect(within(group).getAllByTestId("project-card").map(card => within(card).getByRole("heading").textContent)).toEqual([early.name, renamed.name, named.name]);
  });

  it("Novo episódio usa o último da Publicação, não o nome ou a atualização; a série tem endereço recarregável", async () => {
    const early = project(1, "Herança — Ep. 99", { updated_at: "2026-10-10T20:00:00Z" });
    const latest = project(2, "Herança — Ep. 1", { updated_at: "2026-10-09T20:00:00Z" });
    const posts = [post(early, "Herança", 2), post(latest, "Herança", 10)];
    vi.spyOn(api, "listProjects").mockResolvedValue([latest, early]);
    vi.spyOn(api, "publication").mockImplementation(async id => posts.find(post => post.project_id === id)!);
    vi.mocked(api.publicationQueue).mockResolvedValue({ ...queue, series: [{ series: "Herança", next_project_id: early.id, episodes: posts }] });
    window.location.hash = paths.seriesDetail("Herança");
    renderApp(<Projects onOpen={vi.fn()} />);
    const region = await screen.findByRole("region", { name: "Herança" });
    const user = userEvent.setup();
    await user.click(within(region).getByRole("button", { name: "Novo episódio" }));
    await waitFor(() => expect(within(region).getByLabelText("Episódio anterior")).toHaveValue(latest.id));
    expect(within(region).getByLabelText("Número do novo episódio")).toHaveValue(11);
    await user.click(screen.getByRole("link", { name: "Voltar para Séries" }));
    await screen.findByTestId("series-card");
    expect(parseHash(window.location.hash)).toEqual({ page: "projects" });
  });

  it("não confunde vídeo de origem com final; capa do final mais recente e estados levam ao próximo passo", async () => {
    const projects = [
      project(1, "Família — Ep. 1", { cover_frame_id: "old-cover", updated_at: "2026-10-10T12:00:00Z" }),
      project(2, "Família — Ep. 2", { cover_frame_id: "final-cover", updated_at: "2026-10-02T12:00:00Z" }),
      project(3, "Família — Ep. 3", { cover_frame_id: "source-cover", updated_at: "2026-10-03T12:00:00Z", has_media: true }),
      project(4, "Família — Ep. 4", { origin_kind: "autoral", has_media: false, block_count: 2 }),
      project(5, "Família — Ep. 5", { origin_kind: "vazio", has_media: false, block_count: 0 }),
    ];
    const posts = projects.map((project, index) => post(project, "Família", index + 1));
    // Editar um episódio antigo não o torna o final mais recente.
    posts[0]!.updated_at = "2026-10-01T12:00:00Z";
    posts[0]!.status = "postado";
    posts[1]!.status = "pronto_para_postar";
    posts[0]!.file = posts[1]!.file = { path: "final.mp4", kind: "final", sha256: "final", available: true, duration_seconds: 10 };
    posts[2]!.file = { ...posts[1]!.file, available: false };
    vi.spyOn(api, "listProjects").mockResolvedValue(projects);
    vi.mocked(api.publicationQueue).mockResolvedValue({ ...queue, series: [{ series: "Família", next_project_id: projects[1]!.id, episodes: posts }] });
    renderApp(<Projects onOpen={vi.fn()} />);
    const card = await screen.findByTestId("series-card");
    await waitFor(() => expect(card).toHaveTextContent("5 episódios · 2 com vídeo"));
    expect(card.querySelector("img")).toHaveAttribute("src", "/api/assets/final-cover/content");
    await userEvent.setup().click(within(card).getByRole("link"));
    const cards = await screen.findAllByTestId("project-card");
    expect(cards.map(card => card.querySelector(".episode-status")?.textContent)).toEqual(["postado", "pronto", "roteiro", "cenas", "roteiro"]);
    expect(within(cards[0]!).getByRole("link", { name: /Próximo passo/ })).toHaveAttribute("href", paths.projectPublication(projects[0]!.id));
    expect(within(cards[1]!).getByRole("link", { name: /Postar o episódio/ })).toHaveAttribute("href", paths.projectPublication(projects[1]!.id));
    expect(within(cards[4]!).getByRole("link", { name: /Escrever o roteiro/ })).toHaveAttribute("href", paths.script(projects[4]!.id));
  });

  it("Influencer fica fora; ensaios ficam recolhidos neste navegador e voltam aos Avulsos; Arquivar vai ao servidor (T67)", async () => {
    const authored = project(1, "Piloto curto", { origin_kind: "autoral", has_media: false });
    const video = project(2, "Referência filmada", { origin_kind: "video" });
    const trial = project(3, "Ensaio técnico");
    const influencer = project(4, "Influencer — candidatos");
    const list = vi.spyOn(api, "listProjects").mockResolvedValue([authored, video, trial, influencer]);
    const archive = vi.spyOn(api, "archiveItem").mockResolvedValue({
      kind: "projeto", kind_label: "Projeto/episódio", item_id: trial.id, project_id: trial.id, label: trial.name,
      state: "archived", archived_by: "Coletex", archived_at: "2026-10-13T12:00:00Z",
    });
    vi.spyOn(api, "pendingDecisions").mockRejectedValue(new Error("sem caixa no teste"));
    const rendered = renderApp(<Projects onOpen={vi.fn()} />);
    const singles = await screen.findByRole("region", { name: /^Avulsos/ });
    expect(screen.queryByRole("heading", { name: influencer.name })).not.toBeInTheDocument();
    const user = userEvent.setup();
    const authoredCard = within(singles).getByRole("heading", { name: authored.name }).closest("li")!;
    expect(within(authoredCard).getByRole("link", { name: /Abrir episódio/ })).toHaveAttribute("href", paths.script(authored.id));
    const videoCard = within(singles).getByRole("heading", { name: video.name }).closest("li")!;
    expect(within(videoCard).getByRole("link", { name: /Abrir estúdio/ })).toHaveAttribute("href", paths.project(video.id));
    const summary = screen.getByText("Ensaios e testes");
    expect(summary.closest("details")).not.toHaveAttribute("open");
    await user.click(summary);
    await user.click(screen.getByRole("button", { name: `Mostrar ${trial.name} nos Avulsos` }));
    expect(within(singles).getByRole("heading", { name: trial.name })).toBeInTheDocument();
    rendered.unmount();
    renderApp(<Projects onOpen={vi.fn()} />);
    const reloadedSingles = await screen.findByRole("region", { name: /^Avulsos/ });
    expect(within(reloadedSingles).getByRole("heading", { name: trial.name })).toBeInTheDocument();
    // Arquivar pergunta, grava no servidor e recarrega a lista (que já vem sem o projeto).
    list.mockResolvedValue([authored, video, influencer]);
    await user.click(within(reloadedSingles).getByRole("button", { name: `Arquivar ${trial.name}` }));
    expect(archive).not.toHaveBeenCalled();
    await answerDialog(user, "Arquivar");
    expect(archive).toHaveBeenCalledWith("projeto", trial.id);
    await waitFor(() => expect(within(reloadedSingles).queryByRole("heading", { name: trial.name })).not.toBeInTheDocument());
    expect(toastText()).toContain("Mais → Arquivados");
  });

  it("falha da Publicação preserva projetos e não afirma zero vídeos; recuperar reagrupa", async () => {
    const p = project(1, "Episódio renomeado");
    vi.spyOn(api, "listProjects").mockResolvedValue([p]);
    vi.mocked(api.publicationQueue).mockRejectedValueOnce(new Error("Consulta indisponível")).mockResolvedValue({ ...queue, series: [{ series: "Família", next_project_id: p.id, episodes: [post(p, "Família", 1)] }] });
    renderApp(<Projects onOpen={vi.fn()} />);
    const singles = await screen.findByRole("region", { name: /^Avulsos/ });
    expect(within(singles).getByRole("heading", { name: p.name })).toBeInTheDocument();
    await userEvent.setup().click(await screen.findByRole("button", { name: "Tentar de novo" }));
    await screen.findByTestId("series-card");
    expect(within(singles).queryByRole("heading", { name: p.name })).not.toBeInTheDocument();
  });
});

describe("etapas por tipo de projeto", () => {
  it("autoral percorre cinco áreas, mantém os endereços e expõe ferramentas sob demanda", async () => {
    renderApp(<ProjectNav projectId={P} area="roteiro" authored />);
    const nav = screen.getByRole("navigation");
    const main = nav.querySelector(".project-nav__primary")!;
    expect([...main.querySelectorAll("a")].map((link) => {
      const route = parseHash(link.hash);
      return route.page === "project" ? route.area : route.page;
    })).toEqual(["roteiro", "biblioteca", "cena", "producao", "publicacao"]);
    expect(nav.querySelector("details")).not.toHaveAttribute("open");
    const user = userEvent.setup();
    await user.click(nav.querySelector("summary")!);
    await user.click(within(nav).getByRole("link", { name: /^Progresso por cena/ }));
    expect(window.location.hash).toBe(paths.pipeline(P));
    expect(nav.querySelector('a[href="' + paths.project(P) + '"]')).toBeNull();
  });

  it("vídeo mantém três áreas principais e preserva a cena nos links secundários", async () => {
    renderApp(<ProjectNav projectId={P} area="estudio" authored={false} blockId={P} />);
    const nav = screen.getByRole("navigation");
    const main = nav.querySelector(".project-nav__primary")!;
    expect([...main.querySelectorAll("a")].map((link) => {
      const route = parseHash(link.hash);
      return route.page === "project" ? route.area : route.page;
    })).toEqual(["estudio", "historia", "analise"]);
    await userEvent.setup().click(nav.querySelector("summary")!);
    expect(within(nav).getByRole("link", { name: /^Prompts/ })).toHaveAttribute("href", paths.prompts(P, P));
  });

  it("endereço técnico direto revela e marca a ferramenta ativa, sem esconder as cinco etapas", () => {
    renderApp(<ProjectNav projectId={P} area="historia" authored />);
    const nav = screen.getByRole("navigation");
    expect(nav.querySelector("details")).toHaveAttribute("open");
    expect(within(nav).getByRole("link", { name: /^História/ })).toHaveAttribute("aria-current", "page");
    expect(nav.querySelector(".project-nav__primary")?.querySelectorAll("a")).toHaveLength(5);
  });

  it("o caminho de volta do autoral vai ao Roteiro, e Séries é um alias da lista", async () => {
    renderApp(<ProjectCrumbs projectId={P} authored name="Episódio" page="Biblioteca" />);
    await userEvent.setup().click(screen.getByRole("link", { name: "Episódio" }));
    expect(window.location.hash).toBe(paths.script(P));
    await userEvent.setup().click(screen.getByRole("link", { name: "Séries" }));
    expect(parseHash(window.location.hash)).toEqual(parseHash(paths.projects));
  });
});
