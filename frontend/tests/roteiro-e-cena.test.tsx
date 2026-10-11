// Visão Geral do Roteiro e Área de Trabalho da Cena (protótipo Antigravity rev. 4, aprovado em 04/10/2026).
// Cobre: L1/L2 (título e elenco da adaptação, o original identificado); L7 (situação real da Esteira, uma cena em mais
// de um filtro); L4 (última tentativa por operação separada do histórico; falha antiga não trava; Enter incerto nunca
// vira “nada enviado”); L3 (modo só do próximo pacote desta cena; Frames desabilita as extras sem apagar a escolha;
// Quadro B obrigatório só em Frames); limite do Omni (A + 3 = 4 permitido, A + 4 bloqueado); histórico de versões em
// diálogo com o foco devolvido; troca de cena sem recarregar o projeto; filtro preservado ao voltar.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { AuthoredScriptView, FlowOccurrence, FlowOccurrencesView, NarrativeView, PipelineScene, PipelineView, PromptView, PromptsBoard, Workspace } from "../src/api/types";
import { ScenePage } from "../src/pages/scene/ScenePage";
import { ScriptOverviewPage } from "../src/pages/script/ScriptOverviewPage";
import { workspace } from "./fixtures";
import { renderApp } from "./render";

const PROJECT = "11111111-1111-4111-8111-111111111111";
const ok = [{ key: "leitura", label: "Leitura", status: "ok", summary: "Aceita", details: [], warnings: [] }];

function scene(n: number, extra: Partial<PipelineScene> = {}): PipelineScene {
  return {
    block_id: `b${n}`, position: n, title: `Rosa ${n}`, production_title: `Fruta ${n}`, start_us: 0, end_us: 2_000_000, stages: ok,
    blocker: null, choices: [], production: "aguarda_quadro", package: null, next: null, ...extra,
  } as PipelineScene; // prettier-ignore
}

const SCENES = [
  scene(1, { production: "pacote_pronto", blocker: "Gerar no Flow (fora do estúdio)" }),
  scene(4, { production: "aguarda_quadro", blocker: "Gere o quadro inicial" }),
  scene(7, {
    production: "video_validado",
    next: { kind: "aprovar_conjunto", stage: "aprovacao", label: "Aprovar em conjunto (só o pendente)", summary: [], needs_choice: false },
  }),
  scene(9, { production: "video_validado", title: "Sem roteiro", production_title: "Sem roteiro" }),
];

const view = { project_id: PROJECT, reading_version: "v", scenes: SCENES, export_defaults: { model: null, mode: "adaptation" }, counts: {}, image_results: [], appearance_decisions: [] } as unknown as PipelineView;

const ACTION = "Onde: Sala da casa, à noite.\nO que acontece: O pai manda varrer.\nComeça: O pai aponta.\nTermina: Ela varre.\nAtuação:\n• Pai (caju): o que se vê: Aponta · emoção a transmitir pelo que se vê acima: Irritação.";

function prompt(n: number, extra: Partial<PromptView> = {}): PromptView {
  return {
    id: `p${n}`, revision: 3, text: `Bloco ${n}\nTexto inteiro do roteiro ${n}`, review: { state: "approved" },
    fields: { action: ACTION, camera: "Plano médio fixo.", composition: "Formato 9:16 (vertical).", dialogue: "Pai (caju): “Anda logo.” (0,18–1,18 s nesta cena)", planned_duration_us: 10_220_000 },
    dependencies: { video_reference_ids: [], cast: [] }, video_reference_problems: [], ...extra,
  } as unknown as PromptView; // prettier-ignore
}

function entry(n: number, p: PromptView | null = prompt(n)) {
  return {
    block_id: `b${n}`, position: n, revision: 1, prompt: p,
    cast: [
      { entity_id: "pai", kind: "character", name: "Pai (caju)", entity_revision: 1, entity_state: "approved", references: [] },
      { entity_id: "sala", kind: "setting", name: "Sala da família", entity_revision: 1, entity_state: "approved", references: [] },
    ],
  }; // prettier-ignore
}

const board = (entries: unknown[]) => ({ project_id: PROJECT, entries, counts: {}, without_prompt: 0, pending_proposals: 0, orphans: [] }) as unknown as PromptsBoard;

