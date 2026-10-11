import { act, fireEvent, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "../src/App";
import { api } from "../src/api/client";
import type { BridgeStatus, FlowDashboard } from "../src/api/types";
import { FlowPage } from "../src/pages/FlowPage";
import { paths } from "../src/navigation";
import { workspace } from "./fixtures";
import { renderApp } from "./render";

const PROJECT = workspace().project;
const OTHER = { ...PROJECT, id: "22222222-2222-4222-8222-222222222222", name: "Outro episódio" };
const OFFLINE: BridgeStatus = { links: [], requests: [], available: false, flow_open: false };
const REQUEST = { id: "request-one", check_code: "R6UD", origin: "chrome-extension://fixture", extension_id: "fixture", label: "Extensão de teste", created_at: "2026-10-11T12:00:00Z", expires_at: "2026-10-11T12:10:00Z" };
const PENDING: BridgeStatus = { ...OFFLINE, requests: [REQUEST] };
const ONLINE: BridgeStatus = { ...OFFLINE, available: true, flow_open: true, links: [{ id: "link-one", label: "Extensão de teste", origin: REQUEST.origin, created_at: REQUEST.created_at, last_seen_at: REQUEST.created_at, online: true, flow_open: true, flow_project: "flow-open-project", extension_version: "1.5.3.36", conta_flow: { indice: 2, email_mascarado: "c***@gmail.com" } }] };
function queue(status: FlowDashboard["queues"][number]["status"], label: string, pause_reason: string | null = null): FlowDashboard["queues"][number] {
  return { run_id: "queue", project_id: OTHER.id, project_name: OTHER.name, export_code: "paused", source: "asset", source_label: "imagens", status, status_label: label, pause_reason, revision: 1, allow_copy: false, in_flight: false };
}
function mockQueuePage() {
  vi.spyOn(api, "getProject").mockResolvedValue(workspace({ project: OTHER }));
  vi.spyOn(api, "listAssetExports").mockResolvedValue([]);
  vi.spyOn(api, "listFlowExports").mockResolvedValue([]);
  vi.spyOn(api, "listResults").mockResolvedValue([]);
  vi.spyOn(api, "flowCapabilities").mockResolvedValue([]);
  vi.spyOn(api, "assetQueueCurrent").mockResolvedValue(null);
  vi.spyOn(api, "flowTurn").mockResolvedValue({ active: null, waiting: [] });
}
async function settle() { await act(async () => { for (let i = 0; i < 10; i++) await Promise.resolve(); }); }
async function tick() { await act(async () => { await vi.advanceTimersByTimeAsync(5000); }); }

beforeEach(() => {
  vi.restoreAllMocks();
  vi.useFakeTimers();
  vi.spyOn(window, "scrollTo").mockImplementation(() => {});
  vi.spyOn(api, "bridgeStatus").mockResolvedValue(OFFLINE);
  vi.spyOn(api, "listProjects").mockResolvedValue([PROJECT, OTHER]);
  vi.spyOn(api, "assetQueueList").mockResolvedValue([]);
  vi.spyOn(api, "flowDashboard").mockResolvedValue({ queues: [], accounts: [] });
  window.location.hash = paths.flow;
});
afterEach(() => vi.useRealTimers());

describe("página própria Flow", () => {
  it("abre a fila de outro projeto pelo painel global sem criar ou iniciar fila", async () => {
    vi.mocked(api.flowDashboard).mockResolvedValue({ queues: [queue("paused", "pausada", "conferir conta")], accounts: [] });
    mockQueuePage();
    renderApp(<App />);
    await settle();
    fireEvent.click(screen.getByRole("link", { name: /Outro episódio · pacote paused/ }));
    await act(async () => { window.dispatchEvent(new HashChangeEvent("hashchange")); });
    await settle();
    expect(screen.getByRole("heading", { name: "Fila do Flow" })).toBeInTheDocument();
    expect(window.location.hash).toBe(paths.queue(OTHER.id));
    expect(screen.getByRole("heading", { name: "Fila do Flow" }).closest(".page")).toHaveTextContent(OTHER.name);
  });

  it("pedido novo aparece sem recarregar e autorizar pela faixa retira o pedido e atualiza a conexão", async () => {
    let bridge = OFFLINE;
    vi.mocked(api.bridgeStatus).mockImplementation(async () => bridge);
    vi.spyOn(api, "bridgeApprove").mockImplementation(async () => { bridge = ONLINE; });
    renderApp(<App />);
    await settle();
    expect(screen.queryByRole("complementary", { name: "Autorização do Flow" })).not.toBeInTheDocument();
    bridge = PENDING;
    await tick();
    expect(screen.getByTestId("flow-connection-request")).toHaveTextContent("R6UD");
    fireEvent.click(screen.getByRole("button", { name: "Autorizar código R6UD" }));
    await settle();
    expect(screen.queryByTestId("flow-connection-request")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Autorizar código R6UD" })).not.toBeInTheDocument();
    expect(screen.getByTestId("flow-connection")).toHaveTextContent("conectada");
    expect(screen.getByTestId("flow-status").closest("a")).toHaveAttribute("href", paths.flow);
  });

  it("a faixa autoriza fora de Flow e expõe falha de autorização sem esconder o pedido", async () => {
    window.location.hash = paths.projects;
    vi.mocked(api.bridgeStatus).mockResolvedValue(PENDING);
    vi.spyOn(api, "bridgeApprove").mockRejectedValue(new Error("Pedido vencido"));
    renderApp(<App />);
    await settle();
    const banner = screen.getByRole("alert");
    fireEvent.click(within(banner).getByRole("button", { name: "Autorizar código R6UD" }));
    await settle();
    expect(banner).toHaveTextContent("Pedido vencido");
    expect(within(banner).getByRole("button", { name: "Autorizar código R6UD" })).toBeEnabled();
    expect(screen.queryByRole("heading", { name: "Flow" })).not.toBeInTheDocument();
  });

  it("recusa no painel e vínculo por código atualizam a página sem gerar ou iniciar filas", async () => {
    let bridge = PENDING;
    vi.mocked(api.bridgeStatus).mockImplementation(async () => bridge);
    vi.spyOn(api, "bridgeDeny").mockImplementation(async () => { bridge = OFFLINE; });
    vi.spyOn(api, "bridgePairingCode").mockResolvedValue({ code: "ABCD-EFGH", expires_at: REQUEST.expires_at });
    renderApp(<App />);
    await settle();
    fireEvent.click(screen.getByRole("button", { name: "Recusar" }));
    await settle();
    expect(screen.queryByTestId("flow-connection-request")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Vincular por código" }));
    await settle();
    expect(screen.getByTestId("flow-connection")).toHaveTextContent("ABCD-EFGH");
    expect(screen.queryByRole("button", { name: "Iniciar" })).not.toBeInTheDocument();
  });

  it("atualiza fila pausada e preserva o último estado com aviso se a consulta falhar", async () => {
    vi.mocked(api.flowDashboard).mockResolvedValue({ queues: [queue("ready", "pronta")], accounts: [] });
    renderApp(<FlowPage bridge={OFFLINE} onChanged={() => {}} />);
    await settle();
    vi.mocked(api.flowDashboard).mockResolvedValue({ queues: [queue("paused", "pausada", "extensão offline")], accounts: [] });
    await tick();
    const queues = screen.getByRole("region", { name: "Filas de todos os projetos" });
    expect(queues).toHaveTextContent("extensão offline");
    vi.mocked(api.flowDashboard).mockRejectedValue(new Error("rede indisponível"));
    await tick();
    expect(screen.getByRole("alert")).toHaveTextContent("rede indisponível");
    expect(queues).toHaveTextContent("extensão offline");
  });

  it("quadro da fila de projeto recebe pedido novo pelo polling global", async () => {
    window.location.hash = paths.queue(PROJECT.id);
    let bridge = OFFLINE;
    vi.mocked(api.bridgeStatus).mockImplementation(async () => bridge);
    mockQueuePage();
    renderApp(<App />);
    await settle();
    expect(screen.getByTestId("flow-connection")).not.toHaveTextContent("R6UD");
    bridge = PENDING;
    await tick();
    expect(screen.getByTestId("flow-connection")).toHaveTextContent("R6UD");
    expect(screen.getByRole("button", { name: "Autorizar código R6UD" })).toBeInTheDocument();
  });
});
