// UX-S5: Personagens novos com abas (Para decidir · Em andamento · Histórico), 12 cartões por página, conferência
// ampla e fila do Gemini resumida, com recusas sempre visíveis; atalhos abrem a aba, a página e o item certos.
import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { Candidate, CandidateState, GeminiSheet } from "../src/api/candidates";
import { api } from "../src/api/client";
import type { ProjectSummary, ReviewerIdentity } from "../src/api/types";
import { ShowDestination, showDestination } from "../src/components/ShowDestination";
import { parseHash, paths } from "../src/navigation";
import { CandidatesPage } from "../src/pages/candidates/CandidatesPage";
import { InboxPage } from "../src/pages/inbox/InboxPage";
import { renderApp } from "./render";

const P = "11111111-1111-1111-1111-111111111111";
const id = (n: number) => `00000000-0000-4000-8000-${String(n).padStart(12, "0")}`;
const view = (cid: string, v: string, label: string) => ({
  view: v, label, file: `${v}.png`, url: `/api/candidatos/${cid}/imagens/${v}.png`, sha256: "a".repeat(64), width: 512, height: 512, seed: null, prompt: `prompt ${v}`,
});
function candidate(n: number, state: CandidateState = "pending", patch: Partial<Candidate> = {}): Candidate {
  const cid = id(n);
  return {
    id: cid, external_id: `ext-${n}`, origin: "colab", origin_label: "Colab", kind: "character", kind_label: "Personagem", style: "realista",
    name: `Personagem ${n}`, identity_spec: "id", style_spec: "s", model: "Qwen", lora: null, seed: null, prompt: "p", license: "Uso interno",
    reference: { descricao: "", arquivo: null, sha256: null, url: null },
    views: [view(cid, "frente", "Frente"), view(cid, "perfil", "Perfil"), view(cid, "costas", "Costas")],
    provenance_line: "Colab", state, submitted_by: "Agente", submitted_kind: "agent", created_at: "2026-10-12T10:00:00Z",
    decided_by: state === "pending" ? null : "Coletex", decided_at: null, decision_note: null, variation_of: null, variation_request_id: null,
    suggested_project_id: P, project_id: null, entity_id: null, ...patch,
  };
}
const request = (rid: string, label: string, state: GeminiSheet["requests"][number]["state"], extra: Partial<GeminiSheet["requests"][number]> = {}) => ({
  id: rid, view: label.toLowerCase(), label, state, attempts: 1, account: 2, duration_ms: 31_000, sha256: null, width: null, height: null,
  last_error: null, prompt: `Prompt final de ${label}`, refusal_text: null, prompt_history: [], image_url: null, pose_similarity: null, ...extra,
});
const sheet = (sid: string, name: string, state: GeminiSheet["state"], requests: GeminiSheet["requests"]): GeminiSheet => ({
  id: sid, name, kind: "character", style: "s", description: "d", state, variation_of: null, candidate_id: null,
  created_at: new Date().toISOString(), finished_at: state === "queued" ? null : new Date().toISOString(), message: null, requested_by: "Coletex",
  conversation_url: null, conversation_images: 0, requests,
});

// 14 para decidir (2 páginas), 1 variação, 2 aprovados, 1 recusado, 1 retirado.
const ALL: Candidate[] = [
  ...Array.from({ length: 14 }, (_, i) => candidate(i + 1)),
  candidate(20, "variation", { decision_note: "olhos maiores" }),
  candidate(21, "approved"), candidate(22, "approved"),
  candidate(23, "rejected", { decision_note: "fora do estilo" }),
  candidate(24, "withdrawn"),
];
const project = { id: P, name: "Herança" } as ProjectSummary;

