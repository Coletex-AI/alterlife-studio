// Decidir só em Para aprovar (Coletex, 12/10): roteiro autoral, sinopse, prompt, ficha dramática e voz entram na caixa,
// decidem pela rota que já existe com a revisão exata e abrem o texto completo para ler antes. O revisor (Claude ou
// Coletex) decide na linha; a voz é só da pessoa. Aprovar o roteiro pede confirmação (cria cenas e falas).
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import type { PendingDecisions, PendingItem } from "../src/api/caixa";
import { api } from "../src/api/client";
import { parseHash, paths } from "../src/navigation";
import { InboxPage } from "../src/pages/inbox/InboxPage";
import { answerDialog, renderApp } from "./render";

const P = "11111111-1111-4111-8111-111111111111";
const E = "22222222-2222-4222-8222-222222222222";
const PROMPT = "33333333-3333-4333-8333-333333333333";
const PROPOSAL = "44444444-4444-4444-8444-444444444444";
const revisor = { decider: "revisor", decider_label: "Revisor (Claude ou Coletex)" } as const;
const item = (patch: Partial<PendingItem>): PendingItem => ({
  key: "k", source: "roteiro", title: "t", detail: null, project_id: P, project_name: "O bolo da mãe", episode: null,
  since: "2026-10-13T12:00:00Z", requested_by: "Claude (agente)", decider: "pessoa", decider_label: "Pessoa (Coletex)",
  open: "roteiro", open_label: "Abrir o roteiro", count: null, entity_id: null, entity_name: null, thumbnail_asset_id: null,
  action: null, waits_for: [], blockers: [], ...patch,
});
const roteiro = item({ ...revisor, key: `roteiro:${P}:roteiro`, title: "Roteiro autoral · O bolo da mãe",
  detail: "Revisão 2: 6 cenas, 48 s. Aprovar cria ou atualiza as cenas, as falas e os roteiros de produção em rascunho.",
  action: { kind: "roteiro_autoral", subject_type: null, subject_id: P, revision: 2 } });
const prompt = item({ ...revisor, key: `prompt:${PROMPT}`, source: "prompt", open: "prompts", open_label: "Abrir o texto completo",
  title: "Prompt da cena 03 · A professora prova", detail: "Revisão 4. Plano médio na cozinha…", block_id: "b3",
  action: { kind: "prompt", subject_type: "prompt", subject_id: PROMPT, revision: 4 } });
const ficha = item({ ...revisor, key: `ficha_dramatica:${E}:ficha_dramatica`, source: "ficha_dramatica", open: "item_biblioteca",
  open_label: "Abrir a ficha de Framboesa", title: "Ficha dramática de Framboesa", entity_id: E, entity_name: "Framboesa",
  action: { kind: "ficha_dramatica", subject_type: null, subject_id: E, revision: 1 } });
const voz = item({ key: `voz:${PROPOSAL}`, source: "voz", open: "vozes", open_label: "Abrir Vozes para ouvir",
  title: "Voz “Narradora” para Dona Melancia", detail: "Motivo: calma e grave", entity_id: "55555555-5555-4555-8555-555555555555",
  entity_name: "Dona Melancia", action: { kind: "voz_personagem", subject_type: null, subject_id: PROPOSAL, revision: 1 } });
const caixa = (items: PendingItem[]): PendingDecisions => ({
  today: "2026-10-13", total: items.length, by_decider: { revisor: 3, pessoa: 1 }, notes: [], items, decided_today: [],
});

afterEach(() => { vi.restoreAllMocks(); sessionStorage.clear(); window.location.hash = ""; });

async function openAll() {
  const user = userEvent.setup();
  for (const toggle of await screen.findAllByRole("button", { expanded: false })) await user.click(toggle);
  return user;
}
const card = (title: string) => screen.getAllByTestId("inbox-item").find(r => r.querySelector("strong")?.textContent === title)!;

it("cada decisão nova chama a rota existente com a revisão exata e tem o link para ler tudo", async () => {
  const pending = vi.spyOn(api, "pendingDecisions").mockResolvedValue(caixa([roteiro, prompt, ficha, voz]));
  const script = vi.spyOn(api, "decideAuthoredScript").mockResolvedValue({} as never);
  const decide = vi.spyOn(api, "decide").mockResolvedValue({} as never);
  const profile = vi.spyOn(api, "decideDramaticProfile").mockResolvedValue({} as never);
  const voice = vi.spyOn(api, "decideVoiceProposal").mockResolvedValue({} as never);
  renderApp(<InboxPage />);
  const user = await openAll();

  expect(within(card(prompt.title)).getByRole("link", { name: "Abrir o texto completo" })).toHaveAttribute("href", paths.prompts(P, "b3"));
  expect(within(card(ficha.title)).getByRole("link", { name: "Abrir a ficha de Framboesa" })).toHaveAttribute("href", paths.libraryItem(P, E));
  expect(within(card(voz.title)).getByRole("link", { name: "Abrir Vozes para ouvir" })).toHaveAttribute("href", paths.voices);
  expect(within(card(roteiro.title)).getByRole("link", { name: "Abrir o roteiro" })).toHaveAttribute("href", paths.script(P));

  // Roteiro: aprovar cria cenas e falas, então pergunta antes.
  await user.click(within(card(roteiro.title)).getByRole("button", { name: `Aprovar ${roteiro.title}` }));
  expect(screen.getByRole("dialog")).toHaveTextContent("Nada vai ao Flow e nada gasta crédito.");
  await answerDialog(user, "Aprovar a revisão 2");
  await waitFor(() => expect(script).toHaveBeenCalledWith(P, { expected_revision: 2, decision: "approved" }));

  pending.mockResolvedValue(caixa([prompt, ficha, voz]));
  await user.click(within(card(prompt.title)).getByRole("button", { name: `Aprovar ${prompt.title}` }));
  await waitFor(() => expect(decide).toHaveBeenCalledWith({ subject_type: "prompt", subject_id: PROMPT, subject_revision: 4, decision: "approved" }));

  await user.click(within(card(ficha.title)).getByRole("button", { name: `Recusar ${ficha.title}` }));
  expect(screen.getByRole("dialog")).toHaveTextContent("A revisão 1 da ficha dramática fica recusada.");
  await answerDialog(user, "Recusar");
  await waitFor(() => expect(profile).toHaveBeenCalledWith(E, { expected_revision: 1, decision: "rejected" }));

  await user.click(within(card(voz.title)).getByRole("button", { name: `Aprovar ${voz.title}` }));
  await waitFor(() => expect(voice).toHaveBeenCalledWith(PROPOSAL, "approved"));
});

