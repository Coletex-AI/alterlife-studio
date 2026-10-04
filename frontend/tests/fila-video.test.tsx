// Fila do Flow com as origens das cenas: quadro inicial (imagem, grátis) e vídeo (pago), no modo registrado NO PACOTE
// (Elementos, o padrão desde 04/10/2026). O pacote fixa o quadro aprovado: o anterior, sem versões fixadas, não abre fila
// nova. O modelo e a duração são escolhidos ao criar, com o custo da tabela mostrado antes; a leitura do Flow com outro
// custo, outra duração ou outra resolução não confere. Imagem não localizada: as saídas, sem subir nada.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { AssetRunView, BridgeStatus, FlowCapability, FlowExport, FlowSettings } from "../src/api/types";
import { parseHash, paths } from "../src/navigation";
import { AssetQueuePanel, durationFit, seenDifferences, tableCost } from "../src/pages/library/AssetQueuePanel";
import { renderApp } from "./render";

const PROJECT = "11111111-1111-4111-8111-111111111111";
const PACK = "22222222-2222-4222-8222-222222222222";
const BRIDGE = { links: [], requests: [], available: true, flow_open: false } as unknown as BridgeStatus;
const CAPS = [
  { key: "imagem", operation: "image", label: "Imagem (Flow)", max_references: 3, confirmed_references: 3, note: "", durations_s: [], costs_720p: {} },
  { key: "video-omni", operation: "video", label: "Vídeo — Omni 1.1 Flash", max_references: null, confirmed_references: 4, note: "",
    flow_label: "Omni 1.1 Flash", durations_s: [4, 6, 8, 10], costs_720p: { "4": 7, "6": 10, "8": 12, "10": 15 } },
  { key: "video-veo-lite", operation: "video", label: "Vídeo — Veo 3.1 Lite", max_references: null, confirmed_references: 3, note: "",
    flow_label: "Veo 3.1 Lite", durations_s: [8], costs_720p: { "8": 10 } },
] as unknown as FlowCapability[];
const PIN = [{ role: "inicio", result_id: "r7", sha256: "a".repeat(64), export_code: "69fb5e", item_code: "B7", decision: "approved", review: "provisorio" }];
const scene = (block: string, position: number, planned: number, pinned: unknown[] = []) =>
  ({ code: `B${position}`, file_prefix: `AL-v1-B${position}`, block_id: block, block_position: position, block_title: `Cena ${position}`,
     planned_duration_us: planned, stale_reason: null, pinned_frames: pinned }); // prettier-ignore
const VIDEO = { id: "v1", code: "44264c", media_kind: "video", superseded_by: null, frame: null, video_mode: "Elementos", video_mode_origin: "pacote",
  items: [scene("b6", 6, 9_810_000), scene("b7", 7, 10_220_000, PIN)] } as unknown as FlowExport;
const OLD = { id: "v0", code: "b0e0a5", media_kind: "video", superseded_by: null, frame: null, video_mode: null, video_mode_origin: "sem_registro",
  items: [scene("b9", 9, 4_000_000)] } as unknown as FlowExport;
const FRAME = { id: "q1", code: "69fb5e", media_kind: "image", superseded_by: null, frame: "inicio", items: [scene("b7", 7, 10_220_000)] } as unknown as FlowExport;
const VIDEO_EXPECTED: FlowSettings = { mode: "Vídeo", video_mode: "Frames", aspect: "9:16", count: 1, model: "Omni 1.1 Flash", resolution: "720p", duration_s: 10, cost_credits: 15 };

