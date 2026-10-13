// T38/T42/UX-S1: caixa “Para aprovar”: grupos recolhidos que abrem com um clique, itens que só abrem a tela da decisão,
// e fichas/cadastros/imagens que se aprovam na própria linha, em ordem, com aviso, contador do topo e “Histórico de hoje”.
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent, { type UserEvent } from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import type { DecidedToday, PendingDecisions, PendingItem } from "../src/api/caixa";
import { api } from "../src/api/client";
import type { DecisionResult, GenerationResult, InfluencerProfileView, ProjectSummary } from "../src/api/types";
import { App } from "../src/App";
import { parseHash } from "../src/navigation";
import { InboxPage } from "../src/pages/inbox/InboxPage";
import { answerDialog, renderApp, toastText } from "./render";

const P = "11111111-1111-1111-1111-111111111111";
const E = "22222222-2222-2222-2222-222222222222";
const item = (patch: Partial<PendingItem>): PendingItem => ({
  key: "k", source: "esteira", title: "t", detail: null, project_id: P, project_name: "Herança 7", episode: null,
  since: "2026-10-09T12:00:00Z", requested_by: null, decider: "pessoa", decider_label: "Pessoa (Coletex)",
  open: "esteira", open_label: "Esteira do episódio", count: null, entity_id: null, entity_name: null, thumbnail_asset_id: null,
  action: null, waits_for: [], blockers: [], ...patch,
});
const caixa = (items: PendingItem[], decided_today: DecidedToday[] = []): PendingDecisions => ({
  today: "2026-10-11", total: items.length, by_decider: { pessoa: items.length }, notes: [], items, decided_today,
});
const box: PendingDecisions = {
  today: "2026-10-09", total: 4, by_decider: { revisor: 1, pessoa: 2, pessoa_ou_agente: 1 }, notes: [], decided_today: [],
  items: [
    item({ key: "a", title: "Esteira: Aprovação dos quadros A", decider: "revisor", decider_label: "Revisor (Claude ou Coletex)", requested_by: "Esteira (GeminiOMP)" }),
    item({ key: "b", source: "agenda", title: "Vaga de amanhã, 10/10 às 11:00, ainda não agendada", open: "publicacao", open_label: "Publicação do projeto", episode: "Ep. 7 · A Herança" }),
    item({ key: "c", source: "trocar_pessoa", title: "Trocar a pessoa: executar o simulado (sem custo)", decider: "pessoa_ou_agente", decider_label: "Pessoa ou agente (simulado, sem custo)", open: "influencer", open_label: "Influencer · Trocar a pessoa" }),
    item({ key: "d", source: "laboratorio", title: "41 fichas do Laboratório propostas, não revisadas", project_id: null, project_name: null, open: "laboratorio", open_label: "Laboratório · Acervo", count: 41 }),
  ],
};

// O caso do Jonny: a imagem pendente vem antes da ficha, que espera por ela.
const jonny = { source: "influencer", project_name: "Influencers", open: "influencer", entity_id: E, entity_name: "Jonny", open_label: "Ficha de Jonny" } as const;
const imagem = item({ ...jonny, key: "influencer:img", title: "Imagem de Jonny", detail: "Imagem “frente” · imagem-mestra da ficha", thumbnail_asset_id: "asset-1",
  action: { kind: "biblioteca", subject_type: "library_reference", subject_id: "ref-1", revision: 2 } });
const ficha = item({ ...jonny, key: "influencer:ficha", title: "Ficha de Jonny", detail: "Ficha de influencer, revisão 1.", thumbnail_asset_id: "asset-1",
  action: { kind: "ficha_influencer", subject_type: null, subject_id: E, revision: 1 }, waits_for: ["influencer:img"] });
const approved = (title: string, at: string): DecidedToday => ({
  at, title, summary: `${title} aprovada por Coletex.`, decision: "approved", actor: "Coletex", project_id: P, project_name: "Influencers",
});

afterEach(() => { vi.restoreAllMocks(); sessionStorage.clear(); window.location.hash = ""; });

