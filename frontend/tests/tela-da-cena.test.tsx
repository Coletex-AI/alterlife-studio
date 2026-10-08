// Tela da cena: o próximo passo e o roteiro de produção primeiro; a leitura do original separada (não vai para a
// geração); elenco com a aparência da cena e a função da imagem; decisões e execução da Esteira só com esta cena;
// cena sem leitura; e as duas limitações tratadas (uso provisório no conjunto, exigências de imagem na Biblioteca).
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { AppearanceDecision, BlockPromptEntry, EntityView, NarrativeView, PipelineScene, PipelineView, PromptView, PromptsBoard } from "../src/api/types";
import { ReviewSetPanel } from "../src/pages/prompts/ReviewSetPanel";
import { ScenePage } from "../src/pages/scene/ScenePage";
import { workspace } from "./fixtures";
import { renderApp } from "./render";

const PROJECT = "11111111-1111-4111-8111-111111111111";
const B7 = "b7";

const stages = [
  { key: "leitura", label: "Leitura", status: "ok", summary: "Aceita", details: [], warnings: [] },
  { key: "prompt", label: "Prompt", status: "pronto", summary: "Revisão 6 usa versões antigas", details: [], warnings: [] },
];

function scene(extra: Partial<PipelineScene> = {}): PipelineScene {
  return {
    block_id: B7, position: 7, title: "O pai manda a rosa negra varrer", production_title: "O pai manda a jabuticaba varrer",
    start_us: 37_600_000, end_us: 47_830_000, stages, blocker: "Prompt: versões antigas", choices: [], production: "pacote_desatualizado", package: null,
    next: { kind: "atualizar_prompt", stage: "prompt", label: "Atualizar o prompt para as versões atuais", summary: ["Mantém o texto editado"], needs_choice: false },
    ...extra,
  } as PipelineScene;
}

const decision: AppearanceDecision = {
  key: "luna:moca", entity_id: "luna", variant_id: "moca", entity_name: "Luna (jabuticaba)", variant_name: "Moça", decision: "apoio",
  decision_label: "usar como apoio de identidade", actor: "Claude Code — agente", actor_kind: "agent", at: "2026-10-03T07:46:15Z", note: "",
  images: ["Gerada no Flow"], scenes: [7, 8], affected: [], options: [
    { value: "apoio", label: "Usar como apoio de identidade" }, { value: "remover", label: "Retirar a imagem" }, { value: "preparar", label: "Preparar a imagem certa" },
  ], effects: { apoio: "a", remover: "b", preparar: "c" }, history: [],
};

function view(s: PipelineScene, extra: Partial<PipelineView> = {}): PipelineView {
  const nine = scene({ block_id: "b9", position: 9, title: "Você acha que o rei vai…", production_title: "Você acha que o rei vai…",
    stages: [{ key: "leitura", label: "Leitura", status: "bloqueado", summary: "Sem leitura aceita", details: [], warnings: [] }] as never,
    next: null, blocker: "Sem leitura aceita: a esteira não inventa a cena", production: "sem_pacote" });
  return { project_id: PROJECT, reading_version: "v", scenes: [s, nine], export_defaults: { model: null, mode: "adaptation" }, counts: {}, adaptation: true,
           image_packages: [], image_results: [], appearance_decisions: [decision], ...extra } as PipelineView;
}

const prompt = {
  id: "p7", revision: 6, text: "Bloco 07 — O pai manda a jabuticaba varrer\nIdentidade: …", review: { state: "stale" },
  fields: { action: "O pai manda a moça jabuticaba apressar a limpeza.", camera: "Plano médio fixo.", dialogue: "Pai (caju): “Anda logo.”", planned_duration_us: 10_220_000 },
} as unknown as PromptView;

const entry = {
  block_id: B7, position: 7, revision: 1, prompt,
  cast: [
    { entity_id: "luna", kind: "character", name: "Luna (jabuticaba)", entity_revision: 3, entity_state: "approved", variant_id: "moca", variant_name: "Moça",
      references: [{ id: "ref-luna", asset_id: "a1", revision: 1, state: "approved", caption: "Jabuticaba", variant_id: null }] },
    { entity_id: "alba", kind: "character", name: "Alba (lichia)", entity_revision: 1, entity_state: "approved", variant_id: "alba-moca", variant_name: "Moça", references: [] },
  ],
} as unknown as BlockPromptEntry;

