import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { PendingItem } from "../src/api/caixa";
import type { HubSwapRequest } from "../src/api/swaps";
import { parseHash } from "../src/navigation";
import { InboxPage } from "../src/pages/inbox/InboxPage";
import { VideoList } from "../src/pages/influencer/RequestedVideos";
import { App } from "../src/App";
import { leaveInbox } from "../src/lib/returnToInbox";
import { EMPTY_VIEW } from "../src/pages/inbox/grouping";
import { renderApp } from "./render";

const P = "11111111-1111-4111-8111-111111111111";
const A = "22222222-2222-4222-8222-222222222222";
const B = "33333333-3333-4333-8333-333333333333";
const E = "44444444-4444-4444-8444-444444444444";
const origin = `#/projeto/${P}/influencer/${E}?aba=videos`;
const pending = (id: string, step = "conferir"): PendingItem => ({
  key: `trocar_pessoa:${id}:${step}`, source: "trocar_pessoa", title: "Mesmo movimento", detail: null,
  project_id: P, project_name: "Projeto fictício", episode: null, since: "2026-10-12T10:00:00Z",
  requested_by: "Teste", decider: "pessoa", decider_label: "Pessoa", open: "influencer", open_label: "Influencer",
  count: null, entity_id: null, entity_name: null, thumbnail_asset_id: null, action: null, waits_for: [], blockers: [],
});
const request = (id: string, state: HubSwapRequest["state"] = "ready"): HubSwapRequest => ({
  id, project_id: P, post_id: "post", engine: "flow_omni", state, state_label: state, review: "candidate",
  estimate_cents: 0, reserved_cents: 0, estimate_credits: 20, reserved_credits: 0, request_ceiling: null,
  flow_stage: null, retryable: false, segments: [], seams_us: [], error: null, author: "Teste",
  confirmed_by: null, reviewed_by: null, sent_kind: null, people: [], video_url: null, sheet_url: null,
  created_at: "2026-10-12T10:00:00Z", updated_at: "2026-10-12T10:00:00Z",
  intent: { id, post_id: "post", motion_id: "motion", motion_revision: 1, people: [], engine: "flow_omni",
    format: "source", duration: "source", resolution: "720p", keep_audio: false },
});
beforeEach(() => {
  window.sessionStorage.clear();
  vi.spyOn(api, "pendingDecisions").mockResolvedValue({ today: "2026-10-12", total: 2,
    by_decider: { pessoa: 2 }, notes: [], decided_today: [], items: [pending(A), pending(B)] });
  vi.spyOn(api, "personSwap").mockRejectedValue(new Error("Mídia indisponível neste teste isolado"));
});

it("a rota identifica o pedido exato e guarda o retorno à ficha", () => {
  expect(parseHash(`#/para-aprovar?pedido=${A}&voltar=${encodeURIComponent(origin)}`))
    .toEqual({ page: "inbox", requestId: A, returnTo: origin });
});

it("ignora retorno externo e identificador inválido", () => {
  expect(parseHash(`#/para-aprovar?pedido=${A}&voltar=https%3A%2F%2Fexample.com`))
    .toEqual({ page: "inbox", requestId: A });
  expect(parseHash("#/para-aprovar?pedido=invalido&voltar=javascript%3Aalert(1)"))
    .toEqual({ page: "inbox", requestId: "" });
  expect(parseHash("#/para-aprovar?pedido="))
    .toEqual({ page: "inbox", requestId: "" });
});

it("dois vídeos com o mesmo título levam cada um ao próprio pedido", async () => {
  renderApp(<VideoList requests={[request(A), request(B)]} motions={[{ id: "motion", title: "Mesmo movimento" }]} reload={async () => {}} />);
  const links = screen.getAllByRole("link", { name: "Decidir em Para aprovar" });
  expect(links[0]).toHaveAttribute("href", `#/para-aprovar?pedido=${A}&voltar=%23%2Finfluencers`);
  expect(links[1]).toHaveAttribute("href", `#/para-aprovar?pedido=${B}&voltar=%23%2Finfluencers`);
});

