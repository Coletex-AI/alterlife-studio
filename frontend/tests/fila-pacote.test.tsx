// Fila no Flow a partir de um pacote de imagens (Biblioteca), modo direto: criar não envia; a leitura da caixa do Flow
// (modelo, formato, quantidade, Agente, custo) aparece antes de iniciar; iniciar só com a leitura conferindo, a
// confirmação de gasto e o projeto do Flow visto pela extensão; itens desatualizados não entram; resultados e tempos.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { AssetExportView, AssetRunView, BridgeStatus } from "../src/api/types";
import { AssetQueuePanel, seenDifferences } from "../src/pages/library/AssetQueuePanel";
import { renderApp } from "./render";

const PROJECT = "11111111-1111-4111-8111-111111111111";
const FLOW = "5a878cfb-17c5-49bf-b624-6ad44a5fb5aa";
const item = (code: string, stale: string | null = null) =>
  ({ code, file_prefix: `AL-2ba76e-${code}`, label: `Personagem: Alba — ${code}`, stale_reason: stale, support: [], warnings: [] }) as unknown as AssetExportView["items"][number];
const PACK = { id: "x1", code: "2ba76e", items: [item("R02"), item("R03"), item("R04", "o prompt de imagem mudou depois deste pacote")] } as unknown as AssetExportView;
const BRIDGE = { links: [{ id: "l", online: true, flow_open: true, flow_project: FLOW }], requests: [], available: true, flow_open: true } as unknown as BridgeStatus;
const EXPECTED = { mode: "Imagem", aspect: "9:16", count: 1, model: "Nano Banana Pro" } as const;
const SEEN = { settings: { ...EXPECTED }, agent_on: false, cost_credits: 0, cost_text: "0 créditos", flow_project: FLOW, message: null };
const RUN = {
  id: "r1", project_id: PROJECT, export_id: "x1", export_code: "2ba76e", status: "ready", status_label: "pronta (nada enviado)", pause_reason: null,
  max_attempts: 1, expected: EXPECTED, flow_seen: null, flow_seen_at: null, flow_project: null, revision: 1, created_at: "", updated_at: "",
  items: [{ id: "i1", item_code: "R02", file_prefix: "AL-2ba76e-R02", label: "Alba Moça", entity_name: "Alba", variant_name: "Moça", references: 1,
            state: "waiting", status_label: "na fila (nada enviado)", blocked_reason: null, attempts: [], actions: ["skip"] }],
} as unknown as AssetRunView;

