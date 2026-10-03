// Entrega 2.4 na interface: revisão em conjunto da cena, prompts pela leitura e "Escolha…" quando o nome só é parecido.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import { ReviewSetPanel } from "../src/pages/prompts/ReviewSetPanel";
import { LibraryPlanSection } from "../src/pages/story/LibraryPlanSection";
import { ReadingPromptsSection } from "../src/pages/story/ReadingPromptsSection";
import { renderApp } from "./render";

const PROJECT = "11111111-1111-4111-8111-111111111111";

describe("revisão em conjunto da cena", () => {
  it("lista o que falta, mostra o que fica de fora e aprova com as revisões exatas", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "reviewSet").mockResolvedValue({
      project_id: PROJECT,
      block_ids: ["b7"],
      items: [
        { subject_type: "storyboard_block", subject_id: "b7", revision: 1, label: "Cena 07 — Varre", state: "needs_review", blocks: [7] },
        { subject_type: "library_variant", subject_id: "v1", revision: 1, label: "Aparência “Moça” de Luna", state: "draft", blocks: [7] },
        { subject_type: "prompt", subject_id: "p7", revision: 3, label: "Prompt da cena 07 (revisão 3)", state: "draft", blocks: [7] },
      ],
      excluded: [{ label: "Imagem de Luna", reason: "sem imagem gerada" }],
    });
    const approve = vi.spyOn(api, "approveReviewSet").mockResolvedValue({
      review_set_id: "rs1", approved: ["a", "b", "c"], failed: [], message: "Conjunto aprovado por Claude Code — agente (agente): 3 item(ns).",
    });
    const changed = vi.fn().mockResolvedValue(undefined);
    renderApp(<ReviewSetPanel projectId={PROJECT} blockId="b7" version="1" onChanged={changed} />);
    const panel = await screen.findByTestId("review-set");
    expect(panel).toHaveTextContent("Aparência “Moça” de Luna (revisão 1)");
    expect(panel).toHaveTextContent("Fora do conjunto — Imagem de Luna: sem imagem gerada");
    await user.click(within(panel).getByRole("button", { name: "Aprovar conjunto (3)" }));
    expect(approve).toHaveBeenCalledWith(PROJECT, ["b7"], [
      { subject_type: "storyboard_block", subject_id: "b7", revision: 1 },
      { subject_type: "library_variant", subject_id: "v1", revision: 1 },
      { subject_type: "prompt", subject_id: "p7", revision: 3 },
    ]);
    expect(changed).toHaveBeenCalled();
  });
});

describe("prompts pela leitura (página História)", () => {
  it("propõe e leva cada cena à página Prompts; cena sem leitura não recebe nada", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "proposePromptsFromReading").mockResolvedValue({
      message: "1 proposta(s) de prompt pela leitura; 1 bloco(s) sem proposta.",
      items: [
        { block_id: "b7", position: 7, prompt_id: "p7", prompt_created: true, proposal_id: "pp7", fields: ["action", "dialogue"], warnings: [] },
        { block_id: "b9", position: 9, prompt_created: false, fields: [], skipped: "sem leitura aceita: nada é proposto", warnings: [] },
      ],
    });
    renderApp(<ReadingPromptsSection projectId={PROJECT} onDone={vi.fn().mockResolvedValue(undefined)} />);
    await user.click(await screen.findByRole("button", { name: "Propor prompts pelas leituras aceitas" }));
    const list = await screen.findByTestId("reading-prompts-result");
    expect(list).toHaveTextContent("Cena 07: proposta (prompt novo) com Ação, Falas");
    expect(within(list).getByRole("link", { name: /ver e decidir/ })).toHaveAttribute("href", `#/projeto/${PROJECT}/prompts/b7`);
    expect(list).toHaveTextContent("1 cena(s) sem leitura aceita: nada proposto.");
  });
});

