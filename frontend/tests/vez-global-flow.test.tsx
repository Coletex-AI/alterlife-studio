// Vez global do Flow (F2-29): com outra fila ativa (de qualquer projeto), iniciar vira “Pedir a vez” (sem precisar da
// leitura desta fila agora); a fila aguardando mostra a posição e quem pediu, e sai da espera sem enviar; a visão geral
// mostra a ativa e as que aguardam, com o projeto, e tira da espera.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { AssetExportView, AssetRunView, BridgeStatus, FlowTurnOverview } from "../src/api/types";
import { FlowTurnPanel } from "../src/components/FlowTurnPanel";
import { AssetQueuePanel } from "../src/pages/library/AssetQueuePanel";
import { renderApp } from "./render";

const PROJECT = "11111111-1111-4111-8111-111111111111";
const OTHER = "22222222-2222-4222-8222-222222222222";
const FLOW = "5a878cfb-17c5-49bf-b624-6ad44a5fb5aa";
const PACK = { id: "x1", code: "2ba76e", items: [] } as unknown as AssetExportView;
const BRIDGE = { links: [{ id: "l", online: true, flow_open: true, flow_project: FLOW }], requests: [], available: true, flow_open: true } as unknown as BridgeStatus;
const RUN = {
  id: "r1", project_id: PROJECT, export_id: "x1", export_code: "2ba76e", status: "ready", status_label: "pronta (nada enviado)", pause_reason: null,
  max_attempts: 1, expected: { mode: "Imagem", aspect: "9:16", count: 1, model: "Nano Banana Pro" }, flow_seen: null, flow_seen_at: null,
  flow_project: null, revision: 1, created_at: "", updated_at: "", items: [],
} as unknown as AssetRunView;
const ACTIVE = {
  run_id: "r0", project_id: OTHER, project_name: "Episódio 5", export_code: "9c1d2e", source: "scene_video", source_label: "vídeo das cenas",
  status: "running", status_label: "em andamento", revision: 4, requested_by: "Coletex", requested_kind: "human", requested_at: "2026-10-08T10:00:00Z",
  flow_project: FLOW, allow_copy: false, in_flight: true,
} as const;
const TURN: FlowTurnOverview = { active: ACTIVE, active_note: null, waiting: [] };