const narrative = {
  project_id: PROJECT, coverage: {}, proposals: [],
  blocks: [9].map((n) => ({
    block_id: `b${n}`, position: n, current_title: "Sem roteiro", start_us: 0, end_us: 1, pending_proposals: 0, versions: 1,
    reading: { block_id: `b${n}`, title: "Sem roteiro", setting_name: "Jardim (leitura)", characters: [{ name: "rosa negra", behavior: [] }], objects: [], dialogue: [], uncertainties: [] },
  })),
} as unknown as NarrativeView; // prettier-ignore

function occ(block: string, operation: FlowOccurrence["operation"], state: string, extra: Partial<FlowOccurrence> = {}): FlowOccurrence {
  const kind = ({ failed: "falhou", uncertain: "incerto" } as Record<string, FlowOccurrence["occurrence"]>)[state] ?? null;
  return {
    block_id: block, operation, operation_label: { quadro_a: "Quadro A (inicial)", quadro_b: "Quadro B (final)", video: "Vídeo", imagem: "Imagem" }[operation],
    run_id: "r", run_source: operation === "video" ? "scene_video" : "scene_image", export_id: `e-${block}-${operation}-${state}`, export_code: "abc123", item_code: "B01",
    prompt_revision: 3, attempt_id: `a-${block}-${operation}-${state}`, attempt_number: 1, state,
    state_label: { failed: "o Flow recusou ou falhou", uncertain: "incerto", done: "concluído (a revisar)" }[state] ?? state, stage: null,
    may_have_spent: true, message: state === "failed" ? "O Flow mostrou: “Falha: pode violar nossas políticas”" : null, occurrence: kind,
    occurrence_label: kind ? { falhou: "o Flow recusou ou falhou", incerto: "incerto (pode ter gastado)" }[kind as "falhou" | "incerto"] : null,
    created_at: "2026-10-04T04:00:00Z", updated_at: "2026-10-04T04:00:00Z", ...extra,
  } as FlowOccurrence; // prettier-ignore
}

// Cena 01 (dados reais da novela): o quadro B falhou e depois deu certo noutro pacote; o vídeo ficou incerto.
// Cena 04: só o quadro A concluído. Cena 07: Enter incerto em andamento no vídeo.
const OCCURRENCES: FlowOccurrencesView = {
  project_id: PROJECT,
  last: [
    occ("b1", "quadro_b", "done"),
    occ("b1", "video", "uncertain"),
    occ("b4", "quadro_a", "done"),
    occ("b7", "video", "sending", {
      stage: "enter_incerto", occurrence: "enter_incerto",
      state_label: "Enter incerto: o envio pode ter acontecido (sem confirmação)", occurrence_label: "Enter incerto: o envio pode ter acontecido (sem confirmação)",
    }), // prettier-ignore
  ],
  history: [occ("b1", "video", "uncertain"), occ("b1", "quadro_b", "failed")],
};

function setup({ entries = [entry(1), entry(4), entry(7)], occurrences = OCCURRENCES }: { entries?: unknown[]; occurrences?: FlowOccurrencesView | null } = {}) {
  vi.spyOn(api, "getProject").mockResolvedValue(workspace());
  const pipeline = vi.spyOn(api, "pipeline").mockResolvedValue(view);
  vi.spyOn(api, "promptsBoard").mockResolvedValue(board(entries));
  vi.spyOn(api, "narrative").mockResolvedValue(narrative);
  vi.spyOn(api, "getLibrary").mockResolvedValue({ project_id: PROJECT, counts: {}, suggestions_available: false, entities: [] } as never);
  vi.spyOn(api, "listResults").mockResolvedValue([]);
  vi.spyOn(api, "listFlowExports").mockResolvedValue([]);
  vi.spyOn(api, "getTimeline").mockRejectedValue(new Error("sem montagem"));
  vi.spyOn(api, "flowOccurrences").mockResolvedValue(occurrences as FlowOccurrencesView);
  return pipeline;
}

beforeEach(() => sessionStorage.clear());