describe("fila do Flow: quadro inicial e vídeo das cenas", () => {
  it("custo pela tabela e a duração planejada contra o clipe", () => {
    expect(tableCost(CAPS, "Omni 1.1 Flash", 10)).toBe(15);
    expect(tableCost(CAPS, "veo 3.1 lite", 8)).toBe(10);
    expect(tableCost(CAPS, "Veo 3.1 Lite", 10)).toBeNull();
    expect(durationFit(9_810_000, 10)).toMatch(/cabe \(sobram 0[.,]19 s/);
    expect(durationFit(10_220_000, 10)).toMatch(/faltam 0[.,]22 s — completar na montagem/);
  });

  it("leitura do Flow de vídeo: custo, duração, resolução e Frames diferentes não conferem", () => {
    const seen = (settings: Partial<FlowSettings>, cost: number) =>
      ({ settings: { ...VIDEO_EXPECTED, ...settings }, agent_on: false, cost_credits: cost, cost_text: `${cost} créditos`, flow_project: null, message: null });
    expect(seenDifferences(VIDEO_EXPECTED, seen({}, 15))).toEqual([]);
    expect(seenDifferences(VIDEO_EXPECTED, seen({}, 12))).toEqual(["custo 12 crédito(s) (pela tabela: 15)"]);
    expect(seenDifferences(VIDEO_EXPECTED, seen({ duration_s: 8, resolution: "360p" as "720p" }, 15))).toEqual([
      "resolução 360p (vídeo é sempre 720p)",
      "duração 8 s",
    ]);
    expect(seenDifferences(VIDEO_EXPECTED, seen({ video_mode: "Elementos" }, 15))).toEqual(["Elementos (esperado Frames)"]);
    // Fila de pacote em Elementos (o padrão): Frames na caixa não confere.
    expect(seenDifferences({ ...VIDEO_EXPECTED, video_mode: "Elementos" }, seen({ video_mode: "Frames" }, 15))).toEqual(["Frames (esperado Elementos)"]);
    // Imagem é grátis: um custo lido na caixa de imagem não confere.
    const image = { aspect: "9:16", count: 1, model: "Nano Banana Pro" } as FlowSettings;
    expect(seenDifferences(image, { settings: { ...image, mode: "Imagem" }, agent_on: false, cost_credits: 2, cost_text: "2", flow_project: null, message: null })).toEqual([
      "custo 2 crédito(s) (imagem é grátis)",
    ]);
  });

  it("vídeo das cenas: modo do pacote; cena sem quadro fixado não pode ir; modelo e duração com o custo antes de criar", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "assetQueueCurrent").mockResolvedValue(null);
    vi.spyOn(api, "bridgeStatus").mockResolvedValue(BRIDGE);
    const create = vi.spyOn(api, "assetQueueCreate").mockResolvedValue(null as never);
    renderApp(
      <AssetQueuePanel projectId={PROJECT} exports={[]} sceneExports={[VIDEO, FRAME]} capabilities={CAPS} framesReady={new Set(["b7"])} onChanged={() => {}} />,
    );
    await user.selectOptions(screen.getByLabelText("Origem da fila"), "scene_video");
    await user.selectOptions(screen.getByLabelText("Pacote da fila"), "v1");
    const panel = screen.getByTestId("asset-queue-new");
    const boxes = within(panel).getAllByRole("checkbox");
    expect(boxes[0]).toBeDisabled();
    expect(panel).toHaveTextContent("pacote anterior sem versões fixadas dos quadros");
    expect(screen.getByTestId("asset-queue-video-mode")).toHaveTextContent("Vídeo em Elementos (do pacote) — o quadro inicial aprovado é a 1ª imagem");
    expect(screen.queryByLabelText("Frames ou Elementos")).toBeNull(); // a fila não troca o modo do pacote
    await user.click(boxes[1]!);
    expect(screen.getByTestId("asset-queue-cost")).toHaveTextContent("15 créditos por envio · 1 cena(s) marcada(s), 1 envio cada: 15 créditos");
    expect(within(panel).getAllByTestId("asset-queue-fit")[1]).toHaveTextContent(/faltam 0[.,]22 s/);
    await user.selectOptions(screen.getByLabelText("Modelo de vídeo"), "Veo 3.1 Lite");
    expect(screen.getByLabelText("Duração do vídeo")).toHaveValue("8");
    expect(screen.getByTestId("asset-queue-cost")).toHaveTextContent("10 créditos por envio");
    await user.click(screen.getByRole("button", { name: "Criar fila (1) — não envia" }));
    await waitFor(() =>
      expect(create).toHaveBeenCalledWith(PROJECT, {
        export_id: "v1", item_codes: ["B7"], max_attempts: 1, source: "scene_video",
        expected: { mode: "Vídeo", video_mode: "Elementos", aspect: "9:16", count: 1, model: "Veo 3.1 Lite", resolution: "720p", duration_s: 8 },
      }),
    );
  });

  it("pacote anterior sem modo registrado: sinalizado e a fila não é criada", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "assetQueueCurrent").mockResolvedValue(null);
    vi.spyOn(api, "bridgeStatus").mockResolvedValue(BRIDGE);
    renderApp(<AssetQueuePanel projectId={PROJECT} exports={[]} sceneExports={[OLD]} capabilities={CAPS} onChanged={() => {}} />);
    await user.selectOptions(screen.getByLabelText("Origem da fila"), "scene_video");
    await user.selectOptions(screen.getByLabelText("Pacote da fila"), "v0");
    expect(screen.getByTestId("asset-queue-video-mode")).toHaveTextContent("modo não registrado (pacote anterior a 04/10/2026) — monte um pacote novo");
    expect(screen.getByRole("button", { name: /Criar fila/ })).toBeDisabled();
  });

  it("imagem não localizada: motivo, termos e as saídas; “Procurar de novo” leva o termo digitado", async () => {
    const user = userEvent.setup();
    const run = {
      id: "run1", project_id: PROJECT, export_id: "v1", export_code: "44264c", source: "scene_video", source_label: "vídeo das cenas",
      status: "paused", status_label: "pausada", pause_reason: null, max_attempts: 1, revision: 3,
      expected: { ...VIDEO_EXPECTED, video_mode: "Elementos" }, flow_seen: null, flow_seen_at: null, flow_project: "f1",
      created_at: "", updated_at: "",
      items: [{
        id: "it1", item_code: "B7", file_prefix: "AL-v1-B7", label: "Vídeo da cena 07", entity_name: "", variant_name: null, references: 1,
        state: "blocked", status_label: "não localizada nesta busca (nada enviado)", blocked_reason: "Não localizei…",
        actions: ["search_again", "allow_copy", "manual_pick", "skip"],
        recovery: { not_located: { index: 0, reason: "limite", terms: ["Figure leaves babies"], candidates: [{ title: "Figure…", file_id: "0fc1cb75aa" }], entity_name: "Início da cena 07" } },
        attempts: [{ id: "a1", number: 1, state: "not_located", state_label: "não localizada nesta busca (nada enviado)", may_have_spent: false,
                     message: "Não localizei", stage: "anexos", settings_seen: null, results: [], timings: {}, updated_at: "",
                     attached: [{ index: 1, name: "alterlife-luna.jpg", file_id: "54c52a6d11", como: "reusada", sha256: "b".repeat(64) }] }],
      }],
    } as unknown as AssetRunView; // prettier-ignore
    vi.spyOn(api, "assetQueueCurrent").mockResolvedValue(run);
    vi.spyOn(api, "bridgeStatus").mockResolvedValue(BRIDGE);
    const act = vi.spyOn(api, "assetQueueItemAction").mockResolvedValue(run);
    renderApp(<AssetQueuePanel projectId={PROJECT} exports={[]} sceneExports={[VIDEO]} capabilities={CAPS} onChanged={() => {}} />);
    const box = await screen.findByTestId("asset-queue-not-located");
    expect(box).toHaveTextContent("5 candidatas conferidas, nenhuma com o id desta imagem. Termos: Figure leaves babies.");
    expect(box).toHaveTextContent("não foi dada como perdida");
    expect(screen.getByTestId("asset-queue-attached")).toHaveTextContent("alterlife-luna.jpg — reusada (id conferido)");
    for (const name of ["Procurar de novo no Flow", "Escolher no Flow (incluo à mão; o id é conferido)", "Subir uma cópia nova (autorizo, uma vez)", "Pular"])
      expect(screen.getByRole("button", { name })).toBeEnabled();
    await user.type(screen.getByLabelText("Termo de busca no Flow"), "Hooded figure");
    await user.click(screen.getByRole("button", { name: "Procurar de novo no Flow" }));
    await waitFor(() =>
      expect(act).toHaveBeenCalledWith("run1", "it1", { action: "search_again", expected_revision: 3, index: 0, term: "Hooded figure" }),
    );
  });

  it("“Gerar no Flow” num pacote de quadro abre como quadros das cenas (imagem)", async () => {
    vi.spyOn(api, "assetQueueCurrent").mockResolvedValue(null);
    vi.spyOn(api, "bridgeStatus").mockResolvedValue(BRIDGE);
    renderApp(<AssetQueuePanel projectId={PROJECT} exports={[]} sceneExports={[VIDEO, FRAME]} capabilities={CAPS} initialExportId="q1" initialCodes={["B7"]} onChanged={() => {}} />);
    await waitFor(() => expect(screen.getByLabelText("Pacote da fila")).toHaveValue("q1"));
    expect(screen.getByLabelText("Origem da fila")).toHaveValue("scene_image");
    expect(screen.getByLabelText("Modelo esperado")).toHaveValue("Nano Banana Pro");
    expect(screen.getByRole("button", { name: "Criar fila (1) — não envia" })).toBeEnabled();
  });

  it("rota com itens=- : nenhum item marcado (todos já têm resultado aprovado)", () => {
    expect(paths.queue(PROJECT, { packId: PACK, itemCodes: [] })).toBe(`#/projeto/${PROJECT}/fila?pacote=${PACK}&itens=-`);
    expect(parseHash(`#/projeto/${PROJECT}/fila?pacote=${PACK}&itens=-`)).toMatchObject({ area: "fila", packId: PACK, itemCodes: [] });
  });
});
