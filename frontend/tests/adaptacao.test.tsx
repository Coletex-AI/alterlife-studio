// Rodada 3 — adaptação: pacote substituído em Produção, decisão por papel na Esteira (cópia de outro projeto, aparências,
// traços essenciais), criar a adaptação num projeto derivado e o pacote único do trecho.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { AdaptationView, FlowExport, PipelineScene, PipelineView } from "../src/api/types";
import { FlowExportSection } from "../src/pages/production/FlowSection";
import { AdaptationPanel } from "../src/pages/pipeline/AdaptationPanel";
import { PipelinePage } from "../src/pages/pipeline/PipelinePage";
import { workspace } from "./fixtures";
import { renderApp } from "./render";

const PROJECT = "11111111-1111-4111-8111-111111111111";

describe("pacote substituído", () => {
  it("o pacote antigo aparece como substituído, com aviso para não gerar a partir dele", async () => {
    vi.spyOn(api, "flowCapabilities").mockResolvedValue([]);
    const old = { id: "x1", project_id: PROJECT, code: "815b43", media_kind: "video", created_at: "2026-10-03T04:02:00Z", actor: "a", items: [], skipped: [],
                  package_sha256: "s", note: "", superseded_by: "x2", superseded_by_code: "797ed4", superseded_at: "2026-10-03T04:09:00Z" } as unknown as FlowExport;
    const fresh = { ...old, id: "x2", code: "797ed4", superseded_by: null, superseded_by_code: null, superseded_at: null } as unknown as FlowExport;
    const exports = { data: [fresh, old], error: null, loading: false, reload: () => Promise.resolve() } as never;
    renderApp(<FlowExportSection projectId={PROJECT} exports={exports} onCreated={() => undefined} />);
    const cards = await screen.findAllByTestId("flow-export");
    expect(within(cards[1]!).getByTestId("flow-export-superseded")).toHaveTextContent("Substituído pelo pacote 797ed4");
    expect(within(cards[1]!).getByTestId("flow-export-superseded")).toHaveTextContent("não use este pacote para gerar");
    expect(within(cards[0]!).queryByTestId("flow-export-superseded")).toBeNull();
  });
});

const role = {
  role_key: "character:luna rosa negra", kind: "character", original_name: "Luna (rosa negra)", scenes: [6, 7, 8], block_ids: ["b6"],
  what_reading_says: ["Cena 07: Moça de rosa negra, vestido escuro de pétalas."], context: "Rosa negra; criada para servir a irmã.",
  appearances: [{ original_label: "Menina", scenes: [6] }, { original_label: "Moça", scenes: [7, 8] }],
  entity_variants: [], traits: [], rationale: "", revision: 0,
} as AdaptationView["roles"][number];

describe("decisão por papel", () => {
  it("trazer de outro projeto, com aparências, traços essenciais e justificativa", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "adaptationRoles").mockResolvedValue({ project_id: PROJECT, derived_from: { project_id: "p0", name: "Novela" }, roles: [role], glossary: [], decided: 0, undecided: 1 });
    vi.spyOn(api, "libraryCatalog").mockResolvedValue([
      { project_id: "pj", project_name: "Piloto Jabuticaba", entity_id: "jab", kind: "character", name: "Jabuticaba", state: "approved", identity_spec: "Cabeça de jabuticaba.", variants: ["Depois da transformação"], images: 2 },
    ]);
    vi.spyOn(api, "getLibrary").mockResolvedValue({ project_id: PROJECT, entities: [], counts: {}, suggestions_available: false } as never);
    const decide = vi.spyOn(api, "decideRole").mockResolvedValue({ ...role, decision: "other_project" });
    renderApp(<AdaptationPanel projectId={PROJECT} onChanged={() => Promise.resolve()} />);
    const card = await screen.findByTestId("adaptation-role");
    expect(card).toHaveTextContent("Luna (rosa negra)");
    expect(card).toHaveTextContent("criada para servir a irmã");
    await user.click(within(card).getByRole("button", { name: "Decidir" }));
    await user.click(within(card).getByLabelText("Trazer de outro projeto (cópia com origem)"));
    await user.selectOptions(within(card).getByRole("combobox", { name: "Item de outro projeto" }), "jab");
    await user.type(within(card).getByRole("textbox", { name: "Nome neste projeto" }), "Luna (jabuticaba)");
    await user.selectOptions(within(card).getByRole("combobox", { name: "Aparência para “Menina”" }), "nova");
    await user.type(within(card).getByRole("textbox", { name: "Nome da aparência nova para “Menina”" }), "Menina");
    await user.type(within(card).getByRole("textbox", { name: "O que muda em “Menina”" }), "Criança, vestido escuro de criada.");
    await user.selectOptions(within(card).getByRole("combobox", { name: "Aparência para “Moça”" }), "principal");
    await user.type(within(card).getByRole("textbox", { name: "Traço do original 1" }), "rosa negra, posta para servir");
    await user.type(within(card).getByRole("textbox", { name: "Equivalente na adaptação 1" }), "jabuticaba, fruta comum de quintal");
    await user.type(within(card).getByRole("textbox", { name: "Por que esta escolha" }), "Mesma função na trama.");
    await user.click(within(card).getByRole("button", { name: "Gravar decisão" }));
    await waitFor(() =>
      expect(decide).toHaveBeenCalledWith(PROJECT, {
        role_key: "character:luna rosa negra", decision: "other_project", source_entity_id: "jab", entity_id: null, name: "Luna (jabuticaba)", new: null,
        appearances: [
          { original_label: "Menina", variant_id: null, new_variant: { name: "Menina", variant_spec: "Criança, vestido escuro de criada." } },
          { original_label: "Moça", variant_id: null, new_variant: null },
        ],
        traits: [{ original: "rosa negra, posta para servir", equivalent: "jabuticaba, fruta comum de quintal" }],
        rationale: "Mesma função na trama.",
      }),
    );
  });
});

