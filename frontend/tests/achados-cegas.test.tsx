// Achados do teste às cegas da 2.3 (pacote L-b9aa53): contador de leituras aguardando, aviso de frame de outro plano,
// grafias da mesma ficha numa linha só e a diferença entre “vassoura” e a ficha “Vassoura e balde”.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { LibraryPlanItem, NarrativeProposal, NarrativeView } from "../src/api/types";
import { LibraryPlanSection } from "../src/pages/story/LibraryPlanSection";
import { StoryPage } from "../src/pages/story/StoryPage";
import { workspace } from "./fixtures";
import { renderApp } from "./render";

const PROJECT = "11111111-1111-4111-8111-111111111111";
const claim = (text: string, frames: string[] = [], basis: "observado" | "inferido" = "observado") => ({
  text, basis, confidence: "alta" as const, evidence: { frame_ids: frames, segment_ids: [] },
});

function proposal(over: Partial<NarrativeProposal> = {}): NarrativeProposal {
  return {
    id: "np2", project_id: PROJECT, agent: "Claude (pacote sem MCP)", via: "arquivo", status: "pending", created_at: "2026-10-03T02:16:00Z",
    has_context: false, block_ids: ["b2"], accepted_block_ids: [], context_accepted: false, warnings: [], stale_blocks: [],
    package_id: "pk", package_code: "L-b9aa53",
    package_coverage: { in_package: 1, read: [2], skipped: [], no_answer: [], blocks_in_project: 3 },
    document: {
      format: "alterlife.narrative-reading/1", project_id: PROJECT, agent: "Claude (pacote sem MCP)", context: null,
      blocks: [{ block_id: "b2", title: "A rosa negra varre", setting: claim("Sala da casa.", ["fOutro"]), action: claim("Ela varre.", ["fBom"]),
                 characters: [], objects: [], dialogue: [], uncertainties: [] }],
    },
    ...over,
  } as NarrativeProposal;
}

function view(over: Partial<NarrativeView> = {}): NarrativeView {
  return {
    project_id: PROJECT, context: null,
    blocks: [
      { block_id: "b1", position: 1, current_title: "Um", start_us: 0, end_us: 4_000_000, reading: null, pending_proposals: 0, versions: 0 },
      { block_id: "b2", position: 2, current_title: "Dois", start_us: 4_000_000, end_us: 7_000_000, reading: claimReading(), proposal_id: "old", pending_proposals: 0, versions: 1 },
      { block_id: "b3", position: 3, current_title: "Três", start_us: 7_000_000, end_us: 9_000_000, reading: null, pending_proposals: 0, versions: 0 },
    ],
    coverage: { blocos: 3, com_leitura: 1, pendentes: 0, sem_leitura: 2, leituras_aguardando: 0, blocos_aguardando: 0 },
    proposals: [],
    ...over,
  };
}

function claimReading() {
  return { block_id: "b2", title: "Aceita", characters: [], objects: [], dialogue: [], uncertainties: [] } as never;
}

function mockPage() {
  vi.spyOn(api, "getProject").mockResolvedValue(workspace());
  vi.spyOn(api, "reviewer").mockResolvedValue({ name: "Claude Code — agente (ensaio técnico)", kind: "agent" });
  vi.spyOn(api, "analysisPackages").mockResolvedValue([]);
}

