// Página História (leitura narrativa): cobertura, base de cada afirmação, aceite em grupo e autoria × decisão.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { NarrativeProposal, NarrativeView } from "../src/api/types";
import { parseHash, paths } from "../src/navigation";
import { StoryPage } from "../src/pages/story/StoryPage";
import { workspace } from "./fixtures";
import { renderApp } from "./render";

const PROJECT = "11111111-1111-4111-8111-111111111111";

const reading = {
  block_id: "b1",
  title: "O cartaz e a semelhança",
  setting: { text: "Rua de terra.", basis: "observado" as const, confidence: "alta" as const, evidence: { frame_ids: ["f1"], segment_ids: [] } },
  characters: [
    {
      name: "personagem verde",
      emotion: { text: "Encanto.", basis: "inferido" as const, confidence: "media" as const, evidence: { frame_ids: [], segment_ids: [] } },
      behavior: [],
    },
  ],
  objects: [],
  dialogue: [{ segment_id: "s1", speaker: "personagem verde", basis: "inferido" as const, confidence: "baixa" as const }],
  uncertainties: ["Quem fala não é confirmado pela imagem."],
};

function proposal(over: Partial<NarrativeProposal> = {}): NarrativeProposal {
  return {
    id: "np1", project_id: PROJECT, agent: "Claude Code (MCP)", via: "mcp", status: "pending", created_at: "2026-10-02T20:00:00Z",
    has_context: true, block_ids: ["b1", "b2"], accepted_block_ids: [], context_accepted: false, warnings: ["Cobertura parcial: 2 de 3 blocos lidos."],
    stale_blocks: [],
    document: {
      format: "alterlife.narrative-reading/1", project_id: PROJECT, agent: "Claude Code (MCP)",
      context: { synopsis: "Ela acha que se parece com o cartaz.", characters: [], main_events: [], uncertainties: [] },
      blocks: [reading, { ...reading, block_id: "b2", title: "A ideia", setting: null, characters: [], dialogue: [], uncertainties: [] }],
    },
    ...over,
  };
}

function view(over: Partial<NarrativeView> = {}): NarrativeView {
  return {
    project_id: PROJECT,
    context: null,
    blocks: [
      { block_id: "b1", position: 1, current_title: "Bloco 1", start_us: 0, end_us: 4_000_000, reading: null, pending_proposals: 1, versions: 0 },
      { block_id: "b2", position: 2, current_title: "Bloco 2", start_us: 4_000_000, end_us: 7_000_000, reading: null, pending_proposals: 1, versions: 0 },
      { block_id: "b3", position: 3, current_title: "Bloco 3", start_us: 7_000_000, end_us: 10_000_000, reading: null, pending_proposals: 0, versions: 0 },
    ],
    coverage: { blocos: 3, com_leitura: 0, pendentes: 2, sem_leitura: 1 },
    proposals: [proposal()],
    ...over,
  };
}

