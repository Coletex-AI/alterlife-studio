// Bloqueios da revisão integrada (rodada 2): vínculo confirmado sem escolha repetida (D1), duração planejada × cena
// (D2), dúvidas e notas técnicas fora do texto de geração (D3), propostas superadas (D4) e fala que atravessa o
// limite (D5).
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api, ApiError } from "../src/api/client";
import type { FlowExport, PromptView, ProposalView } from "../src/api/types";
import { edgeSpeechNotes, speechOwnerText } from "../src/lib/boundaries";
import { FlowExportSection } from "../src/pages/production/FlowSection";
import { DoubtsPanel, DurationPanel, SupersededHistory } from "../src/pages/prompts/ReadingChecks";
import { LibraryPlanSection } from "../src/pages/story/LibraryPlanSection";
import { renderApp } from "./render";

const PROJECT = "11111111-1111-4111-8111-111111111111";

function prompt(extra: Partial<PromptView>): PromptView {
  return { id: "p7", revision: 8, block_id: "b7", ...extra } as PromptView;
}

describe("D1 — Biblioteca: vínculo confirmado não pede escolha de novo", () => {
  it("vínculo confirmado e único candidato pré-selecionado deixam aplicar sem escolher; o pré-selecionado é marcado", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "getLibrary").mockResolvedValue({ project_id: PROJECT, entities: [], counts: {}, suggestions_available: false } as never);
    const base = { kind: "character" as const, entity_state: "approved", remembered: false, notes: "", variants: [], links: [], sources: {}, stale: [] };
    vi.spyOn(api, "libraryPlan").mockResolvedValue({
      project_id: PROJECT, reading_version: "v1", left_out: [], rules: [], last_application: null,
      items: [
        { ...base, key: "character:luna rosa negra", name: "Luna (rosa negra)", action: "reuse", entity_id: "e2", entity_name: "Luna (rosa negra)",
          link_reason: "linked_scenes", preselected: false, suggestions: [{ entity_id: "e2", name: "Luna (rosa negra)", state: "approved", score: 1 }],
          warnings: ["Usa “Luna (rosa negra)”, já vinculado às cenas 07 (vínculo confirmado antes): nenhuma escolha nova."] },
        { ...base, key: "prop:balde", kind: "prop", name: "balde", action: "reuse", entity_id: "e9", entity_name: "Balde de lata",
          link_reason: "single_candidate", preselected: true, suggestions: [{ entity_id: "e9", name: "Balde de lata", state: "draft", score: 0.5 }],
          warnings: ["Pré-selecionado: “Balde de lata” é o único item parecido do mesmo tipo. Nome parecido não prova identidade: confira antes de aplicar (ou troque a escolha)."] },
      ],
    });
    const apply = vi.spyOn(api, "applyLibraryPlan").mockResolvedValue({
      application_id: "a", created: [], reused: ["x"], skipped: [], variants_created: 0, links_added: 0, links_changed: 0, errors: [], message: "ok",
    });
    renderApp(<LibraryPlanSection projectId={PROJECT} version="1" />);
    const section = await screen.findByTestId("library-plan");
    expect(within(section).queryByTestId("library-plan-decide")).toBeNull();
    expect(within(section).getByTestId("plan-linked")).toHaveTextContent("vínculo já confirmado nesta cena");
    expect(within(section).getByTestId("plan-preselected")).toHaveTextContent("pré-selecionado — confira");
    const button = within(section).getByRole("button", { name: /^Aplicar:/ });
    expect(button).toBeEnabled();
    await user.click(button);
    expect(apply).toHaveBeenCalledWith(PROJECT, {
      reading_version: "v1",
      choices: [
        { key: "character:luna rosa negra", action: "reuse", entity_id: "e2" },
        { key: "prop:balde", action: "reuse", entity_id: "e9" },
      ],
    });
  });
});

describe("D2 — duração planejada × cena", () => {
  it("em Prompts: usar a da cena ou manter com estratégia explícita", async () => {
    const user = userEvent.setup();
    const decide = vi.spyOn(api, "decideDuration").mockResolvedValue(prompt({}));
    const update = vi.spyOn(api, "updatePrompt").mockResolvedValue(prompt({ revision: 9 }));
    const p = prompt({ duration_divergence: { planned_us: 10_220_000, scene_us: 9_825_000, decision: null, message: "Duração planejada no prompt: 10,22 s; a cena no Estúdio tem 9,82 s. Decida…" } });
    const onChanged = vi.fn(() => Promise.resolve());
    renderApp(<DurationPanel prompt={p} blockId="b7" busy={false} run={(fn) => void fn()} onChanged={onChanged} />);
    const panel = screen.getByTestId("duration-divergence");
    expect(panel).toHaveTextContent("Nenhuma fala é cortada");
    await user.click(within(panel).getByRole("button", { name: /adaptar o ritmo/ }));
    expect(decide).toHaveBeenCalledWith("p7", { strategy: "adaptar", expected_planned_us: 10_220_000, expected_scene_us: 9_825_000 });
    await user.click(within(panel).getByRole("button", { name: /Usar a duração da cena/ }));
    expect(update).toHaveBeenCalledWith("p7", 8, { planned_duration_us: 9_825_000 });
  });

  it("na exportação: recusada sem decisão, pede a estratégia por cena e monta com ela", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "flowCapabilities").mockResolvedValue([]);
    const create = vi
      .spyOn(api, "createFlowExport")
      .mockRejectedValueOnce(
        new ApiError(422, "duration_decision_required", "Duração planejada diferente da cena sem decisão", {
          blocks: [{ block_id: "b7", block_position: 7, block_title: "A rosa negra varre", prompt_id: "p7", planned_us: 10_220_000, scene_us: 9_825_000 }],
        }),
      )
      .mockResolvedValueOnce({ code: "abc123", items: [] } as unknown as FlowExport);
    const exports = { data: [], error: null, loading: false, reload: () => Promise.resolve() };
    renderApp(<FlowExportSection projectId={PROJECT} exports={exports} onCreated={() => undefined} />);
    await user.click(screen.getByRole("button", { name: "Montar pacote (não gasta créditos)" }));
    const panel = await screen.findByTestId("duration-decision-required");
    expect(panel).toHaveTextContent("Cena 07 — A rosa negra varre: planejada 10,220 s × cena 9,825 s");
    const confirm = within(panel).getByRole("button", { name: "Confirmar as estratégias e montar" });
    expect(confirm).toBeDisabled();
    await user.selectOptions(within(panel).getByLabelText("Estratégia de duração da cena 07"), "dividir");
    await user.click(confirm);
    await waitFor(() => expect(create).toHaveBeenLastCalledWith(PROJECT, expect.objectContaining({ duration_strategies: { b7: "dividir" } })));
  });
});