describe("contador da História", () => {
  it("conta leituras aguardando decisão mesmo em cenas já lidas e atualiza ao importar e descartar", async () => {
    const user = userEvent.setup();
    mockPage();
    const pending = view({
      blocks: view().blocks.map((b) => (b.block_id === "b2" ? { ...b, pending_proposals: 1 } : b)),
      coverage: { blocos: 3, com_leitura: 1, pendentes: 0, sem_leitura: 2, leituras_aguardando: 1, blocos_aguardando: 1 },
      proposals: [proposal()],
    });
    const narrative = vi.spyOn(api, "narrative").mockResolvedValueOnce(view()).mockResolvedValueOnce(pending).mockResolvedValue(view());
    vi.spyOn(api, "importNarrative").mockResolvedValue({ proposal: proposal(), created: true });
    vi.spyOn(api, "discardNarrative").mockResolvedValue(proposal({ status: "discarded" }));
    renderApp(<StoryPage projectId={PROJECT} />);
    const counter = await screen.findByTestId("story-coverage");
    expect(counter).toHaveTextContent("1 de 3 blocos lidos · 0 leituras aguardando decisão · 2 sem leitura");

    const file = new File([JSON.stringify({})], "resposta.json", { type: "application/json" });
    await user.upload(screen.getByTestId("story-import"), file);
    await waitFor(() => expect(screen.getByTestId("story-coverage")).toHaveTextContent("1 leitura aguardando decisão (cena 02)"));
    expect(screen.getByTestId("story-coverage")).not.toHaveTextContent("0 aguardando");

    await user.click(screen.getByRole("button", { name: "Descartar" }));
    await user.click(await screen.findByRole("button", { name: "Descartar leitura" }));
    await waitFor(() => expect(screen.getByTestId("story-coverage")).toHaveTextContent("0 leituras aguardando decisão"));
    expect(narrative).toHaveBeenCalledTimes(3);
  });

  it("sem os campos novos (servidor antigo), conta pelas propostas pendentes", async () => {
    mockPage();
    vi.spyOn(api, "narrative").mockResolvedValue(
      view({ coverage: { blocos: 3, com_leitura: 1, pendentes: 0, sem_leitura: 2 }, proposals: [proposal(), proposal({ id: "np3" })] }),
    );
    renderApp(<StoryPage projectId={PROJECT} />);
    expect(await screen.findByTestId("story-coverage")).toHaveTextContent("2 leituras aguardando decisão");
  });
});

describe("frame de outro plano", () => {
  it("o cartão avisa qual afirmação usa o frame marcado, sem tratar a marca como certeza, e a miniatura é marcada", async () => {
    const user = userEvent.setup();
    mockPage();
    vi.spyOn(api, "narrative").mockResolvedValue(
      view({
        proposals: [
          proposal({
            other_shot_evidence: [
              { block_id: "b2", position: 2, field: "Onde", basis: "observado", text: "Sala da casa.", frame_id: "fOutro", time: "37,73 s",
                mark: "antes do corte de imagem em 38,00 s: provavelmente ainda o plano da cena 01" },
            ],
          }),
        ],
      }),
    );
    renderApp(<StoryPage projectId={PROJECT} />);
    const card = await screen.findByTestId("narrative-proposal");
    const warn = within(card).getByTestId("proposal-other-shot");
    expect(warn).toHaveTextContent("Cena 02 · Onde (Visto): “Sala da casa.”");
    expect(warn).toHaveTextContent("frame de 37,73 s");
    expect(warn).toHaveTextContent("provavelmente ainda o plano da cena 01");
    expect(warn).toHaveTextContent("A marca é provável, não certa");
    expect(warn).toHaveTextContent("se a afirmação descreve a transição");
    // Aviso, não bloqueio: aceitar continua possível.
    expect(within(card).getByRole("button", { name: /^Aceitar 1 bloco/ })).toBeEnabled();
    await user.click(within(card).getByText("Ver o que a leitura diz"));
    const marked = within(card).getAllByTestId("frame-other-shot");
    expect(marked).toHaveLength(1);
    expect(marked[0]).toHaveTextContent("outro plano?");
    expect(marked[0]!.querySelector("img")?.getAttribute("src")).toContain("fOutro");
  });

  it("sem frame marcado, nenhum aviso", async () => {
    mockPage();
    vi.spyOn(api, "narrative").mockResolvedValue(view({ proposals: [proposal({ other_shot_evidence: [] })] }));
    renderApp(<StoryPage projectId={PROJECT} />);
    const card = await screen.findByTestId("narrative-proposal");
    expect(within(card).queryByTestId("proposal-other-shot")).toBeNull();
  });
});

const base = { remembered: false, notes: "", sources: {}, stale: [] as string[], entity_state: "approved", preselected: false };