it("a lista dentro da ficha conserva sua aba como origem", () => {
  renderApp(<VideoList requests={[request(A)]} returnTo={origin} reload={async () => {}} />);
  expect(screen.getByRole("link", { name: "Decidir em Para aprovar" }))
    .toHaveAttribute("href", `#/para-aprovar?pedido=${A}&voltar=%23%2Fprojeto%2F${P}%2Finfluencer%2F${E}%3Faba%3Dvideos`);
});

it("um identificador de pedido não inclui pendências de outra origem", async () => {
  vi.mocked(api.pendingDecisions).mockResolvedValue({ today: "2026-10-12", total: 2, by_decider: { pessoa: 2 },
    notes: [], decided_today: [], items: [pending(A), { ...pending(A), key: `outra:${A}:conferir`, source: "biblioteca" }] });
  renderApp(<InboxPage requestId={A} />);
  await waitFor(() => expect(screen.getAllByTestId("inbox-group")).toHaveLength(1));
  expect(screen.getByTestId("inbox-group")).toHaveAttribute("data-group", `trocar_pessoa:${A}:conferir`);
});

it("a confirmação de gasto também leva ao pedido, sem autorizar envio", async () => {
  const send = vi.spyOn(api, "sendPersonSwap");
  renderApp(<VideoList requests={[request(A, "awaiting_confirmation")]} reload={async () => {}} />);
  await userEvent.setup().click(screen.getByRole("link", { name: "Confirmar em Para aprovar" }));
  await waitFor(() => expect(window.location.hash).toBe(`#/para-aprovar?pedido=${A}&voltar=%23%2Finfluencers`));
  expect(send).not.toHaveBeenCalled();
});

it("abre só o pedido escolhido mesmo se a sessão tinha filtros de outro projeto", async () => {
  leaveInbox(origin, { ...EMPTY_VIEW, search: "Outro personagem", project: B, kind: "fichas", page: 8 });
  renderApp(<InboxPage requestId={A} returnTo={origin} />);
  await waitFor(() => expect(screen.getAllByTestId("inbox-group")).toHaveLength(1));
  const group = screen.getByTestId("inbox-group");
  expect(group).toHaveAttribute("data-group", `trocar_pessoa:${A}:conferir`);
  await waitFor(() => expect(within(group).getByRole("button", { name: /Mesmo movimento/ })).toHaveAttribute("aria-expanded", "true"));
  expect(screen.getByRole("link", { name: "Voltar à origem" })).toHaveAttribute("href", origin);
});

it("pedido já decidido mostra estado vazio, sem abrir outra decisão com o mesmo título", async () => {
  renderApp(<InboxPage requestId={E} />);
  await screen.findByText(/Este pedido não tem decisão pendente/);
  expect(screen.queryByTestId("inbox-group")).not.toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Mostrar tudo o que espera decisão" })).toHaveAttribute("href", "#/para-aprovar");
});

it("pedido inválido mantém o escopo vazio em vez de exibir pedidos alheios", async () => {
  renderApp(<InboxPage requestId="" />);
  await screen.findByText("Pedido não identificado");
  expect(screen.queryByTestId("inbox-group")).not.toBeInTheDocument();
});

it("o App encaminha o pedido da rota e permite alternar pedidos e voltar à caixa completa", async () => {
  vi.spyOn(api, "listProjects").mockResolvedValue([]);
  vi.spyOn(api, "bridgeStatus").mockResolvedValue({ available: false, flow_open: false, links: [], requests: [] });
  vi.spyOn(window, "scrollTo").mockImplementation(() => {});
  window.location.hash = `#/para-aprovar?pedido=${A}`;
  render(<App />);
  await waitFor(() => expect(screen.getByTestId("inbox-group")).toHaveAttribute("data-group", `trocar_pessoa:${A}:conferir`));
  await userEvent.setup().type(screen.getByRole("searchbox", { name: "Buscar por nome" }), "Filtro antigo");
  await act(async () => { window.location.hash = `#/para-aprovar?pedido=${B}`; });
  await waitFor(() => expect(screen.getByTestId("inbox-group")).toHaveAttribute("data-group", `trocar_pessoa:${B}:conferir`));
  expect(screen.getByRole("searchbox", { name: "Buscar por nome" })).toHaveValue("");
  await userEvent.setup().click(screen.getByRole("link", { name: "Mostrar tudo o que espera decisão" }));
  await waitFor(() => expect(screen.getAllByTestId("inbox-group")).toHaveLength(2));
});