describe("fila no Flow a partir de um pacote (modo direto)", () => {
  it("cria a fila sem enviar, com Nano Banana Pro por padrão; item desatualizado não pode ser marcado", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "assetQueueCurrent").mockResolvedValue(null);
    vi.spyOn(api, "bridgeStatus").mockResolvedValue(BRIDGE);
    const create = vi.spyOn(api, "assetQueueCreate").mockResolvedValue(RUN);
    renderApp(<AssetQueuePanel projectId={PROJECT} exports={[PACK]} onChanged={() => {}} />);
    expect(screen.queryByText(/Instruções para o agente/)).not.toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText("Pacote da fila"), "x1");
    expect(screen.queryByRole("combobox", { name: "Quantidade esperada" })).not.toBeInTheDocument();
    const boxes = within(screen.getByTestId("asset-queue-new")).getAllByRole("checkbox");
    expect(boxes[2]).toBeDisabled();
    await user.click(boxes[0]!);
    await user.click(boxes[1]!);
    await user.click(screen.getByRole("button", { name: "Criar fila (2) — não envia" }));
    await waitFor(() =>
      expect(create).toHaveBeenCalledWith(PROJECT, {
        export_id: "x1", item_codes: ["R02", "R03"], max_attempts: 1, expected: { aspect: "9:16", count: 1, model: "Nano Banana Pro" },
      }),
    );
  });

  it("fila histórica x2 não inicia mesmo quando a leitura do Flow confere", async () => {
    const user = userEvent.setup();
    const expected = { ...EXPECTED, count: 2 };
    vi.spyOn(api, "assetQueueCurrent").mockResolvedValue({ ...RUN, expected, flow_seen: { ...SEEN, settings: expected }, flow_seen_at: new Date().toISOString() });
    vi.spyOn(api, "bridgeStatus").mockResolvedValue(BRIDGE);
    renderApp(<AssetQueuePanel projectId={PROJECT} exports={[PACK]} onChanged={() => {}} />);
    const start = await screen.findByRole("button", { name: "Iniciar" });
    await user.selectOptions(screen.getByLabelText("Projeto do Flow"), FLOW);
    await user.click(screen.getByRole("checkbox", { name: /pode gastar créditos/ }));
    expect(start).toBeDisabled();
  });

  it("com a leitura da caixa diferente (e nenhuma outra fila ativa), não dá para iniciar", async () => {
    vi.spyOn(api, "assetQueueCurrent").mockResolvedValue({ ...RUN, flow_seen: { ...SEEN, settings: { ...EXPECTED, model: "Nano Banana 2" } }, flow_seen_at: new Date().toISOString() });
    vi.spyOn(api, "bridgeStatus").mockResolvedValue(BRIDGE);
    renderApp(<AssetQueuePanel projectId={PROJECT} exports={[PACK]} onChanged={() => {}} />);
    expect(await screen.findByText(/Não confere: modelo Nano Banana 2/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Iniciar" })).toBeDisabled();
    expect(seenDifferences(RUN.expected, { ...SEEN, agent_on: true })).toEqual(["o Agente está ligado (desligue na caixa)"]);
    expect(seenDifferences(RUN.expected, null)).toEqual([]);
  });

  it("mostra modelo e custo lidos e só inicia com a confirmação de gasto e o projeto do Flow", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "assetQueueCurrent").mockResolvedValue({ ...RUN, flow_seen: SEEN, flow_seen_at: new Date().toISOString() });
    vi.spyOn(api, "bridgeStatus").mockResolvedValue(BRIDGE);
    const action = vi.spyOn(api, "assetQueueAction").mockResolvedValue({ ...RUN, status: "running", status_label: "em andamento", revision: 2 });
    renderApp(<AssetQueuePanel projectId={PROJECT} exports={[PACK]} onChanged={() => {}} />);
    const seen = await screen.findByTestId("asset-queue-seen");
    expect(seen).toHaveTextContent("Nano Banana Pro");
    expect(seen).toHaveTextContent("custo indicado: 0 créditos por envio");
    expect(seen).toHaveTextContent("Agente desligado");
    const start = screen.getByRole("button", { name: "Iniciar" });
    expect(start).toBeDisabled();
    await user.selectOptions(screen.getByLabelText("Projeto do Flow"), FLOW);
    expect(start).toBeDisabled();
    await user.click(screen.getByRole("checkbox", { name: /pode gastar créditos/ }));
    await user.click(start);
    await waitFor(() =>
      expect(action).toHaveBeenCalledWith("r1", { action: "start", expected_revision: 1, confirm_spend: true, flow_project: FLOW }),
    );
  });

  it("erro antes do envio: motivo por extenso e “Tentar de novo” na mesma fila", async () => {
    const user = userEvent.setup();
    const message = "não consegui subir a imagem de apoio alterlife-alba.jpg — soltar na caixa: a área não apareceu Nada foi enviado ao Flow.";
    const attempt = {
      id: "a1", number: 1, state: "error", state_label: "erro", may_have_spent: false, message, stage: "attaching", settings_seen: null,
      attached: [], results: [], timings: {}, updated_at: "",
    };
    const paused = {
      ...RUN, status: "paused", status_label: "pausada", pause_reason: `Erro na extensão no item R02: ${message}`,
      items: [{ ...RUN.items[0]!, state: "finished", status_label: "erro", attempts: [attempt], actions: ["retry", "skip"] }],
    } as unknown as AssetRunView;
    vi.spyOn(api, "assetQueueCurrent").mockResolvedValue(paused);
    vi.spyOn(api, "bridgeStatus").mockResolvedValue(BRIDGE);
    const itemAction = vi.spyOn(api, "assetQueueItemAction").mockResolvedValue({ ...paused, revision: 2 });
    renderApp(<AssetQueuePanel projectId={PROJECT} exports={[PACK]} onChanged={() => {}} />);
    expect(await screen.findByTestId("asset-queue-problem")).toHaveTextContent(`R02 (erro): ${message}`);
    expect(screen.getByTestId("asset-queue-item-message")).toHaveClass("field-error");
    expect(screen.queryByRole("button", { name: "Nova tentativa (gasta crédito)" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Tentar de novo (nada foi gasto)" }));
    await waitFor(() => expect(itemAction).toHaveBeenCalledWith("r1", "i1", { action: "retry", expected_revision: 1 }));
  });

  it("mostra os resultados (editor, arquivo, SHA-256, dimensões) e os tempos da tentativa", async () => {
    const attempt = {
      id: "a1", number: 1, state: "done", state_label: "concluído (a revisar)", may_have_spent: true, message: "1 resultado(s) importado(s)", stage: null,
      settings_seen: null, updated_at: "",
      results: [{ file_name: "AL-2ba76e-R02_tentativa2.jpg", edit_id: "d9583df8-a525", file_id: "898d4fcd-e931", sha256: "7ab833031a098119ff", width: 768,
                  height: 1376, mime: "image/jpeg", history_check: "confere" }],
      timings: { clique: "2026-10-03T19:10:09Z", aceitacao: "2026-10-03T19:10:10Z", primeiro_resultado: null, fim: "2026-10-03T19:10:16Z", download: "2026-10-03T19:10:17Z" },
    };
    const done = { ...RUN, status: "done", status_label: "concluída", items: [{ ...RUN.items[0]!, attempts: [attempt] }] } as unknown as AssetRunView;
    vi.spyOn(api, "assetQueueCurrent").mockResolvedValue(done);
    vi.spyOn(api, "bridgeStatus").mockResolvedValue(BRIDGE);
    renderApp(<AssetQueuePanel projectId={PROJECT} exports={[PACK]} onChanged={() => {}} />);
    const results = await screen.findByTestId("asset-queue-results");
    expect(results).toHaveTextContent("AL-2ba76e-R02_tentativa2.jpg · image/jpeg 768×1376 · editor d9583df8 · arquivo 898d4fcd · SHA-256 7ab833031a09… · histórico confere");
    const timings = screen.getByTestId("asset-queue-timings");
    expect(timings).toHaveTextContent(/clique .* · aceito .* · conferido .* · baixado/);
    expect(timings).not.toHaveTextContent("1º bloco novo");
  });

  it("envio sem aceite e sem bloco novo: a pessoa pode confirmar que nada foi enviado", async () => {
    const user = userEvent.setup();
    const attempt = {
      id: "a1", number: 1, state: "generating", state_label: "gerando", may_have_spent: true, message: null, stage: null, settings_seen: null,
      attached: [{ name: "alterlife-alba.jpg", metodo: "soltar na caixa" }], results: [],
      timings: { clique: "2026-10-03T20:25:58Z", aceitacao: null, primeiro_resultado: null, fim: null, download: null }, updated_at: "",
    };
    const running = {
      ...RUN, status: "running", status_label: "em andamento",
      items: [{ ...RUN.items[0]!, status_label: "gerando", attempts: [attempt], actions: ["verify", "not_sent"] }],
    } as unknown as AssetRunView;
    vi.spyOn(api, "assetQueueCurrent").mockResolvedValue(running);
    vi.spyOn(api, "bridgeStatus").mockResolvedValue(BRIDGE);
    const itemAction = vi.spyOn(api, "assetQueueItemAction").mockResolvedValue({ ...running, revision: 2 });
    renderApp(<AssetQueuePanel projectId={PROJECT} exports={[PACK]} onChanged={() => {}} />);
    expect(await screen.findByTestId("asset-queue-attached")).toHaveTextContent("alterlife-alba.jpg — soltar na caixa");
    await user.click(screen.getByRole("button", { name: "Nada foi enviado (confirmo)" }));
    await waitFor(() => expect(itemAction).toHaveBeenCalledWith("r1", "i1", { action: "not_sent", expected_revision: 1 }));
  });

  it("“não aceito” que foi enviado à mão: a pessoa marca e a fila procura o resultado", async () => {
    const user = userEvent.setup();
    const attempt = {
      id: "a1", number: 1, state: "not_accepted", state_label: "não aceito pelo Flow (nada enviado)", may_have_spent: false,
      message: "Não aceito pelo Flow (nada enviado)", stage: "envio", settings_seen: null, attached: [], results: [], timings: {}, updated_at: "",
    };
    const paused = {
      ...RUN, status: "paused", status_label: "pausada", pause_reason: "O Flow não aceitou o envio; nada foi enviado.",
      items: [{ ...RUN.items[0]!, state: "finished", status_label: "não aceito", attempts: [attempt], actions: ["retry", "sent_by_hand", "skip"] }],
    } as unknown as AssetRunView;
    vi.spyOn(api, "assetQueueCurrent").mockResolvedValue(paused);
    vi.spyOn(api, "bridgeStatus").mockResolvedValue(BRIDGE);
    const itemAction = vi.spyOn(api, "assetQueueItemAction").mockResolvedValue({ ...paused, revision: 2 });
    renderApp(<AssetQueuePanel projectId={PROJECT} exports={[PACK]} onChanged={() => {}} />);
    await user.click(await screen.findByRole("button", { name: "Foi enviado à mão (procurar o resultado)" }));
    await waitFor(() => expect(itemAction).toHaveBeenCalledWith("r1", "i1", { action: "sent_by_hand", expected_revision: 1 }));
  });
});