describe("Visão Geral do Roteiro", () => {
  it("salvar ritmo mantém o rascunho enquanto o projeto recarrega e depois", async () => {
    const user = userEvent.setup();
    setup();
    const ws = workspace();
    ws.project.origin_kind = "vazio";
    let finishRead!: (value: Workspace) => void;
    const pendingRead = new Promise<Workspace>(resolve => { finishRead = resolve; });
    vi.mocked(api.getProject).mockResolvedValueOnce(ws).mockReturnValue(pendingRead);
    const current = {
      revision: 1, story: { title: "Ensaio", logline: "", synopsis: "", cast: [] }, total_us: 8_000_000,
      scenes: [{ key: "c01", title: "Narrador", planned_duration_us: 8_000_000, where: "", what: "Fala", starts: "", ends: "", acting: [], objects: "", camera: "Plano médio.", cast: [], setting: null, props: [], derived_from: [],
        lines: [{key:"f01", speaker_entity_id:null, speaker_label:"Narrador", text:"Texto salvo.", start_us:0, end_us:7_000_000}] }],
      sources: [], status: "proposed", status_label: "proposta", author: "Teste", author_kind: "agent",
      note: null, created_at: "", decided_by: null, decided_kind: null, decided_at: null, decision_note: null, materialized_at: null,
    } as const;
    vi.spyOn(api, "authoredScript").mockResolvedValue({
      project_id: PROJECT, project_revision: 1, speech_rate: 2.5, speech_budgets: [], origin_kind: "vazio",
      current, shown: current, approved: null, changes: [], needs_review: false, shown_changes: [], shown_needs_review: false, current_sources: [], revisions: [current],
    } as unknown as AuthoredScriptView);
    vi.spyOn(api, "updateProject").mockResolvedValue({ ...ws.project, revision: 2, speech_rate: 3 });
    renderApp(<ScriptOverviewPage projectId={PROJECT} />);
    await user.click(await screen.findByRole("button", { name: /^Cena c01 ·/ }));
    await user.clear(screen.getByRole("textbox", { name: "Texto da fala" }));
    await user.type(screen.getByRole("textbox", { name: "Texto da fala" }), "Rascunho ainda não enviado.");
    await user.clear(screen.getByRole("spinbutton", { name: "Ritmo estimado de fala (palavras/s)" }));
    await user.type(screen.getByRole("spinbutton", { name: "Ritmo estimado de fala (palavras/s)" }), "3");
    await user.click(screen.getByRole("button", { name: "Salvar ritmo do projeto" }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Salvar ritmo do projeto" })).toBeEnabled());
    expect(screen.getByRole("textbox", { name: "Texto da fala" })).toHaveValue("Rascunho ainda não enviado.");
    finishRead({ ...ws, project: { ...ws.project, revision: 2, speech_rate: 3 } });
    await waitFor(() => expect(screen.getByRole("textbox", { name: "Texto da fala" })).toHaveValue("Rascunho ainda não enviado."));
    expect(screen.getByRole("button", { name: "Propor esta revisão" })).toBeEnabled();
  });

  it("título e elenco da adaptação com o original identificado; situação da Esteira; uma cena em dois filtros", async () => {
    const user = userEvent.setup();
    setup();
    renderApp(<ScriptOverviewPage projectId={PROJECT} />);
    const rows = await screen.findAllByTestId("script-row");
    expect(rows).toHaveLength(4);
    const seven = rows.find((r) => r.dataset.position === "7")!;
    expect(seven).toHaveTextContent("Fruta 7");
    expect(seven).toHaveTextContent("Leitura do original: Rosa 7");
    expect(seven).toHaveTextContent("Sala da família");
    expect(seven).toHaveTextContent("Pai (caju)");
    expect(seven).toHaveTextContent("Vídeo gerado e validado");
    // Sem roteiro de produção: cenário e elenco da leitura, ditos como tal.
    const nine = rows.find((r) => r.dataset.position === "9")!;
    expect(nine).toHaveTextContent("Jardim (leitura)");
    expect(nine).toHaveTextContent("rosa negra");
    expect(within(nine).getAllByText("(leitura do original)")).toHaveLength(2);

    await user.click(screen.getByRole("button", { name: /^Vídeo validado \(2\)/ }));
    expect(screen.getAllByTestId("script-row").map((r) => r.dataset.position)).toEqual(["7", "9"]);
    await user.click(screen.getByRole("button", { name: /^Com pendência \/ a fazer \(3\)/ }));
    expect(screen.getAllByTestId("script-row").map((r) => r.dataset.position)).toEqual(["1", "4", "7"]);
    await user.click(screen.getByRole("button", { name: /^Aguarda quadro A \(1\)/ }));
    expect(screen.getAllByTestId("script-row").map((r) => r.dataset.position)).toEqual(["4"]);
  });

  it("L4: a última tentativa com problema e o histórico são filtros diferentes; Enter incerto conta como problema atual", async () => {
    const user = userEvent.setup();
    setup();
    renderApp(<ScriptOverviewPage projectId={PROJECT} />);
    await screen.findAllByTestId("script-row");
    await user.click(screen.getByRole("button", { name: /^Última tentativa com problema \(2\)/ }));
    const last = screen.getAllByTestId("script-row");
    expect(last.map((r) => r.dataset.position)).toEqual(["1", "7"]);
    // A 01 mostra só a última do vídeo (incerta), não a falha antiga do quadro B.
    expect(within(last[0]!).getAllByTestId("script-row-flow").map((e) => e.textContent)).toEqual(["Flow última tentativa · Vídeo: incerto"]);
    expect(last[1]).toHaveTextContent("Enter incerto: o envio pode ter acontecido");
    expect(last[1]).not.toHaveTextContent("nada enviado");
    await user.click(screen.getByRole("button", { name: /^Com ocorrência no Flow \(histórico\) \(1\)/ }));
    expect(screen.getAllByTestId("script-row").map((r) => r.dataset.position)).toEqual(["1"]);
  });

  it("abrir a área leva à cena; ao voltar, o filtro escolhido continua", async () => {
    const user = userEvent.setup();
    setup();
    const first = renderApp(<ScriptOverviewPage projectId={PROJECT} />);
    await screen.findAllByTestId("script-row");
    await user.click(screen.getByRole("button", { name: /^Pacote pronto \(1\)/ }));
    await user.click(screen.getByRole("button", { name: "Abrir área da cena 01" }));
    await waitFor(() => expect(window.location.hash).toBe(`#/projeto/${PROJECT}/cena/b1`));
    first.unmount();
    renderApp(<ScriptOverviewPage projectId={PROJECT} />);
    await screen.findAllByTestId("script-row");
    expect(screen.getByRole("button", { name: /^Pacote pronto \(1\)/ })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByTestId("script-count")).toHaveTextContent("Exibindo 1 de 4 cenas");
  });

  it("sem a consulta do Flow, a situação da Esteira continua e os filtros do Flow ficam vazios", async () => {
    setup({ occurrences: null });
    vi.spyOn(api, "flowOccurrences").mockRejectedValue(new Error("fora do ar"));
    renderApp(<ScriptOverviewPage projectId={PROJECT} />);
    expect(await screen.findAllByTestId("script-row")).toHaveLength(4);
    expect(await screen.findByTestId("script-flow-unavailable")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^Última tentativa com problema \(0\)/ })).toBeInTheDocument();
  });
});

