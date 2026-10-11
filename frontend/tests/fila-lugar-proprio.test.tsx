// Rota da fila com pacote e itens escolhidos (“Gerar no Flow”) e painel com o pacote já escolhido.
import { screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { AssetExportView, BridgeStatus } from "../src/api/types";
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

describe("fila do Flow num lugar próprio", () => {
  it("rota da fila com pacote e itens; itens fora do padrão são ignorados", () => {
    const to = paths.queue(PROJECT, { packId: PACK_ID, itemCodes: ["R02", "R03"] });
    expect(to).toBe(`#/projeto/${PROJECT}/fila?pacote=${PACK_ID}&itens=R02%2CR03`);
    expect(parseHash(to)).toEqual({ page: "project", projectId: PROJECT, area: "fila", packId: PACK_ID, itemCodes: ["R02", "R03"] });
    expect(parseHash(`#/projeto/${PROJECT}/fila?itens=R02,x;drop`)).toMatchObject({ area: "fila", itemCodes: ["R02"] });
    expect(parseHash(`#/projeto/${PROJECT}/fila`)).toEqual({ page: "project", projectId: PROJECT, area: "fila", packId: undefined, itemCodes: undefined });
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
