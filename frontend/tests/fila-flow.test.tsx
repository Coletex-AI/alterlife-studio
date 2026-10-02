// Fila de imagens no Flow pela extensão vinculada: o estúdio confere referências (miniaturas, nomes, problemas),
// cria a fila sem enviar, e só a pessoa inicia (confirmando o gasto). Ações por item não reenviam sozinhas.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { BridgeStatus, PreflightItem, QueueReference, QueueRun } from "../src/api/types";
import { ProductionPage } from "../src/pages/production/ProductionPage";
import { block, workspace } from "./fixtures";
import { PROJECT } from "./fixtures3";
import { answerDialog, renderStudio } from "./render";

const B1 = block(1, 0, 5_000_000, { title: "Abertura" });
const B2 = block(2, 5_000_000, 9_000_000, { title: "Cartaz" });

function ref(index: number, name: string, extra: Partial<QueueReference> = {}): QueueReference {
  return {
    index,
    reference_id: `r${index}`,
    reference_revision: 1,
    entity_id: `e${index}`,
    entity_name: name,
    role: "character",
    role_label: "personagem",
    variant_name: null,
    caption: `${name} frente`,
    asset_id: `a${index}`,
    sha256: "ab".repeat(32),
    file_ok: true,
    problem: null,
    ...extra,
  };
}

const FLOW_PROJECT = "11111111-2222-3333-4444-555555555555";
const OTHER_PROJECT = "99999999-8888-7777-6666-555555555555";
const OFFLINE: BridgeStatus = { links: [], requests: [], available: false, flow_open: false };
const ONLINE: BridgeStatus = {
  links: [
    {
      id: "l1",
      label: "Extensão AlterLife Flow",
      origin: "chrome-extension://x",
      created_at: "2026-10-02T12:00:00Z",
      last_seen_at: "2026-10-02T12:00:05Z",
      online: true,
      flow_open: true,
      flow_project: FLOW_PROJECT,
      extension_version: "1.5.3-alterlife.1",
    },
  ],
  requests: [],
  available: true,
  flow_open: true,
};

function run(extra: Partial<QueueRun> = {}): QueueRun {
  return {
    id: "run1",
    project_id: PROJECT,
    export_id: "e1",
    export_code: "3f9a2c",
    status: "ready",
    status_label: "pronta (nada enviado)",
    pause_reason: null,
    max_attempts: 2,
    revision: 1,
    created_at: "2026-10-02T12:00:00Z",
    updated_at: "2026-10-02T12:00:00Z",
    items: [
      {
        id: "i1",
        item_code: "B01",
        file_prefix: "AL-3f9a2c-B01",
        block_id: B1.id,
        block_position: 1,
        block_title: "Abertura",
        prompt_id: "p1",
        prompt_revision: 3,
        state: "waiting",
        label: "na fila (nada enviado)",
        blocked_reason: null,
        references: [ref(0, "6 verde"), ref(1, "7 dourado")],
        attempts: [],
        actions: ["skip"],
      },
    ],
    ...extra,
  };
}

function base(bridge: BridgeStatus, current: QueueRun | null) {
  vi.spyOn(api, "getProject").mockResolvedValue(workspace({ blocks: [B1, B2] }));
  vi.spyOn(api, "listFlowExports").mockResolvedValue([]);
  vi.spyOn(api, "listResults").mockResolvedValue([]);
  vi.spyOn(api, "getTimeline").mockRejectedValue(new Error("sem linha do tempo"));
  vi.spyOn(api, "bridgeStatus").mockResolvedValue(bridge);
  return vi.spyOn(api, "currentQueue").mockResolvedValue(current);
}

