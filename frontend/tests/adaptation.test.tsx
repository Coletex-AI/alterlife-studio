// Etapa 2 na interface: abas do estúdio, biblioteca e prompts revisáveis (com a API simulada).
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api, ApiError } from "../src/api/client";
import type {
  AdaptationOverview,
  CastMember,
  EntityView,
  LibraryView,
  PromptView,
  PromptsBoard,
  ProposalView,
  ReviewInfo,
  ReviewState,
} from "../src/api/types";
import { Library } from "../src/pages/Library";
import { Prompts } from "../src/pages/Prompts";
import { Workbench } from "../src/pages/Workbench";
import { diagnostics, workspace } from "./fixtures";
import { answerDialog, renderApp, renderStudio, toastText } from "./render";

const PROJECT = "11111111-1111-4111-8111-111111111111";
const NOW = "2026-10-01T12:00:00.000Z";
const review = (state: ReviewState = "draft", extra: Partial<ReviewInfo> = {}): ReviewInfo => ({
  state,
  last_decision: null,
  approved_revision: null,
  ...extra,
});
const zero = (): Record<ReviewState, number> => ({ draft: 0, needs_review: 0, approved: 0, rejected: 0, stale: 0 });

function entity(extra: Partial<EntityView> = {}): EntityView {
  return {
    id: "e1",
    project_id: PROJECT,
    kind: "character",
    name: "6 verde",
    identity_spec: "Boneco verde, olhos grandes.",
    style_spec: "3D suave.",
    notes: "",
    origin: "user",
    suggestion_key: null,
    revision: 1,
    review: review(),
    variants: [],
    references: [],
    blocks: [],
    created_at: NOW,
    updated_at: NOW,
    ...extra,
  };
}

function library(entities: EntityView[], extra: Partial<LibraryView> = {}): LibraryView {
  const counts = zero();
  for (const e of entities) counts[e.review.state] += 1;
  return { project_id: PROJECT, entities, counts, suggestions_available: false, ...extra };
}

function member(extra: Partial<CastMember> = {}): CastMember {
  return {
    entity_id: "e1",
    kind: "character",
    name: "6 verde",
    entity_revision: 2,
    entity_state: "approved",
    variant_id: null,
    variant_name: null,
    variant_revision: null,
    variant_state: null,
    references: [],
    ...extra,
  };
}

function prompt(extra: Partial<PromptView> = {}): PromptView {
  return {
    id: "p1",
    project_id: PROJECT,
    block_id: "b1",
    revision: 2,
    fields: {
      identity: "6 verde: boneco verde.",
      style: "3D suave.",
      composition: "Vertical 9:16.",
      action: "Ele acena.",
      camera: "",
      continuity: "",
      negatives: "texto na tela",
      planned_duration_us: 4_000_000,
    },
    text: "Bloco 01 — Bloco 1\nIdentidade: 6 verde: boneco verde.",
    dependencies: {
      block_id: "b1",
      block_revision: 1,
      block_position: 1,
      block_title: "Bloco 1",
      block_start_us: 0,
      block_end_us: 4_000_000,
      cast: [
        { entity_id: "e1", entity_revision: 1, entity_kind: "character", entity_name: "6 verde", variant_id: null, variant_revision: null, variant_name: null, references: [] },
      ],
      composition_frame_id: "f1",
    },
    changes: [],
    blockers: [],
    can_approve: true,
    review: review("needs_review"),
    provenance: { method: "template", human_fields: [] },
    pending_proposals: 0,
    created_at: NOW,
    updated_at: NOW,
    ...extra,
  };
}

function board(first: PromptView | null, cast: CastMember[] = [member()]): PromptsBoard {
  const counts = zero();
  if (first) counts[first.review.state] += 1;
  return {
    project_id: PROJECT,
    entries: [
      { block_id: "b1", position: 1, revision: 1, cast, prompt: first },
      { block_id: "b2", position: 2, revision: 1, cast: [], prompt: null },
      { block_id: "b3", position: 3, revision: 1, cast: [], prompt: null },
    ],
    counts,
    without_prompt: first ? 2 : 3,
    pending_proposals: first?.pending_proposals ?? 0,
    orphans: [],
  };
}

function overview(extra: Partial<AdaptationOverview["library"]> = {}, prompts: Partial<AdaptationOverview["prompts"]> = {}): AdaptationOverview {
  return {
    project_id: PROJECT,
    library: { items: 2, counts: zero(), pending: 3, stale: 0, suggestions_available: false, ...extra },
    prompts: { blocks: 3, counts: { ...zero(), approved: 1, stale: 1 }, without_prompt: 1, pending_proposals: 2, ...prompts },
  };
}

