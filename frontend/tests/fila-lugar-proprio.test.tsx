// A fila do Flow num lugar próprio: rota com pacote e itens escolhidos (“Gerar no Flow”), indicador fixo da conexão no
// topo (conectado ou não, projeto do Flow, fila em andamento) e o painel abrindo com o pacote já escolhido.
import { screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { AssetExportView, AssetRunView, BridgeStatus } from "../src/api/types";
import { FlowStatusIndicator } from "../src/components/FlowStatus";
import { parseHash, paths } from "../src/navigation";
import { AssetQueuePanel } from "../src/pages/library/AssetQueuePanel";
import { renderApp } from "./render";

const PROJECT = "11111111-1111-4111-8111-111111111111";
const PACK_ID = "22222222-2222-4222-8222-222222222222";
const FLOW = "5a878cfb-17c5-49bf-b624-6ad44a5fb5aa";
const item = (code: string, stale: string | null = null) =>
  ({ code, file_prefix: `AL-2ba76e-${code}`, label: `Alba ${code}`, stale_reason: stale, support: [], warnings: [] }) as unknown as AssetExportView["items"][number];
const PACK = { id: PACK_ID, code: "2ba76e", items: [item("R02"), item("R03"), item("R04", "mudou")] } as unknown as AssetExportView;
const link = (online: boolean, flow_project: string | null = null) =>
  ({ id: "l", label: "AlterLife Flow", origin: "chrome-extension://x", created_at: "", last_seen_at: "", online, flow_open: online, flow_project, extension_version: "1.5.3-alterlife.7" }) as BridgeStatus["links"][number];
const bridge = (links: BridgeStatus["links"]) => ({ links, requests: [], available: true, flow_open: links.some((l) => l.online) }) as BridgeStatus;
const RUNNING = {
  id: "r1", project_id: PROJECT, export_id: PACK_ID, export_code: "2ba76e", status: "running", status_label: "em andamento", pause_reason: null,
  max_attempts: 1, expected: { aspect: "9:16", count: 1, model: "Nano Banana Pro" }, flow_seen: null, flow_seen_at: null, flow_project: FLOW,
  revision: 2, created_at: "", updated_at: "",
  items: [{ id: "i1", item_code: "R02", file_prefix: "AL-2ba76e-R02", label: "Alba", entity_name: "Alba", variant_name: "Moça", references: 1,
            state: "waiting", status_label: "gerando", blocked_reason: null, actions: ["verify"],
            attempts: [{ id: "a1", number: 1, state: "generating", state_label: "gerando", may_have_spent: true, message: null, stage: null,
                         settings_seen: null, attached: [], results: [], timings: {}, updated_at: "" }] }],
} as unknown as AssetRunView;

describe("fila do Flow num lugar próprio", () => {
  it("rota da fila com pacote e itens; itens fora do padrão são ignorados", () => {
    const to = paths.queue(PROJECT, { packId: PACK_ID, itemCodes: ["R02", "R03"] });
    expect(to).toBe(`#/projeto/${PROJECT}/fila?pacote=${PACK_ID}&itens=R02%2CR03`);
    expect(parseHash(to)).toEqual({ page: "project", projectId: PROJECT, area: "fila", packId: PACK_ID, itemCodes: ["R02", "R03"] });
    expect(parseHash(`#/projeto/${PROJECT}/fila?itens=R02,x;drop`)).toMatchObject({ area: "fila", itemCodes: ["R02"] });
    expect(parseHash(`#/projeto/${PROJECT}/fila`)).toEqual({ page: "project", projectId: PROJECT, area: "fila", packId: undefined, itemCodes: undefined });
  });

  it("indicador do topo: sem extensão, desconectada e conectada com projeto e fila em andamento (leva à fila)", async () => {
    const status = vi.spyOn(api, "bridgeStatus").mockResolvedValue(bridge([]));
    const current = vi.spyOn(api, "assetQueueCurrent").mockResolvedValue(null);
    const first = renderApp(<FlowStatusIndicator projectId={PROJECT} />);
    expect(await screen.findByText("sem extensão vinculada")).toBeInTheDocument();
    first.unmount();

    status.mockResolvedValue(bridge([link(false)]));
    const second = renderApp(<FlowStatusIndicator projectId={PROJECT} />);
    expect(await screen.findByText("extensão desconectada")).toBeInTheDocument();
    second.unmount();

    status.mockResolvedValue(bridge([link(true, FLOW)]));
    current.mockResolvedValue(RUNNING);
    renderApp(<FlowStatusIndicator projectId={PROJECT} />);
    const indicator = await screen.findByTestId("flow-status");
    await waitFor(() => expect(indicator).toHaveTextContent("Flow conectado"));
    expect(indicator).toHaveTextContent("5a878cfb");
    expect(indicator).toHaveTextContent("fila em andamento · R02 gerando");
    expect(indicator.closest("a")).toHaveAttribute("href", paths.queue(PROJECT));
  });

  it("“Gerar no Flow” abre o painel com o pacote e os itens escolhidos (o desatualizado fica de fora); criar não envia", async () => {
    vi.spyOn(api, "assetQueueCurrent").mockResolvedValue(null);
    vi.spyOn(api, "bridgeStatus").mockResolvedValue(bridge([link(true, FLOW)]));
    renderApp(<AssetQueuePanel projectId={PROJECT} exports={[PACK]} initialExportId={PACK_ID} initialCodes={["R02", "R04"]} onChanged={() => {}} />);
    await waitFor(() => expect(screen.getByLabelText("Pacote da fila")).toHaveValue(PACK_ID));
    const boxes = within(screen.getByTestId("asset-queue-new")).getAllByRole("checkbox");
    expect(boxes.map((b) => (b as HTMLInputElement).checked)).toEqual([true, false, false]);
    expect(screen.getByRole("button", { name: "Criar fila (1) — não envia" })).toBeEnabled();
  });
});