const library = {
  project_id: PROJECT, counts: {}, suggestions_available: false,
  entities: [
    { id: "luna", name: "Luna (jabuticaba)", identity_spec: "Cabeça de jabuticaba. Voz feminina.", style_spec: "Mulher adulta.", variants: [{ id: "moca", name: "Moça", variant_spec: "Moça jovem e esguia, vestido de criada." }], references: [] },
    { id: "alba", name: "Alba (lichia)", identity_spec: "Cabeça de lichia.", style_spec: "", variants: [{ id: "alba-moca", name: "Moça", variant_spec: "Vestido branco." }], references: [] },
  ] as unknown as EntityView[],
};

const narrative = {
  project_id: PROJECT, coverage: {}, proposals: [],
  blocks: [{ block_id: B7, position: 7, current_title: "O pai manda a rosa negra varrer", start_us: 0, end_us: 1, pending_proposals: 0, versions: 1,
    reading: { block_id: B7, title: "O pai manda a rosa negra varrer", characters: [], objects: [], dialogue: [], uncertainties: [],
      action: { text: "O pai manda a moça negra apressar a limpeza.", basis: "observado", confidence: "alta", evidence: { frame_ids: [], segment_ids: [] } } } }],
} as unknown as NarrativeView;

function setup(s: PipelineScene, extra: Partial<PipelineView> = {}) {
  vi.spyOn(api, "getProject").mockResolvedValue(workspace({ project: { ...workspace().project, derived_from_project_id: "p0" } }));
  const pipeline = vi.spyOn(api, "pipeline").mockResolvedValue(view(s, extra));
  vi.spyOn(api, "promptsBoard").mockResolvedValue({ project_id: PROJECT, entries: [entry], counts: {}, without_prompt: 0, pending_proposals: 0, orphans: [] } as unknown as PromptsBoard);
  vi.spyOn(api, "narrative").mockResolvedValue(narrative);
  vi.spyOn(api, "getLibrary").mockResolvedValue(library as never);
  vi.spyOn(api, "listResults").mockResolvedValue([]);
  vi.spyOn(api, "listFlowExports").mockResolvedValue([]);
  vi.spyOn(api, "getTimeline").mockRejectedValue(new Error("sem montagem"));
  return pipeline;
}