describe("leitura → Biblioteca: nome parecido é só sugestão", () => {
  it("exige escolher antes de aplicar", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "getLibrary").mockResolvedValue({ project_id: PROJECT, entities: [], counts: {}, suggestions_available: false } as never);
    vi.spyOn(api, "libraryPlan").mockResolvedValue({
      project_id: PROJECT, reading_version: "v1", left_out: [], rules: [], last_application: null,
      items: [{
        key: "character:rosa negra luna", kind: "character", name: "rosa negra (Luna)", action: "decide", entity_id: "e2",
        entity_name: "Luna (rosa negra)", entity_state: "approved", remembered: false,
        suggestions: [{ entity_id: "e2", name: "Luna (rosa negra)", state: "approved", score: 1 }],
        notes: "", variants: [], links: [], sources: {}, stale: [], warnings: ["Nome parecido com “Luna (rosa negra)”: escolha se é o mesmo item ou um novo."],
      }],
    });
    const apply = vi.spyOn(api, "applyLibraryPlan").mockResolvedValue({
      application_id: "a", created: [], reused: ["x"], skipped: [], variants_created: 0, links_added: 0, links_changed: 0, errors: [], message: "ok",
    });
    renderApp(<LibraryPlanSection projectId={PROJECT} version="1" />);
    const section = await screen.findByTestId("library-plan");
    expect(within(section).getByTestId("library-plan-decide")).toHaveTextContent("1 item(ns) com nome parecido aguardam escolha");
    const button = within(section).getByRole("button", { name: /^Aplicar:/ });
    expect(button).toBeDisabled();
    await user.selectOptions(within(section).getByRole("combobox"), "reuse:e2");
    expect(button).toBeEnabled();
    await user.click(button);
    expect(apply).toHaveBeenCalledWith(PROJECT, { reading_version: "v1", choices: [{ key: "character:rosa negra luna", action: "reuse", entity_id: "e2" }] });
  });
});

describe("títulos pela leitura", () => {
  it("mostra atual × proposto, deixa marcar e ajustar, e aplica só o marcado", async () => {
    const user = userEvent.setup();
    const { TitlesSection } = await import("../src/pages/story/TitlesSection");
    vi.spyOn(api, "narrativeTitles").mockResolvedValue([
      { block_id: "b7", position: 7, block_revision: 2, current: "“Anda logo.”", proposed: "A rosa negra varre; a branca pede chá" },
      { block_id: "b8", position: 8, block_revision: 1, current: "“Ninguém…”", proposed: "Preparando a branca para o rei" },
    ]);
    const apply = vi.spyOn(api, "applyNarrativeTitles").mockResolvedValue({ changed: ["x"], failed: [], message: "1 título(s) trocado(s)." });
    renderApp(<TitlesSection projectId={PROJECT} version="1" onDone={vi.fn().mockResolvedValue(undefined)} />);
    const rows = await screen.findAllByTestId("title-row");
    expect(rows[0]).toHaveTextContent("Atual: “Anda logo.”");
    expect(rows[0]).toHaveTextContent("Proposto: A rosa negra varre; a branca pede chá");
    expect(screen.getByRole("button", { name: "Trocar 0 título(s)" })).toBeDisabled();
    await user.click(within(rows[0]!).getByRole("checkbox"));
    const field = screen.getByRole("textbox", { name: "Novo título da cena 07" });
    await user.clear(field);
    await user.type(field, "Luna varre; Alba pede chá");
    await user.click(screen.getByRole("button", { name: "Trocar 1 título(s)" }));
    expect(apply).toHaveBeenCalledWith(PROJECT, [{ block_id: "b7", expected_revision: 2, title: "Luna varre; Alba pede chá" }]);
  });
});

