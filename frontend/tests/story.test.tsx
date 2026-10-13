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
  it("obra autoral sem leitura: explica que a história é o Roteiro e leva até ele, sem instruções de vídeo (E2E 12/10)", async () => {
    const ws = workspace();
    vi.spyOn(api, "getProject").mockResolvedValue({ ...ws, project: { ...ws.project, origin_kind: "autoral", has_media: false } });
    vi.spyOn(api, "narrative").mockResolvedValue(view({ proposals: [], coverage: { ...view().coverage, com_leitura: 0 } }));
    vi.spyOn(api, "reviewer").mockResolvedValue({ name: "Coletex", kind: "human" });
    renderApp(<StoryPage projectId={PROJECT} />);
    const box = await screen.findByTestId("story-authored");
    expect(within(box).getByRole("link", { name: "Abrir o Roteiro" })).toHaveAttribute("href", paths.script(PROJECT));
    expect(screen.queryByText(/Importar leitura \(\.json\)/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Pacote de análise para o Claude/)).not.toBeInTheDocument();
  });

  it("endereço próprio entre Estúdio e Biblioteca", () => {
    expect(parseHash(paths.story(PROJECT))).toEqual({ page: "project", projectId: PROJECT, area: "historia" });
  });

  it("mostra cobertura, quem decide, e aceita em grupo só os blocos escolhidos", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "getProject").mockResolvedValue(workspace());
    vi.spyOn(api, "narrative").mockResolvedValue(view());
    vi.spyOn(api, "reviewer").mockResolvedValue({ name: "Claude Code — agente (ensaio técnico)", kind: "agent" });
    const accept = vi.spyOn(api, "acceptNarrative").mockResolvedValue(proposal({ status: "partial", accepted_block_ids: ["b1"] }));
    vi.spyOn(api, "narrative").mockResolvedValue(
      view({
        proposals: [
          proposal({
            context_plan: {
              base_version: "ctx-1",
              partial: true,
              blocks_read: 2,
              blocks_in_project: 3,
              kept: ["Premissa"],
              notes: ["Leitura parcial: esta leitura cobre 2 de 3 cenas. O contexto aceito vale para a história inteira: substituições e remoções começam desmarcadas."],
              changes: [
                { key: "synopsis", field: "synopsis", label: "Sinopse", kind: "replace", current: "A história inteira.", proposed: "Ela acha que se parece com o cartaz.", default: false },
                { key: "character:mae", field: "characters", label: "Personagem “Mãe”", kind: "add", proposed: "Segura a caixa.", default: true },
              ],
            },
          }),
        ],
      }),
    );
    renderApp(<StoryPage projectId={PROJECT} />);
    expect(await screen.findByTestId("story-coverage")).toHaveTextContent("0 de 3 blocos lidos · 1 leitura aguardando decisão (cenas 01, 02) · 1 sem leitura");
    expect(await screen.findByTestId("story-reviewer")).toHaveTextContent("Claude Code — agente (ensaio técnico) (agente, por delegação)");
    const card = screen.getByTestId("narrative-proposal");
    expect(card).toHaveTextContent("Leitura de Claude Code (MCP)");
    expect(card).toHaveTextContent("Aviso: Cobertura parcial");
    await user.click(within(card).getByText("Ver o que a leitura diz"));
    expect(within(card).getAllByText("Visto").length).toBeGreaterThan(0);
    expect(within(card).getAllByText("Inferido").length).toBeGreaterThan(0);
    expect(within(card).getAllByText("“Primeira fala.”", { exact: false }).length).toBeGreaterThan(0);
    await user.click(within(card).getByRole("checkbox", { name: /Cena 02/ }));
    // Contexto por mudança: a substituição aparece com o aceito e o proposto, desmarcada; o acréscimo, marcado.
    const changes = within(card).getByTestId("context-changes");
    expect(changes).toHaveTextContent("Leitura parcial: esta leitura cobre 2 de 3 cenas.");
    const [replace, add] = within(changes).getAllByTestId("context-change");
    expect(replace).toHaveTextContent("Sinopse substitui o aceito");
    expect(replace).toHaveTextContent("Aceito hojeA história inteira.");
    expect(within(replace!).getByRole("checkbox")).not.toBeChecked();
    expect(within(add!).getByRole("checkbox")).toBeChecked();
    await user.click(within(card).getByRole("button", { name: "Aceitar 1 bloco(s) e 1 mudança(s) no contexto" }));
    expect(accept).toHaveBeenCalledWith("np1", {
      block_ids: ["b1"],
      include_context: true,
      context_changes: ["character:mae"],
      context_base: "ctx-1",
      confirm_old_version: false,
    });
  });

  it("marcar a substituição avisa que o texto aceito sai; desmarcar 'decidir o contexto' deixa o contexto para depois", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "getProject").mockResolvedValue(workspace());
    vi.spyOn(api, "reviewer").mockResolvedValue({ name: "Coletex", kind: "human" });
    const accept = vi.spyOn(api, "acceptNarrative").mockResolvedValue(proposal({ status: "partial" }));
    vi.spyOn(api, "narrative").mockResolvedValue(
      view({
        proposals: [
          proposal({
            context_plan: {
              base_version: null, partial: false, blocks_read: 3, blocks_in_project: 3, kept: [], notes: [],
              changes: [{ key: "remove:premise", field: "premise", label: "Premissa", kind: "remove", current: "Premissa aceita.", default: false }],
            },
          }),
        ],
      }),
    );
    renderApp(<StoryPage projectId={PROJECT} />);
    const card = await screen.findByTestId("narrative-proposal");
    const change = within(card).getByTestId("context-change");
    expect(change).toHaveTextContent("apagar (pedido explícito da leitura)");
    await user.click(within(change).getByRole("checkbox"));
    expect(within(card).getByTestId("context-replacing")).toHaveTextContent("1 substituição(ões) ou remoção(ões)");
    await user.click(within(card).getByTestId("context-decide"));
    await user.click(within(card).getByRole("button", { name: "Aceitar 2 bloco(s)" }));
    expect(accept).toHaveBeenCalledWith("np1", {
      block_ids: ["b1", "b2"], include_context: false, context_changes: null, context_base: null, confirm_old_version: false,
    });
  });

  it("cena que mudou depois do pacote: marcada na lista e aceitar pede confirmação", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "getProject").mockResolvedValue(workspace());
    vi.spyOn(api, "reviewer").mockResolvedValue({ name: "Coletex", kind: "human" });
    vi.spyOn(api, "analysisPackages").mockResolvedValue([]);
    const accept = vi.spyOn(api, "acceptNarrative").mockResolvedValue(proposal({ status: "partial" }));
    vi.spyOn(api, "narrative").mockResolvedValue(
      view({
        proposals: [
          proposal({
            has_context: false, package_id: "pk1", package_code: "L-abc123", version_warnings: [],
            version_changes_now: ["a cena 01 mudou (revisão 2 → 3: título)"], old_version_blocks: ["b1"],
          }),
        ],
      }),
    );
    renderApp(<StoryPage projectId={PROJECT} />);
    const card = await screen.findByTestId("narrative-proposal");
    expect(within(card).getByTestId("proposal-version")).toHaveTextContent(
      "Baseada em versão antiga: depois do pacote L-abc123, a cena 01 mudou (revisão 2 → 3: título). Aceitar a cena 01 pede confirmação.",
    );
    expect(within(card).getByTestId("block-old-version")).toHaveTextContent("mudou depois do pacote");
    expect(within(card).getByRole("link", { name: "ver a cena atual" })).toHaveAttribute("href", paths.project(PROJECT, "b1"));
    await user.click(within(card).getByRole("button", { name: "Aceitar 2 bloco(s)" }));
    const dialog = await screen.findByRole("dialog");
    expect(dialog).toHaveTextContent("Aceitar leitura baseada em versão antiga?");
    expect(dialog).toHaveTextContent("a cena 01 mudou (revisão 2 → 3: título)");
    await user.click(within(dialog).getByRole("button", { name: "Cancelar" }));
    expect(accept).not.toHaveBeenCalled();
    await user.click(within(card).getByRole("button", { name: "Aceitar 2 bloco(s)" }));
    await user.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Aceitar mesmo assim" }));
    expect(accept).toHaveBeenCalledWith("np1", expect.objectContaining({ block_ids: ["b1", "b2"], confirm_old_version: true }));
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