const row = (name: string) => screen.getAllByTestId("inbox-item").find((r) => r.querySelector("strong")?.textContent === name)!;
/** Abre todos os grupos recolhidos da página atual. */
async function openGroups(user: UserEvent) {
  for (const toggle of await screen.findAllByRole("button", { expanded: false })) await user.click(toggle);
}

it("cada item sem ação abre a tela da decisão e o filtro separa quem decide", async () => {
  vi.spyOn(api, "pendingDecisions").mockResolvedValue(box);
  renderApp(<InboxPage />);
  const user = userEvent.setup();
  // Esteira e vaga do mesmo projeto ficam num grupo do episódio; simulado e Laboratório, cada um no seu.
  expect((await screen.findAllByTestId("inbox-group")).map(g => g.getAttribute("aria-label"))).toEqual([
    "Herança 7 — 2 pendências do episódio", "Trocar a pessoa: executar o simulado (sem custo)", "41 fichas do Laboratório propostas, não revisadas",
  ]);
  expect(screen.queryByTestId("inbox-item")).not.toBeInTheDocument();
  await openGroups(user);
  const rows = screen.getAllByTestId("inbox-item");
  const hrefs = rows.map((r) => within(r).getByRole("link", { name: /Abrir/ }).getAttribute("href"));
  expect(hrefs).toEqual([`#/projeto/${P}/esteira`, `#/projeto/${P}/publicacao`, `#/projeto/${P}/influencer`, "#/laboratorio?aba=acervo"]);
  expect(rows[1]).toHaveTextContent("Ep. 7 · A Herança");
  expect(rows[0]).toHaveTextContent("Revisor (Claude ou Coletex)");
  expect(screen.queryByRole("button", { name: /^Aprovar/ })).not.toBeInTheDocument();

  await user.selectOptions(screen.getByRole("combobox", { name: "Quem decide" }), "pessoa");
  expect(screen.getAllByTestId("inbox-item")).toHaveLength(2);
  expect(screen.queryByText("Esteira: Aprovação dos quadros A")).not.toBeInTheDocument();
  expect(screen.queryByText(/executar o simulado/)).not.toBeInTheDocument();
});

it("caixa vazia diz que nada espera decisão e que nada foi decidido hoje; a rota tem endereço próprio", async () => {
  vi.spyOn(api, "pendingDecisions").mockResolvedValue(caixa([]));
  renderApp(<InboxPage />);
  expect(await screen.findByText("Nada esperando decisão")).toBeInTheDocument();
  expect(screen.getByText("Nada decidido hoje.")).toBeInTheDocument();
  expect(parseHash("#/para-aprovar")).toEqual({ page: "inbox" });
});

it("vindo do cartão da Biblioteca (?item=), mostra só as pendências do item, conta só elas e volta para tudo ou para o item", async () => {
  vi.spyOn(api, "pendingDecisions").mockResolvedValue({ ...box, total: 6, items: [...box.items, imagem, ficha] });
  expect(parseHash(`#/para-aprovar?item=${E}`)).toEqual({ page: "inbox", entityId: E });
  expect(parseHash("#/para-aprovar?item=qualquer")).toEqual({ page: "inbox" });
  renderApp(<InboxPage entityId={E} />);
  const rows = await screen.findAllByTestId("inbox-item");
  expect(rows.map((r) => r.querySelector("strong")?.textContent)).toEqual(["Imagem de Jonny", "Ficha de Jonny"]);
  // Página nova (UX-S1): a etiqueta "Todos" conta só as pendências do item; os grupos dele já vêm abertos.
  expect(screen.getByRole("button", { name: /^Todos/ })).toHaveTextContent("Todos 2");
  expect(screen.getByRole("link", { name: "Mostrar tudo o que espera decisão" })).toHaveAttribute("href", "#/para-aprovar");
  expect(screen.getByRole("link", { name: "Voltar para o item na Biblioteca" })).toHaveAttribute("href", `#/projeto/${P}/biblioteca/${E}?passo=imagens`);
});