function mockPromptsApi(first: PromptView | null, proposals: ProposalView[] = [], cast?: CastMember[]) {
  vi.spyOn(api, "promptsBoard").mockResolvedValue(board(first, cast));
  vi.spyOn(api, "listProposals").mockResolvedValue(proposals);
  vi.spyOn(api, "getLibrary").mockResolvedValue(library([entity({ revision: 2, review: review("approved") })]));
}

function renderPrompts(onChanged = vi.fn()) {
  return renderStudio(
    <Prompts workspace={workspace()} selectedBlockId="b1" onSelectBlock={vi.fn()} onDirtyChange={vi.fn()} onChanged={onChanged} />,
  );
}

// ------------------------------------------------------------------ estúdio

describe("abas da etapa 2 no estúdio", () => {
  it("mostram pendências da biblioteca, prompts desatualizados e propostas", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "diagnostics").mockResolvedValue(diagnostics());
    vi.spyOn(api, "getProject").mockResolvedValue(workspace());
    vi.spyOn(api, "adaptationOverview").mockResolvedValue(overview());
    vi.spyOn(api, "getLibrary").mockResolvedValue(library([entity()]));
    renderApp(<Workbench projectId={PROJECT} />);
    expect(await screen.findByRole("tab", { name: "Biblioteca 3 pendentes" })).toBeInTheDocument();
    const prompts = screen.getByRole("tab", { name: /^Prompts/ });
    expect(prompts).toHaveTextContent("1 desatualizado(s)");
    expect(prompts).toHaveTextContent("2 propostas");
    expect(prompts).toHaveTextContent("2 pendentes");
    // A faixa mostra só números e ícones abaixo de 1440 px; o nome lido pelo leitor de tela continua completo.
    expect(prompts).toHaveAccessibleName("Prompts 1 desatualizado(s) 2 propostas 2 pendentes");
    expect(screen.getByRole("tab", { name: "Histórico do projeto" })).toBeInTheDocument();
    await user.click(screen.getByRole("tab", { name: "Biblioteca 3 pendentes" }));
    expect(await screen.findByRole("heading", { name: /6 verde/ })).toBeInTheDocument();
  });

  it("biblioteca vazia aparece como vazia, sem contar pendências", async () => {
    vi.spyOn(api, "diagnostics").mockResolvedValue(diagnostics());
    vi.spyOn(api, "getProject").mockResolvedValue(workspace());
    vi.spyOn(api, "adaptationOverview").mockResolvedValue(overview({ items: 0, pending: 0 }));
    renderApp(<Workbench projectId={PROJECT} />);
    expect(await screen.findByRole("tab", { name: "Biblioteca vazia" })).toBeInTheDocument();
  });
});

// ------------------------------------------------------------------ biblioteca