describe("prévia da Biblioteca", () => {
  it("grafias da mesma ficha numa linha só, com aparências, cenas e evidências de cada uma", async () => {
    vi.spyOn(api, "getLibrary").mockResolvedValue({ project_id: PROJECT, entities: [], counts: {}, suggestions_available: false } as never);
    const alba: LibraryPlanItem = {
      ...base, key: "character:alba rosa imperial branca", kind: "character", name: "Alba (rosa imperial branca)", action: "reuse",
      entity_id: "e1", entity_name: "Alba (rosa imperial branca)", link_reason: "linked_scenes",
      suggestions: [{ entity_id: "e1", name: "Alba (rosa imperial branca)", state: "approved", score: 1 }],
      variants: [
        { label: "Bebê", spec: "Bebê na manta.", action: "reuse", blocks: [1, 2], evidence: ["f1"] },
        { label: "Menina", spec: "Menina na caixa.", action: "reuse", blocks: [6], evidence: ["f6", "f6b"] },
      ],
      links: [
        { block_id: "b1", position: 1, action: "exists" }, { block_id: "b2", position: 2, action: "exists" },
        { block_id: "b6", position: 6, action: "exists" },
      ],
      warnings: ["Grafias da leitura agrupadas nesta linha: “Alba (rosa imperial branca)”, “rosa branca (Alba)” — todas são “Alba (rosa imperial branca)” (vínculo confirmado)."],
      aliases: ["Alba (rosa imperial branca)", "rosa branca (Alba)"],
      occurrences: [
        { key: "character:alba rosa imperial branca", name: "Alba (rosa imperial branca)", positions: [6], link_reason: "linked_scenes", sources: {},
          variants: [{ label: "Menina", spec: "Menina na caixa.", action: "reuse", blocks: [6], evidence: ["f6", "f6b"] }] },
        { key: "character:rosa branca alba", name: "rosa branca (Alba)", positions: [1, 2], link_reason: "remembered", sources: {},
          variants: [{ label: "Bebê", spec: "Bebê na manta.", action: "reuse", blocks: [1, 2], evidence: ["f1"] }] },
      ],
    };
    vi.spyOn(api, "libraryPlan").mockResolvedValue({ project_id: PROJECT, reading_version: "v", left_out: [], rules: [], last_application: null, items: [alba] });
    renderApp(<LibraryPlanSection projectId={PROJECT} version="1" />);
    const section = await screen.findByTestId("library-plan");
    expect(within(section).getAllByTestId("plan-item")).toHaveLength(1);
    const aliases = within(section).getByTestId("plan-aliases");
    expect(aliases).toHaveTextContent("Lida como 2 grafias");
    const rows = within(aliases).getAllByRole("listitem");
    expect(rows[0]).toHaveTextContent("“Alba (rosa imperial branca)” · cena 06 · aparência “Menina” · 2 frame(s)");
    expect(rows[1]).toHaveTextContent("“rosa branca (Alba)” · cenas 01, 02 · aparência “Bebê” · 1 frame(s)");
  });

  it("vassoura × “Vassoura e balde”: a diferença aparece e pede escolha; a ficha aprovada não muda", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "getLibrary").mockResolvedValue({ project_id: PROJECT, entities: [], counts: {}, suggestions_available: false } as never);
    const broom: LibraryPlanItem = {
      ...base, key: "prop:vassoura", kind: "prop", name: "vassoura", action: "decide", entity_id: "e7", entity_name: "Vassoura e balde",
      link_reason: null, suggestions: [{ entity_id: "e7", name: "Vassoura e balde", state: "approved", score: 0.5 }],
      identity: "Vassoura na mão da menina negra.", variants: [], links: [{ block_id: "b6", position: 6, action: "add" }],
      warnings: ["Nome parecido com “Vassoura e balde”, mas a ficha traz o que a leitura não cita (veja a diferença): escolha usar a ficha mesmo assim, criar um item novo ou ignorar."],
      differences: [
        "A ficha “Vassoura e balde” traz no nome “balde”, que a leitura da cena 06 não cita. Usar esta ficha poria isso na cena; a ficha não é alterada.",
        "A identidade da ficha também descreve: xícara, chá.",
      ],
    };
    vi.spyOn(api, "libraryPlan").mockResolvedValue({ project_id: PROJECT, reading_version: "v", left_out: [], rules: [], last_application: null, items: [broom] });
    const apply = vi.spyOn(api, "applyLibraryPlan").mockResolvedValue({
      application_id: "a", created: ["vassoura"], reused: [], skipped: [], variants_created: 0, links_added: 1, links_changed: 0, errors: [], message: "ok",
    });
    renderApp(<LibraryPlanSection projectId={PROJECT} version="1" />);
    const section = await screen.findByTestId("library-plan");
    const diff = within(section).getByTestId("plan-differences");
    expect(diff).toHaveTextContent("traz no nome “balde”");
    expect(diff).toHaveTextContent("xícara, chá");
    expect(within(section).queryByTestId("plan-preselected")).toBeNull();
    expect(within(section).getByRole("button", { name: /^Aplicar:/ })).toBeDisabled();
    await user.selectOptions(within(section).getByRole("combobox", { name: "O que fazer com vassoura" }), "create");
    await user.click(within(section).getByRole("button", { name: /^Aplicar:/ }));
    expect(apply).toHaveBeenCalledWith(PROJECT, { reading_version: "v", choices: [{ key: "prop:vassoura", action: "create", entity_id: null }] });
  });
});