it("aprova na linha em ordem: a ficha espera a imagem, o aviso diz o que foi aprovado e o item sai da lista", async () => {
  let current = caixa([imagem, ficha]);
  vi.spyOn(api, "pendingDecisions").mockImplementation(async () => current);
  const decide = vi.spyOn(api, "decide").mockImplementation(async () => {
    current = caixa([ficha], [approved("Imagem de Jonny", "2026-10-11T13:05:00Z")]);
    return {} as DecisionResult;
  });
  const decideProfile = vi.spyOn(api, "decideInfluencerProfile").mockImplementation(async () => {
    current = caixa([], [approved("Ficha de Jonny", "2026-10-11T13:06:00Z"), approved("Imagem de Jonny", "2026-10-11T13:05:00Z")]);
    return {} as InfluencerProfileView;
  });
  renderApp(<InboxPage />);
  const user = userEvent.setup();
  await screen.findAllByTestId("inbox-group");
  await openGroups(user);

  // Pendente: nome claro, miniatura e a dependência à vista; a ficha ainda não aprova.
  const fichaRow = row("Ficha de Jonny");
  expect(within(fichaRow).getByTestId("inbox-order")).toHaveTextContent("Aprove antes: Imagem de Jonny.");
  expect(within(fichaRow).getByRole("button", { name: "Aprovar Ficha de Jonny" })).toBeDisabled();
  expect(within(fichaRow).getByRole("link", { name: /Abrir ficha/ })).toHaveAttribute("href", `#/projeto/${P}/influencer/${E}`);
  expect(row("Imagem de Jonny").querySelector("img")).toHaveAttribute("src", "/api/assets/asset-1/content");

  await user.click(screen.getByRole("button", { name: "Aprovar Imagem de Jonny" }));
  expect(decide).toHaveBeenCalledWith({ subject_type: "library_reference", subject_id: "ref-1", subject_revision: 2, decision: "approved" });
  await waitFor(() => expect(screen.getAllByTestId("inbox-item")).toHaveLength(1));
  expect(toastText()).toContain("Aprovado: Imagem de Jonny (Influencers).");
  expect(screen.queryByTestId("inbox-order")).not.toBeInTheDocument();
  expect(screen.getAllByTestId("decided-today").map((li) => li.textContent)).toEqual([expect.stringContaining("AprovadoImagem de Jonny")]);

  await user.click(screen.getByRole("button", { name: "Aprovar Ficha de Jonny" }));
  expect(decideProfile).toHaveBeenCalledWith(E, { expected_revision: 1, decision: "approved" });
  expect(await screen.findByText("Nada esperando decisão")).toBeInTheDocument();
  expect(toastText()).toContain("Aprovado: Ficha de Jonny (Influencers).");
  const today = screen.getAllByTestId("decided-today");
  expect(today.map((li) => within(li).getByText(/de Jonny$/).textContent)).toEqual(["Ficha de Jonny", "Imagem de Jonny"]);
  expect(screen.getByTestId("inbox-history").querySelector("summary")).toHaveTextContent("Histórico de hoje 2");
});

it("recusar pede confirmação; erro da rota aparece e o item continua", async () => {
  vi.spyOn(api, "pendingDecisions").mockResolvedValue(caixa([imagem]));
  const decide = vi.spyOn(api, "decide").mockRejectedValueOnce(new Error("A imagem está na revisão 3.")).mockResolvedValue({} as DecisionResult);
  renderApp(<InboxPage />);
  const user = userEvent.setup();
  await screen.findAllByTestId("inbox-item");

  await user.click(screen.getByRole("button", { name: "Aprovar Imagem de Jonny" }));
  await waitFor(() => expect(toastText()).toContain("Não foi possível aprovar Imagem de Jonny: A imagem está na revisão 3."));
  expect(screen.getAllByTestId("inbox-item")).toHaveLength(1);

  await user.click(screen.getByRole("button", { name: "Recusar Imagem de Jonny" }));
  await answerDialog(user, "Cancelar");
  expect(decide).toHaveBeenCalledTimes(1);
  await user.click(screen.getByRole("button", { name: "Recusar Imagem de Jonny" }));
  await answerDialog(user, "Recusar");
  expect(decide).toHaveBeenLastCalledWith({ subject_type: "library_reference", subject_id: "ref-1", subject_revision: 2, decision: "rejected" });
  await waitFor(() => expect(toastText()).toContain("Recusado: Imagem de Jonny (Influencers)."));
});

