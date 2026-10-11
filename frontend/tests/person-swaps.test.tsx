import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { SwapOverview, SwapRequest } from "../src/api/swaps";
import type { InfluencerPostView, MotionView } from "../src/api/types";
import { PersonSwaps } from "../src/pages/influencer/PersonSwaps";
import { renderApp } from "./render";

const request: SwapRequest = {
  id: "intent", post_id: "post", engine: "genjutsu", estimate_cents: 159, reserved_cents: 0,
  estimate_credits: 0, reserved_credits: 0, segments: [], seams_us: [],
  state: "awaiting_confirmation", state_label: "aguardando confirmação", error: null, review: "candidate",
  author: "Agente MCP", confirmed_by: null, reviewed_by: null, sent_kind: null, request_ceiling: null, flow_stage: null, retryable: false,
  intent: { id: "intent", post_id: "post", motion_id: "motion", motion_revision: 1, people: [], engine: "genjutsu", format: "source", duration: 5, resolution: "480p", keep_audio: false },
  people: [{ name: "Zeca", revision: 1, replace: "o homem", images: [{ asset_id: "asset", url: "/image", sha256: "hash" }] }],
  video_url: null, sheet_url: null,
};
const overview = (requests: SwapRequest[] = [request]): SwapOverview => ({
  config: { ceiling_cents: 1000, rate_480: "0.318", rate_720: "0.681", price_confirmed: false, flow_ceiling_credits: 60, flow_chunk_credits: 20, flow_price_confirmed: false },
  reserved_cents: 0, reserved_credits: 0, engines: [{ id: "simulado", enabled: true, paid: false }, { id: "genjutsu", enabled: false, paid: true }, { id: "flow_omni", enabled: true, paid: true }], requests,
});
afterEach(() => vi.restoreAllMocks());
const render = (posts: InfluencerPostView[] = [], motions: MotionView[] = []) => renderApp(<PersonSwaps projectId="project" posts={posts} motions={motions} influencers={[]} reloadPosts={async () => {}} />);

it("envio do simulado pelo agente não aparece como confirmação; confirmação humana fica só no motor pago", async () => {
  vi.spyOn(api, "personSwaps").mockResolvedValue(overview([
    { ...request, id: "sim", engine: "simulado", estimate_cents: 0, state: "sent", state_label: "enviado", confirmed_by: "GeminiOMP", sent_kind: "agent" },
    { ...request, id: "pago", state: "sent", state_label: "enviado", confirmed_by: "Coletex", sent_kind: "human" },
  ]));
  render();
  const [simulated, paid] = await screen.findAllByTestId("swap-request");
  expect(simulated).toHaveTextContent("enviado pelo agente GeminiOMP (simulado, sem custo)");
  expect(simulated).not.toHaveTextContent(/confirmação/);
  expect(paid).toHaveTextContent("confirmação humana: Coletex");
});

it("não autoriza envio pago com valor ausente, menor ou maior; valor exato habilita", async () => {
  vi.spyOn(api, "personSwaps").mockResolvedValue(overview());
  render();
  const user = userEvent.setup();
  const button = await screen.findByRole("button", { name: "Confirmar gasto e enviar" });
  const amount = screen.getByRole("textbox", { name: "Digite o valor em USD para confirmar gasto" });
  expect(button).toBeDisabled();
  await user.type(amount, "1.58");
  expect(button).toBeDisabled();
  await user.clear(amount); await user.type(amount, "1.60");
  expect(button).toBeDisabled();
  await user.clear(amount); await user.type(amount, "1.59");
  expect(button).toBeEnabled();
});

it("resultado continua candidato; revisão humana requer nota e imagens e folha são comparáveis", async () => {
  vi.spyOn(api, "personSwaps").mockResolvedValue(overview([{ ...request, engine: "simulado", state: "ready", state_label: "pronto", video_url: "/video", sheet_url: "/sheet" }]));
  render();
  const user = userEvent.setup();
  const card = await screen.findByTestId("swap-request");
  expect(within(card).getByText(/candidato, não aprovado/)).toBeInTheDocument();
  expect(within(card).getByRole("img", { name: "Referência aprovada de Zeca" })).toHaveAttribute("src", "/image");
  expect(within(card).getByRole("img", { name: /Folha do resultado/ })).toHaveAttribute("src", "/sheet");
  const approve = within(card).getByRole("button", { name: "Aprovar candidato" });
  expect(approve).toBeDisabled();
  await user.type(within(card).getByRole("textbox", { name: "Nota da conferência humana" }), "Rosto e traço conferidos.");
  expect(approve).toBeEnabled();
  expect(within(card).getByRole("button", { name: "Refazer" })).toBeEnabled();
});

it("vídeo só pesquisa e corte menor que 4 s não são oferecidos", async () => {
  vi.spyOn(api, "personSwaps").mockResolvedValue(overview([]));
  const post = (id: string, motion_id: string) => ({ id, motion_id, route: "guided_motion", title: id } as InfluencerPostView);
  const motion = (id: string, rights: string, seconds: number) => ({ id, rights, trim_start_us: 0, trim_end_us: seconds * 1e6 } as MotionView);
  render([post("pesquisa", "research"), post("curto", "short"), post("válido", "own"), post("terceiro", "third")], [motion("research", "research_only", 6), motion("short", "own", 3.9), motion("own", "own", 4), motion("third", "third_party", 6)]);
  const selector = await screen.findByRole("combobox", { name: "Post e vídeo do banco de movimentos" });
  expect(within(selector).queryByRole("option", { name: /pesquisa/ })).not.toBeInTheDocument();
  expect(within(selector).queryByRole("option", { name: /curto/ })).not.toBeInTheDocument();
  expect(within(selector).getByRole("option", { name: /válido/ })).toBeInTheDocument();
  expect(within(selector).getByRole("option", { name: "terceiro ·" })).toBeInTheDocument();
});

it("Flow confirma em créditos, nunca em centavos USD; valor exato é obrigatório", async () => {
  vi.spyOn(api, "personSwaps").mockResolvedValue(overview([{
    ...request, engine: "flow_omni", estimate_cents: 0, estimate_credits: 40,
    intent: { ...request.intent, engine: "flow_omni", duration: "source", resolution: "720p" },
    segments: [
      { id: "s1", position: 0, start_us: 0, duration_us: 10_000_000, state: "ready", cost_credits: null, continuity: null },
      { id: "s2", position: 1, start_us: 10_000_000, duration_us: 3_000_000, state: "waiting", cost_credits: null, continuity: null },
    ],
    seams_us: [10_000_000],
  }]));
  render();
  const user = userEvent.setup();
  const button = await screen.findByRole("button", { name: "Confirmar gasto e enviar" });
  const amount = screen.getByRole("textbox", { name: "Digite os créditos para confirmar gasto" });
  expect(button).toBeDisabled();
  await user.type(amount, "0.40");
  expect(button).toBeDisabled();
  await user.clear(amount); await user.type(amount, "39");
  expect(button).toBeDisabled();
  await user.clear(amount); await user.type(amount, "40");
  expect(button).toBeEnabled();
});
