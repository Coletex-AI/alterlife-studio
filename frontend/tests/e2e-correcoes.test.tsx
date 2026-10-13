// Correções do teste de ponta a ponta de 12/10 (entrega-claude/teste-e2e-frontend/RESULTADO/RELATORIO.md).
import { screen, within } from "@testing-library/react";
import { expect, it } from "vitest";
import type { BridgeLink, BridgeStatus } from "../src/api/types";
import { FlowConnection } from "../src/components/FlowConnection";
import { mainFlowLink } from "../src/lib/useFlowStatus";
import { renderApp } from "./render";

const link = (patch: Partial<BridgeLink>): BridgeLink => ({
  id: "l", label: "AlterLife Flow", origin: "chrome-extension://x", created_at: "2026-10-12T10:00:00Z",
  last_seen_at: "2026-10-12T10:00:00Z", online: true, flow_open: false, flow_project: null, extension_version: "1.5.3.53",
  role: "both", browser: "Edge", ...patch,
});

it("topo e Produção escolhem a mesma conexão: a online com o Flow aberto, depois a mais recente; Gemini não conta", () => {
  const chrome = link({ id: "chrome", browser: "Chrome", last_seen_at: "2026-10-12T12:00:00Z" });
  const edge = link({ id: "edge", flow_open: true, flow_project: "abc12345-proj", last_seen_at: "2026-10-12T11:00:00Z" });
  const gemini = link({ id: "gemini", role: "gemini", flow_project: "x", last_seen_at: "2026-10-12T13:00:00Z" });
  const old = link({ id: "old", online: false, flow_project: "antigo" });
  expect(mainFlowLink([chrome, gemini, old, edge])?.id).toBe("edge");
  expect(mainFlowLink([chrome, link({ id: "c2", last_seen_at: "2026-10-12T09:00:00Z" })])?.id).toBe("chrome");
  expect(mainFlowLink([old, gemini])).toBeNull();
});

it("Produção marca a principal e recolhe as conexões desconectadas, que ainda podem ser desvinculadas", () => {
  const bridge: BridgeStatus = {
    available: true, flow_open: true, requests: [],
    links: [
      link({ id: "chrome", browser: "Chrome", label: "Chrome sem projeto" }),
      link({ id: "edge", label: "Edge com o Flow", flow_open: true, flow_project: "abc12345-proj" }),
      link({ id: "old", label: "Antiga", online: false }),
    ],
  };
  renderApp(<FlowConnection bridge={bridge} onChanged={() => {}} />);
  const rows = screen.getAllByTestId("flow-connection-link");
  expect(rows[0]).toHaveTextContent("principal");
  expect(rows[0]).toHaveTextContent("Edge com o Flow");
  const old = screen.getByTestId("flow-connection-old");
  expect(old).not.toHaveAttribute("open");
  expect(within(old).getByText("Conexões desconectadas (1)")).toBeInTheDocument();
  expect(within(old).getByRole("button", { name: "Desvincular", hidden: true })).toBeInTheDocument();
});
