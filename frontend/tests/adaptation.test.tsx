// Etapa 2 (refino): páginas Biblioteca e Prompts do projeto, percurso guiado e conservação dos dados (API simulada).
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api, ApiError } from "../src/api/client";
import type { PendingDecisions, PendingItem } from "../src/api/caixa";
import type {
  AdaptationOverview,
  CastMember,
  EntityView,
  LibraryView,
  PilotSuggestionsView,
  PromptView,
  PromptsBoard,
  ProposalView,
  ReviewInfo,
  ReviewState,
  Workspace,
} from "../src/api/types";
import { parseHash, paths } from "../src/navigation";
import { LibraryPage } from "../src/pages/library/LibraryPage";
import { missingParts, nextStep } from "../src/pages/library/model";
import { PromptsPage } from "../src/pages/prompts/PromptsPage";
import { Workbench } from "../src/pages/Workbench";
import { block, diagnostics, workspace } from "./fixtures";
import { answerDialog, renderApp, renderStudio, toastText } from "./render";

const PROJECT = "11111111-1111-4111-8111-111111111111";
const ENTITY = "22222222-2222-4222-8222-222222222222";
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
    id: ENTITY,
    project_id: PROJECT,
    kind: "character",
    name: "Rosinha",
    identity_spec: "Menina de 8 anos, cabelo cacheado, laço amarelo.",
    style_spec: "Desenho 2D, cores quentes.",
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

function library(entities: EntityView[]): LibraryView {
  const counts = zero();
  for (const e of entities) counts[e.review.state] += 1;
  return { project_id: PROJECT, entities, counts, suggestions_available: false };
}

const NOT_PILOT: PilotSuggestionsView = { available: false, reason: "não é o piloto", items: [], example: null };
const PILOT: PilotSuggestionsView = {
  available: true,
  items: [
    {
      key: "6-verde",
      kind: "character",
      name: "6 verde",
      identity_spec: "Figura verde em forma de 6.",
      style_spec: "",
      notes: "",
      variants: [{ key: "antes", name: "Antes da transformação", variant_spec: "" }],
      block_labels: ["01"],
      already_added: false,
    },
    { key: "copo", kind: "prop", name: "Copo da bebida", identity_spec: "Copo de vidro.", style_spec: "", notes: "", variants: [], block_labels: ["06"], already_added: false },
  ],
  example: {
    entity_key: "6-verde",
    frames: [
      { label: "Antes, na história original", time_us: 40_000_000, file_name: "frame_021_040.000.jpg", asset_id: "fa", availability: "available" },
      { label: "Depois, na história original", time_us: 52_000_000, file_name: "frame_027_052.000.jpg", asset_id: null, availability: "missing" },
    ],
  },
};

function overview(): AdaptationOverview {
  return {
    project_id: PROJECT,
    library: { items: 1, counts: zero(), pending: 1, stale: 0, suggestions_available: false },
    prompts: { blocks: 3, counts: zero(), without_prompt: 3, pending_proposals: 0 },
  };
}

function mockLibrary(entities: EntityView[], suggestions: PilotSuggestionsView = NOT_PILOT, ws: Workspace = workspace()) {
  vi.spyOn(api, "getProject").mockResolvedValue(ws);
  vi.spyOn(api, "adaptationOverview").mockResolvedValue(overview());
  vi.spyOn(api, "pilotSuggestions").mockResolvedValue(suggestions);
  return vi.spyOn(api, "getLibrary").mockResolvedValue(library(entities));
}

// ------------------------------------------------------------------ endereços

describe("páginas do projeto: endereços", () => {
  it("o endereço antigo do projeto continua abrindo o Estúdio; cada página tem o seu", () => {
    expect(parseHash(`#/projeto/${PROJECT}`)).toEqual({ page: "project", projectId: PROJECT, area: "estudio", blockId: undefined });
    expect(parseHash(`#/projeto/${PROJECT}?bloco=${ENTITY}`)).toMatchObject({ area: "estudio", blockId: ENTITY });
    expect(parseHash(paths.library(PROJECT))).toMatchObject({ area: "biblioteca", entityId: undefined, newKind: undefined });
    expect(parseHash(paths.libraryItem(PROJECT, ENTITY, "cenas"))).toMatchObject({ area: "biblioteca", entityId: ENTITY, step: "cenas" });
    expect(parseHash(paths.libraryNew(PROJECT, "prop"))).toMatchObject({ area: "biblioteca", newKind: "prop" });
    expect(parseHash(`#/projeto/${PROJECT}/biblioteca/${ENTITY}?passo=qualquer`)).toMatchObject({ step: undefined });
    expect(parseHash(paths.prompts(PROJECT, ENTITY))).toMatchObject({ area: "prompts", blockId: ENTITY });
    expect(parseHash("#/projeto/nao-e-id/biblioteca")).toEqual({ page: "projects" });
  });

  it("o Estúdio mostra a navegação do projeto e não tem mais as abas Biblioteca e Prompts", async () => {
    vi.spyOn(api, "diagnostics").mockResolvedValue(diagnostics());
    vi.spyOn(api, "getProject").mockResolvedValue(workspace());
    vi.spyOn(api, "adaptationOverview").mockResolvedValue(overview());
    renderApp(<Workbench projectId={PROJECT} initialBlockId="b2" />);
    const nav = await screen.findByRole("navigation", { name: "Páginas do projeto" });
    expect(within(nav).getByRole("link", { name: /^Estúdio/ })).toHaveAttribute("aria-current", "page");
    await userEvent.setup().click(nav.querySelector("summary")!);
    expect(await within(nav).findByRole("link", { name: "Biblioteca 1 pendente" })).toHaveAttribute("href", `#/projeto/${PROJECT}/biblioteca`);
    // A cena aberta passa para os Prompts.
    expect(within(nav).getByRole("link", { name: /^Prompts/ })).toHaveAttribute("href", `#/projeto/${PROJECT}/prompts/b2`);
    const tabs = within(screen.getByRole("tablist", { name: "Áreas de revisão" })).getAllByRole("tab");
    expect(tabs.map((t) => t.textContent?.replace(/\s*\d+.*$/, "").trim())).toEqual(["Storyboard", "Transcrição", "Sons fora das falas", "Direção notas por voz ou texto", "Histórico do projeto"]);
    expect(screen.getByTestId("block-item-2")).toHaveAttribute("aria-selected", "true");
  });
});

// ------------------------------------------------------------------ regras do percurso