describe("página História", () => {
  it("endereço próprio entre Estúdio e Biblioteca", () => {
    expect(parseHash(paths.story(PROJECT))).toEqual({ page: "project", projectId: PROJECT, area: "historia" });
  });

  it("mostra cobertura, quem decide, e aceita em grupo só os blocos escolhidos", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "getProject").mockResolvedValue(workspace());
    vi.spyOn(api, "narrative").mockResolvedValue(view());
    vi.spyOn(api, "reviewer").mockResolvedValue({ name: "Claude Code — agente (ensaio técnico)", kind: "agent" });
    const accept = vi.spyOn(api, "acceptNarrative").mockResolvedValue(proposal({ status: "partial", accepted_block_ids: ["b1"] }));
    renderApp(<StoryPage projectId={PROJECT} />);
    expect(await screen.findByTestId("story-coverage")).toHaveTextContent("0 de 3 blocos lidos · 2 aguardando · 1 sem leitura");
    expect(await screen.findByTestId("story-reviewer")).toHaveTextContent("Claude Code — agente (ensaio técnico) (agente, por delegação)");
    const card = screen.getByTestId("narrative-proposal");
    expect(card).toHaveTextContent("Leitura de Claude Code (MCP)");
    expect(card).toHaveTextContent("Aviso: Cobertura parcial");
    await user.click(within(card).getByText("Ver o que a leitura diz"));
    expect(within(card).getAllByText("Visto").length).toBeGreaterThan(0);
    expect(within(card).getAllByText("Inferido").length).toBeGreaterThan(0);
    expect(within(card).getAllByText("“Primeira fala.”", { exact: false }).length).toBeGreaterThan(0);
    await user.click(within(card).getByRole("checkbox", { name: /Cena 02/ }));
    await user.click(within(card).getByRole("button", { name: "Aceitar contexto e 1 bloco(s)" }));
    expect(accept).toHaveBeenCalledWith("np1", { block_ids: ["b1"], include_context: true });
  });

  it("resposta ao pacote mostra o pacote, a cobertura e o aviso de versão antiga", async () => {
    vi.spyOn(api, "getProject").mockResolvedValue(workspace());
    vi.spyOn(api, "reviewer").mockResolvedValue({ name: "Coletex", kind: "human" });
    vi.spyOn(api, "analysisPackages").mockResolvedValue([]);
    vi.spyOn(api, "narrative").mockResolvedValue(
      view({
        proposals: [
          proposal({
            via: "arquivo", agent: "Claude (pacote sem MCP)", package_id: "pk1", package_code: "L-abc123",
            warnings: ["Cobertura do pacote L-abc123: 1 de 2 cena(s) lida(s)."],
            version_warnings: ["a cena 01 mudou (revisão 2 → 3)"],
            package_coverage: { in_package: 2, read: [1], skipped: [{ position: 2, reason: "Frames escuros." }], no_answer: [], blocks_in_project: 3 },
          }),
        ],
      }),
    );
    renderApp(<StoryPage projectId={PROJECT} />);
    const card = await screen.findByTestId("narrative-proposal");
    expect(card).toHaveTextContent("por arquivo, resposta ao pacote L-abc123");
    expect(within(card).getByTestId("proposal-version")).toHaveTextContent("Baseada em versão antiga: depois do pacote L-abc123, a cena 01 mudou (revisão 2 → 3)");
    expect(within(card).getByTestId("proposal-coverage")).toHaveTextContent("1 de 2 cena(s) lida(s) (01); cena 02 pulada: Frames escuros.");
    expect(card).not.toHaveTextContent("Aviso: Cobertura do pacote");
  });

  it("bloco com leitura aceita mostra autoria do agente separada de quem aceitou", async () => {
    vi.spyOn(api, "getProject").mockResolvedValue(workspace());
    vi.spyOn(api, "reviewer").mockResolvedValue({ name: "Coletex", kind: "human" });
    vi.spyOn(api, "narrative").mockResolvedValue(
      view({
        proposals: [],
        coverage: { blocos: 3, com_leitura: 1, pendentes: 0, sem_leitura: 2 },
        blocks: [
          { block_id: "b1", position: 1, current_title: "Bloco 1", start_us: 0, end_us: 4_000_000, reading, proposal_id: "np1",
            agent: "Claude Code (MCP)", accepted_by: "Coletex", accepted_actor_kind: "human", pending_proposals: 0, versions: 2 },
          { block_id: "b2", position: 2, current_title: "Bloco 2", start_us: 4_000_000, end_us: 7_000_000, reading: null, pending_proposals: 0, versions: 0 },
          { block_id: "b3", position: 3, current_title: "Bloco 3", start_us: 7_000_000, end_us: 10_000_000, reading: null, pending_proposals: 0, versions: 0 },
        ],
      }),
    );
    renderApp(<StoryPage projectId={PROJECT} />);
    const [first, second] = await screen.findAllByTestId("story-block");
    expect(first).toHaveTextContent("O cartaz e a semelhança");
    expect(first).toHaveTextContent("Leitura de Claude Code (MCP) · aceita por Coletex (usuário)");
    expect(first).toHaveTextContent("revisão 2 da leitura desta cena");
    expect(first).toHaveTextContent("Dúvidas: Quem fala não é confirmado pela imagem.");
    expect(second).toHaveTextContent("Sem leitura.");
  });
});

