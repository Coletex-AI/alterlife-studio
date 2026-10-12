import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { CatalogItem, InfluencerHub, PublicationQueue, PublicationView } from "../src/api/types";
import { GoTo } from "../src/components/GoTo";
import { buildGoToIndex, searchGoTo } from "../src/lib/goTo";
import { paths, useLeaveGuard } from "../src/navigation";
import { workspace } from "./fixtures";
import { renderApp } from "./render";

const P = "11111111-1111-4111-8111-111111111111";
const E = "22222222-2222-4222-8222-222222222222";
const project = { ...workspace().project, id: P, name: "Herança — Ep. 4 — A volta" };
const catalog: CatalogItem[] = [{ project_id: P, project_name: project.name, entity_id: E, kind: "character", name: "Jónny", state: "draft", identity_spec: "", variants: ["Roupa de verão"], images: 0 }];
const hub: InfluencerHub = {
  influencers: [{ project_id: P, project_name: project.name, entity_id: E, entity_name: "Jónny", niche: "Comédia", signature_trait: "", master: null, ready: false, profile_status: "draft", revision: 1, approved_revision: null, missing: [], videos: 0, to_review: 0 }],
  characters: [], motions: [], projects: [], requests: [], home_project_id: P,
};
const publication: PublicationQueue = { series: [], goal: { start_date: "2026-10-01", end_date: "2026-10-30", followers: null, followers_date: null, followers_target: 10000, views_30_days: 0, views_target: 100000, incomplete: true, notes: [] } };

beforeEach(() => {
  window.location.hash = "#/ambiente";
  vi.spyOn(api, "listProjects").mockResolvedValue([project]);
  vi.spyOn(api, "publicationQueue").mockResolvedValue(publication);
  vi.spyOn(api, "influencerHub").mockResolvedValue(hub);
  vi.spyOn(api, "libraryCatalog").mockResolvedValue(catalog);
  vi.spyOn(api, "flowTurn").mockResolvedValue({ active: null, waiting: [] });
});

