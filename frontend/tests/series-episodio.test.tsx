import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { ProjectSummary, PublicationQueue, PublicationView } from "../src/api/types";
import { ProjectCrumbs, ProjectNav } from "../src/components/ProjectNav";
import { Projects } from "../src/pages/Projects";
import { parseHash, paths } from "../src/navigation";
import { workspace } from "./fixtures";
import { renderApp } from "./render";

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
  vi.spyOn(api, "listPackages").mockResolvedValue([]);
  vi.spyOn(api, "listJobs").mockResolvedValue([]);
  vi.spyOn(api, "publicationQueue").mockResolvedValue(queue);
});

describe("séries", () => {
  it("a Publicação prevalece sobre o nome e reúne episódios em ordem numérica sem duplicar projetos", async () => {
    const named = project(1, "Herança — Ep. 10 — Segredo");
    const early = project(2, "Herança — Ep. 2 — Volta");
    const renamed = project(3, "Outra série — Ep. 99 — Teste");
    vi.spyOn(api, "listProjects").mockResolvedValue([named, renamed, early]);
    vi.mocked(api.publicationQueue).mockResolvedValue({ ...queue, series: [{ series: "Herança", next_project_id: renamed.id, episodes: [post(renamed, "Herança", 3)] }] });
    renderApp(<Projects onOpen={vi.fn()} />);
    const group = await screen.findByRole("region", { name: "Herança" });
    await waitFor(() => expect(within(group).getAllByTestId("project-card").map((card) => within(card).getByRole("heading").textContent)).toEqual([early.name, renamed.name, named.name]));
    expect(screen.queryByRole("region", { name: "Outra série" })).not.toBeInTheDocument();
    expect(screen.getAllByTestId("project-card")).toHaveLength(3);
  });

  it("Novo episódio de cada série pré-seleciona o último pela ordem da Publicação, não pelo nome ou atualização", async () => {
    const early = project(1, "Herança — Ep. 99", { updated_at: "2026-10-10T20:00:00Z" });
    const latest = project(2, "Herança — Ep. 1", { updated_at: "2026-10-09T20:00:00Z" });
    const other = project(3, "Família — Ep. 4");
    const posts = [post(early, "Herança", 2), post(latest, "Herança", 10), post(other, "Família", 4)];
    vi.spyOn(api, "listProjects").mockResolvedValue([latest, other, early]);
    vi.spyOn(api, "publication").mockImplementation(async (id) => posts.find((p) => p.project_id === id)!);
    vi.mocked(api.publicationQueue).mockResolvedValue({
      ...queue, series: [
        { series: "Herança", next_project_id: early.id, episodes: posts.slice(0, 2) },
        { series: "Família", next_project_id: other.id, episodes: posts.slice(2) },
      ],
    });
    renderApp(<Projects onOpen={vi.fn()} />);
    const user = userEvent.setup();
    const heritage = await screen.findByRole("region", { name: "Herança" });
    await user.click(within(heritage).getByRole("button", { name: "Novo episódio" }));
    await waitFor(() => expect(within(heritage).getByLabelText("Episódio anterior")).toHaveValue(latest.id));
    expect(within(heritage).getByLabelText("Série")).toHaveValue("Herança");
    expect(within(heritage).getByLabelText("Número do novo episódio")).toHaveValue(11);
    const family = screen.getByRole("region", { name: "Família" });
    await user.click(within(family).getByRole("button", { name: "Novo episódio" }));
    await waitFor(() => expect(within(family).getByLabelText("Episódio anterior")).toHaveValue(other.id));
    expect(within(family).getByLabelText("Número do novo episódio")).toHaveValue(5);
    expect(within(heritage).getByLabelText("Episódio anterior")).toHaveValue(latest.id);
  });

  it("avulsos abrem por origem; ensaios só aparecem ao expandir", async () => {
    const authored = project(1, "História original", { origin_kind: "autoral", has_media: false });
    const video = project(2, "Referência filmada", { origin_kind: "video" });
    const trial = project(3, "Ensaio técnico");
    const blank = project(4, "História a escrever", { origin_kind: "vazio", has_media: false, block_count: 0 });
    vi.spyOn(api, "listProjects").mockResolvedValue([authored, video, trial, blank]);
    renderApp(<Projects onOpen={vi.fn()} />);
    const singles = await screen.findByRole("region", { name: /^Avulsos/ });
    const user = userEvent.setup();
    const cardOf = (name: string) => within(singles).getByRole("heading", { name }).closest("li")!;
    await user.click(within(cardOf(authored.name)).getByRole("link"));
    expect(parseHash(window.location.hash)).toMatchObject({ projectId: authored.id, area: "roteiro" });
    await user.click(within(cardOf(video.name)).getByRole("link"));
    expect(parseHash(window.location.hash)).toMatchObject({ projectId: video.id, area: "estudio" });
    await user.click(within(cardOf(blank.name)).getByRole("link"));
    expect(parseHash(window.location.hash)).toMatchObject({ projectId: blank.id, area: "roteiro" });
    const summary = screen.getByText("Ensaios e testes");
    expect(summary.closest("details")).not.toHaveAttribute("open");
    await user.click(summary);
    expect(summary.closest("details")).toHaveAttribute("open");
    expect(screen.getByRole("heading", { name: trial.name })).toBeInTheDocument();
  });

  it("falha da Publicação não oculta projetos; recuperar a consulta reagrupa sem recarregar a tela", async () => {
    const p = project(1, "Episódio renomeado");
    vi.spyOn(api, "listProjects").mockResolvedValue([p]);
    vi.mocked(api.publicationQueue).mockRejectedValueOnce(new Error("Consulta indisponível")).mockResolvedValue({ ...queue, series: [{ series: "Família", next_project_id: p.id, episodes: [post(p, "Família", 1)] }] });
    renderApp(<Projects onOpen={vi.fn()} />);
    const singles = await screen.findByRole("region", { name: /^Avulsos/ });
    expect(within(singles).getByRole("heading", { name: p.name })).toBeInTheDocument();
    await userEvent.setup().click(await screen.findByRole("button", { name: "Tentar de novo" }));
    const series = await screen.findByRole("region", { name: "Família" });
    expect(within(series).getByRole("heading", { name: p.name })).toBeInTheDocument();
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
    await user.click(within(nav).getByText("Ferramentas técnicas"));
    await user.click(within(nav).getByRole("link", { name: /^Esteira/ }));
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
    await userEvent.setup().click(within(nav).getByText("Ferramentas técnicas"));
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