describe("Área de Trabalho da Cena", () => {
  it("roteiro nos blocos do layout, atuação por personagem e falas com tempo; o texto integral fica nos textos", async () => {
    setup();
    renderApp(<ScenePage projectId={PROJECT} blockId="b7" />);
    expect(await screen.findByTestId("scene-title")).toHaveTextContent("Cena 07 · Fruta 7");
    const script = screen.getByTestId("scene-script");
    expect(within(script).getByText("Sala da casa, à noite.")).toBeInTheDocument();
    expect(within(script).getByText("O pai aponta.")).toBeInTheDocument();
    expect(script).toHaveTextContent("Plano médio fixo. · Formato 9:16 (vertical).");
    const acting = screen.getAllByTestId("scene-acting-entry");
    expect(acting[0]).toHaveTextContent("O que se vê: Aponta");
    expect(acting[0]).toHaveTextContent("Emoção / intenção: Irritação");
    expect(screen.getByTestId("scene-dialogue")).toHaveTextContent("Pai (caju): “Anda logo.” 0,18–1,18 s");
    expect(screen.getByTestId("scene-final-text")).toHaveTextContent("Texto inteiro do roteiro 7");
  });

  it("L4 na cena: falha antiga fica no histórico do Quadro B e não muda o próximo passo; a última do vídeo é a incerta", async () => {
    setup();
    renderApp(<ScenePage projectId={PROJECT} blockId="b1" />);
    expect(await screen.findByTestId("scene-blocker")).toHaveTextContent("Gerar no Flow (fora do estúdio)");
    const b = screen.getByTestId("scene-frame-fim-flow");
    expect(within(b).getByTestId("scene-frame-fim-flow-last")).toHaveTextContent("concluído (a revisar)");
    expect(within(b).getByTestId("scene-frame-fim-flow-history")).toHaveTextContent("o Flow recusou ou falhou");
    expect(within(b).getByTestId("scene-frame-fim-flow-history")).toHaveTextContent("pode violar nossas políticas");
    expect(screen.getByTestId("scene-video-occurrences-last")).toHaveTextContent("incerto · pode ter gastado crédito");
  });

  it("Enter incerto no vídeo: aparece como possível envio, sem “nada enviado” e sem botão de reenviar", async () => {
    setup();
    renderApp(<ScenePage projectId={PROJECT} blockId="b7" />);
    const last = await screen.findByTestId("scene-video-occurrences-last");
    expect(last).toHaveTextContent("Enter incerto: o envio pode ter acontecido (sem confirmação)");
    expect(last).toHaveTextContent("pode ter gastado crédito");
    expect(screen.getByTestId("scene-video")).not.toHaveTextContent(/nada enviado/i);
    expect(screen.queryByRole("button", { name: /reenviar/i })).not.toBeInTheDocument();
  });

  it("L3: Frames vale só para o próximo pacote desta cena; desabilita as extras sem apagar a escolha; Quadro B obrigatório só em Frames", async () => {
    const user = userEvent.setup();
    const withRefs = prompt(4, {
      dependencies: {
        video_reference_ids: ["ref-pai"],
        cast: [{ entity_id: "pai", entity_name: "Pai (caju)", references: [{ reference_id: "ref-pai", caption: "Caju" }] }],
      },
    } as never);
    setup({ entries: [entry(1), entry(4, withRefs), entry(7)] });
    vi.spyOn(api, "listResults").mockResolvedValue([{ id: "ra", block_id: "b4", frame: "inicio", status: "approved", status_label: "aprovado", original_name: "a.png", revision: 1 }] as never);
    vi.spyOn(api, "flowCapabilities").mockResolvedValue([{ key: "video-omni", confirmed_references: 4, flow_label: "Omni 1.1 Flash" }] as never);
    const pick = vi.spyOn(api, "setVideoReferences");
    const build = vi.spyOn(api, "createFlowExport").mockResolvedValue({ code: "novo01" } as never);
    renderApp(<ScenePage projectId={PROJECT} blockId="b4" />);
    expect(await screen.findByTestId("scene-frame-fim-badge")).toHaveTextContent("Dispensável em Elementos");
    const box = within(screen.getByTestId("scene-cast")).getByRole("checkbox", { name: /Pai \(caju\) — Caju/ });
    expect(box).toBeChecked();
    expect(box).toBeEnabled();

    await user.click(screen.getByRole("button", { name: "Frames (opcional)" }));
    expect(screen.getByTestId("scene-frame-fim-badge")).toHaveTextContent("Obrigatório em Frames");
    expect(box).toBeDisabled();
    expect(box).toBeChecked();
    expect(screen.getByTestId("scene-video-refs-count")).toHaveTextContent("a escolha fica guardada");
    expect(pick).not.toHaveBeenCalled();
    // Frames sem o Quadro B aprovado: o pacote não é montado.
    expect(screen.getByTestId("scene-video-build")).toBeDisabled();

    await user.click(screen.getByRole("button", { name: "Elementos (padrão)" }));
    expect(box).toBeEnabled();
    await user.click(screen.getByTestId("scene-video-build"));
    await waitFor(() =>
      expect(build).toHaveBeenCalledWith(PROJECT, expect.objectContaining({ media_kind: "video", block_ids: ["b4"], video_mode: "Elementos", mode: "adaptation" })),
    );
  });

  it("limite do Omni: Quadro A + 3 extras = 4 permitido; a quinta fica bloqueada (nada é retirado sozinho)", async () => {
    const refs = ["r1", "r2", "r3", "r4"].map((id) => ({ reference_id: id, caption: id.toUpperCase() }));
    const make = (chosen: string[]) =>
      prompt(4, { dependencies: { video_reference_ids: chosen, cast: [{ entity_id: "pai", entity_name: "Pai (caju)", references: refs }] } } as never);
    setup({ entries: [entry(1), entry(4, make(["r1", "r2", "r3"])), entry(7)] });
    vi.spyOn(api, "listResults").mockResolvedValue([{ id: "ra", block_id: "b4", frame: "inicio", status: "approved", status_label: "aprovado", revision: 1 }] as never);
    vi.spyOn(api, "flowCapabilities").mockResolvedValue([{ key: "video-omni", confirmed_references: 4, flow_label: "Omni 1.1 Flash" }] as never);
    const first = renderApp(<ScenePage projectId={PROJECT} blockId="b4" />);
    expect(await screen.findByTestId("scene-video-refs-count")).toHaveTextContent("4 de 4 no Omni 1.1 Flash");
    const cast = screen.getByTestId("scene-cast");
    expect(within(cast).getByRole("checkbox", { name: /R4$/ })).toBeDisabled();
    expect(within(cast).getByRole("checkbox", { name: /R1$/ })).toBeEnabled();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    first.unmount();

    // Escolha antiga acima do limite (A + 4 = 5): aviso de bloqueio, todas continuam marcadas.
    setup({ entries: [entry(1), entry(4, make(["r1", "r2", "r3", "r4"])), entry(7)] });
    vi.spyOn(api, "listResults").mockResolvedValue([{ id: "ra", block_id: "b4", frame: "inicio", status: "approved", status_label: "aprovado", revision: 1 }] as never);
    vi.spyOn(api, "flowCapabilities").mockResolvedValue([{ key: "video-omni", confirmed_references: 4, flow_label: "Omni 1.1 Flash" }] as never);
    renderApp(<ScenePage projectId={PROJECT} blockId="b4" />);
    expect(await screen.findByRole("alert")).toHaveTextContent("5 referências (limite: 4 no total)");
    expect(within(screen.getByTestId("scene-cast")).getAllByRole("checkbox", { checked: true })).toHaveLength(4);
  });

  it("histórico de versões em diálogo: revisões reais do roteiro; fechar devolve o foco ao botão", async () => {
    const user = userEvent.setup();
    setup();
    vi.spyOn(api, "promptRevisions").mockResolvedValue([
      { revision: 1, change_kind: "created", changed_fields: [], actor: "Coletex", created_at: "2026-10-01T10:00:00Z" },
      { revision: 3, change_kind: "edited", changed_fields: ["action"], actor: "Claude Code — agente", note: "Ajuste de atuação", created_at: "2026-10-03T10:00:00Z" },
    ] as never);
    renderApp(<ScenePage projectId={PROJECT} blockId="b7" />);
    const open = await screen.findByRole("button", { name: /Histórico de versões/ });
    await user.click(open);
    const dialog = await screen.findByTestId("scene-history-dialog");
    const items = await within(dialog).findAllByRole("listitem");
    expect(items[0]).toHaveTextContent("Revisão 3 (atual)");
    expect(items[0]).toHaveTextContent("Ajuste de atuação");
    // Foco contido: do último botão, o Tab volta ao primeiro (não sai do diálogo).
    within(dialog).getByRole("button", { name: "Fechar" }).focus();
    await user.tab();
    expect(within(dialog).getByRole("button", { name: "Fechar o histórico" })).toHaveFocus();
    await user.click(within(dialog).getByRole("button", { name: "Fechar" }));
    await waitFor(() => expect(screen.queryByTestId("scene-history-dialog")).not.toBeInTheDocument());
    expect(open).toHaveFocus();
  });

  it("trocar de cena não recarrega o projeto nem muda o que é de outra cena", async () => {
    const user = userEvent.setup();
    const pipeline = setup();
    function Harness() {
      const [block, setBlock] = useState("b7");
      return (
        <>
          <button type="button" onClick={() => setBlock("b4")}>
            trocar
          </button>
          <ScenePage projectId={PROJECT} blockId={block} />
        </>
      );
    }
    renderApp(<Harness />);
    expect(await screen.findByTestId("scene-title")).toHaveTextContent("Cena 07");
    await user.click(screen.getByRole("button", { name: "trocar" }));
    expect(await screen.findByTestId("scene-title")).toHaveTextContent("Cena 04");
    expect(pipeline).toHaveBeenCalledTimes(1);
  });
});