it("ficha incompleta mostra o que falta e não aprova na linha", async () => {
  const incompleta = { ...ficha, waits_for: [], blockers: ["Escreva os 3 bordões (há 1)."] };
  vi.spyOn(api, "pendingDecisions").mockResolvedValue(caixa([incompleta]));
  renderApp(<InboxPage />);
  const fichaRow = (await screen.findAllByTestId("inbox-item"))[0]!;
  expect(within(fichaRow).getByRole("list", { name: "Falta na ficha" })).toHaveTextContent("Escreva os 3 bordões (há 1).");
  expect(within(fichaRow).getByRole("button", { name: "Aprovar Ficha de Jonny" })).toBeDisabled();
  expect(within(fichaRow).getByRole("button", { name: "Recusar Ficha de Jonny" })).toBeEnabled();
});

it("o contador do topo aparece em qualquer página, leva à lista e acompanha a aprovação", async () => {
  const shared = item({ key: "shared", decider: "pessoa_ou_agente" });
  const reviewer = item({ key: "reviewer", decider: "revisor" });
  const withOthers = (items: PendingItem[]) => ({
    ...caixa([...items, shared, reviewer]), by_decider: { pessoa: items.length, revisor: 1, pessoa_ou_agente: 1 },
  });
  let current = withOthers([imagem, ficha]);
  vi.spyOn(api, "pendingDecisions").mockImplementation(async () => current);
  vi.spyOn(api, "listProjects").mockResolvedValue([]);
  vi.spyOn(api, "listPackages").mockResolvedValue([]);
  vi.spyOn(api, "decide").mockImplementation(async () => {
    current = withOthers([ficha]);
    return {} as DecisionResult;
  });
  const user = userEvent.setup();
  render(<App />);
  const counter = await screen.findByRole("link", { name: /Para aprovar/ });
  await waitFor(() => {
    expect(counter.querySelector("strong")).toHaveTextContent("2 suas");
    expect(counter.querySelector(".topnav__count")).toHaveTextContent("4 no total");
  });
  expect(counter).toHaveAttribute("href", "#/para-aprovar");

  await user.click(counter);
  await user.click(await screen.findByRole("button", { name: /Jonny — 1 referência nova/ }));
  await user.click(await screen.findByRole("button", { name: "Aprovar Imagem de Jonny" }));
  await waitFor(() => {
    expect(counter.querySelector("strong")).toHaveTextContent("1 suas");
    expect(counter.querySelector(".topnav__count")).toHaveTextContent("3 no total");
    expect(counter).toHaveAttribute("aria-current", "page");
  });
});


it("montagem indisponível não esconde a ação de avaliar um vídeo de cena", async () => {
  vi.spyOn(api, "pendingDecisions").mockResolvedValue(caixa([]));
  vi.spyOn(api, "listProjects").mockResolvedValue([{ id: P, name: "Projeto sem montagem" } as ProjectSummary]);
  const video: GenerationResult = {
    id: "video-importado", project_id: P, media_kind: "video", original_name: "resultado-importado.mp4",
    mime_type: "video/mp4", sha256: "a".repeat(64), size_bytes: 1024, duration_us: 5_000_000,
    width: 720, height: 1280, has_audio: true, media_check: "ok", media_problem: null,
    export_id: null, export_code: null, item_code: null, block_id: null, block_position: null,
    prompt_id: null, prompt_revision: null, planned_duration_us: null, duration_delta_us: null,
    association: "unassigned", association_note: null, status: "needs_review", status_label: "Para conferir",
    stale: false, stale_reason: null, competing: 0, revision: 1,
    decided_by: null, decided_at: null, decision_note: null, created_at: "2026-10-11T12:00:00Z",
  };
  vi.spyOn(api, "listResults").mockResolvedValue([video]);
  vi.spyOn(api, "getTimeline").mockRejectedValue(new Error("Não há áudio original para a montagem"));
  vi.spyOn(api, "agentRequests").mockResolvedValue([]);
  vi.spyOn(api, "videoReviews").mockResolvedValue([]);
  renderApp(<InboxPage />);
  const user = userEvent.setup();
  // Pedir avaliação fica em “Ferramentas do agente”, recolhido no fim; um clique abre.
  expect(screen.getByTestId("inbox-agent-tools")).not.toHaveAttribute("open");
  await user.click(screen.getByText("Ferramentas do agente"));
  const project = screen.getByRole("combobox", { name: "Projeto do vídeo" });
  await within(project).findByRole("option", { name: "Projeto sem montagem" });
  await user.selectOptions(project, P);
  expect(await screen.findByRole("heading", { name: /resultado-importado\.mp4/ })).toBeVisible();
  expect(screen.getByRole("button", { name: "Pedir avaliação do agente" })).toBeEnabled();
  expect(await screen.findByRole("link", { name: "Conferir montagem no projeto" })).toHaveAttribute("href", `#/projeto/${P}/producao`);
});

