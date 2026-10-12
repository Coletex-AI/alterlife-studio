// UX-S8: Biblioteca geral (#/biblioteca) — busca de projeto ou item, filtros série · avulsos · testes e lista com capa.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { CatalogItem, ProjectSummary } from "../src/api/types";
import { LibraryDirectory } from "../src/pages/library/LibraryDirectory";
import { workspace } from "./fixtures";
import { renderApp } from "./render";

const id = (n: number) => `${String(n).padStart(8, "0")}-1111-4111-8111-111111111111`;
const project = (n: number, name: string, extra: Partial<ProjectSummary> = {}): ProjectSummary => ({ ...workspace().project, id: id(n), name, cover_frame_id: null, ...extra });
const item = (n: number, name: string, extra: Partial<CatalogItem> = {}): CatalogItem => ({
  project_id: id(n), project_name: "", entity_id: `${name}-id`, kind: "character", name, state: "approved", identity_spec: "", variants: [], images: 1, ...extra,
});

function mock() {
  vi.spyOn(api, "listProjects").mockResolvedValue([
    project(1, "Herança — Ep. 2 — A volta"),
    project(2, "Herança — Ep. 1 — O teste da faxineira"),
    project(3, "Influencer — candidatos"),
    project(4, "Ensaio técnico antigo", { cover_frame_id: "frame-4" }),
  ]);
  vi.spyOn(api, "publicationQueue").mockResolvedValue({ series: [], goal: {} } as never);
  vi.spyOn(api, "libraryCatalog").mockResolvedValue([
    item(3, "Jonny", { cover_asset_id: "asset-jonny" }),
    item(3, "Mesa", { kind: "prop", cover_asset_id: "asset-mesa" }),
    item(1, "Seu Abacaxi"),
    item(1, "Mansão", { kind: "setting" }),
  ]);
}

it("agrupa em série, avulsos e testes recolhidos; cada linha tem capa, contagem e abre a Biblioteca do projeto", async () => {
  mock();
  renderApp(<LibraryDirectory />);
  const series = await screen.findByRole("region", { name: "Herança" });
  // Episódios em ordem; o teste fica recolhido e não some.
  expect(within(series).getAllByRole("heading", { level: 3 }).map((h) => h.textContent)).toEqual(["Herança — Ep. 1 — O teste da faxineira", "Herança — Ep. 2 — A volta"]);
  const singles = screen.getByRole("region", { name: "Avulsos" });
  const influencer = within(singles).getByTestId("library-project");
  expect(influencer).toHaveTextContent("2 itens · 1 no elenco · 1 objeto");
  // Capa: a imagem do elenco primeiro, não a do objeto.
  expect(influencer.querySelector("img")).toHaveAttribute("src", "/api/assets/asset-jonny/content");
  expect(within(influencer).getByRole("link", { name: "Abrir Biblioteca" })).toHaveAttribute("href", `#/projeto/${id(3)}/biblioteca`);
  const trials = screen.getByText("Ensaios e testes").closest("details")!;
  expect(trials).not.toHaveAttribute("open");
  expect(within(trials).getByTestId("library-project").querySelector("img")).toHaveAttribute("src", "/api/assets/frame-4/content");
  expect(screen.getByRole("button", { name: /^Todos/ })).toHaveTextContent("Todos 4");
  expect(screen.getByRole("button", { name: /^Séries/ })).toHaveTextContent("Séries 2");
});

it("busca acha o projeto pelo nome de um item e diz qual; os filtros contam só o que a busca achou", async () => {
  mock();
  const user = userEvent.setup();
  renderApp(<LibraryDirectory />);
  await screen.findByRole("region", { name: "Herança" });
  await user.type(screen.getByRole("searchbox", { name: "Buscar projeto ou item" }), "jonny");
  const rows = screen.getAllByTestId("library-project");
  expect(rows).toHaveLength(1);
  expect(rows[0]).toHaveTextContent("Influencer — candidatos");
  expect(within(rows[0]!).getByTestId("library-project-hits")).toHaveTextContent("Tem: Jonny");
  expect(screen.getByRole("button", { name: /^Avulsos/ })).toHaveTextContent("Avulsos 1");
  expect(screen.getByRole("button", { name: /^Séries/ })).toHaveTextContent("Séries 0");

  await user.clear(screen.getByRole("searchbox", { name: "Buscar projeto ou item" }));
  await user.click(screen.getByRole("button", { name: /^Testes/ }));
  // No filtro Testes, o grupo aparece aberto.
  expect(screen.getByRole("region", { name: "Ensaios e testes" })).toHaveTextContent("Ensaio técnico antigo");
  expect(screen.getAllByTestId("library-project")).toHaveLength(1);

  await user.type(screen.getByRole("searchbox", { name: "Buscar projeto ou item" }), "abacaxi");
  expect(screen.getByText("Nenhum projeto ou item com “abacaxi” neste filtro.")).toBeInTheDocument();
});
