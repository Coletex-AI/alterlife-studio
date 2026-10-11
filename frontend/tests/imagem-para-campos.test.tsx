import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { AgentRequest } from "../src/api/agentRequests";
import type { EntityView, UploadResult } from "../src/api/types";
import { ImageFillChoice, ImageFillStatus } from "../src/pages/library/ImageFill";
import { renderApp } from "./render";

const request = (state: AgentRequest["state"]): AgentRequest => ({
  id: "req", type: "entity_from_image", target_id: "item", instruction: "",
  state, requested_by: "Coletex", claimed_by: state === "aberto" ? null : "Claude",
  created_at: "2026-10-11T15:00:00Z", claimed_at: null, finished_at: null,
  result_ref: state === "respondido" ? "item:2" : null, baseline_revision: 1, reference_id: "ref",
});
afterEach(() => {
  vi.restoreAllMocks();
  window.location.hash = "";
});

it("envia a imagem, cria o item do tipo escolhido e abre o item já recarregado", async () => {
  const upload = vi.spyOn(api, "uploadImage").mockResolvedValue({ asset: { id: "asset-1" }, created: true } as UploadResult);
  const create = vi.spyOn(api, "createEntityFromImage").mockResolvedValue({ entity: { id: "item" } as EntityView, request: request("aberto") });
  const reloaded = vi.fn(async () => undefined);
  renderApp(<ImageFillChoice projectId="p1" onCreated={reloaded} />);
  const user = userEvent.setup();
  await user.selectOptions(screen.getByRole("combobox", { name: "Tipo" }), "prop");
  await user.upload(screen.getByLabelText("Enviar imagem e preencher"), new File(["x"], "mesa.png", { type: "image/png" }));
  await waitFor(() => expect(window.location.hash).toBe("#/projeto/p1/biblioteca/item"));
  expect(upload).toHaveBeenCalledWith("p1", expect.any(File), "mesa.png");
  expect(create).toHaveBeenCalledWith("p1", { asset_id: "asset-1", kind: "prop" });
  expect(reloaded).toHaveBeenCalledTimes(1);
});

it("arquivo que não é imagem não cria nada", async () => {
  const create = vi.spyOn(api, "createEntityFromImage");
  renderApp(<ImageFillChoice projectId="p1" onCreated={async () => undefined} />);
  await userEvent.setup({ applyAccept: false }).upload(screen.getByLabelText("Enviar imagem e preencher"), new File(["x"], "nota.txt", { type: "text/plain" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("não é PNG, JPEG nem WebP");
  expect(create).not.toHaveBeenCalled();
});

it("acompanha o pedido e recarrega o item uma vez quando os campos chegam", async () => {
  const list = vi.spyOn(api, "agentRequests").mockResolvedValueOnce([request("em_andamento")]).mockResolvedValue([request("respondido")]);
  const proposed = vi.fn(async () => undefined);
  renderApp(<ImageFillStatus entityId="item" onProposed={proposed} />);
  expect(await screen.findByText(/o agente está preenchendo/)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Cancelar pedido" })).toBeInTheDocument();
  await waitFor(() => expect(screen.getByText(/campos propostos — confira e aprove/)).toBeInTheDocument(), { timeout: 4000 });
  expect(proposed).toHaveBeenCalledTimes(1);
  expect(screen.queryByRole("button", { name: "Cancelar pedido" })).toBeNull();
  expect(list).toHaveBeenCalledWith("item");
});

it("item sem pedido pela imagem não mostra nada", async () => {
  vi.spyOn(api, "agentRequests").mockResolvedValue([{ ...request("aberto"), type: "influencer_profile" }]);
  const { container } = renderApp(<ImageFillStatus entityId="item" onProposed={async () => undefined} />);
  await waitFor(() => expect(api.agentRequests).toHaveBeenCalled());
  expect(container.querySelector("[aria-label='Preencher pela imagem']")).toBeNull();
});