describe("tela da cena", () => {
  it("mostra primeiro o próximo passo e o roteiro que vai para a geração; a leitura do original fica recolhida e separada", async () => {
    setup(scene());
    renderApp(<ScenePage projectId={PROJECT} blockId={B7} />);
    expect(await screen.findByTestId("scene-title")).toHaveTextContent("O pai manda a jabuticaba varrer");
    expect(screen.getByTestId("scene-original-title")).toHaveTextContent("Título original (leitura): O pai manda a rosa negra varrer");
    expect(screen.getByTestId("scene-next-action")).toHaveTextContent("Atualizar o prompt para as versões atuais");
    expect(screen.getByTestId("scene-script-source")).toHaveTextContent("É este texto que vai para a geração");
    expect(screen.getByTestId("scene-script-action")).toHaveTextContent("O pai manda a moça jabuticaba apressar a limpeza.");
    expect(screen.getByTestId("scene-dialogue")).toHaveTextContent("Pai (caju): “Anda logo.”");
    const original = screen.getByTestId("scene-original");
    expect(original).not.toHaveAttribute("open");
    expect(within(original).getByText(/não vai para a geração/)).toBeInTheDocument();
    expect(original).toHaveTextContent("O pai manda a moça negra apressar a limpeza.");
  });

  it("elenco: aparência desta cena, função da imagem, referência ausente e decisão revisável ali mesmo", async () => {
    setup(scene());
    renderApp(<ScenePage projectId={PROJECT} blockId={B7} />);
    const members = await screen.findAllByTestId("scene-member");
    const luna = members.find((m) => m.dataset.name === "Luna (jabuticaba)")!;
    expect(within(luna).getByTestId("scene-member-look")).toHaveTextContent("Aparência nesta cena: Moça — Moça jovem e esguia, vestido de criada.");
    expect(within(luna).getByTestId("scene-member-image")).toHaveTextContent("imagem principal só como apoio de identidade");
    expect(within(luna).getByRole("button", { name: "Rever decisão" })).toBeInTheDocument();
    const alba = members.find((m) => m.dataset.name === "Alba (lichia)")!;
    expect(within(alba).getByTestId("scene-member-image")).toHaveTextContent("sem imagem — vai só pelo texto (referência ausente)");
  });

  it("executa a próxima ação só desta cena, com a escolha respondida na própria tela", async () => {
    const user = userEvent.setup();
    const choice = { kind: "nota" as const, key: "uso_provisorio", label: "Nota do uso provisório", question: "Imagem gerada entra em uso provisório.", options: [], suggestion: null, context: [] };
    setup(scene({ next: { kind: "aprovar_conjunto", stage: "aprovacao", label: "Aprovar em conjunto (só o pendente)", summary: ["Imagem de Luna — entra em uso provisório"], needs_choice: true }, choices: [choice] }));
    const run = vi.spyOn(api, "runPipeline").mockResolvedValue({ run_id: "r", steps: [{ kind: "aprovar_conjunto", scenes: [7], ok: true, message: "ok", details: [] }], skipped: [], message: "feito" });
    renderApp(<ScenePage projectId={PROJECT} blockId={B7} />);
    const next = await screen.findByTestId("scene-next");
    const button = within(next).getByRole("button", { name: "Aprovar em conjunto (só o pendente)" });
    expect(button).toBeDisabled();
    await user.type(within(next).getByRole("textbox", { name: /Nota do uso provisório/ }), "Seguir a cena");
    await user.click(button);
    await waitFor(() =>
      expect(run).toHaveBeenCalledWith(PROJECT, expect.objectContaining({
        block_ids: [B7], trecho_ids: [B7], expected: { [B7]: "aprovar_conjunto" },
        choices: [{ block_id: B7, kind: "nota", key: "uso_provisorio", value: "Seguir a cena", note: null }],
      })),
    );
  });

  it("exportar: as vizinhas prontas vão no mesmo pacote (como o lote da Esteira) e dá para deixar uma de fora", async () => {
    const user = userEvent.setup();
    const exportar = { kind: "exportar", stage: "producao", label: "Exportar o pacote para o Flow", summary: [], needs_choice: false } as PipelineScene["next"];
    const six = scene({ block_id: "b6", position: 6, next: exportar });
    const seven = scene({ next: exportar });
    const eight = scene({ block_id: "b8", position: 8, next: null, production: "pacote_pronto" });
    setup(seven, { scenes: [six, seven, eight] } as Partial<PipelineView>);
    const run = vi.spyOn(api, "runPipeline").mockResolvedValue({ run_id: "r", steps: [], skipped: [], message: "feito" });
    renderApp(<ScenePage projectId={PROJECT} blockId={B7} />);
    const mates = await screen.findByTestId("scene-pack-mates");
    expect(mates).toHaveTextContent("Cena 06");
    expect(mates).toHaveTextContent("Cena 08");
    expect(mates).toHaveTextContent("já tem pacote atual");
    await user.click(screen.getByRole("button", { name: "Exportar o pacote para o Flow" }));
    await waitFor(() =>
      expect(run).toHaveBeenLastCalledWith(PROJECT, expect.objectContaining({
        block_ids: [B7, "b6"], trecho_ids: ["b6", B7, "b8"], expected: { [B7]: "exportar", b6: "exportar" }, export_together: true,
      })),
    );
    await user.click(within(await screen.findByTestId("scene-pack-mates")).getByRole("checkbox", { name: /Cena 06/ }));
    await user.click(screen.getByRole("button", { name: "Exportar o pacote para o Flow" }));
    await waitFor(() => expect(run).toHaveBeenLastCalledWith(PROJECT, expect.objectContaining({ block_ids: [B7], trecho_ids: [B7, "b8"] })));
  });

  it("cena sem leitura: explica e leva à História, sem inventar roteiro", async () => {
    setup(scene());
    renderApp(<ScenePage projectId={PROJECT} blockId="b9" />);
    expect(await screen.findByTestId("scene-no-reading")).toHaveTextContent("não tem roteiro de produção");
    expect(screen.getByRole("link", { name: /Ler ou aceitar a leitura na História/ })).toBeInTheDocument();
  });

  it("obra autoral travada na origem: fala do roteiro autoral e leva ao Roteiro, não à leitura", async () => {
    const blocked = scene({ block_id: "b9", position: 9, title: "Framboesa esconde a mãe", production_title: "Framboesa esconde a mãe",
      stages: [{ key: "leitura", label: "Roteiro autoral", status: "bloqueado", area: "roteiro", summary: "Fonte alterada desde a aprovação (rev. 1): veja o Roteiro autoral", details: [], warnings: [] }] as never,
      next: null, production: "sem_pacote",
      blocker: "Roteiro autoral: Cadastro do objeto “Caixa de bolo”: na revisão 2 (a leitura usou a 1). Renove as fontes no Roteiro autoral (mesmo texto) e aprove, ou ajuste a cena." }); // prettier-ignore
    setup(scene(), { scenes: [scene(), blocked] });
    vi.spyOn(api, "getProject").mockResolvedValue(workspace({ project: { ...workspace().project, origin_kind: "autoral" } }));
    renderApp(<ScenePage projectId={PROJECT} blockId="b9" />);
    const box = await screen.findByTestId("scene-no-reading");
    expect(box).toHaveTextContent("roteiro autoral aprovado");
    expect(box).toHaveTextContent("Renove as fontes");
    expect(box).not.toHaveTextContent("leitura aceita");
    expect(screen.getByRole("link", { name: /Abrir o Roteiro autoral/ })).toHaveAttribute("href", `#/projeto/${PROJECT}/roteiro`);
    expect(screen.queryByRole("link", { name: /Ler ou aceitar a leitura/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("option", { name: /sem leitura/ })).not.toBeInTheDocument();
  });
});

describe("aprovação em conjunto com imagem gerada", () => {
  it("marca a imagem como uso provisório e só aprova com nota", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "reviewSet").mockResolvedValue({
      project_id: PROJECT, block_ids: ["b6"], excluded: [], needs_note: true,
      items: [{ subject_type: "library_reference", subject_id: "ref1", revision: 1, label: "Imagem de Luna: Gerada no Flow", state: "draft", blocks: [6], provisional: true }],
    });
    const approve = vi.spyOn(api, "approveReviewSet").mockResolvedValue({ review_set_id: "s", approved: ["x"], failed: [], message: "Conjunto aprovado; 1 imagem(ns) em uso provisório" });
    renderApp(<ReviewSetPanel projectId={PROJECT} blockId="b6" version="1" onChanged={() => Promise.resolve()} />);
    expect(await screen.findByTestId("review-set-provisional")).toHaveTextContent("entra em uso provisório");
    const button = screen.getByRole("button", { name: /Aprovar conjunto/ });
    expect(button).toBeDisabled();
    await user.type(screen.getByLabelText("Nota do uso provisório do conjunto"), "Seguir a cena");
    await user.click(button);
    await waitFor(() => expect(approve).toHaveBeenCalledWith(PROJECT, ["b6"], [{ subject_type: "library_reference", subject_id: "ref1", revision: 1 }], "Seguir a cena"));
  });
});