// UX-S1: o caso real de 12/10, “Personagem novo: Jonny” no fim de uma fila longa.
const P2 = "33333333-3333-3333-3333-333333333333";
const jonnyRef = (i: number) => item({ key: `biblioteca:ref${i}`, source: "biblioteca", title: "Imagem de Jonny", detail: `vista ${i}`, project_name: "Influencers",
  open: "biblioteca", entity_id: E, entity_name: "Jonny", thumbnail_asset_id: `asset-${i}`,
  action: { kind: "biblioteca", subject_type: "library_reference", subject_id: `ref-${i}`, revision: 1 } });
const candidate = (i: number, name: string) => item({ key: `personagens_novos:c${i}`, source: "personagens_novos", title: `Personagem novo: ${name}`,
  project_id: null, project_name: null, open: "personagens", open_label: "Personagens novos" });
const post = item({ key: `publicacao:${P2}:url`, source: "publicacao", title: "Post sem URL: completar o registro", project_id: P2,
  project_name: "A Herança do Seu Abacaxi — Ep. 1", episode: "Ep. 1 · A Herança do Seu Abacaxi", open: "publicacao", open_label: "Publicação do projeto" });
const longQueue = () => caixa([
  ...[1, 2, 3, 4, 5].map(jonnyRef),
  ...Array.from({ length: 30 }, (_, i) => candidate(i, `Figurante ${i + 1}`)),
  post,
  candidate(99, "Jonny"),
]);
const tags = () => within(screen.getByRole("group", { name: "Tipo" })).getAllByRole("button").map(b => b.textContent);
const groupNames = () => screen.getAllByTestId("inbox-group").map(g => g.getAttribute("aria-label"));

it("busca e etiquetas por tipo acham o personagem do fim da fila sem rolar", async () => {
  vi.spyOn(api, "pendingDecisions").mockResolvedValue(longQueue());
  renderApp(<InboxPage />);
  const user = userEvent.setup();
  await screen.findAllByTestId("inbox-group");
  expect(tags()).toEqual(["Todos 37", "Vídeos 0", "Referências 5", "Fichas 0", "Personagens 31", "Roteiros e prompts 0", "Episódios 1", "Outros 0"]);
  expect(screen.getAllByTestId("inbox-group")).toHaveLength(10);
  expect(screen.queryByRole("button", { name: /Personagem novo: Jonny/ })).not.toBeInTheDocument();

  // Busca sem diferenciar maiúsculas: as 5 referências do Jonny num grupo e o candidato Jonny, nada mais.
  await user.type(screen.getByRole("searchbox"), "jonny");
  expect(groupNames()).toEqual(["Jonny — 5 referências novas", "Personagem novo: Jonny"]);
  expect(tags()).toEqual(["Todos 6", "Vídeos 0", "Referências 5", "Fichas 0", "Personagens 1", "Roteiros e prompts 0", "Episódios 0", "Outros 0"]);
  expect(screen.queryByRole("navigation", { name: "Páginas de grupos" })).not.toBeInTheDocument();

  // A etiqueta deixa um grupo só, que já abre com as 5 imagens.
  await user.click(screen.getByRole("button", { name: "Referências 5" }));
  const cards = screen.getAllByTestId("inbox-item");
  expect(cards).toHaveLength(5);
  expect(cards.map(card => card.querySelector("img")?.getAttribute("src"))).toEqual([1, 2, 3, 4, 5].map(i => `/api/assets/asset-${i}/content`));

  // Sem acento também acha (Herança → heranca), pelo projeto ou episódio.
  await user.click(screen.getByRole("button", { name: "Limpar filtros" }));
  await user.type(screen.getByRole("searchbox"), "heranca");
  expect(groupNames()).toEqual(["Post sem URL: completar o registro"]);
  expect(within(screen.getByTestId("inbox-item")).getByRole("link", { name: /Abrir/ })).toHaveAttribute("href", `#/projeto/${P2}/publicacao`);

  await user.clear(screen.getByRole("searchbox"));
  await user.type(screen.getByRole("searchbox"), "ninguém");
  expect(screen.getByText("Nada com estes filtros")).toBeInTheDocument();
});