describe("D3 — dúvidas da leitura e notas técnicas", () => {
  it("dúvidas pedem decisão; notas técnicas ficam só para revisão", async () => {
    const user = userEvent.setup();
    const decide = vi.spyOn(api, "decideDoubt").mockResolvedValue(prompt({}));
    const p = prompt({
      reading_doubts: [
        { key: "locutor:s21@fbed1c9f", kind: "locutor", label: "Locutor", text: "Quem diz “Ela nasceu para servir.”? A leitura não identificou o locutor." },
        { key: "acao:action@fbed1c9f", kind: "acao", label: "Ação", text: "x", decision: { decision: "assumida", actor: "Coletex", actor_kind: "human", at: "2026-10-03T01:00:00Z" } },
      ],
      reading_notes: ["O frame de 37,73 s ainda é o plano da cena 06."],
    });
    renderApp(<DoubtsPanel prompt={p} blockId="b7" busy={false} run={(fn) => void fn()} onChanged={() => Promise.resolve()} />);
    const panel = screen.getByTestId("reading-doubts");
    expect(panel).toHaveTextContent("Dúvidas da leitura (1 sem decisão)");
    expect(panel).toHaveTextContent("assumida por Coletex (usuário)");
    expect(within(panel).getByTestId("reading-notes")).toHaveTextContent("só para revisão, não vão ao Flow");
    const [open] = within(panel).getAllByTestId("reading-doubt");
    await user.click(within(open!).getByRole("button", { name: "Assumir como está" }));
    expect(decide).toHaveBeenCalledWith("p7", { doubt_key: "locutor:s21@fbed1c9f", decision: "assumida" });
  });
});

describe("D4 — propostas superadas", () => {
  it("ficam no histórico, sem decisão pendente", () => {
    const old = { id: "old1", prompt_id: "p7", agent: "Estúdio — pela leitura narrativa", imported_at: "2026-10-02T22:00:00Z", fields: { action: "a", dialogue: "b" }, superseded_by: "new12345abc" } as unknown as ProposalView;
    renderApp(<SupersededHistory superseded={[old]} />);
    expect(screen.getByTestId("superseded-proposals")).toHaveTextContent("1 proposta(s) anterior(es) superada(s) pela atual — no histórico, sem decisão pendente");
  });
});

describe("D5 — fala que atravessa o limite", () => {
  it("o Estúdio diz qual bloco gera a fala e a prévia isolada explica o começo antes do trecho", () => {
    const anda = { text: "Anda logo.", start_us: 37_780_000, end_us: 38_780_000 };
    const b06 = { position: 6, source_start_us: 27_790_000, source_end_us: 38_000_000 };
    const b07 = { position: 7, source_start_us: 38_000_000, source_end_us: 47_825_000 };
    expect(speechOwnerText(anda, b06, b07, 38_000_000)).toBe(
      "Na geração, a fala vai inteira para o bloco 07 (0,78 s de 1,00 s); o bloco 06 não a gera. Nada se perde nem se repete na montagem.",
    );
    expect(edgeSpeechNotes([anda], 38_000_000, 47_825_000, "original")).toEqual([
      "A fala “Anda logo.” (37,78–38,78 s) começa 0,22 s antes deste trecho: com o áudio original, a prévia isolada a mostra cortada no começo (o texto e o tempo originais não mudam).",
    ]);
    expect(edgeSpeechNotes([anda], 27_790_000, 47_825_000, "original")).toEqual([]);
  });
});

describe("D3 — origem do frame na Composição", () => {
  it("aponta a nota de origem e aplica o texto sem ela só quando a pessoa pede", async () => {
    const user = userEvent.setup();
    const update = vi.spyOn(api, "updatePrompt").mockResolvedValue(prompt({ revision: 10 }));
    const neutral = "Formato 9:16 (vertical). Guia de enquadramento: use a imagem de enquadramento anexada só como referência de composição, não como imagem da adaptação.";
    const { OriginNotice } = await import("../src/pages/prompts/ReadingChecks");
    renderApp(<OriginNotice prompt={prompt({ composition_without_origin: neutral })} busy={false} run={(fn) => void fn()} onChanged={() => Promise.resolve()} />);
    const notice = screen.getByTestId("composition-origin");
    expect(update).not.toHaveBeenCalled();
    await user.click(within(notice).getByRole("button", { name: "Tirar a origem do frame da Composição" }));
    expect(update).toHaveBeenCalledWith("p7", 8, { composition: neutral });
  });
});