it("roteiro com fonte alterada mostra o motivo e não deixa aprovar; recusar continua possível", async () => {
  const blocked = { ...roteiro, blockers: ["Cadastro do personagem “Framboesa”: na revisão 2 (a leitura usou a 1)."] };
  vi.spyOn(api, "pendingDecisions").mockResolvedValue(caixa([blocked]));
  renderApp(<InboxPage />);
  // Um só grupo já abre sozinho.
  await screen.findAllByTestId("inbox-item");
  const row = card(roteiro.title);
  expect(row).toHaveTextContent("na revisão 2 (a leitura usou a 1)");
  expect(within(row).getByRole("button", { name: `Aprovar ${roteiro.title}` })).toBeDisabled();
  expect(within(row).getByRole("button", { name: `Recusar ${roteiro.title}` })).toBeEnabled();
});

it("prompts do mesmo projeto ficam num grupo “Roteiros e prompts” e podem ir em lote depois de vistos", async () => {
  const second = { ...prompt, key: "prompt:outro", title: "Prompt da cena 04 · O elogio", action: { ...prompt.action!, subject_id: "outro" } };
  vi.spyOn(api, "pendingDecisions").mockResolvedValue(caixa([prompt, second]));
  renderApp(<InboxPage />);
  const groups = await screen.findAllByTestId("inbox-group");
  expect(groups.map(g => g.getAttribute("aria-label"))).toEqual(["O bolo da mãe — 2 roteiros e prompts"]);
  expect(within(screen.getByRole("group", { name: "Tipo" })).getByRole("button", { name: /Roteiros e prompts 2/ })).toBeInTheDocument();
});

it("o link de uma decisão exata abre só ela, pela origem: o mesmo id de outra origem não entra", async () => {
  const other = item({ key: `biblioteca:${P}`, source: "biblioteca", title: "Outra origem com o mesmo id", action: null });
  vi.spyOn(api, "pendingDecisions").mockResolvedValue(caixa([roteiro, other]));
  renderApp(<InboxPage requestId={P} requestSource="roteiro" returnTo={paths.script(P)} />);
  await waitFor(() => expect(screen.getAllByTestId("inbox-group")).toHaveLength(1));
  expect(screen.getByTestId("inbox-group")).toHaveAttribute("aria-label", roteiro.title);
});

it("cena com prompt esperando decide na linha; ?cena= abre a revisão em conjunto dela em Para aprovar", async () => {
  const B = "66666666-6666-4666-8666-666666666666";
  const cena = item({ ...revisor, key: `cena:${B}`, source: "cena", open: "estudio", open_label: "Abrir a cena no Estúdio",
    title: "Cena 03 · O casal encontra as bebês", block_id: B, action: { kind: "cena", subject_type: "storyboard_block", subject_id: B, revision: 2 } });
  const doPrompt = { ...prompt, block_id: B };
  const outra = item({ key: "esteira:x", source: "esteira", open: "esteira", title: "Outra decisão do projeto" });
  vi.spyOn(api, "pendingDecisions").mockResolvedValue(caixa([cena, doPrompt, outra]));
  const set = vi.spyOn(api, "reviewSet").mockResolvedValue({ project_id: P, block_ids: [B], excluded: [], needs_note: false,
    items: [{ subject_type: "storyboard_block", subject_id: B, revision: 2, label: "Cena 03", state: "draft", blocks: [3], provisional: false }] });
  const decide = vi.spyOn(api, "decide").mockResolvedValue({} as never);

  expect(parseHash(paths.inboxScene(P, B, paths.prompts(P, B)))).toEqual({ page: "inbox", sceneBlockId: B, sceneProjectId: P, returnTo: paths.prompts(P, B) });
  renderApp(<InboxPage sceneBlockId={B} sceneProjectId={P} returnTo={paths.prompts(P, B)} />);
  expect(await screen.findByTestId("review-set")).toBeInTheDocument();
  expect(set).toHaveBeenCalledWith(P, [B]);
  expect(screen.getByRole("link", { name: "Voltar à origem" })).toHaveAttribute("href", paths.prompts(P, B));
  await screen.findAllByTestId("inbox-group");
  expect(screen.queryByText("Outra decisão do projeto")).not.toBeInTheDocument(); // só o que é desta cena
  const user = userEvent.setup();
  for (const toggle of screen.queryAllByRole("button", { expanded: false })) await user.click(toggle);
  expect(within(card(cena.title)).getByRole("link", { name: "Abrir a cena no Estúdio" })).toHaveAttribute("href", paths.project(P, B));
  await user.click(within(card(cena.title)).getByRole("button", { name: `Aprovar ${cena.title}` }));
  await waitFor(() => expect(decide).toHaveBeenCalledWith({ subject_type: "storyboard_block", subject_id: B, subject_revision: 2, decision: "approved" }));
});