it("10 grupos por página; filtrar volta à primeira página", async () => {
  vi.spyOn(api, "pendingDecisions").mockResolvedValue(longQueue());
  renderApp(<InboxPage />);
  const user = userEvent.setup();
  const pages = await screen.findByRole("navigation", { name: "Páginas de grupos" });
  expect(pages).toHaveTextContent("Página 1 de 4");
  expect(groupNames()[0]).toBe("Jonny — 5 referências novas");
  await user.click(within(pages).getByRole("button", { name: "Próxima" }));
  expect(pages).toHaveTextContent("Página 2 de 4");
  expect(groupNames()).toEqual(Array.from({ length: 10 }, (_, i) => `Personagem novo: Figurante ${i + 10}`));
  await user.click(screen.getByRole("button", { name: "Próxima" }));
  await user.click(screen.getByRole("button", { name: "Próxima" }));
  expect(groupNames()).toEqual(["Personagem novo: Figurante 30", "Post sem URL: completar o registro", "Personagem novo: Jonny"]);
  expect(screen.getByRole("button", { name: "Próxima" })).toBeDisabled();

  await user.selectOptions(screen.getByRole("combobox", { name: "Projeto" }), P2);
  expect(groupNames()).toEqual(["Post sem URL: completar o registro"]);
  await user.selectOptions(screen.getByRole("combobox", { name: "Projeto" }), "");
  expect(screen.getByRole("navigation", { name: "Páginas de grupos" })).toHaveTextContent("Página 1 de 4");
});

it("na tela aberta daqui aparece “Voltar para Para aprovar”, que volta com a busca e o grupo abertos", async () => {
  window.location.hash = "#/para-aprovar";
  vi.spyOn(api, "pendingDecisions").mockResolvedValue(longQueue());
  vi.spyOn(api, "listProjects").mockResolvedValue([]);
  vi.spyOn(api, "listPackages").mockResolvedValue([]);
  const user = userEvent.setup();
  render(<App />);
  await user.type(await screen.findByRole("searchbox"), "Herança");
  await user.click(await screen.findByRole("link", { name: /^Abrir/ }));
  await waitFor(() => expect(window.location.hash).toBe(`#/projeto/${P2}/publicacao`));

  await user.click(await screen.findByRole("link", { name: "Voltar para Para aprovar" }));
  expect(await screen.findByRole("searchbox")).toHaveValue("Herança");
  expect(await screen.findByRole("button", { name: /Post sem URL/, expanded: true })).toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "Voltar para Para aprovar" })).not.toBeInTheDocument();

  // Indo para outro lugar, o voltar some e a origem é esquecida.
  await user.click(screen.getByRole("link", { name: /^Abrir/ }));
  await screen.findByRole("link", { name: "Voltar para Para aprovar" });
  await user.click(screen.getByRole("link", { name: "Séries" }));
  await waitFor(() => expect(screen.queryByRole("link", { name: "Voltar para Para aprovar" })).not.toBeInTheDocument());
  expect(sessionStorage.length).toBe(0);
});
