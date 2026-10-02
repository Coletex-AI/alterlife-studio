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