describe("tipo de ator das decisões", () => {
  it("decisão sem registro aparece como não registrado, nunca como humana por suposição", async () => {
    const { decisionSentence } = await import("../src/components/ReviewStatus");
    const review = (kind: "human" | "agent" | "not_recorded") =>
      ({
        state: "approved",
        approved_revision: 2,
        last_decision: { id: "d", decision: "approved", subject_revision: 2, actor_kind: kind, actor_name: "Coletex", created_at: "2026-10-02T12:00:00Z" },
      }) as never;
    expect(decisionSentence(review("not_recorded"), 2)).toContain("por Coletex (tipo de ator não registrado) em");
    expect(decisionSentence(review("agent"), 2)).toContain("por Coletex (agente) em");
    expect(decisionSentence(review("human"), 2)).toContain("por Coletex (pessoa) em");
    const { approvedBy } = await import("../src/components/ReviewStatus");
    expect(approvedBy(review("agent"))).toMatch(/^Aprovado na revisão 2 por Coletex \(agente\) em/);
    const stale = { ...(review("not_recorded") as object), state: "stale" } as never;
    expect(approvedBy(stale)).toMatch(/^Aprovação desatualizada; aprovado na revisão 2 por Coletex \(tipo de ator não registrado\)/);
    expect(decisionSentence(stale, 3)).toContain("foi aprovada por Coletex (tipo de ator não registrado), mas o conteúdo agora está na revisão 3");
  });
});

describe("pacote de análise sem MCP (2.3)", () => {
  it("escolhe as cenas, monta o pacote e lista com download e o que mudou", async () => {
    const user = userEvent.setup();
    const { AnalysisPackageSection } = await import("../src/pages/story/AnalysisPackageSection");
    const pkg = {
      id: "pk1", code: "L-abc123", project_id: PROJECT, created_at: "2026-10-02T12:00:00Z", created_by: "Coletex", actor_kind: "human" as const,
      block_ids: ["b1", "b2"], positions: [1, 2], frames: 5, segments: 3, file_name: "analise-novela-L-abc123.zip", responses: [],
      changed_since: ["a cena 01 mudou (revisão 2 → 3)"],
    };
    const list = vi.spyOn(api, "analysisPackages").mockResolvedValueOnce([]).mockResolvedValue([pkg]);
    const create = vi.spyOn(api, "createAnalysisPackage").mockResolvedValue(pkg);
    const view = {
      project_id: PROJECT, coverage: { blocos: 3, com_leitura: 2, pendentes: 0, sem_leitura: 1 }, proposals: [],
      blocks: [
        { block_id: "b1", position: 1, current_title: "a", start_us: 0, end_us: 1, reading: { block_id: "b1", title: "A" }, versions: 1, pending_proposals: 0 },
        { block_id: "b2", position: 2, current_title: "b", start_us: 1, end_us: 2, reading: { block_id: "b2", title: "B" }, versions: 1, pending_proposals: 0 },
        { block_id: "b3", position: 3, current_title: "c", start_us: 2, end_us: 3, reading: null, versions: 0, pending_proposals: 0 },
      ],
    } as never;
    renderApp(<AnalysisPackageSection projectId={PROJECT} view={view} version="1" />);
    const section = await screen.findByTestId("analysis-package");
    expect(within(section).getByRole("button", { name: "Montar pacote (0 cena(s))" })).toBeDisabled();
    await user.click(within(section).getByRole("button", { name: "com leitura (2)" }));
    await user.click(within(section).getByRole("button", { name: "Montar pacote (2 cena(s))" }));
    expect(create).toHaveBeenCalledWith(PROJECT, ["b1", "b2"]);
    const item = await screen.findByTestId("analysis-package-item");
    expect(item).toHaveTextContent("L-abc123");
    expect(within(item).getByRole("link", { name: /Baixar analise-novela-L-abc123.zip/ })).toHaveAttribute("href", "/api/analysis-packages/pk1/package.zip");
    expect(item).toHaveTextContent("Mudou desde a exportação: a cena 01 mudou (revisão 2 → 3)");
    expect(list).toHaveBeenCalled();
  });
});