function mockApi(sheets: GeminiSheet[] = []) {
  vi.spyOn(api, "candidates").mockResolvedValue({ candidates: ALL });
  vi.spyOn(api, "listProjects").mockResolvedValue([project]);
  vi.spyOn(api, "reviewer").mockResolvedValue({ name: "Coletex", kind: "human" } as ReviewerIdentity);
  vi.spyOn(api, "geminiSheets").mockResolvedValue({ sheets, pause_seconds: 40 });
}
const names = () => screen.getAllByTestId("cand-card").map((card) => card.getAttribute("aria-label"));
beforeEach(() => {
  Element.prototype.scrollIntoView = vi.fn();
});
afterEach(() => vi.restoreAllMocks());

it("Para decidir: 12 cartões por página com Anterior/Próxima; contagens das três abas", async () => {
  mockApi();
  renderApp(<CandidatesPage />);
  const user = userEvent.setup();
  await waitFor(() => expect(screen.getAllByTestId("cand-card")).toHaveLength(12));
  expect(screen.getByTestId("cand-tab-decidir")).toHaveAttribute("aria-selected", "true");
  expect(screen.getByTestId("cand-tab-decidir")).toHaveTextContent("Para decidir 14");
  expect(screen.getByTestId("cand-tab-andamento")).toHaveTextContent("Em andamento 1");
  expect(screen.getByTestId("cand-tab-historico")).toHaveTextContent("Histórico 4");
  const top = screen.getByRole("navigation", { name: "Páginas (topo)" });
  expect(top).toHaveTextContent("Página 1 de 2 · 1–12 de 14");
  expect(within(top).getByRole("button", { name: "Anterior" })).toBeDisabled();
  // Importação recolhida, mas o alvo dos agentes continua no DOM.
  expect(screen.getByTestId("cand-drop")).not.toBeVisible();

  await user.click(within(top).getByRole("button", { name: "Próxima" }));
  expect(names()).toEqual(["Personagem 13", "Personagem 14"]);
  expect(top).toHaveTextContent("Página 2 de 2 · 13–14 de 14");
  expect(within(top).getByRole("button", { name: "Próxima" })).toBeDisabled();
});

it("busca pelo nome volta à primeira página e Histórico separa aprovados, recusados e retirados", async () => {
  mockApi();
  renderApp(<CandidatesPage />);
  const user = userEvent.setup();
  await screen.findAllByTestId("cand-card");
  await user.click(within(screen.getByRole("navigation", { name: "Páginas (topo)" })).getByRole("button", { name: "Próxima" }));
  await user.type(screen.getByRole("searchbox", { name: "Buscar pelo nome" }), "personagem 1");
  // Personagem 1 e 10–14: cabem numa página.
  expect(names()).toEqual(["Personagem 1", "Personagem 10", "Personagem 11", "Personagem 12", "Personagem 13", "Personagem 14"]);
  expect(screen.queryByTestId("cand-pager")).not.toBeInTheDocument();
  await user.clear(screen.getByRole("searchbox", { name: "Buscar pelo nome" }));

  await user.click(screen.getByTestId("cand-tab-historico"));
  expect(names()).toEqual(["Personagem 21", "Personagem 22"]);
  await user.click(screen.getByRole("button", { name: "Recusados · 1" }));
  expect(names()).toEqual(["Personagem 23"]);
  await user.click(screen.getByRole("button", { name: "Retirados · 1" }));
  expect(screen.getByTestId("cand-card")).toHaveTextContent("Retirado pelo remetente · não é recusa");
});