describe("vez global do Flow", () => {
  it("com outra fila ativa, “Pedir a vez” não precisa da leitura desta fila e leva o allow_copy", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "assetQueueCurrent").mockResolvedValue(RUN);
    vi.spyOn(api, "bridgeStatus").mockResolvedValue(BRIDGE);
    vi.spyOn(api, "flowTurn").mockResolvedValue(TURN);
    const queued = { ...RUN, status: "queued", status_label: "aguardando a vez (nada enviado)", revision: 2,
      turn: { waiting: true, position: 1, waiting_total: 1, requested_at: "2026-10-08T10:05:00Z", requested_by: "Coletex", requested_kind: "human", allow_copy: true, flow_project: FLOW } } as AssetRunView; // prettier-ignore
    const action = vi.spyOn(api, "assetQueueAction").mockResolvedValue(queued);
    renderApp(<AssetQueuePanel projectId={PROJECT} exports={[PACK]} onChanged={() => {}} />);
    const ask = await screen.findByRole("button", { name: "Pedir a vez" });
    expect(screen.getByTestId("asset-queue-ahead")).toHaveTextContent("Episódio 5: pacote 9c1d2e");
    expect(ask).toBeDisabled();
    await user.selectOptions(screen.getByLabelText("Projeto do Flow"), FLOW);
    await user.click(screen.getByRole("checkbox", { name: /pode gastar créditos/ }));
    await user.click(screen.getByRole("checkbox", { name: /seguir no projeto aberto/ }));
    expect(ask).toBeEnabled(); // sem leitura desta fila: a que vale é a feita na vez
    await user.click(ask);
    await waitFor(() =>
      expect(action).toHaveBeenCalledWith("r1", { action: "start", expected_revision: 1, confirm_spend: true, flow_project: FLOW, allow_copy: true }),
    );
    expect(await screen.findByText(/Aguardando a vez \(posição 1\)/)).toBeInTheDocument();
  });

  it("fila aguardando: posição, quem pediu e “Tirar da espera” (nada enviado)", async () => {
    const user = userEvent.setup();
    const queued = { ...RUN, status: "queued", status_label: "aguardando a vez (nada enviado)", revision: 3,
      turn: { waiting: true, position: 2, waiting_total: 2, requested_at: "2026-10-08T10:05:00Z", requested_by: "Claude", requested_kind: "agent", allow_copy: false, flow_project: FLOW } } as AssetRunView; // prettier-ignore
    vi.spyOn(api, "assetQueueCurrent").mockResolvedValue(queued);
    vi.spyOn(api, "bridgeStatus").mockResolvedValue(BRIDGE);
    vi.spyOn(api, "flowTurn").mockResolvedValue(TURN);
    const action = vi.spyOn(api, "assetQueueAction").mockResolvedValue({ ...RUN, revision: 4 });
    renderApp(<AssetQueuePanel projectId={PROJECT} exports={[PACK]} onChanged={() => {}} />);
    const box = await screen.findByTestId("asset-queue-turn");
    expect(box).toHaveTextContent("Aguardando a vez: posição 2 de 2");
    expect(box).toHaveTextContent("Pedida por Claude (agente)");
    expect(box).toHaveTextContent("a fila pausa com o motivo");
    expect(screen.queryByTestId("asset-queue-seen")).not.toBeInTheDocument(); // leitura de antes da espera não conta
    expect(screen.queryByRole("button", { name: "Iniciar" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Tirar da espera" }));
    await waitFor(() => expect(action).toHaveBeenCalledWith("r1", { action: "leave", expected_revision: 3 }));
  });

  it("visão geral: a ativa (de outro projeto) e as que aguardam, com posição e quem pediu", async () => {
    const user = userEvent.setup();
    const waiting = [
      { ...ACTIVE, run_id: "r1", project_id: PROJECT, project_name: "Episódio 6", export_code: "2ba76e", status: "queued", status_label: "aguardando a vez (nada enviado)", position: 1, requested_by: "Claude", requested_kind: "agent", in_flight: false, revision: 7 },
      { ...ACTIVE, run_id: "r2", project_name: "Influencer", export_code: "7f7f7f", status: "queued", status_label: "aguardando a vez (nada enviado)", position: 2, allow_copy: true, in_flight: false, revision: 2 },
    ] as FlowTurnOverview["waiting"]; // prettier-ignore
    vi.spyOn(api, "flowTurn").mockResolvedValue({ active: ACTIVE, active_note: "Envio sem resultado confirmado: a extensão procura esse resultado antes de passar a vez.", waiting });
    const action = vi.spyOn(api, "assetQueueAction").mockResolvedValue(RUN);
    renderApp(<FlowTurnPanel projectId={PROJECT} />);
    const active = await screen.findByTestId("flow-turn-active");
    expect(active).toHaveTextContent("Ativa agora: Episódio 5 · pacote 9c1d2e (vídeo das cenas) · pedida por Coletex (pessoa)");
    expect(active).toHaveTextContent("antes de passar a vez");
    const rows = screen.getAllByTestId("flow-turn-waiting");
    expect(rows.map((r) => r.textContent)).toEqual([
      expect.stringContaining("1º · este projeto · pacote 2ba76e"),
      expect.stringContaining("2º · Influencer · pacote 7f7f7f"),
    ]);
    expect(rows[0]).toHaveTextContent("Claude (agente)");
    expect(rows[1]).toHaveTextContent("segue no projeto aberto se o Flow mudar");
    await user.click(within(rows[1]!).getByRole("button", { name: "Tirar da espera" }));
    await waitFor(() => expect(action).toHaveBeenCalledWith("r2", { action: "leave", expected_revision: 2 }));
  });

  it("visão geral vazia: ninguém ativo, ninguém aguardando", async () => {
    vi.spyOn(api, "flowTurn").mockResolvedValue({ active: null, active_note: null, waiting: [] });
    renderApp(<FlowTurnPanel />);
    expect(await screen.findByText("Nenhuma fila ativa agora.")).toBeInTheDocument();
    expect(screen.getByTestId("flow-turn-empty")).toHaveTextContent("Ninguém aguardando a vez.");
  });
});