describe("fila de imagens no Flow", () => {
  beforeEach(() => vi.restoreAllMocks());

  it("vincula por código e mostra a extensão indisponível sem vínculo", async () => {
    base(OFFLINE, null);
    vi.spyOn(api, "bridgePairingCode").mockResolvedValue({ code: "ABCD-EFGH", expires_at: "2026-10-02T12:10:00Z" });
    const user = userEvent.setup();
    renderStudio(<ProductionPage projectId={PROJECT} />);
    expect(await screen.findByTestId("bridge-status")).toHaveTextContent("Extensão não vinculada");
    await user.click(screen.getByRole("button", { name: "Vincular extensão" }));
    expect(await screen.findByText("ABCD-EFGH")).toBeInTheDocument();
  });

  it("confere referências com miniaturas e bloqueia a fila quando falta arquivo", async () => {
    base(ONLINE, null);
    const items: PreflightItem[] = [
      {
        block_id: B1.id,
        block_position: 1,
        block_title: "Abertura",
        prompt_id: "p1",
        prompt_revision: 3,
        text: "Bloco 01\nIdentidade",
        references: [ref(0, "6 verde"), ref(1, "7 dourado")],
        composition_frame_asset_id: "f1",
        ok: true,
        problems: [],
        warnings: ["O frame do vídeo original não vai para o Flow."],
      },
      {
        block_id: B2.id,
        block_position: 2,
        block_title: "Cartaz",
        prompt_id: "p2",
        prompt_revision: 1,
        text: "Bloco 02",
        references: [ref(0, "7 dourado", { file_ok: false, problem: "O arquivo da referência sumiu." })],
        composition_frame_asset_id: null,
        ok: false,
        problems: ["“7 dourado”: o arquivo da referência sumiu. Envie a imagem de novo na Biblioteca e aprove."],
        warnings: [],
      },
    ];
    const preflight = vi.spyOn(api, "queuePreflight").mockResolvedValue(items);
    const create = vi.spyOn(api, "createQueue");
    const user = userEvent.setup();
    renderStudio(<ProductionPage projectId={PROJECT} />);
    await waitFor(() => expect(screen.getByTestId("bridge-status")).toHaveTextContent("Extensão disponível"));
    expect(screen.getByTestId("bridge-status")).toHaveTextContent("Flow aberto");
    await user.click(screen.getByRole("checkbox", { name: /Bloco 01 · Abertura/ }));
    await user.click(screen.getByRole("checkbox", { name: /Bloco 02 · Cartaz/ }));
    await user.click(screen.getByRole("button", { name: "Conferir referências" }));
    expect(preflight).toHaveBeenCalledWith(PROJECT, [B1.id, B2.id]);
    const cards = await screen.findAllByTestId("preflight-item");
    expect(
      within(cards[0]!)
        .getAllByRole("img")
        .map((i) => i.getAttribute("alt")),
    ).toEqual(["Referência de 6 verde", "Referência de 7 dourado"]);
    expect(cards[1]).toHaveTextContent("bloqueado");
    expect(cards[1]).toHaveTextContent("sem arquivo");
    expect(cards[1]).toHaveTextContent("Envie a imagem de novo na Biblioteca");
    expect(screen.getByRole("button", { name: "Criar fila (não envia)" })).toBeDisabled();
    expect(create).not.toHaveBeenCalled();
  });

  it("iniciar exige escolher quem envia e o projeto do Flow, e pede confirmação de gasto", async () => {
    base(ONLINE, run());
    vi.spyOn(api, "playwrightStatus").mockResolvedValue({
      chrome_available: true,
      flow_open: true,
      project_id: null,
      open_projects: [OTHER_PROJECT, FLOW_PROJECT],
      worker_running: false,
      error: null,
      how_to_enable: "",
    });
    const action = vi.spyOn(api, "queueAction").mockResolvedValue(run({ status: "running", status_label: "em andamento", revision: 2 }));
    const user = userEvent.setup();
    renderStudio(<ProductionPage projectId={PROJECT} />);
    expect(await screen.findByTestId("queue-status")).toHaveTextContent("pronta (nada enviado)");
    const iniciar = screen.getByRole("button", { name: "Iniciar" });
    expect(iniciar).toBeDisabled(); // nada escolhido: não inicia
    const projeto = screen.getByLabelText("Projeto do Flow");
    // CDP com dois projetos abertos: nenhum é escolhido sozinho.
    await user.selectOptions(screen.getByLabelText("Quem envia"), "cdp");
    await waitFor(() => expect(within(projeto).getAllByRole("option")).toHaveLength(3));
    expect(projeto).toHaveValue("");
    expect(iniciar).toBeDisabled();
    // Extensão: só o projeto que ela tem aberto.
    await user.selectOptions(screen.getByLabelText("Quem envia"), "extension");
    expect(within(projeto).getAllByRole("option").map((o) => o.getAttribute("value"))).toEqual(["", FLOW_PROJECT]);
    await user.selectOptions(projeto, FLOW_PROJECT);
    expect(iniciar).toBeEnabled();
    await user.click(iniciar);
    const dialog = await screen.findByRole("dialog");
    expect(dialog).toHaveTextContent("Cada envio gasta créditos da sua conta.");
    expect(dialog).toHaveTextContent(FLOW_PROJECT);
    await answerDialog(user, "Cancelar");
    expect(action).not.toHaveBeenCalled();
    await user.click(iniciar);
    await answerDialog(user, "Iniciar e gastar créditos");
    await waitFor(() =>
      expect(action).toHaveBeenCalledWith("run1", 1, "start", true, { transport: "extension", flow_project: FLOW_PROJECT }),
    );
  });

  it("pedido de vínculo só vale com Autorizar; mostra o ID da extensão e o código de conferência", async () => {
    base(
      {
        ...OFFLINE,
        requests: [
          {
            id: "req1",
            origin: `chrome-extension://${"b".repeat(32)}`,
            extension_id: "b".repeat(32),
            check_code: "K7QM",
            label: "AlterLife Flow",
            created_at: "2026-10-02T12:00:00Z",
            expires_at: "2026-10-02T12:10:00Z",
          },
        ],
      },
      null,
    );
    const approve = vi.spyOn(api, "bridgeApprove").mockResolvedValue({});
    const deny = vi.spyOn(api, "bridgeDeny").mockResolvedValue(undefined);
    const user = userEvent.setup();
    renderStudio(<ProductionPage projectId={PROJECT} />);
    const pedido = await screen.findByTestId("bridge-request");
    expect(pedido).toHaveTextContent("K7QM");
    expect(pedido).toHaveTextContent("b".repeat(32));
    expect(approve).not.toHaveBeenCalled();
    await user.click(within(pedido).getByRole("button", { name: "Recusar" }));
    await waitFor(() => expect(deny).toHaveBeenCalledWith("req1"));
    await user.click(within(pedido).getByRole("button", { name: "Autorizar esta extensão" }));
    await waitFor(() => expect(approve).toHaveBeenCalledWith("req1"));
  });

  it("envio incerto: mostra que pode ter gasto e oferece procurar de novo sem reenviar", async () => {
    const uncertain = run({
      status: "paused",
      status_label: "pausada",
      pause_reason: "Um envio ficou sem resultado confirmado.",
      revision: 5,
    });
    uncertain.items[0] = {
      ...uncertain.items[0]!,
      state: "finished",
      label: "incerto",
      actions: ["verify", "retry", "skip"],
      attempts: [
        {
          id: "t1",
          number: 1,
          file_stem: "AL-3f9a2c-B01_tentativa1",
          state: "uncertain",
          state_label: "incerto",
          may_have_spent: true,
          message: "Pode ter gerado (e gasto crédito). Nada foi reenviado.",
          stage: null,
          attached: [],
          result_ids: [],
          updated_at: "2026-10-02T12:05:00Z",
        },
      ],
    };
    base(ONLINE, uncertain);
    const item = vi.spyOn(api, "queueItemAction").mockResolvedValue(uncertain);
    const user = userEvent.setup();
    renderStudio(<ProductionPage projectId={PROJECT} />);
    const row = await screen.findByTestId("queue-item");
    expect(row).toHaveTextContent("AL-3f9a2c-B01_tentativa1 · incerto · enviado ao Flow");
    expect(screen.getByText("Um envio ficou sem resultado confirmado.")).toBeInTheDocument();
    await user.click(within(row).getByRole("button", { name: "Procurar de novo (não gasta)" }));
    await waitFor(() => expect(item).toHaveBeenCalledWith("run1", "i1", 5, "verify"));
    expect(within(row).getByRole("button", { name: "Nova tentativa (gasta créditos)" })).toBeEnabled();
  });
});