describe("biblioteca", () => {
  it("cria um item em rascunho com tipo, nome, identidade e estilo", async () => {
    const user = userEvent.setup();
    const created = entity({ id: "e9", name: "7 dourado", identity_spec: "Boneco dourado." });
    vi.spyOn(api, "getLibrary").mockResolvedValueOnce(library([])).mockResolvedValue(library([created]));
    const create = vi.spyOn(api, "createEntity").mockResolvedValue(created);
    const changed = vi.fn();
    renderApp(<Library workspace={workspace()} onDirtyChange={vi.fn()} onChanged={changed} />);
    await user.click(await screen.findByRole("button", { name: "Criar o primeiro item" }));
    await user.type(screen.getByRole("textbox", { name: "Nome" }), "7 dourado");
    await user.type(screen.getByRole("textbox", { name: /^Identidade/ }), "Boneco dourado.");
    await user.click(screen.getByRole("button", { name: "Criar em rascunho" }));
    expect(create).toHaveBeenCalledWith(PROJECT, { kind: "character", name: "7 dourado", identity_spec: "Boneco dourado.", style_spec: "" });
    expect(await screen.findByRole("heading", { name: /7 dourado/ })).toBeInTheDocument();
    expect(toastText()).toContain("Personagem “7 dourado” criado em rascunho.");
    expect(changed).toHaveBeenCalled();
  });

  it("sem identidade o item não pode ser aprovado; editar avisa sobre prompts dependentes", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "getLibrary").mockResolvedValue(library([entity({ identity_spec: "" })]));
    const decide = vi.spyOn(api, "decide");
    const dirty = vi.fn();
    renderApp(<Library workspace={workspace()} onDirtyChange={dirty} onChanged={vi.fn()} />);
    const card = await screen.findByRole("region", { name: /Revisão humana: Personagem “6 verde”/ });
    expect(within(card).getByRole("button", { name: "Aprovar revisão 1" })).toBeDisabled();
    expect(within(card).getByTestId("review-blockers")).toHaveTextContent("Descreva a identidade do item e salve.");
    await user.type(screen.getByRole("textbox", { name: /^Identidade/ }), "Verde.");
    expect(screen.getByText(/prompts que usam este item e já estavam aprovados ficam com a aprovação desatualizada/)).toBeInTheDocument();
    expect(dirty).toHaveBeenLastCalledWith(true);
    expect(within(card).getByText(/Salve ou descarte as alterações antes de decidir/)).toBeInTheDocument();
    expect(decide).not.toHaveBeenCalled();
  });

  it("aprova a revisão exata do item", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "getLibrary").mockResolvedValue(library([entity({ revision: 3 })]));
    const decide = vi.spyOn(api, "decide").mockResolvedValue({
      recorded: true,
      decision: { id: "d1", decision: "approved", subject_revision: 3, actor_kind: "human", actor_name: "Revisor", created_at: NOW },
      review: review("approved"),
    });
    renderApp(<Library workspace={workspace()} onDirtyChange={vi.fn()} onChanged={vi.fn()} />);
    await user.click(await screen.findByRole("button", { name: "Aprovar revisão 3" }));
    expect(decide).toHaveBeenCalledWith({ subject_type: "library_entity", subject_id: "e1", subject_revision: 3, decision: "approved", note: undefined });
  });

  it("acrescenta só as sugestões escolhidas, como rascunho", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "getLibrary").mockResolvedValue(library([], { suggestions_available: true }));
    const items = (copoAdded: boolean) => [
      { key: "cartaz", kind: "prop" as const, name: "Cartaz", identity_spec: "Cartaz SLIM 6.", style_spec: "", notes: "", variants: [], block_labels: ["03"], already_added: false },
      { key: "copo", kind: "prop" as const, name: "Copo", identity_spec: "Copo de vidro.", style_spec: "", notes: "", variants: [], block_labels: ["05"], already_added: copoAdded },
      { key: "6-verde", kind: "character" as const, name: "6 verde", identity_spec: "", style_spec: "", notes: "", variants: [], block_labels: [], already_added: true },
    ];
    vi.spyOn(api, "pilotSuggestions")
      .mockResolvedValueOnce({ available: true, items: items(false) })
      .mockResolvedValue({ available: true, items: items(true) });
    const apply = vi.spyOn(api, "applySuggestions").mockResolvedValue({ created: [entity({ id: "e5", name: "Copo", kind: "prop" })], skipped: [], links_created: 1, missing_block_labels: [] });
    renderApp(<Library workspace={workspace()} onDirtyChange={vi.fn()} onChanged={vi.fn()} />);
    await user.click(await screen.findByText(/Sugestões do piloto:/));
    expect(screen.queryByText("Copo de vidro.")).toBeInTheDocument();
    expect(screen.queryByRole("checkbox", { name: /6 verde/ })).not.toBeInTheDocument();
    await user.click(screen.getByRole("checkbox", { name: /Copo/ }));
    await user.click(screen.getByRole("button", { name: /Acrescentar 1 como rascunho/ }));
    expect(apply).toHaveBeenCalledWith(PROJECT, ["copo"], true);
    await waitFor(() => expect(toastText()).toContain("1 sugestão(ões) acrescentada(s) como rascunho"));
    // A lista se atualiza: o que já entrou na biblioteca não aparece mais para escolher.
    await waitFor(() => expect(screen.queryByRole("checkbox", { name: /Copo/ })).not.toBeInTheDocument());
    expect(screen.getByText(/Sugestões do piloto:/).parentElement).toHaveTextContent("1 itens descritos");
  });

  it("recusa imagem que não é PNG, JPEG nem WebP sem enviar", async () => {
    const user = userEvent.setup({ applyAccept: false });
    vi.spyOn(api, "getLibrary").mockResolvedValue(library([entity()]));
    const upload = vi.spyOn(api, "uploadImage");
    const { container } = renderApp(<Library workspace={workspace()} onDirtyChange={vi.fn()} onChanged={vi.fn()} />);
    await screen.findByRole("heading", { name: /6 verde/ });
    const input = container.querySelector<HTMLInputElement>(".reference-upload input[type=file]");
    expect(input).not.toBeNull();
    await user.upload(input!, new File(["<svg/>"], "desenho.svg", { type: "image/svg+xml" }));
    expect(await screen.findByText(/não é PNG, JPEG nem WebP/)).toBeInTheDocument();
    expect(upload).not.toHaveBeenCalled();
  });
});

