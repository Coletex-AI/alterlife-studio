// Fila no Flow a partir de um pacote de imagens (Biblioteca): criar não envia; iniciar só com a confirmação de gasto e
// o projeto do Flow visto pela extensão; itens desatualizados não entram; a instrução fixa para o agente aparece.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { AssetExportView, AssetRunView, BridgeStatus } from "../src/api/types";
import { AGENT_INSTRUCTION, AssetQueuePanel } from "../src/pages/library/AssetQueuePanel";
import { renderApp } from "./render";

const PROJECT = "11111111-1111-4111-8111-111111111111";
const FLOW = "5a878cfb-17c5-49bf-b624-6ad44a5fb5aa";
const item = (code: string, stale: string | null = null) =>
  ({ code, file_prefix: `AL-2ba76e-${code}`, label: `Personagem: Alba — ${code}`, stale_reason: stale, support: [], warnings: [] }) as unknown as AssetExportView["items"][number];
const PACK = { id: "x1", code: "2ba76e", items: [item("R02"), item("R03"), item("R04", "o prompt de imagem mudou depois deste pacote")] } as unknown as AssetExportView;
const BRIDGE = { links: [{ id: "l", online: true, flow_open: true, flow_project: FLOW }], requests: [], available: true, flow_open: true } as unknown as BridgeStatus;
const RUN = {
  id: "r1", project_id: PROJECT, export_id: "x1", export_code: "2ba76e", status: "ready", status_label: "pronta (nada enviado)", pause_reason: null,
  max_attempts: 1, expected: { aspect: "9:16", count: 2, model: "Nano Banana Pro" }, flow_project: null, revision: 1, created_at: "", updated_at: "",
  items: [{ id: "i1", item_code: "R02", file_prefix: "AL-2ba76e-R02", label: "Alba Moça", entity_name: "Alba", variant_name: "Moça", state: "waiting",
            status_label: "na fila (nada enviado)", blocked_reason: null, attempts: [], actions: ["skip"] }],
} as AssetRunView;

describe("fila no Flow a partir de um pacote", () => {
  it("cria a fila sem enviar, com o esperado no Flow; item desatualizado não pode ser marcado", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "assetQueueCurrent").mockResolvedValue(null);
    vi.spyOn(api, "bridgeStatus").mockResolvedValue(BRIDGE);
    const create = vi.spyOn(api, "assetQueueCreate").mockResolvedValue(RUN);
    renderApp(<AssetQueuePanel projectId={PROJECT} exports={[PACK]} onChanged={() => {}} />);
    expect(screen.getByTestId("agent-instruction")).toHaveTextContent("não reescreva, não resuma, não traduza e não acrescente nada");
    expect(AGENT_INSTRUCTION).toContain("Imagem de referência —");
    await user.selectOptions(screen.getByLabelText("Pacote da fila"), "x1");
    const boxes = within(screen.getByTestId("asset-queue-new")).getAllByRole("checkbox");
    expect(boxes[2]).toBeDisabled();
    await user.click(boxes[0]!);
    await user.click(boxes[1]!);
    await user.click(screen.getByRole("button", { name: "Criar fila (2) — não envia" }));
    await waitFor(() =>
      expect(create).toHaveBeenCalledWith(PROJECT, {
        export_id: "x1", item_codes: ["R02", "R03"], max_attempts: 1, expected: { aspect: "9:16", count: 2, model: "Nano Banana Pro" },
      }),
    );
  });

  it("iniciar só com a confirmação de gasto e o projeto do Flow aberto na extensão", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "assetQueueCurrent").mockResolvedValue(RUN);
    vi.spyOn(api, "bridgeStatus").mockResolvedValue(BRIDGE);
    const action = vi.spyOn(api, "assetQueueAction").mockResolvedValue({ ...RUN, status: "running", status_label: "em andamento", revision: 2 });
    renderApp(<AssetQueuePanel projectId={PROJECT} exports={[PACK]} onChanged={() => {}} />);
    const start = await screen.findByRole("button", { name: "Iniciar" });
    expect(start).toBeDisabled();
    await user.selectOptions(screen.getByLabelText("Projeto do Flow"), FLOW);
    expect(start).toBeDisabled();
    await user.click(screen.getByRole("checkbox", { name: /pode gastar créditos/ }));
    await user.click(start);
    await waitFor(() =>
      expect(action).toHaveBeenCalledWith("r1", { action: "start", expected_revision: 1, confirm_spend: true, flow_project: FLOW }),
    );
  });
});