describe("vídeo em Elementos na tela da cena (04/10/2026)", () => {
  const OPENING = "A primeira imagem anexada é o QUADRO INICIAL APROVADO desta cena: use-a como referência principal de composição, cenário, luz, roupas e identidade dos personagens.";
  const withDeps = {
    ...prompt,
    dependencies: {
      video_reference_ids: [],
      cast: [
        { entity_id: "luna", entity_name: "Luna (jabuticaba)", variant_name: "Moça", references: [{ reference_id: "ref-luna", caption: "Jabuticaba", scope: "aparencia" }] },
        { entity_id: "alba", entity_name: "Alba (lichia)", variant_name: "Moça", references: [{ reference_id: "ref-alba", caption: "Lichia", scope: "aparencia" }] },
      ],
    },
    video_reference_problems: [],
  } as unknown as PromptView;
  const startFrame = { id: "r7", block_id: B7, frame: "inicio", status: "approved", sha256: "a".repeat(64), original_name: "quadro.png", stages: null };
  const videoPack = {
    id: "v1", code: "c0ffee", media_kind: "video", superseded_by: null, frame: null, video_mode: "Elementos", video_mode_origin: "pacote",
    items: [{
      code: "B07", block_id: B7, stale_reason: null, file_prefix: "AL-c0ffee-B07", reference_warnings: [],
      text: `Bloco 07 — O pai manda a jabuticaba varrer\n${OPENING} O vídeo não precisa começar idêntico a ela.\nIdentidade: …`,
      pinned_frames: [{ role: "inicio", result_id: "r7", sha256: "a".repeat(64), export_code: "69fb5e", item_code: "B07", decision: "approved", review: "provisorio", decided_by: "Coletex" }],
      text_changes: ["Abertura de Elementos (aprovada em 04/10/2026) depois do título: o quadro inicial aprovado é a referência principal."],
    }],
  }; // prettier-ignore

  it("quadro final só para Frames; imagens do vídeo com a conta do modelo; texto do pacote com a abertura e o quadro fixado", async () => {
    const user = userEvent.setup();
    setup(scene({ next: null, production: "pacote_pronto", blocker: null }));
    vi.spyOn(api, "promptsBoard").mockResolvedValue({ project_id: PROJECT, entries: [{ ...entry, prompt: withDeps }], counts: {}, without_prompt: 0, pending_proposals: 0, orphans: [] } as unknown as PromptsBoard);
    vi.spyOn(api, "listResults").mockResolvedValue([startFrame] as never);
    vi.spyOn(api, "listFlowExports").mockResolvedValue([videoPack] as never);
    vi.spyOn(api, "flowCapabilities").mockResolvedValue([
      { key: "video-omni", operation: "video", label: "Vídeo — Omni 1.1 Flash", confirmed_references: 4, flow_label: "Omni 1.1 Flash", durations_s: [4], costs_720p: { "4": 7 } },
    ] as never);
    const pick = vi.spyOn(api, "setVideoReferences").mockResolvedValue(withDeps);
    renderApp(<ScenePage projectId={PROJECT} blockId={B7} />);
    expect(await screen.findByTestId("scene-frame-inicio")).toBeInTheDocument();
    expect(screen.getByTestId("scene-frames")).toHaveTextContent("opcional — só para vídeo em Frames");
    const refs = await screen.findByTestId("scene-video-refs");
    expect(within(refs).getByTestId("scene-video-refs-count")).toHaveTextContent("1 de 4 no Omni 1.1 Flash (o quadro inicial conta)");
    // Layout do Antigravity: a caixa “usar como referência extra” fica em cada membro do elenco; a conta, no topo.
    const cast = screen.getByTestId("scene-cast");
    expect(within(cast).getAllByRole("checkbox")).toHaveLength(2);
    await user.click(within(cast).getByLabelText(/Luna \(jabuticaba\) \(Moça\) — Jabuticaba/));
    await waitFor(() => expect(pick).toHaveBeenCalledWith("p7", 6, ["ref-luna"]));
    expect(screen.getByRole("link", { name: /Gerar vídeo no Flow \(Elementos\)/ })).toBeInTheDocument();
    const text = screen.getByTestId("scene-video-text").textContent ?? "";
    expect(text.split("\n")[1]).toMatch(/^A primeira imagem anexada é o QUADRO INICIAL APROVADO/);
    expect(screen.getByTestId("scene-video-pinned")).toHaveTextContent("Quadro inicial fixado: pacote 69fb5e/B07 · provisorio por Coletex");
    expect(screen.getByTestId("scene-video-text-changes")).toHaveTextContent("Abertura de Elementos");
  });

  it("cena sem escolha: mostra que vai só o Quadro A e aplica a escolha padrão como regra do agente (F2-21)", async () => {
    const user = userEvent.setup();
    const proposal = {
      rule: "essenciais-v1", rule_label: "Escolha padrão (regra do agente): essenciais…",
      candidates: [
        { reference_id: "ref-alba", entity_id: "alba", entity_name: "Alba (lichia)", role_label: "Personagem essencial: Alba", reason: "essencial com imagem da própria aparência" },
        { reference_id: "ref-luna", entity_id: "luna", entity_name: "Luna (jabuticaba)", role_label: "Apoio de identidade: Luna", reason: "essencial só com a imagem principal (apoio de identidade)" },
      ],
      pending: ["“Rei” é essencial e não tem imagem utilizável nesta cena: vai só pelo texto (e pelo Quadro A)."],
    };
    const noChoice = { ...withDeps, dependencies: { ...withDeps.dependencies, video_reference_ids: null }, video_reference_choice: null, video_reference_default: proposal } as unknown as PromptView;
    const applied = {
      ...withDeps, revision: 7, dependencies: { ...withDeps.dependencies, video_reference_ids: ["ref-alba"] }, video_reference_default: null,
      video_reference_choice: { origin: "regra_padrao", actor: "regra do agente (escolha padrão)", revision: 7, at: "t", requested_by: "Coletex", requested_by_kind: "human",
        reasons: ["Alba (lichia): essencial com imagem da própria aparência", "“Luna (jabuticaba)” ficou fora pelo limite de Vídeo — Omni 1.1 Flash (2 no total, com o Quadro A)."] },
    } as unknown as PromptView; // prettier-ignore
    setup(scene({ next: null, production: "pacote_pronto", blocker: null }));
    const board = vi.spyOn(api, "promptsBoard").mockResolvedValue({ project_id: PROJECT, entries: [{ ...entry, prompt: noChoice }], counts: {}, without_prompt: 0, pending_proposals: 0, orphans: [] } as unknown as PromptsBoard);
    vi.spyOn(api, "listResults").mockResolvedValue([startFrame] as never);
    vi.spyOn(api, "listFlowExports").mockResolvedValue([videoPack] as never);
    vi.spyOn(api, "flowCapabilities").mockResolvedValue([
      { key: "video-omni", operation: "video", label: "Vídeo — Omni 1.1 Flash", confirmed_references: 2, flow_label: "Omni 1.1 Flash", durations_s: [4], costs_720p: { "4": 7 } },
    ] as never);
    const apply = vi.spyOn(api, "applyDefaultVideoReferences").mockImplementation(async () => {
      board.mockResolvedValue({ project_id: PROJECT, entries: [{ ...entry, prompt: applied }], counts: {}, without_prompt: 0, pending_proposals: 0, orphans: [] } as unknown as PromptsBoard);
      return applied;
    });
    renderApp(<ScenePage projectId={PROJECT} blockId={B7} />);
    const box = await screen.findByTestId("scene-video-refs-default");
    expect(box).toHaveTextContent("Sem escolha das imagens do vídeo: o pacote em Elementos leva só o Quadro A");
    expect(box).toHaveTextContent("Alba (lichia) — essencial com imagem da própria aparência");
    expect(box).toHaveTextContent("Luna (jabuticaba) — essencial só com a imagem principal (apoio de identidade) (fica fora pelo limite do Omni 1.1 Flash)");
    expect(within(box).getByTestId("scene-video-refs-default-pending")).toHaveTextContent("“Rei” é essencial");
    await user.click(within(box).getByRole("button", { name: "Aplicar escolha padrão" }));
    await waitFor(() => expect(apply).toHaveBeenCalledWith("p7", 6, "video-omni"));
    const rule = await screen.findByTestId("scene-video-refs-rule");
    expect(rule).toHaveTextContent("Escolha padrão (regra do agente, não escolha humana), aplicada a pedido de Coletex na revisão 7.");
    expect(rule).toHaveTextContent("ficou fora pelo limite");
    expect(screen.queryByTestId("scene-video-refs-default")).not.toBeInTheDocument();
  });
});