describe("Ir para…", () => {
  it("ignora acentos, caixa e pontuação; combina nome, área e sinônimos", () => {
    const index = buildGoToIndex([project], publication, hub, catalog, null);
    expect(searchGoTo(index, "JONNY FICHA").map(r => r.to)).toContain(paths.influencer(P, E));
    expect(searchGoTo(index, "JONNY FOTO").map(r => r.to)).toContain(paths.libraryItem(P, E, "imagens"));
    expect(searchGoTo(index, "verao cadastro").map(r => r.to)).toContain(paths.libraryItem(P, E, "quem"));
    expect(searchGoTo(index, "jonny imagem").map(r => r.to)).toContain(paths.libraryItem(P, E, "imagens"));
    expect(searchGoTo(index, "ANALISE heranca").map(r => r.to)).toContain(paths.analysis(P));
    expect(searchGoTo(index, "nome inexistente")).toEqual([]);
  });

  it("ep 4 não acha ep 40; série e número da Publicação são pesquisáveis mesmo após renomear", () => {
    const forty = { ...project, id: "33333333-3333-4333-8333-333333333333", name: "Herança — Ep. 40" };
    const renamed = { ...project, id: "44444444-4444-4444-8444-444444444444", name: "Título avulso" };
    const post = { project_id: renamed.id, draft: { series: "Família", episode: 4 } } as PublicationView;
    const index = buildGoToIndex([project, forty, renamed], { ...publication, series: [{ series: "Família", next_project_id: null, episodes: [post] }] }, null, [], null);
    const hits = searchGoTo(index, "EP. 4");
    expect(hits.some(r => r.id === `project:${project.id}`)).toBe(true);
    expect(hits.some(r => r.id === `project:${renamed.id}`)).toBe(true);
    expect(hits.some(r => r.id.includes(forty.id))).toBe(false);
    expect(searchGoTo(index, "familia episodio 4").find(r => r.id === `project:${renamed.id}`)?.trail).toContain("Séries › Família");
  });

  it("Ctrl+K foca, setas selecionam, Enter abre o destino e Escape devolve o foco", async () => {
    const user = userEvent.setup();
    renderApp(<><button>Editor</button><GoTo /></>);
    const editor = screen.getByRole("button", { name: "Editor" });
    await user.click(editor);
    await user.keyboard("{Control>}k{/Control}");
    const input = screen.getByRole("combobox", { name: "Ir para…" });
    expect(input).toHaveFocus();
    await user.keyboard("{Escape}");
    expect(editor).toHaveFocus();
    expect(input).toHaveAttribute("aria-expanded", "false");
    await user.keyboard("{Control>}k{/Control}");
    await user.keyboard("{ArrowDown}{ArrowDown}{Enter}");
    await waitFor(() => expect(window.location.hash).toBe(paths.influencers));
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
  });

  it("abre imagens pelo clique e mostra o caminho legível da ficha", async () => {
    const user = userEvent.setup();
    renderApp(<GoTo />);
    await user.click(screen.getByRole("combobox"));
    await user.type(screen.getByRole("combobox"), "jonny");
    const profile = await screen.findByRole("option", { name: /Jónny — Ficha/ });
    expect(profile).toHaveTextContent("Influencers › Jónny › Ficha");
    const images = screen.getByRole("option", { name: /Influencers › Jónny › Imagens na Biblioteca/ });
    await user.click(images);
    await waitFor(() => expect(window.location.hash).toBe(paths.libraryItem(P, E, "imagens")));
  });

  it("Fila do Flow sem projeto pede escolha; no projeto abre a fila local sem enviar", async () => {
    const user = userEvent.setup();
    const view = renderApp(<GoTo />);
    await user.click(screen.getByRole("combobox"));
    await user.click(screen.getByRole("option", { name: /Escolher projeto › Fila do Flow/ }));
    expect(screen.getByRole("combobox")).toHaveValue("fila");
    const local = await screen.findByRole("option", { name: /Herança.*Fila do Flow/ });
    await user.click(local);
    await waitFor(() => expect(window.location.hash).toBe(paths.queue(P)));
    view.unmount();
    window.location.hash = paths.environment;
    renderApp(<GoTo projectId={P} />);
    await user.click(screen.getByRole("combobox"));
    await user.click(screen.getByRole("option", { name: /Projeto atual › Fila do Flow/ }));
    await waitFor(() => expect(window.location.hash).toBe(paths.queue(P)));
  });

  it("falha parcial avisa qual índice faltou e preserva os destinos carregados", async () => {
    vi.mocked(api.libraryCatalog).mockRejectedValue(new Error("indisponível"));
    const user = userEvent.setup();
    renderApp(<GoTo />);
    await user.click(screen.getByRole("combobox"));
    expect(await screen.findByRole("alert")).toHaveTextContent("Biblioteca");
    await user.type(screen.getByRole("combobox"), "jonny ficha");
    expect(await screen.findByRole("option", { name: /Influencers › Jónny › Ficha/ })).toBeInTheDocument();
    await user.clear(screen.getByRole("combobox"));
    await user.type(screen.getByRole("combobox"), "não existe");
    expect(screen.queryByRole("option")).not.toBeInTheDocument();
  });

  it("respeita alterações não salvas ao abrir um resultado", async () => {
    function Editor() { useLeaveGuard(true); return <GoTo />; }
    const user = userEvent.setup();
    renderApp(<Editor />);
    await user.click(screen.getByRole("combobox"));
    await user.keyboard("{Enter}");
    expect(await screen.findByRole("dialog")).toHaveTextContent("Sair sem salvar?");
    await user.click(screen.getByRole("button", { name: "Continuar editando" }));
    expect(window.location.hash).toBe(paths.environment);
  });
});