it("Conferir abre as vistas grandes; aprovar e recusar ficam em Para aprovar, pedir variação continua aqui (12/10)", async () => {
  mockApi();
  const approve = vi.spyOn(api, "approveCandidate");
  renderApp(<CandidatesPage />);
  const user = userEvent.setup();
  const first = (await screen.findAllByTestId("cand-card"))[0]!;
  expect(within(first).queryByText("Prompt final")).not.toBeInTheDocument();
  await user.click(within(first).getByRole("button", { name: "Conferir Personagem 1" }));

  const detail = screen.getByTestId("cand-detail");
  expect(detail).toHaveAttribute("open");
  expect(within(detail).getAllByRole("button", { name: /^Ver imagem: Personagem 1/ })).toHaveLength(3);
  expect(within(detail).getByText("Uso interno")).toBeVisible();
  expect(within(detail).getByTestId("cand-origin")).not.toHaveAttribute("open");
  expect(within(detail).getByRole("button", { name: "Pedir variação" })).toBeEnabled();
  expect(within(detail).queryByRole("button", { name: /^(Aprovar|Recusar)$/ })).not.toBeInTheDocument();
  const link = within(detail).getByRole("link", { name: /Decidir em Para aprovar/ });
  expect(link).toHaveAttribute("href", paths.inboxDecision("personagens_novos", id(1), paths.candidate(id(1))));
  expect(parseHash(link.getAttribute("href")!)).toMatchObject({ page: "inbox", requestId: id(1), requestSource: "personagens_novos",
                                                               returnTo: paths.candidate(id(1)) }); // prettier-ignore
  expect(approve).not.toHaveBeenCalled();
});

it("erro do pedido de variação aparece dentro da conferência, que continua aberta", async () => {
  mockApi();
  vi.spyOn(api, "requestCandidateVariation").mockRejectedValue(new Error("Revisão desatualizada."));
  renderApp(<CandidatesPage />);
  const user = userEvent.setup();
  await user.click((await screen.findAllByRole("button", { name: /^Conferir Personagem 2$/ }))[0]!);
  const detail = screen.getByTestId("cand-detail");
  await user.click(within(detail).getByRole("button", { name: "Pedir variação" }));
  await user.type(within(detail).getByRole("textbox", { name: "O que mudar?" }), "olhos maiores");
  await user.click(within(detail).getByRole("button", { name: "Enviar ao agente" }));
  expect(await within(detail).findByRole("alert")).toHaveTextContent("Revisão desatualizada.");
  expect(screen.getByTestId("cand-detail")).toBeInTheDocument();
});

it("endereço ?candidato= abre a aba, a página e a conferência do item", async () => {
  expect(parseHash(`#/personagens-novos?candidato=${id(13)}`)).toEqual({ page: "candidates", tab: undefined, candidateId: id(13) });
  expect(parseHash("#/personagens-novos?aba=historico")).toEqual({ page: "candidates", tab: "historico", candidateId: undefined });
  expect(parseHash("#/personagens-novos")).toEqual({ page: "candidates", tab: undefined, candidateId: undefined });
  mockApi();
  renderApp(<CandidatesPage candidateId={id(13)} />);
  const detail = await screen.findByTestId("cand-detail");
  expect(within(detail).getByRole("heading", { name: "Personagem 13" })).toBeInTheDocument();
  expect(screen.getByRole("navigation", { name: "Páginas (topo)" })).toHaveTextContent("Página 2 de 2");
});

it("endereço de um recusado abre Histórico › Recusados com a conferência", async () => {
  mockApi();
  renderApp(<CandidatesPage candidateId={id(23)} />);
  const detail = await screen.findByTestId("cand-detail");
  expect(within(detail).getByText("Motivo: fora do estilo")).toBeInTheDocument();
  expect(screen.getByTestId("cand-tab-historico")).toHaveAttribute("aria-selected", "true");
  expect(screen.getByRole("button", { name: "Recusados · 1" })).toHaveAttribute("aria-pressed", "true");
});

