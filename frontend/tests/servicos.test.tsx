import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { ServicesView, ServiceState } from "../src/api/servicos";
import { Environment } from "../src/pages/Environment";
import { renderApp } from "./render";

const service = (key: ServiceState["key"], label: string, state: ServiceState["state"], restartable = true): ServiceState => ({
  key, label, state, detail: `${label} detalhe`, last_signal: key === "extensao" ? "2026-10-11T12:00:00Z" : null, restartable,
});
const view = (can_restart: boolean, restart_running = false): ServicesView => ({
  services: [
    service("estudio", "Estúdio (8742)", "no_ar"),
    service("agente", "Instância do agente (8799)", "parado"),
    service("atendente", "Atendente de pedidos", "parado"),
    service("extensao", "Extensão do navegador", "parado", false),
  ],
  can_restart,
  restart_note: can_restart ? null : "Religar é da pessoa: abra pela instância do estúdio, não pela do agente.",
  restart_running,
  restart_started_at: null,
});
afterEach(() => vi.restoreAllMocks());

it("Religar só aparece no que está parado e pode ser ligado; um clique pede o ligar-tudo e volta a conferir", async () => {
  const services = vi.spyOn(api, "services").mockResolvedValue(view(true));
  const restart = vi.spyOn(api, "restartServices").mockResolvedValue({ started_at: "agora", already_running: false, log: "religar.log" });
  renderApp(<Environment />);
  const agent = await screen.findByRole("region", { name: "Instância do agente (8799)" });
  expect(agent).toHaveTextContent("Parado");
  expect(within(screen.getByRole("region", { name: "Estúdio (8742)" })).queryByRole("button", { name: "Religar" })).toBeNull();
  const extension = screen.getByRole("region", { name: "Extensão do navegador" });
  expect(within(extension).queryByRole("button", { name: "Religar" })).toBeNull();
  expect(extension).toHaveTextContent("Sem sinal");
  expect(extension).toHaveTextContent("Último sinal:");
  expect(screen.getAllByRole("button", { name: "Religar" })).toHaveLength(2);

  const calls = services.mock.calls.length;
  await userEvent.setup().click(within(agent).getByRole("button", { name: "Religar" }));
  expect(restart).toHaveBeenCalledTimes(1);
  await waitFor(() => expect(services.mock.calls.length).toBeGreaterThan(calls));
});

it("na instância do agente o Religar fica desligado e diz por quê", async () => {
  vi.spyOn(api, "services").mockResolvedValue(view(false));
  const restart = vi.spyOn(api, "restartServices");
  renderApp(<Environment />);
  await screen.findByRole("region", { name: "Atendente de pedidos" });
  for (const button of screen.getAllByRole("button", { name: "Religar" })) expect(button).toBeDisabled();
  expect(screen.getByText("Religar é da pessoa: abra pela instância do estúdio, não pela do agente.")).toBeInTheDocument();
  expect(restart).not.toHaveBeenCalled();
});