// ------------------------------------------------------------------ prompts

describe("prompts", () => {
  it("bloco sem prompt cria o rascunho com a revisão do bloco e as versões exatas do elenco", async () => {
    const user = userEvent.setup();
    mockPromptsApi(null);
    const create = vi.spyOn(api, "createPrompt").mockResolvedValue(prompt({ revision: 1 }));
    renderPrompts();
    await user.click(await screen.findByRole("button", { name: "Criar rascunho do prompt" }));
    expect(create).toHaveBeenCalledWith("b1", {
      expected_block_revision: 1,
      entity_versions: [{ entity_id: "e1", entity_revision: 2, variant_id: null, variant_revision: null }],
    });
  });

  it("separa o frame do vídeo original das imagens da adaptação", async () => {
    mockPromptsApi(prompt(), [], [member({ references: [{ id: "r1", asset_id: "a1", revision: 1, state: "approved", caption: "frente" }] })]);
    renderPrompts();
    const guides = await screen.findByRole("region", { name: "Guias visuais" });
    expect(within(guides).getByRole("img", { name: "Frame do vídeo original no bloco 01" })).toHaveAttribute("src", "/api/assets/f1/content");
    expect(within(guides).getByRole("img", { name: "frente" })).toHaveAttribute("src", "/api/assets/a1/content");
    expect(within(guides).getByText("vídeo original")).toBeInTheDocument();
    expect(within(guides).getByText("adaptação")).toBeInTheDocument();
  });

  it("prompt desatualizado explica o que mudou e só atualiza quando o usuário escolhe", async () => {
    const user = userEvent.setup();
    const stale = prompt({
      review: review("stale", { approved_revision: 2 }),
      // Mesmo formato do servidor: o nome vem em label; message só diz o que aconteceu.
      changes: [{ kind: "entity", subject_id: "e1", label: "Personagem “6 verde”", recorded_revision: 1, current_revision: 2, message: "mudou da revisão 1 para a 2" }],
      blockers: [{ kind: "dependencies", label: "dependências", message: "Use as versões atuais antes de aprovar." }],
      can_approve: false,
    });
    mockPromptsApi(stale);
    const refresh = vi.spyOn(api, "refreshPrompt").mockResolvedValue(prompt({ revision: 3 }));
    renderPrompts();
    const changes = await screen.findByTestId("prompt-changes");
    expect(changes).toHaveTextContent("Personagem “6 verde”: mudou da revisão 1 para a 2");
    // A revisão aprovada é a atual: o que mudou foi algo que ela usa (não “revisão 2 → revisão 2”).
    expect(screen.getByText("Aprovação desatualizada: a revisão 2 foi aprovada, mas algo que ela usa mudou depois.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Aprovar revisão 2" })).toBeDisabled();
    expect(screen.getByTestId("review-blockers")).toHaveTextContent("Use as versões atuais antes de aprovar.");
    expect(refresh).not.toHaveBeenCalled();
    await user.click(within(changes).getByRole("button", { name: "Usar as versões atuais e manter o texto" }));
    expect(refresh).toHaveBeenCalledWith("p1", {
      expected_revision: 2,
      expected_block_revision: 1,
      entity_versions: [{ entity_id: "e1", entity_revision: 2, variant_id: null, variant_revision: null }],
      mode: "keep_fields",
    });
  });

  it("refazer pelo modelo pede confirmação", async () => {
    const user = userEvent.setup();
    mockPromptsApi(prompt({ changes: [{ kind: "block", label: "Bloco 01", recorded_revision: 1, current_revision: 2, message: "mudou da revisão 1 para a 2 no storyboard" }] }));
    const refresh = vi.spyOn(api, "refreshPrompt").mockResolvedValue(prompt({ revision: 3 }));
    renderPrompts();
    await user.click(await screen.findByRole("button", { name: "Refazer pelo modelo…" }));
    await answerDialog(user, "Cancelar");
    expect(refresh).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: "Refazer pelo modelo…" }));
    await answerDialog(user, "Refazer pelo modelo");
    expect(refresh).toHaveBeenCalledWith("p1", expect.objectContaining({ mode: "regenerate" }));
  });

  it("salva só os campos alterados, com a revisão esperada, e valida a duração", async () => {
    const user = userEvent.setup();
    mockPromptsApi(prompt());
    const update = vi.spyOn(api, "updatePrompt").mockResolvedValue(prompt({ revision: 3 }));
    renderPrompts();
    const camera = await screen.findByRole("textbox", { name: /^Câmera/ });
    await user.type(camera, "Plano médio, câmera parada.");
    const duration = screen.getByRole("textbox", { name: /^Duração planejada/ });
    await user.clear(duration);
    await user.type(duration, "abc");
    expect(screen.getByText("Duração planejada: use segundos entre 0,1 e 600.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^Salvar/ })).toBeDisabled();
    await user.clear(duration);
    await user.type(duration, "3,5");
    await user.click(screen.getByRole("button", { name: /^Salvar/ }));
    expect(update).toHaveBeenCalledWith("p1", 2, { camera: "Plano médio, câmera parada.", planned_duration_us: 3_500_000 });
  });

  it("proposta do agente: compara campo a campo e aceita só os escolhidos, sem aprovar", async () => {
    const user = userEvent.setup();
    const proposal: ProposalView = {
      id: "q1",
      import_id: "imp1",
      prompt_id: "p1",
      block_id: "b1",
      base_revision: 1,
      current_revision: 2,
      based_on_old_revision: true,
      fields: { camera: "Travelling lento.", style: "3D suave.", action: "Ele acena e sorri." },
      differences: ["camera", "action"],
      rationale: "Mais movimento.",
      status: "pending",
      agent: "Claude",
      file_name: "proposta.json",
      imported_at: NOW,
    };
    mockPromptsApi(prompt({ pending_proposals: 1 }), [proposal]);
    const accept = vi.spyOn(api, "acceptProposal").mockResolvedValue(prompt({ revision: 3, review: review("draft") }));
    const decide = vi.spyOn(api, "decide");
    renderPrompts();
    const card = await screen.findByTestId("proposal");
    expect(card).toHaveTextContent("O agente leu a revisão 1; o prompt agora está na revisão 2.");
    expect(within(card).getByRole("checkbox", { name: "Aceitar Estilo" })).toBeDisabled();
    expect(within(card).getByRole("checkbox", { name: "Aceitar Câmera" })).toBeChecked();
    await user.click(within(card).getByRole("checkbox", { name: "Aceitar Ação" }));
    await user.click(within(card).getByRole("button", { name: /Aceitar 1 campo/ }));
    expect(accept).toHaveBeenCalledWith("q1", 2, ["camera"]);
    expect(decide).not.toHaveBeenCalled();
    await waitFor(() => expect(toastText()).toContain("em rascunho"));
  });

  it("proposta inválida: mostra os erros e avisa que nada foi gravado", async () => {
    const user = userEvent.setup();
    mockPromptsApi(prompt());
    vi.spyOn(api, "importProposal").mockRejectedValue(
      new ApiError(422, "invalid_proposal", "A proposta não segue o formato.", { errors: ["proposals.0.fields.camera: texto esperado"] }),
    );
    const { container } = renderPrompts();
    await screen.findByRole("region", { name: "Prompt do bloco 01" });
    const input = container.querySelector<HTMLInputElement>('input[type=file][accept*="json"]');
    await user.upload(input!, new File(['{"format":"x"}'], "proposta.json", { type: "application/json" }));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Proposta recusada: nada foi gravado.");
    expect(alert).toHaveTextContent("proposals.0.fields.camera: texto esperado");
  });

  it("muda o elenco do bloco e avisa que o prompt aprovado fica desatualizado", async () => {
    const user = userEvent.setup();
    mockPromptsApi(prompt({ review: review("approved") }));
    const setCast = vi.spyOn(api, "setBlockCast").mockResolvedValue({ block_id: "b1", members: [] });
    renderPrompts();
    await user.click(await screen.findByRole("button", { name: "Editar elenco" }));
    await user.click(screen.getByRole("button", { name: "Tirar 6 verde do elenco" }));
    expect(screen.getByText(/a aprovação fica desatualizada ao salvar o elenco/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Salvar elenco" }));
    expect(setCast).toHaveBeenCalledWith("b1", []);
  });
});