it("ShowDestination de um candidato fora da página visível troca a página e destaca o cartão", async () => {
  mockApi();
  window.location.hash = "#/personagens-novos";
  renderApp(<><ShowDestination /><CandidatesPage /></>);
  await waitFor(() => expect(screen.getAllByTestId("cand-card")).toHaveLength(12));
  act(() => showDestination("#/personagens-novos", { selector: `#candidate-${id(14)}` }));
  await waitFor(() => expect(document.getElementById(`candidate-${id(14)}`)).toHaveClass("show-destination"));
  expect(screen.getByRole("navigation", { name: "Páginas (topo)" })).toHaveTextContent("Página 2 de 2");

  act(() => showDestination("#/personagens-novos", { selector: `#candidate-${id(20)}` }));
  await waitFor(() => expect(document.getElementById(`candidate-${id(20)}`)).toHaveClass("show-destination"));
  expect(screen.getByTestId("cand-tab-andamento")).toHaveAttribute("aria-selected", "true");
});

it("Gemini: recusa visível em qualquer aba; resumo por personagem; prompts e contas só ao abrir", async () => {
  const S = "33333333-3333-4333-8333-333333333333";
  mockApi([
    sheet("44444444-4444-4444-8444-444444444444", "Jonny", "done", [request("r1", "Frente", "done"), request("r2", "Folha", "done"), request("r3", "Close", "done")]),
    sheet(S, "Valquíria", "queued", [
      request("r4", "Frente", "done"),
      request("r5", "Perfil", "refused", { refusal_text: "Não posso gerar essa imagem.", attempts: 2 }),
    ]),
  ]);
  renderApp(<CandidatesPage />);
  const user = userEvent.setup();
  const strip = await screen.findByTestId("gemini-strip");
  expect(within(strip).getByRole("alert")).toHaveTextContent("Valquíria · 1 de 2 prontas · Perfil: recusado: revisar o texto");
  expect(strip).not.toHaveTextContent("Jonny");
  expect(screen.getByTestId("cand-tab-andamento")).toHaveTextContent("precisa de você");

  await user.click(screen.getByTestId("cand-tab-andamento"));
  const queue = screen.getByRole("region", { name: "Fila do Gemini web" });
  expect(within(queue).getByRole("button", { name: /^Jonny\s*· 3 de 3 prontas$/ })).toHaveAttribute("aria-expanded", "false");
  expect(queue).toHaveTextContent("Perfil: recusado: revisar o texto. Não posso gerar essa imagem.");
  expect(queue).not.toHaveTextContent("conta 2");
  expect(within(queue).queryByRole("textbox")).not.toBeInTheDocument();

  await user.click(screen.getByTestId("cand-tab-decidir"));
  await user.click(within(screen.getByTestId("gemini-strip")).getByRole("button", { name: "Revisar Valquíria" }));
  expect(screen.getByTestId("cand-tab-andamento")).toHaveAttribute("aria-selected", "true");
  const valquiria = document.getElementById(`gemini-sheet-${S}`)!;
  expect(valquiria).toHaveTextContent("pronta · conta 2 · 31 s");
  expect(within(valquiria).getByRole("button", { name: /^Valquíria\s*· 1 de 2 prontas$/ })).toHaveAttribute("aria-expanded", "true");
});

it("Para aprovar: “Abrir” de um personagem novo leva à conferência dele", async () => {
  vi.spyOn(api, "pendingDecisions").mockResolvedValue({
    today: "2026-10-12", total: 1, by_decider: { pessoa: 1 }, notes: [], decided_today: [],
    items: [{
      key: `personagens_novos:${id(5)}`, source: "personagens_novos", title: "Personagem novo: Personagem 5", detail: null, project_id: P,
      project_name: "Herança", episode: null, since: "2026-10-12T10:00:00Z", requested_by: null, decider: "pessoa", decider_label: "Pessoa (Coletex)",
      open: "personagens", open_label: "Personagens novos", count: null, entity_id: null, entity_name: null, thumbnail_asset_id: null, action: null, waits_for: [], blockers: [],
    }],
  });
  renderApp(<InboxPage />);
  const row = await screen.findByTestId("inbox-item");
  expect(within(row).getByRole("link", { name: /Abrir/ })).toHaveAttribute("href", `#/personagens-novos?candidato=${id(5)}`);
});