function scene(over: Partial<PipelineScene>): PipelineScene {
  return {
    block_id: "b6", position: 6, title: "Seis", start_us: 0, end_us: 9_000_000, stages: [{ key: "leitura", label: "Leitura", status: "ok", summary: "Aceita", details: [], warnings: [] }],
    blocker: null, next: null, choices: [], production: "sem_pacote", package: null, ...over,
  } as PipelineScene;
}

function view(scenes: PipelineScene[], over: Partial<PipelineView> = {}): PipelineView {
  return { project_id: PROJECT, reading_version: "v", scenes, export_defaults: { model: "video-omni", mode: "adaptation" }, counts: {}, adaptation: false, image_packages: [], ...over };
}

describe("esteira: projeto derivado e pacote único", () => {
  it("no projeto de origem, cria a adaptação num projeto derivado", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "getProject").mockResolvedValue(workspace());
    vi.spyOn(api, "pipelineRuns").mockResolvedValue([]);
    vi.spyOn(api, "pipeline").mockResolvedValue(view([scene({})]));
    const derive = vi.spyOn(api, "deriveProject").mockResolvedValue({ project_id: "22222222-2222-4222-8222-222222222222", source_project_id: PROJECT, blocks: 41, segments: 80, frames: 181, readings: 8, message: "ok" });
    renderApp(<PipelinePage projectId={PROJECT} />);
    await user.click(await screen.findByRole("button", { name: /Criar adaptação/ }));
    await user.clear(screen.getByRole("textbox", { name: "Nome do projeto derivado" }));
    await user.type(screen.getByRole("textbox", { name: "Nome do projeto derivado" }), "Novela — adaptação frutas");
    await user.click(screen.getByRole("button", { name: "Criar projeto derivado" }));
    await waitFor(() => expect(derive).toHaveBeenCalledWith(PROJECT, "Novela — adaptação frutas"));
    await waitFor(() => expect(window.location.hash).toBe("#/projeto/22222222-2222-4222-8222-222222222222/esteira"));
  });

  it("trecho com cena já empacotada vai no pacote único", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "getProject").mockResolvedValue({ ...workspace(), project: { ...workspace().project, derived_from_project_id: "p0", derived_from_name: "Novela" } });
    vi.spyOn(api, "pipelineRuns").mockResolvedValue([]);
    vi.spyOn(api, "adaptationRoles").mockResolvedValue({ project_id: PROJECT, roles: [], glossary: [], decided: 0, undecided: 0 });
    vi.spyOn(api, "libraryCatalog").mockResolvedValue([]);
    vi.spyOn(api, "getLibrary").mockResolvedValue({ project_id: PROJECT, entities: [], counts: {}, suggestions_available: false } as never);
    const packed = scene({ block_id: "b7", position: 7, production: "pacote_pronto" });
    const ready = scene({ block_id: "b8", position: 8, next: { kind: "exportar", stage: "producao", label: "Exportar o pacote para o Flow", summary: [], needs_choice: false } });
    vi.spyOn(api, "pipeline").mockResolvedValue(view([packed, ready], { adaptation: true }));
    const run = vi.spyOn(api, "runPipeline").mockResolvedValue({ run_id: "r", steps: [], skipped: [], message: "ok" });
    renderApp(<PipelinePage projectId={PROJECT} />);
    expect(await screen.findByTestId("pipeline-derived")).toHaveTextContent("Adaptação derivada de “Novela”");
    expect(screen.getByRole("checkbox", { name: "Pacote único do trecho" })).toBeChecked();
    await user.click(screen.getByRole("button", { name: /^Executar lote/ }));
    expect(run).toHaveBeenCalledWith(PROJECT, expect.objectContaining({ block_ids: ["b8"], trecho_ids: ["b7", "b8"], export_together: true, export_mode: "adaptation" }));
  });
});