describe("identidade lado a lado antes do vídeo (F2-24)", () => {
  const checks = [
    { key: "identidade", label: "Identidade e aparência conforme a ficha", status: "nao_avaliado", note: "" },
  ];
  const frameA = {
    id: "q1", project_id: PROJECT, media_kind: "image", original_name: "quadro-c03.png", mime_type: "image/png", sha256: "b".repeat(64),
    block_id: B7, block_position: 7, frame: "inicio", export_id: "f1", export_code: "fa11ad", item_code: "B07", association: "matched",
    status: "needs_review", status_label: "a revisar", stale: false, stale_reason: null, revision: 1, competing: 0,
    stages: {
      received: { file_name: "quadro-c03.png", sha256: "b".repeat(64), link: "prefixo", link_label: "ligado pelo prefixo", receipt_status: "nao_informado", unknown: [] },
      technical: { status: "ok", status_label: "verificação técnica sem pendências", blocking: [], caveats: [], checks: [] },
      review: { status: "pendente", status_label: "revisão audiovisual pendente", pending: [], caveats: [], criteria: checks },
    },
  }; // prettier-ignore
  const sheet = {
    result_id: "q1", project_id: PROJECT, block_id: B7, block_position: 7, frame: "inicio", media_kind: "image", status: "needs_review",
    result_url: "/api/flow-results/q1/content", sheet_url: "/api/flow-results/q1/identity-sheet.jpg", required: true,
    complete: false, passed: false, approved_now: false, problem: "voltou para a revisão (não está aprovado)",
    checklist: "Confira POR PERSONAGEM, lado a lado com a referência aprovada: formato e proporção da cabeça…",
    characters: [
      { entity_id: "abacaxi", entity_name: "Seu Abacaxi", variant_name: "Terno azul", check: null,
        references: [{ reference_id: "ref-abx", asset_id: "a-abx", sha256: "c".repeat(64), caption: "frente", appearance: "Terno azul", in_package: true, url: "/api/assets/a-abx/content" }] },
      { entity_id: "limao", entity_name: "Limão", variant_name: null, check: null, references: [] },
    ],
  }; // prettier-ignore

  it("mostra o quadro ao lado da referência aprovada de cada personagem e só decide com a conferência de todos", async () => {
    const user = userEvent.setup();
    setup(scene({ next: null, production: "aguarda_quadro", blocker: null }));
    vi.spyOn(api, "listResults").mockResolvedValue([frameA] as never);
    vi.spyOn(api, "resultIdentity").mockResolvedValue(sheet as never);
    const decide = vi.spyOn(api, "decideResult").mockResolvedValue({ ...frameA, status: "approved" } as never);
    renderApp(<ScenePage projectId={PROJECT} blockId={B7} />);
    const card = await screen.findByTestId("scene-frame-inicio");
    const compares = await within(card).findAllByTestId("identity-compare");
    // No cartão do Quadro A: o quadro e as referências, lado a lado; personagem sem imagem aprovada aparece assim.
    const shown = compares[0]!;
    expect(within(shown).getByAltText("Quadro gerado")).toHaveAttribute("src", "/api/flow-results/q1/content");
    expect(within(shown).getByAltText("Referência aprovada de Seu Abacaxi")).toHaveAttribute("src", "/api/assets/a-abx/content");
    expect(within(shown).getByText("Sem imagem aprovada: confira pela ficha.")).toBeInTheDocument();
    expect(shown).toHaveTextContent("não aprovado agora");
    // Na decisão (tentativa a revisar): sem ok/falha + nota de todos, nem aprovar nem uso provisório.
    const decision = within(card).getByTestId("review-decision");
    await user.type(within(decision).getByLabelText(/Nota da decisão/), "quadro A da C03");
    const provisional = within(decision).getByRole("button", { name: "Autorizar uso provisório" });
    expect(provisional).toBeDisabled();
    expect(within(decision).getByTestId("review-approval-block")).toHaveTextContent("Seu Abacaxi, Limão");
    await user.selectOptions(within(card).getByLabelText("Identidade de Seu Abacaxi"), "ok");
    await user.type(within(card).getByLabelText("Nota da identidade de Seu Abacaxi"), "coroa alta, terno azul");
    expect(provisional).toBeDisabled();
    await user.selectOptions(within(card).getByLabelText("Identidade de Limão"), "ok");
    await user.type(within(card).getByLabelText("Nota da identidade de Limão"), "limão verde, camisa cinza");
    expect(provisional).toBeEnabled();
    await user.click(provisional);
    await waitFor(() =>
      expect(decide).toHaveBeenCalledWith("q1", 1, "provisional", {
        note: "quadro A da C03",
        identity: [
          { entity_id: "abacaxi", status: "ok", note: "coroa alta, terno azul" },
          { entity_id: "limao", status: "ok", note: "limão verde, camisa cinza" },
        ],
      }),
    );
  });
});