describe("História → Biblioteca (prévia e aplicação em lote)", () => {
  it("mostra a prévia, permite trocar a escolha e aplica com as escolhas e a versão da leitura", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "getProject").mockResolvedValue(workspace());
    vi.spyOn(api, "reviewer").mockResolvedValue({ name: "Coletex", kind: "human" });
    vi.spyOn(api, "narrative").mockResolvedValue(
      view({
        proposals: [],
        coverage: { blocos: 3, com_leitura: 1, pendentes: 0, sem_leitura: 2 },
        blocks: [
          { block_id: "b1", position: 1, current_title: "Bloco 1", start_us: 0, end_us: 4_000_000, reading, proposal_id: "np1",
            agent: "Claude Code (MCP)", accepted_by: "Coletex", accepted_actor_kind: "human", pending_proposals: 0, versions: 1 },
        ],
      }),
    );
    vi.spyOn(api, "getLibrary").mockResolvedValue({
      project_id: PROJECT, counts: { draft: 0, needs_review: 0, approved: 2, rejected: 0, stale: 0 }, suggestions_available: false,
      entities: [
        { id: "e1", project_id: PROJECT, kind: "character", name: "Alba (rosa branca)", identity_spec: "x", style_spec: "", notes: "", origin: "user",
          revision: 2, review: { state: "approved" } as never, variants: [], references: [], blocks: [], created_at: "", updated_at: "" },
        { id: "e2", project_id: PROJECT, kind: "character", name: "Pai", identity_spec: "y", style_spec: "", notes: "", origin: "user",
          revision: 1, review: { state: "approved" } as never, variants: [], references: [], blocks: [], created_at: "", updated_at: "" },
      ],
    } as never);
    vi.spyOn(api, "libraryPlan").mockResolvedValue({
      project_id: PROJECT, reading_version: "v1", left_out: ["Cena 01: objeto sem nome (“algo”) — não vira item."],
      rules: ["Emoção, intenção e comportamento ficam na leitura da cena: não entram na ficha."], last_application: null,
      items: [
        { key: "character:rosa branca alba", kind: "character", name: "rosa branca (Alba)", action: "reuse", entity_id: "e1",
          entity_name: "Alba (rosa branca)", entity_state: "approved", remembered: false,
          suggestions: [{ entity_id: "e1", name: "Alba (rosa branca)", state: "approved", score: 0.75 }],
          identity: "Cabeça de rosa branca.", identity_note: "Ficha aprovada mantida; a identidade lida aparece aqui só para comparar.",
          notes: "…", variants: [{ label: "Bebê", spec: "Manta creme.", action: "create", blocks: [1], evidence: [] }],
          links: [{ block_id: "b1", position: 1, variant_label: "Bebê", action: "add" }], sources: { b1: "np1" }, stale: [], warnings: [] },
        { key: "setting:varanda", kind: "setting", name: "varanda", action: "create", remembered: false, suggestions: [],
          identity: "Varanda de madeira na chuva.", notes: "…", variants: [], links: [{ block_id: "b1", position: 1, action: "add" }],
          sources: { b1: "np1" }, stale: [], warnings: [] },
      ],
    });
    const apply = vi.spyOn(api, "applyLibraryPlan").mockResolvedValue({
      application_id: "a1", created: [], reused: ["rosa branca (Alba) → Alba (rosa branca)"], skipped: ["varanda"],
      variants_created: 1, links_added: 1, links_changed: 0, errors: [], message: "0 item(ns) criado(s) em rascunho, 1 reaproveitado(s).",
    });
    renderApp(<StoryPage projectId={PROJECT} />);
    const section = await screen.findByTestId("library-plan");
    const [alba, varanda] = await within(section).findAllByTestId("plan-item");
    expect(alba).toHaveTextContent("Ficha aprovada mantida");
    expect(alba).toHaveTextContent("Aparência “Bebê” — nova · cenas 01");
    expect(varanda).toHaveTextContent("Identidade: Varanda de madeira na chuva.");
    expect(section).toHaveTextContent("Emoção, intenção e comportamento ficam na leitura da cena");
    await user.selectOptions(within(varanda!).getByRole("combobox"), "skip");
    await user.click(within(section).getByRole("button", { name: /Aplicar: criar 0, reaproveitar 1, ignorar 1/ }));
    expect(apply).toHaveBeenCalledWith(PROJECT, {
      reading_version: "v1",
      choices: [
        { key: "character:rosa branca alba", action: "reuse", entity_id: "e1" },
        { key: "setting:varanda", action: "skip", entity_id: null },
      ],
    });
    expect(await within(section).findByTestId("library-plan-result")).toHaveTextContent("1 reaproveitado(s)");
  });
});
