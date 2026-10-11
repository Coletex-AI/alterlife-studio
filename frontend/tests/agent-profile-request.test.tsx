import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { AgentRequest } from "../src/api/agentRequests";
import { AgentProfileRequest } from "../src/pages/influencer/AgentProfileRequest";
import { renderApp } from "./render";

const request = (state: AgentRequest["state"]): AgentRequest => ({
  id: "req", type: "influencer_profile", target_id: "person", instruction: "Complete a ficha",
  state, requested_by: "Coletex", claimed_by: state === "aberto" ? null : "Claude",
  created_at: "2026-10-11T15:00:00Z", claimed_at: null, finished_at: null,
  result_ref: state === "respondido" ? "person:1" : null, baseline_revision: 0, reference_id: null,
});
afterEach(() => vi.restoreAllMocks());

it.each([
  ["aberto", "aguardando", true],
  ["em_andamento", "em andamento", true],
  ["respondido", "ficha proposta, confira e aprove", false],
  ["cancelado", "cancelado", false],
] as const)("pedido %s mostra andamento e só ativos oferecem cancelamento", async (state, label, active) => {
  vi.spyOn(api, "agentRequests").mockResolvedValue([request(state)]);
  renderApp(<AgentProfileRequest entityId="person" onProposed={() => undefined} />);
  expect(await screen.findByText(`Pedido ao agente · ${label}`)).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Cancelar pedido" }) !== null).toBe(active);
  const fill = screen.getByRole("button", { name: "Preencher automaticamente" });
  if (active) expect(fill).toBeDisabled(); else expect(fill).toBeEnabled();
});

it("cancelamento deixa visível o estado final e permite novo pedido", async () => {
  vi.spyOn(api, "agentRequests").mockResolvedValue([request("em_andamento")]);
  vi.spyOn(api, "cancelAgentRequest").mockResolvedValue(request("cancelado"));
  renderApp(<AgentProfileRequest entityId="person" onProposed={() => undefined} />);
  await userEvent.setup().click(await screen.findByRole("button", { name: "Cancelar pedido" }));
  await waitFor(() => expect(screen.getByText("Pedido ao agente · cancelado")).toBeInTheDocument());
  expect(screen.getByRole("button", { name: "Preencher automaticamente" })).toBeEnabled();
});