describe("biblioteca: próximo passo e o que falta", () => {
  it("uma aparência basta: não exige variante, transformação nem cena num projeto sem cenas", () => {
    const one = entity({ review: review("approved") });
    expect(missingParts(one, false)).toEqual([]);
    expect(nextStep(one, false)).toEqual({ step: "conferir", label: "Pronto para os prompts", done: true });
    // Com cenas no projeto, ligar às cenas é o próximo passo (não uma aparência a mais).
    expect(nextStep(one, true)).toMatchObject({ step: "cenas", label: "Escolher as cenas" });
  });

  it("sem identidade começa por “Quem é”; desatualizado pede nova aprovação", () => {
    expect(nextStep(entity({ identity_spec: "" }), true)).toMatchObject({ step: "quem" });
    const stale = entity({ review: review("stale"), blocks: [{ block_id: "b1", position: 1, title: "Bloco 1", variant_id: null }] });
    expect(nextStep(stale, true)).toMatchObject({ step: "conferir", label: "Revisar e aprovar de novo" });
  });
});

// ------------------------------------------------------------------ página da biblioteca

describe("biblioteca: início", () => {
  it("projeto novo: o primeiro passo é claro e não há exemplo do piloto", async () => {
    mockLibrary([]);
    renderApp(<LibraryPage projectId={PROJECT} />);
    expect(await screen.findByRole("heading", { name: "Por onde começar" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Criar meu personagem" })).toBeInTheDocument();
    expect(screen.queryByText("Usar o exemplo do piloto")).not.toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Como funciona o cadastro" })).toHaveTextContent("Quem é");
  });

  it("piloto: o exemplo é um caminho escolhido, fechado por padrão, e nada entra sem clique", async () => {
    const user = userEvent.setup();
    mockLibrary([], PILOT);
    const apply = vi.spyOn(api, "applySuggestions").mockResolvedValue({ created: [], skipped: [], links_created: 0, missing_block_labels: [] });
    renderApp(<LibraryPage projectId={PROJECT} />);
    const open = await screen.findByRole("button", { name: "Ver o exemplo do piloto" });
    expect(screen.queryByRole("region", { name: "Entenda este exemplo" })).not.toBeInTheDocument();
    await user.click(open);
    const example = screen.getByRole("region", { name: "Entenda este exemplo" });
    // Frames da referência pela rota de assets, rotulados como tal; o ausente diz que falta.
    expect(within(example).getByRole("img", { name: /Antes, na história original: frame do vídeo de referência em 40 s/ })).toHaveAttribute(
      "src",
      "/api/assets/fa/content",
    );
    expect(within(example).getByRole("img", { name: "Depois, na história original: frame ausente" })).toBeInTheDocument();
    expect(example).toHaveTextContent("você pode manter essas duas aparências, criar outras ou usar só uma");
    expect(example).toHaveTextContent("Não foram geradas nem aprovadas");
    expect(screen.getByRole("checkbox", { name: /6 verde/ })).not.toBeChecked();
    expect(apply).not.toHaveBeenCalled();
    await user.click(screen.getByRole("checkbox", { name: /Copo da bebida/ }));
    await user.click(screen.getByRole("button", { name: /Acrescentar 1 como rascunho/ }));
    expect(apply).toHaveBeenCalledWith(PROJECT, ["copo"], true);
  });

  it("cartões com imagem ou a falta dela, próximo passo e filtros por tipo", async () => {
    const user = userEvent.setup();
    const prop = entity({ id: "33333333-3333-4333-8333-333333333333", kind: "prop", name: "Caneca azul", identity_spec: "" });
    mockLibrary([entity(), prop]);
    renderApp(<LibraryPage projectId={PROJECT} />);
    const card = await screen.findByTestId("entity-card-Rosinha");
    expect(card).toHaveTextContent("Ainda sem imagem de referência");
    expect(card).toHaveTextContent("Uma aparência");
    expect(within(card).getByRole("button", { name: "Rosinha — próximo passo: Escolher as cenas" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /^Objetos/ }));
    expect(screen.queryByTestId("entity-card-Rosinha")).not.toBeInTheDocument();
    await user.click(within(screen.getByTestId("entity-card-Caneca azul")).getByRole("button", { name: /próximo passo: Descrever quem é/ }));
    expect(window.location.hash).toBe(`#/projeto/${PROJECT}/biblioteca/${prop.id}?passo=quem`);
  });

  it("itens primeiro: busca por nome ou aparência e filtro Elenco; cadastrar e importar só em Adicionar", async () => {
    const user = userEvent.setup();
    const prop = entity({ id: "33333333-3333-4333-8333-333333333333", kind: "prop", name: "Caneca azul" });
    const verao = { id: "v-verao", entity_id: ENTITY, name: "Roupa de verão", variant_spec: "", notes: "", origin: "user", revision: 1, review: review("approved"), created_at: NOW, updated_at: NOW } as const;
    mockLibrary([entity({ variants: [verao] }), prop]);
    renderApp(<LibraryPage projectId={PROJECT} />);
    await screen.findByTestId("entity-card-Rosinha");
    expect(screen.queryByRole("button", { name: "Criar meu personagem" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Importar pacote de personagem" })).not.toBeInTheDocument();

    const search = screen.getByRole("searchbox", { name: "Buscar item" });
    await user.type(search, "verao");
    expect(screen.getByTestId("entity-card-Rosinha")).toBeInTheDocument();
    expect(screen.queryByTestId("entity-card-Caneca azul")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^Objetos/ })).toHaveTextContent("Objetos 0");
    await user.clear(search);
    await user.type(search, "xícara");
    expect(screen.getByText(/Nenhum item com “xícara”/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Limpar busca" }));
    await user.click(screen.getByRole("button", { name: /^Elenco/ }));
    expect(screen.getByTestId("entity-card-Rosinha")).toBeInTheDocument();
    expect(screen.queryByTestId("entity-card-Caneca azul")).not.toBeInTheDocument();

    const add = screen.getByRole("button", { name: "Adicionar" });
    await user.click(add);
    expect(add).toHaveAttribute("aria-expanded", "true");
    const panel = screen.getByRole("region", { name: "Adicionar à Biblioteca" });
    expect(within(panel).getByRole("button", { name: "Criar meu personagem" })).toBeInTheDocument();
    expect(within(panel).getByRole("button", { name: "Importar pacote de personagem" })).toBeInTheDocument();
    expect(within(panel).getByLabelText("Enviar imagem e preencher")).toBeInTheDocument();
    await user.click(within(panel).getByRole("button", { name: "Novo objeto" }));
    expect(window.location.hash).toBe(paths.libraryNew(PROJECT, "prop"));
  });

  it("cada item diz o que espera em Para aprovar e leva à lista filtrada; o resto continua em “Falta aprovar”", async () => {
    const asset = { id: "a1", kind: "reference_image", file_name: "f.png", mime_type: "image/png", sha256: "x", size_bytes: 1, availability: "available", created_at: NOW } as const;
    const ref = (id: string) => ({ id, entity_id: ENTITY, caption: id, asset: { ...asset, id: `asset-${id}` }, revision: 1, review: review("needs_review"), created_at: NOW, updated_at: NOW });
    const variant = { id: "v1", entity_id: ENTITY, name: "Gala", variant_spec: "", notes: "", origin: "user", revision: 1, review: review(), created_at: NOW, updated_at: NOW } as const;
    mockLibrary([entity({ name: "Jonny", references: [ref("r1"), ref("r2"), ref("r3")], variants: [variant] }), entity({ id: "44444444-4444-4444-8444-444444444444", name: "Nilo" })]);
    const pending = (subject_id: string, kind: "biblioteca" | "ficha_influencer", subject_type: NonNullable<PendingItem["action"]>["subject_type"]): PendingItem => ({
      key: `influencer:${subject_id}`, source: "influencer", title: "Imagem de Jonny", detail: null, project_id: PROJECT, project_name: "Influencers", episode: null,
      since: NOW, requested_by: null, decider: "pessoa", decider_label: "Pessoa (Coletex)", open: "influencer", open_label: "Ficha de Jonny", count: null,
      entity_id: ENTITY, entity_name: "Jonny", thumbnail_asset_id: null, action: { kind, subject_type, subject_id, revision: 1 }, waits_for: [], blockers: [],
    });
    const box: PendingDecisions = {
      today: "2026-10-12", total: 3, by_decider: { pessoa: 3 }, notes: [], decided_today: [],
      items: [pending("r1", "biblioteca", "library_reference"), pending("r2", "biblioteca", "library_reference"), pending(ENTITY, "ficha_influencer", null)],
    };
    vi.spyOn(api, "pendingDecisions").mockResolvedValue(box);
    renderApp(<LibraryPage projectId={PROJECT} />);
    const card = await screen.findByTestId("entity-card-Jonny");
    const waiting = await within(card).findByTestId("entity-waiting");
    expect(waiting).toHaveTextContent("2 imagens e a ficha esperando você");
    expect(within(waiting).getByRole("link")).toHaveAttribute("href", `#/para-aprovar?item=${ENTITY}`);
    // r3 e a aparência não estão em Para aprovar: aprovar continua no próprio item.
    expect(within(card).getByText(/Falta aprovar:/)).toHaveTextContent("Falta aprovar: 1 aparência, 1 imagem");
    expect(within(card).getByRole("link", { name: "1 aparência, 1 imagem" })).toHaveAttribute("href", paths.libraryItem(PROJECT, ENTITY, "conferir"));
    expect(within(screen.getByTestId("entity-card-Nilo")).queryByTestId("entity-waiting")).not.toBeInTheDocument();
  });
});

describe("biblioteca: percurso de um item", () => {
  it("criar personagem com uma aparência: cria em rascunho e segue para “Como aparece”, sem variante", async () => {
    const user = userEvent.setup();
    mockLibrary([]);
    const create = vi.spyOn(api, "createEntity").mockResolvedValue(entity({ id: ENTITY }));
    const addVariant = vi.spyOn(api, "addVariant");
    renderApp(<LibraryPage projectId={PROJECT} newKind="character" />);
    const next = await screen.findByRole("button", { name: "Criar e continuar" });
    expect(next).toBeDisabled();
    // O exemplo é só um placeholder: o campo começa vazio.
    expect(screen.getByRole("textbox", { name: "Quem é e o que não pode mudar" })).toHaveValue("");
    await user.type(screen.getByRole("textbox", { name: "Nome" }), "Rosinha");
    await user.type(screen.getByRole("textbox", { name: "Quem é e o que não pode mudar" }), "Menina de 8 anos.");
    await user.click(next);
    expect(create).toHaveBeenCalledWith(PROJECT, { kind: "character", name: "Rosinha", identity_spec: "Menina de 8 anos.", notes: "" });
    await waitFor(() => expect(window.location.hash).toBe(`#/projeto/${PROJECT}/biblioteca/${ENTITY}?passo=aparencia`));
    expect(addVariant).not.toHaveBeenCalled();
  });

  it("item existente: editar não recria (mesmo ID, revisão esperada) e avançar não aprova", async () => {
    const user = userEvent.setup();
    mockLibrary([entity({ revision: 4 })]);
    const update = vi.spyOn(api, "updateEntity").mockResolvedValue(entity({ revision: 5, name: "Rosa" }));
    const create = vi.spyOn(api, "createEntity");
    const decide = vi.spyOn(api, "decide");
    renderApp(<LibraryPage projectId={PROJECT} entityId={ENTITY} step="quem" />);
    const name = await screen.findByRole("textbox", { name: "Nome" });
    await waitFor(() => expect(name).toHaveValue("Rosinha"));
    await user.clear(name);
    await user.type(name, "Rosa");
    await user.click(screen.getByRole("button", { name: "Salvar e continuar" }));
    expect(update).toHaveBeenCalledWith(ENTITY, 4, { name: "Rosa" });
    expect(create).not.toHaveBeenCalled();
    expect(decide).not.toHaveBeenCalled();
    await waitFor(() => expect(window.location.hash).toBe(`#/projeto/${PROJECT}/biblioteca/${ENTITY}?passo=aparencia`));
  });

  it("“Como aparece”: uma aparência é a resposta padrão; outra aparência vira variante do mesmo item", async () => {
    const user = userEvent.setup();
    mockLibrary([entity()]);
    const addVariant = vi.spyOn(api, "addVariant").mockResolvedValue({
      id: "v1",
      entity_id: ENTITY,
      name: "de pijama",
      variant_spec: "Pijama listrado.",
      notes: "",
      origin: "user",
      revision: 1,
      review: review(),
      created_at: NOW,
      updated_at: NOW,
    });
    renderApp(<LibraryPage projectId={PROJECT} entityId={ENTITY} step="aparencia" />);
    expect(await screen.findByRole("radio", { name: "Não, uma aparência basta" })).toBeChecked();
    expect(screen.getByText("Ele tem outra aparência em alguma cena?")).toBeInTheDocument();
    expect(screen.queryByText(/transformação/i)).not.toBeInTheDocument();
    expect(screen.queryByRole("form", { name: "Nova aparência" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("radio", { name: "Sim, cadastrar outra aparência" }));
    const form = screen.getByRole("form", { name: "Nova aparência" });
    await user.type(within(form).getByRole("textbox", { name: "Nome da aparência" }), "de pijama");
    await user.type(within(form).getByRole("textbox", { name: "O que muda" }), "Pijama listrado.");
    await user.click(within(form).getByRole("button", { name: "Acrescentar aparência" }));
    expect(addVariant).toHaveBeenCalledWith(ENTITY, { name: "de pijama", variant_spec: "Pijama listrado." });
  });

  it("cenário não fala em transformação", async () => {
    mockLibrary([entity({ kind: "setting", name: "Cozinha" })]);
    renderApp(<LibraryPage projectId={PROJECT} entityId={ENTITY} step="aparencia" />);
    expect(await screen.findByText("Este cenário aparece de outro jeito em alguma cena?")).toBeInTheDocument();
    expect(screen.queryByText(/transforma/i)).not.toBeInTheDocument();
  });

  it("projeto sem cenas: explica que o vínculo vem depois e não inventa cenas", async () => {
    mockLibrary([entity()], NOT_PILOT, workspace({ blocks: [], segments: [], frames: [] }));
    const setBlocks = vi.spyOn(api, "setEntityBlocks");
    renderApp(<LibraryPage projectId={PROJECT} entityId={ENTITY} step="cenas" />);
    expect(await screen.findByText("Este projeto ainda não tem cenas.")).toBeInTheDocument();
    expect(screen.queryAllByRole("checkbox")).toHaveLength(0);
    expect(setBlocks).not.toHaveBeenCalled();
  });

  it("“Onde aparece” salva as cenas com a aparência de cada uma", async () => {
    const user = userEvent.setup();
    const variant = {
      id: "v1",
      entity_id: ENTITY,
      name: "de pijama",
      variant_spec: "Pijama.",
      notes: "",
      origin: "user" as const,
      revision: 1,
      review: review(),
      created_at: NOW,
      updated_at: NOW,
    };
    mockLibrary([entity({ variants: [variant] })]);
    const setBlocks = vi.spyOn(api, "setEntityBlocks").mockResolvedValue(entity());
    renderApp(<LibraryPage projectId={PROJECT} entityId={ENTITY} step="cenas" />);
    await user.click(await screen.findByRole("checkbox", { name: /Cena 02/ }));
    await user.selectOptions(screen.getByRole("combobox", { name: "Aparência na cena 02" }), "v1");
    await user.click(screen.getByRole("button", { name: "Salvar cenas" }));
    expect(setBlocks).toHaveBeenCalledWith(ENTITY, [{ block_id: "b2", variant_id: "v1" }]);
  });

  it("“Conferir” mostra o resumo, o que falta e leva a decisão da revisão exata a Para aprovar (12/10)", async () => {
    mockLibrary([entity({ revision: 3, blocks: [{ block_id: "b1", position: 1, title: "Bloco 1", variant_id: null }] })]);
    const decide = vi.spyOn(api, "decide").mockResolvedValue({
      recorded: true,
      decision: { id: "d1", decision: "approved", subject_revision: 3, actor_kind: "human", actor_name: "Revisor", created_at: NOW },
      review: review("approved"),
    });
    renderApp(<LibraryPage projectId={PROJECT} entityId={ENTITY} step="conferir" />);
    const summary = await screen.findByRole("region", { name: "Resumo do cadastro" });
    expect(summary).toHaveTextContent("Menina de 8 anos");
    expect(summary).toHaveTextContent("Única aparência");
    expect(summary).toHaveTextContent("Cenas 01");
    expect(summary).toHaveTextContent("Sem imagem da adaptação");
    expect(screen.getByTestId("missing")).toHaveTextContent("Aprovar o cadastro.");
    expect(screen.queryByRole("button", { name: "Aprovar revisão 3" })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Decidir em Para aprovar \(revisão 3\)/ })).toHaveAttribute("href", paths.inboxItem(ENTITY));
    expect(decide).not.toHaveBeenCalled();
    expect(screen.getByRole("link", { name: /Preparar os prompts \(a partir da cena 01\)/ })).toHaveAttribute("href", `#/projeto/${PROJECT}/prompts/b1`);
  });
});

// ------------------------------------------------------------------ prompts

function member(extra: Partial<CastMember> = {}): CastMember {
  return {
    entity_id: ENTITY,
    kind: "character",
    name: "Rosinha",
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
    speech_budget: null,
    fields: {
      identity: "Rosinha: menina de 8 anos.",
      style: "2D.",
      composition: "Vertical 9:16.",
      action: "Ela acena.",
      camera: "",
      continuity: "",
      negatives: "texto na tela",
      planned_duration_us: 4_000_000,
    },
    text: "Bloco 01 — Bloco 1\nIdentidade: Rosinha: menina de 8 anos.",
    dependencies: {
      block_id: "b1",
      block_revision: 1,
      block_position: 1,
      block_title: "Bloco 1",
      block_start_us: 0,
      block_end_us: 4_000_000,
      cast: [
        { entity_id: ENTITY, entity_revision: 1, entity_kind: "character", entity_name: "Rosinha", variant_id: null, variant_revision: null, variant_name: null, references: [] },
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

function mockPrompts(first: PromptView | null, proposals: ProposalView[] = [], cast?: CastMember[], ws: Workspace = workspace()) {
  vi.spyOn(api, "getProject").mockResolvedValue(ws);
  vi.spyOn(api, "adaptationOverview").mockResolvedValue(overview());
  vi.spyOn(api, "promptsBoard").mockResolvedValue(board(first, cast));
  vi.spyOn(api, "listProposals").mockResolvedValue(proposals);
  vi.spyOn(api, "getLibrary").mockResolvedValue(library([entity({ revision: 2, review: review("approved") })]));
}

const renderPrompts = (blockId = "b1") => renderStudio(<PromptsPage projectId={PROJECT} blockId={blockId} />);

describe("prompts: página própria e sequência", () => {
  it("cena sem prompt: um próximo passo (“Preparar prompt”) e as pendências com a ação de cada uma", async () => {
    const user = userEvent.setup();
    mockPrompts(null, [], [member({ entity_state: "needs_review", references: [{ id: "r1", asset_id: "a1", revision: 1, state: "draft", caption: "frente" }] })]);
    const create = vi.spyOn(api, "createPrompt").mockResolvedValue(prompt({ revision: 1 }));
    renderPrompts();
    const next = await screen.findByTestId("next-step");
    expect(within(next).getByRole("heading", { name: "Prepare o prompt desta cena" })).toBeInTheDocument();
    // Cena, ficha e imagem pendentes viram UM passo: a revisão em conjunto (meta de simplificação).
    expect(next).toHaveTextContent("faltam 2 para aprovar");
    expect(within(next).getAllByRole("button", { name: "Preparar prompt" })).toHaveLength(1);
    const rest = within(next).getByText("Depois disso (1)").closest("details")!;
    expect(within(rest).getByText("Revise e aprove em conjunto: cena, elenco e imagens")).toBeInTheDocument();
    expect(within(rest).getByRole("button", { name: "Ir para a revisão em conjunto" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /gerar/i })).not.toBeInTheDocument();
    await user.click(within(next).getByRole("button", { name: "Preparar prompt" }));
    expect(create).toHaveBeenCalledWith("b1", {
      expected_block_revision: 1,
      entity_versions: [{ entity_id: ENTITY, entity_revision: 2, variant_id: null, variant_revision: null }],
    });
  });

  it("a cena em português vem primeiro: frame original separado das imagens, decididas em Para aprovar", async () => {
    mockPrompts(
      prompt({ fields: { ...prompt().fields, dialogue: "Rosinha: “Oi!”", still: "Rosinha parada na porta." } }),
      [],
      [member({ references: [{ id: "r1", asset_id: "a1", revision: 3, state: "draft", caption: "frente" }] })],
    );
    const decide = vi.spyOn(api, "decide").mockResolvedValue({ decision: { subject_revision: 3 } } as never);
    renderPrompts();
    const scene = await screen.findByTestId("scene-summary");
    expect(within(scene).getByRole("img", { name: "Frame do vídeo original na cena 01" })).toHaveAttribute("src", "/api/assets/f1/content");
    expect(within(scene).getByRole("img", { name: "frente" })).toHaveAttribute("src", "/api/assets/a1/content");
    expect(within(scene).getByText("Rosinha parada na porta.")).toBeInTheDocument();
    expect(within(scene).getByTestId("scene-dialogue")).toHaveTextContent("Rosinha: “Oi!”");
    const tile = within(scene).getByTestId("ref-tile");
    expect(within(tile).getByRole("link", { name: "Na Biblioteca" })).toHaveAttribute(
      "href",
      `#/projeto/${PROJECT}/biblioteca/${ENTITY}?passo=imagens&voltar=b1`,
    );
    // A cena vem antes do texto final e da edição.
    const final = screen.getByTestId("final-texts");
    expect(scene.compareDocumentPosition(final) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(within(tile).queryByRole("button", { name: "Aprovar imagem" })).not.toBeInTheDocument();
    expect(within(tile).getByRole("link", { name: "Decidir em Para aprovar" })).toHaveAttribute("href", paths.inboxItem(ENTITY));
    expect(decide).not.toHaveBeenCalled();
  });

  it("o texto legível vem antes dos campos; seções abrem quando falta algo", async () => {
    mockPrompts(prompt());
    renderPrompts();
    const text = await screen.findByTestId("prompt-text");
    const form = screen.getByRole("form", { name: "Editar prompt" });
    expect(text.compareDocumentPosition(form) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    const scene = screen.getByText("A cena: enquadramento, ação, câmera e duração").closest("details")!;
    expect(scene).toHaveAttribute("open"); // a câmera está vazia
    expect(screen.getByText("Continuidade e o que evitar").closest("details")).not.toHaveAttribute("open");
  });

  it("prompt desatualizado explica o que mudou e só atualiza quando o usuário escolhe", async () => {
    const user = userEvent.setup();
    const stale = prompt({
      review: review("stale", { approved_revision: 2 }),
      // Mesmo formato do servidor: o nome vem em label; message só diz o que aconteceu.
      changes: [{ kind: "entity", subject_id: ENTITY, label: "Personagem “Rosinha”", recorded_revision: 1, current_revision: 2, message: "mudou da revisão 1 para a 2" }],
      blockers: [{ kind: "dependencies", label: "dependências", message: "Use as versões atuais antes de aprovar." }],
      can_approve: false,
    });
    mockPrompts(stale);
    const refresh = vi.spyOn(api, "refreshPrompt").mockResolvedValue(prompt({ revision: 3 }));
    renderPrompts();
    const next = await screen.findByTestId("next-step");
    expect(within(next).getByRole("heading", { name: "Atualize o prompt para as versões atuais da cena e da Biblioteca" })).toBeInTheDocument();
    expect(screen.getByTestId("prompt-changes")).toHaveTextContent("Personagem “Rosinha”: mudou da revisão 1 para a 2");
    expect(screen.getByText("Aprovação desatualizada: a revisão 2 foi aprovada, mas algo que ela usa mudou depois.")).toBeInTheDocument();
    // Com pendência não há decisão: o cartão lista o que falta; Para aprovar só recebe o prompt quando estiver pronto.
    expect(screen.queryByRole("button", { name: "Aprovar revisão 2" })).not.toBeInTheDocument();
    expect(screen.getByTestId("review-decide-later")).toHaveTextContent("depois a decisão aparece em Para aprovar");
    expect(refresh).not.toHaveBeenCalled();
    await user.click(within(next).getByRole("button", { name: "Usar as versões atuais e manter o texto" }));
    expect(refresh).toHaveBeenCalledWith("p1", {
      expected_revision: 2,
      expected_block_revision: 1,
      entity_versions: [{ entity_id: ENTITY, entity_revision: 2, variant_id: null, variant_revision: null }],
      mode: "keep_fields",
    });
  });

  it("tudo resolvido: o próximo passo leva a decisão do prompt a Para aprovar, com o texto final aberto", async () => {
    const ready = prompt({ fields: { ...prompt().fields, camera: "Plano médio." } });
    mockPrompts(ready, [], undefined, workspace({ blocks: [block(1, 0, 4_000_000, { review: review("approved") })] }));
    const decide = vi.spyOn(api, "decide").mockResolvedValue({ decision: { subject_revision: 2 } } as never);
    renderPrompts();
    const next = await screen.findByTestId("next-step");
    expect(within(next).getByRole("heading", { name: "Aprove o prompt (revisão 2)" })).toBeInTheDocument();
    expect(screen.getByTestId("final-texts")).toHaveAttribute("open");
    const link = within(next).getByRole("link", { name: "Decidir em Para aprovar (revisão 2)" });
    expect(link.getAttribute("href")).toMatch(/^#\/para-aprovar\?origem=prompt&pedido=p1&voltar=/);
    expect(decide).not.toHaveBeenCalled();
  });

  it("imagens por geração: limite por operação/modelo, função de cada uma, troca e essencial", async () => {
    const user = userEvent.setup();
    const refs = ["r1", "r2", "r3", "r4"].map((id, i) => ({ id, asset_id: `a${i + 1}`, revision: 1, state: "approved" as const, caption: `foto ${i + 1}` }));
    const flow = refs.map((r) => ({
      reference_id: r.id, reference_revision: 1, asset_id: r.asset_id, sha256: "ab", caption: r.caption,
      entity_id: ENTITY, entity_name: "Rosinha", entity_kind: "character" as const, role_label: "Personagem: Rosinha",
    }));
    vi.spyOn(api, "flowCapabilities").mockResolvedValue([
      { key: "imagem", operation: "image", label: "Imagem (Flow)", max_references: 3, confirmed_references: 3, note: "" },
      { key: "video-omni", operation: "video", label: "Vídeo — Omni", max_references: null, confirmed_references: 4, note: "" },
      { key: "video-veo-fast", operation: "video", label: "Vídeo — Veo Fast", max_references: null, confirmed_references: 3, note: "" },
    ]);
    // A escolha de 3 não é cortada na seleção: a quarta pode entrar; o limite é aplicado (e avisado) por operação.
    mockPrompts(prompt({ flow_references: flow.slice(0, 3), flow_references_auto: true }), [], [member({ references: refs })]);
    const set = vi.spyOn(api, "setFlowReferences").mockResolvedValue(prompt({ revision: 3 }));
    const essentials = vi.spyOn(api, "setEssentials").mockResolvedValue(prompt({ revision: 3 }));
    renderPrompts();
    const picker = await screen.findByTestId("flow-refs");
    expect(picker).toHaveTextContent("Imagens para o Flow nesta geração (3)");
    expect(within(picker).getAllByTestId("flow-ref")).toHaveLength(3);
    for (const li of within(picker).getAllByTestId("flow-ref")) expect(li).toHaveTextContent("Personagem: Rosinha");
    const caps = await within(picker).findByTestId("flow-caps");
    expect(caps).toHaveTextContent("Imagem (Flow): vão 3");
    expect(caps).toHaveTextContent("Vídeo — Omni: vão 3");
    expect(within(picker).getByText("Ficam na Biblioteca, fora desta geração (1)")).toBeInTheDocument();
    await user.click(within(picker).getByText("Ficam na Biblioteca, fora desta geração (1)"));
    await user.click(within(picker).getByRole("button", { name: "Usar nesta geração" }));
    expect(set).toHaveBeenCalledWith("p1", 2, ["r1", "r2", "r3", "r4"]);
    await user.click(within(picker).getAllByRole("button", { name: "Tirar desta geração" })[0]!);
    expect(set).toHaveBeenCalledWith("p1", 2, ["r2", "r3"]);
    await user.click(within(within(picker).getByTestId("flow-essentials")).getByRole("checkbox", { name: /Rosinha/ }));
    expect(essentials).toHaveBeenCalledWith("p1", 2, [ENTITY]);
  });

  it("com 4 imagens escolhidas, a imagem avisa quem fica de fora e o vídeo avisa acima do confirmado", async () => {
    const refs = ["r1", "r2", "r3", "r4"].map((id, i) => ({ id, asset_id: `a${i + 1}`, revision: 1, state: "approved" as const, caption: `foto ${i + 1}` }));
    const flow = refs.map((r) => ({
      reference_id: r.id, reference_revision: 1, asset_id: r.asset_id, sha256: "ab", caption: r.caption,
      entity_id: ENTITY, entity_name: "Rosinha", entity_kind: "character" as const, role_label: "Personagem: Rosinha",
    }));
    vi.spyOn(api, "flowCapabilities").mockResolvedValue([
      { key: "imagem", operation: "image", label: "Imagem (Flow)", max_references: 3, confirmed_references: 3, note: "" },
      { key: "video-omni", operation: "video", label: "Vídeo — Omni", max_references: null, confirmed_references: 4, note: "" },
      { key: "video-veo-fast", operation: "video", label: "Vídeo — Veo Fast", max_references: null, confirmed_references: 3, note: "" },
    ]);
    mockPrompts(
      prompt({ flow_references: flow, flow_references_auto: false, essential_entity_ids: [ENTITY], missing_essentials: [] }),
      [],
      [member({ references: refs })],
    );
    renderPrompts();
    const caps = await screen.findByTestId("flow-caps");
    expect(caps).toHaveTextContent("Imagem (Flow): vão 3; 1 fica(m) de fora, avisado no pacote");
    expect(caps).toHaveTextContent("Vídeo — Omni: vão 4");
    expect(caps).toHaveTextContent("Vídeo — Veo Fast: vão 4; acima das 3 já confirmadas");
    expect(within(screen.getByTestId("flow-essentials")).getByRole("checkbox", { name: /Rosinha/ })).toBeChecked();
  });

  it("prompt aprovado: o próximo passo aponta a Produção (pacote de vídeo)", async () => {
    const approved = prompt({ review: review("approved"), fields: { ...prompt().fields, camera: "Plano médio." } });
    mockPrompts(approved, [], undefined, workspace({ blocks: [block(1, 0, 4_000_000, { review: review("approved") })] }));
    renderPrompts();
    const next = await screen.findByTestId("next-step");
    expect(next).toHaveTextContent("Pronto nesta cena");
    expect(within(next).getByRole("link", { name: "Ir para a Produção" })).toHaveAttribute("href", `#/projeto/${PROJECT}/producao`);
  });

  it("preparar o texto de novo pede confirmação", async () => {
    const user = userEvent.setup();
    mockPrompts(prompt({ changes: [{ kind: "block", label: "Bloco 01", recorded_revision: 1, current_revision: 2, message: "mudou da revisão 1 para a 2 no storyboard" }] }));
    const refresh = vi.spyOn(api, "refreshPrompt").mockResolvedValue(prompt({ revision: 3 }));
    renderPrompts();
    await user.click(await screen.findByRole("button", { name: "Preparar o texto de novo…" }));
    await answerDialog(user, "Cancelar");
    expect(refresh).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: "Preparar o texto de novo…" }));
    await answerDialog(user, "Preparar de novo");
    expect(refresh).toHaveBeenCalledWith("p1", expect.objectContaining({ mode: "regenerate" }));
  });

  it("salva só os campos alterados, com a revisão esperada, e valida a duração", async () => {
    const user = userEvent.setup();
    mockPrompts(prompt());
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

  it("muda quem aparece e avisa que o prompt aprovado fica desatualizado", async () => {
    const user = userEvent.setup();
    mockPrompts(prompt({ review: review("approved") }));
    const setCast = vi.spyOn(api, "setBlockCast").mockResolvedValue({ block_id: "b1", members: [] });
    renderPrompts();
    await user.click(await screen.findByRole("button", { name: "Editar quem aparece" }));
    await user.click(screen.getByRole("button", { name: "Tirar Rosinha desta cena" }));
    expect(screen.getByText(/a aprovação fica desatualizada ao salvar/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Salvar quem aparece" }));
    expect(setCast).toHaveBeenCalledWith("b1", []);
  });
});

describe("prompts: aprimorar com um agente (à parte)", () => {
  const proposal: ProposalView = {
    id: "q1",
    import_id: "imp1",
    prompt_id: "p1",
    block_id: "b1",
    base_revision: 1,
    current_revision: 2,
    based_on_old_revision: true,
    fields: { camera: "Travelling lento.", style: "2D.", action: "Ela acena e sorri." },
    differences: ["camera", "action"],
    rationale: "Mais movimento.",
    status: "pending",
    agent: "Claude",
    file_name: "proposta.json",
    imported_at: NOW,
  };

  it("sem proposta, a seção do agente fica recolhida; pacote e importação estão nela", async () => {
    mockPrompts(prompt());
    renderPrompts();
    const section = (await screen.findByText(/Aprimorar com um agente/)).closest("details")!;
    expect(section).not.toHaveAttribute("open");
    expect(within(section).getByRole("link", { name: "Pacote para o agente (.zip)" })).toHaveAttribute(
      "href",
      `/api/projects/${PROJECT}/exports/prompt-package.zip`,
    );
    expect(screen.queryByTestId("proposals-notice")).not.toBeInTheDocument();
  });

  it("proposta pendente: avisada no topo, comparada campo a campo e aceita sem aprovar", async () => {
    const user = userEvent.setup();
    mockPrompts(prompt({ pending_proposals: 1 }), [proposal]);
    const accept = vi.spyOn(api, "acceptProposal").mockResolvedValue(prompt({ revision: 3, review: review("draft") }));
    const decide = vi.spyOn(api, "decide");
    renderPrompts();
    expect(await screen.findByTestId("proposals-notice")).toHaveTextContent("1 proposta(s) do agente aguardando comparação.");
    const card = screen.getByTestId("proposal");
    expect(card).toHaveTextContent("O agente leu a revisão 1; o prompt agora está na revisão 2.");
    expect(within(card).getByRole("checkbox", { name: "Aceitar Estilo" })).toBeDisabled();
    await user.click(within(card).getByRole("checkbox", { name: "Aceitar Ação" }));
    await user.click(within(card).getByRole("button", { name: /Aceitar 1 campo/ }));
    expect(accept).toHaveBeenCalledWith("q1", 2, ["camera"]);
    expect(decide).not.toHaveBeenCalled();
    await waitFor(() => expect(toastText()).toContain("em rascunho"));
  });

  it("proposta corretiva: diz que corrige a já aceita, mostra só o que muda e “Aceitar proposta” não aprova", async () => {
    const user = userEvent.setup();
    const current = prompt({
      revision: 3,
      fields: { ...prompt().fields, dialogue: "Rosinha: “Oi.”", negatives: "texto na tela; sem voz gerada" },
      provenance: { method: "agent_proposal", proposal_id: "q0", accepted_fields: ["identity", "dialogue"] },
      pending_proposals: 1,
    });
    const corrective: ProposalView = {
      ...proposal,
      id: "q2",
      base_revision: 2,
      current_revision: 3,
      fields: { still: "Rosinha parada na porta.", dialogue: "Rosinha: “Oi!”", negatives: "texto na tela" },
      differences: ["still", "dialogue", "negatives"],
      rationale: "Separa imagem e vídeo.",
    };
    mockPrompts(current, [corrective]);
    vi.spyOn(api, "promptRevisions").mockResolvedValue([
      { revision: 3, change_kind: "proposal_accepted", changed_fields: ["identity", "dialogue"], fields: current.fields, text: "", dependencies: current.dependencies, provenance: {}, actor: "Coletex", created_at: NOW },
      { revision: 2, change_kind: "edited", changed_fields: ["camera"], fields: current.fields, text: "", dependencies: current.dependencies, provenance: {}, actor: "Coletex", created_at: NOW },
    ]);
    const accept = vi.spyOn(api, "acceptProposal").mockResolvedValue(prompt({ revision: 4, review: review("draft") }));
    const decide = vi.spyOn(api, "decide");
    renderPrompts();
    const next = await screen.findByTestId("next-step");
    expect(within(next).getByRole("heading", { name: "Decida a proposta do agente (3 campo(s) mudam)" })).toBeInTheDocument();
    expect(await screen.findByTestId("accepted-note")).toHaveTextContent(
      "Revisão 3: você aceitou a proposta do agente. Entraram no texto: Identidade, Falas (pt-BR).",
    );
    const card = screen.getByTestId("proposal-card");
    expect(within(card).getByTestId("proposal-corrective")).toHaveTextContent("correção da proposta que você já aceitou");
    const changes = within(card).getByTestId("proposal-changes");
    expect([...changes.querySelectorAll(":scope > li")].map((li) => li.querySelector("strong")?.textContent)).toEqual([
      "Quadro inicial (imagem)",
      "Falas (pt-BR)",
      "Evitar",
    ]);
    expect(changes).toHaveTextContent("novo");
    const evitar = [...changes.querySelectorAll(":scope > li")].find((li) => li.querySelector("strong")?.textContent === "Evitar")! as HTMLElement;
    expect(evitar).toHaveTextContent("Tira");
    expect(evitar).toHaveTextContent("sem voz gerada");
    expect(evitar).not.toHaveTextContent("Acrescenta");
    // A comparação técnica fica recolhida.
    expect(within(card).getByText("Comparar lado a lado e escolher só alguns campos").closest("details")).not.toHaveAttribute("open");
    await user.click(within(card).getByRole("button", { name: "Aceitar proposta (3 campos)" }));
    expect(accept).toHaveBeenCalledWith("q2", 3, ["still", "dialogue", "negatives"]);
    expect(decide).not.toHaveBeenCalled();
    await waitFor(() => expect(toastText()).toContain("O prompt ainda não está aprovado"));
  });

  it("Biblioteca aberta a partir da cena mostra o caminho de volta", async () => {
    const hash = `#/projeto/${PROJECT}/biblioteca/${ENTITY}?passo=conferir&voltar=b1`;
    expect(parseHash(hash)).toMatchObject({ area: "biblioteca", entityId: ENTITY, step: "conferir", backBlockId: "b1" });
    expect(paths.libraryItem(PROJECT, ENTITY, "conferir", "b1")).toBe(hash);
  });

  it("proposta inválida: mostra os erros e avisa que nada foi gravado", async () => {
    const user = userEvent.setup();
    mockPrompts(prompt());
    vi.spyOn(api, "importProposal").mockRejectedValue(
      new ApiError(422, "invalid_proposal", "A proposta não segue o formato.", { errors: ["proposals.0.fields.camera: texto esperado"] }),
    );
    const { container } = renderPrompts();
    await screen.findByRole("region", { name: "Prompt da cena 01" });
    const input = container.querySelector<HTMLInputElement>('input[type=file][accept*="json"]');
    await user.upload(input!, new File(['{"format":"x"}'], "proposta.json", { type: "application/json" }));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Proposta recusada: nada foi gravado.");
    expect(alert).toHaveTextContent("proposals.0.fields.camera: texto esperado");
  });
});

// ------------------------------------------------------------------ imagens de referência para gerar no Flow

describe("biblioteca: imagens de referência para gerar no Flow", () => {
  const item = (over: Record<string, unknown> = {}) => ({
    key: ENTITY, entity_id: ENTITY, entity_name: "Rosinha", entity_kind: "character" as const, entity_revision: 2,
    variant_id: null, variant_name: null, variant_revision: null, label: "Personagem: Rosinha",
    text: "Imagem de referência — Personagem: Rosinha\nEnquadramento: corpo inteiro, da cabeça aos pés",
    support: [], generated_count: 0, ready: true, blockers: [], warnings: [], ...over,
  });

  it("monta o pacote só com itens prontos, mostra o que aguarda e importa as imagens geradas", async () => {
    const user = userEvent.setup();
    mockLibrary([entity({ review: review("approved") })]);
    vi.spyOn(api, "assetPrompts").mockResolvedValue({
      project_id: PROJECT,
      art_direction: "Animação 3D cinematográfica.",
      items: [
        item(),
        item({
          key: `${ENTITY}:v1`, variant_id: "v1", variant_name: "Depois", label: "Personagem: Rosinha — aparência “Depois”",
          ready: false, blockers: ["Gere, importe e aprove primeiro a imagem de “Rosinha” (aparência principal)."],
        }),
      ],
      candidates: [],
    });
    vi.spyOn(api, "listAssetExports").mockResolvedValue([]);
    // (apoio extra coberto no teste seguinte)
    const create = vi.spyOn(api, "createAssetExport").mockResolvedValue({
      id: "x1", project_id: PROJECT, code: "abc123", created_at: "2026-10-02T18:00:00Z", actor: "agente", art_direction: "a",
      items: [], package_sha256: "ff", note: "",
    });
    const imported = vi.spyOn(api, "importAssetResult").mockResolvedValue({
      export_code: "abc123", item_code: "R01", entity_id: ENTITY, entity_name: "Rosinha", reference_id: "r9", created: true,
      message: "Personagem: Rosinha: imagem ligada em rascunho. Confira e aprove na Biblioteca.",
    });
    renderApp(<LibraryPage projectId={PROJECT} />);
    const pack = await screen.findByTestId("asset-pack");
    const [ready, waiting] = await within(pack).findAllByTestId("asset-item");
    expect(waiting).toHaveTextContent("Aguardando: Gere, importe e aprove primeiro");
    expect(within(waiting!).getByRole("checkbox")).toBeDisabled();
    expect(within(pack).getByRole("button", { name: /Montar pacote de imagens \(0\)/ })).toBeDisabled();
    await user.click(within(ready!).getByRole("checkbox"));
    const art = within(pack).getByTestId("asset-art");
    await user.clear(art);
    await user.type(art, "Animação 3D de longa-metragem, luz quente.");
    await user.click(within(pack).getByRole("button", { name: /Montar pacote de imagens \(1\)/ }));
    expect(create).toHaveBeenCalledWith(PROJECT, {
      art_direction: "Animação 3D de longa-metragem, luz quente.",
      items: [{ entity_id: ENTITY, variant_id: null, support_reference_ids: null }],
    });
    const file = new File([new Uint8Array([1, 2, 3])], "AL-abc123-R01_tentativa1.png", { type: "image/png" });
    await user.type(within(pack).getByTestId("asset-model"), "Nano Banana 2");
    await user.upload(within(pack).getByTestId("asset-import"), file);
    expect(imported).toHaveBeenCalledWith(PROJECT, file, "Nano Banana 2");
    expect(await within(pack).findByTestId("asset-imported")).toHaveTextContent("imagem ligada em rascunho");
  });
});

describe("biblioteca: exigências gravadas no pacote de imagens", () => {
  it("o cartão do pacote mostra a resolução exigida", async () => {
    mockLibrary([entity({ review: review("approved") })]);
    vi.spyOn(api, "assetPrompts").mockResolvedValue({ project_id: PROJECT, art_direction: "a", items: [], candidates: [] });
    vi.spyOn(api, "listAssetExports").mockResolvedValue([{
      id: "x3", project_id: PROJECT, code: "791a19", created_at: "2026-10-03T12:20:00Z", actor: "agente", art_direction: "a",
      items: [], package_sha256: "ff", note: "", requirements: { width: 720, height: 1280, max_duration_s: null },
    }]);
    renderApp(<LibraryPage projectId={PROJECT} />);
    expect(await screen.findByTestId("asset-export-requirements")).toHaveTextContent("Exigido: 720×1280 (fora disso, a imagem é não conforme)");
  });
});

describe("biblioteca: correção de uma aparência com a versão anterior como apoio", () => {
  it("a sugestão (aparência principal) continua e a versão anterior entra depois dela", async () => {
    const user = userEvent.setup();
    mockLibrary([entity({ review: review("approved") })]);
    const main = { reference_id: "r-main", reference_revision: 1, asset_id: "a1", sha256: "aa", entity_id: ENTITY, entity_name: "Rosinha",
      variant_id: null, variant_name: null, role_label: "Mesmo item — Rosinha (aparência principal)", generated: true };
    vi.spyOn(api, "assetPrompts").mockResolvedValue({
      project_id: PROJECT,
      art_direction: "Animação 3D cinematográfica.",
      items: [{
        key: `${ENTITY}:v1`, entity_id: ENTITY, entity_name: "Rosinha", entity_kind: "character", entity_revision: 3,
        variant_id: "v1", variant_name: "Depois", variant_revision: 2, label: "Personagem: Rosinha — aparência “Depois”",
        text: "Imagem de referência", support: [main], generated_count: 1, ready: true, blockers: [], warnings: [],
      }],
      candidates: [
        { reference_id: "r-main", entity_id: ENTITY, entity_name: "Rosinha", variant_id: null, variant_name: null, caption: "principal", asset_id: "a1", generated: true },
        { reference_id: "r-old", entity_id: ENTITY, entity_name: "Rosinha", variant_id: "v1", variant_name: "Depois", caption: "versão anterior", asset_id: "a2", generated: true },
      ],
    });
    vi.spyOn(api, "listAssetExports").mockResolvedValue([]);
    const create = vi.spyOn(api, "createAssetExport").mockResolvedValue({
      id: "x2", project_id: PROJECT, code: "def456", created_at: "2026-10-02T18:00:00Z", actor: "agente", art_direction: "a",
      items: [], package_sha256: "ff", note: "",
    });
    renderApp(<LibraryPage projectId={PROJECT} />);
    const [item] = await within(await screen.findByTestId("asset-pack")).findAllByTestId("asset-item");
    await user.click(within(item!).getByRole("checkbox"));
    const select = within(item!).getByRole("combobox", { name: /Imagem de apoio para/ });
    expect(within(select).queryByRole("option", { name: /principal/ })).toBeNull(); // já está na sugestão
    await user.selectOptions(select, "r-old");
    // exigências da tarefa de imagem (opcionais): sem duração; vão no pacote só quando preenchidas
    expect(screen.queryByLabelText("Duração máxima exigida (s)")).toBeNull();
    await user.type(screen.getByLabelText("Largura exigida"), "720");
    await user.type(screen.getByLabelText("Altura exigida"), "1280");
    await user.click(screen.getByRole("button", { name: /Montar pacote de imagens \(1\)/ }));
    expect(create).toHaveBeenCalledWith(PROJECT, expect.objectContaining({
      items: [{ entity_id: ENTITY, variant_id: "v1", support_reference_ids: ["r-main", "r-old"] }],
      requirements: { width: 720, height: 1280, max_duration_s: null },
    }));
  });
});
