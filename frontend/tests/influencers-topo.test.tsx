// Área Influencers (T40): lista no topo, “Novo vídeo” em 3 passos e o criador guiado. Todo botão desligado diz o
// porquê; nenhum pré-requisito escondido; os motores vêm do backend; o pago não envia sem a confirmação de gasto.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent, { type UserEvent } from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { PendingDecisions, PendingItem } from "../src/api/caixa";
import type { SwapOverview, SwapQuote, SwapRequest } from "../src/api/swaps";
import type { BodyCompatibility } from "../src/api/body";
import type {
  AssetExportView,
  BridgeStatus,
  EntityView,
  HubInfluencer,
  ImageAsset,
  ImageResult,
  InfluencerHub,
  InfluencerProfileView,
  MotionView,
  ReferenceView,
} from "../src/api/types";
import { CreateInfluencer } from "../src/pages/influencer/CreateInfluencer";
import { SwapDecision } from "../src/pages/inbox/SwapDecision";
import { InfluencersHome } from "../src/pages/influencer/InfluencersHome";
import { NewInfluencerVideo } from "../src/pages/influencer/NewInfluencerVideo";
import { MotionGallery } from "../src/pages/influencer/MotionGallery";
import { parseHash, paths } from "../src/navigation";
import { renderApp } from "./render";

const P = "11111111-1111-4111-8111-111111111111";
const J = "22222222-2222-4222-8222-222222222222";
const N = "33333333-3333-4333-8333-333333333333";

const asset = (id: string): ImageAsset => ({
  id, kind: "reference_image", file_name: `${id}.png`, mime_type: "image/png", sha256: id.repeat(8), size_bytes: 10,
  width: 9, height: 16, availability: "available", created_at: "2026-10-10T10:00:00Z",
}); // prettier-ignore

const person = (extra: Partial<HubInfluencer>): HubInfluencer => ({
  project_id: P, project_name: "Influencers", entity_id: J, entity_name: "Jonny", niche: "dança", signature_trait: "ombros gigantes",
  master: asset("a1"), ready: true, profile_status: "approved", revision: 1, approved_revision: 1, missing: [], videos: 0, to_review: 0,
  ...extra,
}); // prettier-ignore

const motion = (extra: Partial<MotionView> = {}): MotionView => ({
  id: "m-1", project_id: P, title: "Dança dos ombros", kind: "danca", kind_label: "dança", original_name: "d.mp4",
  original_sha256: "f".repeat(64), original_bytes: 1000, duration_us: 6_000_000, width: 1080, height: 1920, fps: "30",
  has_audio: false, origin: "gravado", performer: "Ana", rights: "own", rights_label: "gravado por nós", rights_note: "",
  keep_audio: false, trim_start_us: 0, trim_end_us: 6_000_000, checks: { full_body: true, single_person: true, no_cuts: true, anonymous_person: true },
  notes: "", derived: { revision: 1, trim_sha256: "e".repeat(64), trim_bytes: 5, trim_has_audio: false, sheet_frames: 12, sheet_fps: 2 },
  compat: { trim_duration_us: 6_000_000, duration_ok: true, aspect_label: "9:16", aspect_ok: true, blockers: [], warnings: [], usable: true },
  revision: 1, created_at: "2026-10-10T10:00:00Z", updated_at: "2026-10-10T10:00:00Z", ...extra,
}); // prettier-ignore

const nilo = person({ entity_id: N, entity_name: "Nilo", ready: false, profile_status: "draft", missing: ["Descreva o rosto.", "Escreva os 3 bordões (há 0)."] });
const hubOf = (extra: Partial<InfluencerHub> = {}): InfluencerHub => ({
  influencers: [person({}), nilo], characters: [], motions: [motion()], projects: [{ id: P, name: "Influencers", influencers: 2 }],
  home_project_id: P, requests: [], ...extra,
}); // prettier-ignore

const swap = (extra: Partial<SwapRequest> = {}): SwapRequest => ({
  id: "req", post_id: "post", engine: "simulado", estimate_cents: 0, reserved_cents: 0, estimate_credits: 0, reserved_credits: 0,
  request_ceiling: null, flow_stage: null, retryable: false,
  segments: [], seams_us: [], state: "awaiting_confirmation",
  state_label: "aguardando confirmação", error: null, review: "candidate", author: "Coletex", confirmed_by: null, reviewed_by: null,
  sent_kind: null, intent: { id: "req", post_id: "post", motion_id: "m-1", motion_revision: 1, people: [], engine: "simulado",
  format: "source", duration: 5, resolution: "480p", keep_audio: false }, people: [], video_url: null, sheet_url: null, ...extra,
}); // prettier-ignore
const engines = (list: SwapOverview["engines"]): SwapOverview => ({
  config: { ceiling_cents: 0, rate_480: "0.318", rate_720: "0.681", price_confirmed: false, flow_ceiling_credits: 0, flow_chunk_credits: 20,
    flow_price_confirmed: false }, reserved_cents: 0, reserved_credits: 0, engines: list, requests: [],
}); // prettier-ignore
const segment = (position: number): SwapRequest["segments"][number] => ({
  id: `s${position}`, position, start_us: position * 10_000_000, duration_us: 10_000_000, state: "ready", cost_credits: null, continuity: null, seam: null,
}); // prettier-ignore
const flowSwap = (extra: Partial<SwapRequest> = {}): SwapRequest => swap({
  engine: "flow_omni", estimate_credits: 20, segments: [segment(0)],
  intent: { ...swap().intent, engine: "flow_omni", duration: "source", resolution: "720p" }, ...extra,
}); // prettier-ignore
const flowQuote = (extra: Partial<SwapQuote> = {}): SwapQuote => ({
  engine: "flow_omni", model: "Omni 1.1 Flash", estimate_cents: 0, estimate_credits: 20, duration_s: 10, resolution: "720p", segments: 1,
  seams: [], project_covers: false, ...extra,
}); // prettier-ignore
const bridge = (online: boolean): BridgeStatus => ({
  links: [{ id: "l1", label: "Chrome", origin: "chrome-extension://x", created_at: "", last_seen_at: null, online, flow_open: online, extension_version: null }],
  requests: [], available: true, flow_open: online,
}); // prettier-ignore
const FLOW_ENGINES = engines([{ id: "simulado", enabled: true, paid: false }, { id: "flow_omni", enabled: true, paid: true }]);
const currentStage = () => screen.getByTestId("video-track").querySelector('[aria-current="step"]');
const bodyNote = (extra: Partial<BodyCompatibility> = {}): BodyCompatibility => ({
  name: "Jonny", status: "sem_medida", ratio: null, limit: 0.85, frames: 40, valid_frames: 0,
  intervals: [], reason: "Poucos quadros de frente", motion_revision: 1, profile_revision: 1, ...extra,
});

beforeEach(() => {
  vi.restoreAllMocks();
  vi.spyOn(api, "influencerMotionReferences").mockResolvedValue([]);
  vi.spyOn(api, "influencerPosts").mockResolvedValue([]);
  vi.spyOn(api, "motionBody").mockResolvedValue(bodyNote());
});

/** Galeria do passo 2: o clique abre a prévia; “Usar este vídeo” escolhe. */
async function useMotion(user: UserEvent, title: RegExp) {
  await user.click(await screen.findByRole("button", { name: new RegExp(`^Prévia de ${title.source}`) }));
  await user.click(within(screen.getByTestId("ref-preview")).getByTestId("ref-use"));
}

describe("endereços", () => {
  it("as rotas novas abrem com o que veio no endereço; a aba antiga do projeto continua no mesmo endereço", () => {
    expect(parseHash(paths.influencers)).toEqual({ page: "influencers", view: "home", projectId: undefined, entityId: undefined, motionId: undefined });
    expect(parseHash(paths.createInfluencer({ projectId: P, entityId: J }))).toMatchObject({ view: "create", projectId: P, entityId: J });
    expect(parseHash(paths.influencerVideo({ projectId: P, entityId: J, motionId: N }))).toMatchObject({ view: "video", entityId: J, motionId: N });
    expect(parseHash(`#/projeto/${P}/influencer/${J}`)).toMatchObject({ page: "project", area: "influencer", entityId: J });
  });
});

describe("Influencers no topo", () => {
  it("ficha incompleta abre o personagem existente; sem ninguém pronto o Novo vídeo diz o porquê", async () => {
    vi.spyOn(api, "influencerHub").mockResolvedValue(hubOf({ influencers: [nilo], motions: [] }));
    renderApp(<InfluencersHome />);
    const card = await screen.findByTestId("hub-influencer");
    expect(within(card).getByText("Ficha incompleta")).toBeInTheDocument();
    await userEvent.setup().click(within(card).getByRole("link", { name: "Ver ficha" }));
    expect(parseHash(window.location.hash)).toMatchObject({ page: "project", area: "influencer", projectId: P, entityId: N });
    expect(screen.getByRole("button", { name: "Novo vídeo" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Subir um vídeo" })).toBeEnabled();
  });

  it("etiquetas contam cada situação; conferir abre o painel sem gasto; aprovar tira o vídeo de Para conferir", async () => {
    const user = userEvent.setup();
    const make = (id: string, patch: Partial<SwapRequest>) => ({
      ...swap({ state: "ready", video_url: "/result.mp4", ...patch }), id, project_id: P, created_at: "2026-10-12T15:00:00Z", updated_at: "",
      intent: { ...swap().intent, people: [{ entity_id: J, profile_revision: 1, replace: "pessoa" }] },
    });
    const ready = make("ready", {});
    const requests = [ready, make("progress", { state: "sent", flow_stage: "queued" }), make("failed", { state: "failed", retryable: true }),
      { ...make("pay", { state: "awaiting_confirmation", video_url: null }), ...flowSwap({ state: "awaiting_confirmation" }), id: "pay", project_id: P, created_at: "2026-10-12T15:00:00Z", updated_at: "" }];
    vi.spyOn(api, "influencerHub").mockImplementation(async () => hubOf({ requests }));
    const review = vi.spyOn(api, "reviewPersonSwap").mockImplementation(async (_id, decision) => { ready.review = decision; return ready; });
    vi.spyOn(api, "pendingDecisions").mockResolvedValue({ total: 0 } as PendingDecisions);
    renderApp(<InfluencersHome />);
    const tag = (name: string) => screen.findByRole("tab", { name: new RegExp(`^${name}`) });
    // Regra de 12/10 (Coletex): decidir só em Para aprovar. Influencers mostra a situação e leva até lá.
    expect(await tag("Esperando você")).toHaveAccessibleName("Esperando você 1");
    expect(await tag("Envio a confirmar")).toHaveAccessibleName("Envio a confirmar 1");
    expect(await tag("Em andamento")).toHaveAccessibleName("Em andamento 1");
    expect(await tag("Com problema")).toHaveAccessibleName("Com problema 1");
    expect(await tag("Movimentos para novos vídeos")).toHaveAccessibleName("Movimentos para novos vídeos 1");
    expect(await tag("Esperando você")).toHaveAttribute("aria-selected", "true");
    const row = screen.getAllByTestId("requested-video").filter(r => !r.closest("[hidden]"));
    expect(row.map(r => r.dataset.requestId)).toEqual(["ready"]);
    expect(within(row[0]!).getByRole("link", { name: "Decidir em Para aprovar" })).toHaveAttribute("href", "#/para-aprovar?pedido=ready&voltar=%23%2Finfluencers");
    expect(within(row[0]!).queryByRole("button", { name: "Conferir" })).toBeNull();
    await user.click(await tag("Envio a confirmar"));
    const pay = screen.getAllByTestId("requested-video").filter(r => !r.closest("[hidden]"));
    expect(within(pay[0]!).getByRole("link", { name: "Confirmar em Para aprovar" })).toHaveAttribute("href", "#/para-aprovar?pedido=pay&voltar=%23%2Finfluencers");
    expect(review).not.toHaveBeenCalled();
  });

  it("T60: a conferência mostra as emendas, avisa a sem rosto e pula para 1 s antes nos dois vídeos", async () => {
    const seam = { time_us: 8_600_000, face_visible: true, sharpness: 80, face_at_seam: true, sem_rosto: false };
    const ready = {
      ...flowSwap({ state: "ready", video_url: "/result.mp4", seams_us: [8_600_000, 17_000_000, 25_000_000], segments: [
        { ...segment(0), start_us: 2_000_000, duration_us: 8_600_000 },
        { ...segment(1), start_us: 10_600_000, duration_us: 8_400_000, seam },
        { ...segment(2), start_us: 19_000_000, duration_us: 8_000_000, seam: { ...seam, time_us: 17_000_000, face_at_seam: false } },
        // Medida do vídeo-fonte com rosto, mas o quadro de continuidade do resultado saiu sem rosto: ele decide.
        { ...segment(3), start_us: 27_000_000, duration_us: 4_000_000, seam: { ...seam, time_us: 25_000_000 },
          continuity: { time_us: 7_800_000, sharpness: 3, sem_rosto: true } },
      ] }), id: "ready", project_id: P, created_at: "", updated_at: "",
    }; // prettier-ignore
    vi.spyOn(api, "personSwap").mockResolvedValue(ready as unknown as SwapRequest);
    renderApp(<SwapDecision item={{ key: "trocar_pessoa:ready:conferir", project_id: P } as PendingItem} reload={async () => {}} />);
    const items = await screen.findAllByTestId("swap-seam");
    expect(items.map((li) => li.textContent?.replace("Ver de 1 s antes", "").trim())).toEqual([
      "8,6 s · rosto de frente nítido",
      "17,0 s · rosto de frente nítido até 2 s antes",
      "25,0 s · continuidade sem rosto de frente; confira a emenda",
    ]);
    const [result, original] = Array.from(document.querySelectorAll<HTMLVideoElement>(".swap-video-compare video"));
    await userEvent.setup().click(within(items[2]!).getByTestId("swap-seam-jump"));
    // Resultado em 24 s; original em 2 s (início do corte) + 24 s = 26 s.
    expect([result!.currentTime, original!.currentTime]).toEqual([24, 26]);
  });

  it("preserva o motivo técnico sem deixá-lo como explicação principal", async () => {
    const user = userEvent.setup();
    const error = "Falha local no corte, continuidade ou costura; nenhum reenvio.";
    vi.spyOn(api, "influencerHub").mockResolvedValue(hubOf({ requests: [{
      ...swap({ state: "failed", error }), id: "failed", project_id: P, created_at: "", updated_at: "",
    }] }));
    renderApp(<InfluencersHome />);
    // Sem nada para conferir ou confirmar, a lista abre no problema.
    expect(await screen.findByRole("tab", { name: /^Com problema/ })).toHaveAttribute("aria-selected", "true");
    await user.click(screen.getByRole("button", { name: "Ver o problema" }));
    const technical = await screen.findByText(error);
    const details = technical.closest("details")!;
    expect(details.open).toBe(false);
    expect(technical).not.toBeVisible();
    await user.click(within(details).getByText("Detalhes do problema"));
    expect(technical).toBeVisible();
    expect(screen.getByRole("link", { name: "Fazer um novo" })).toBeVisible();
  });
});

describe("Novo vídeo em 3 passos", () => {
  async function toStep3(hub: InfluencerHub, overview: SwapOverview) {
    vi.spyOn(api, "influencerHub").mockResolvedValue(hub);
    vi.spyOn(api, "personSwaps").mockResolvedValue(overview);
    renderApp(<NewInfluencerVideo />);
    const user = userEvent.setup();
    const who = await screen.findByTestId("video-who");
    expect(within(who).getByRole("button", { name: /^Nilo/ })).toBeDisabled();
    expect(within(who).getByRole("link", { name: "Completar a ficha de Nilo" })).toBeInTheDocument();
    expect(screen.getByTestId("video-next-1")).toBeDisabled();
    await user.click(within(who).getByRole("button", { name: /^Jonny/ }));
    await user.click(screen.getByTestId("video-next-1"));
    await useMotion(user, /Dança dos ombros/);
    await user.click(screen.getByTestId("video-next-2"));
    return user;
  }

  it("vídeo impedido diz o porquê na própria conferência; “só pesquisa” nunca segue", async () => {
    vi.spyOn(api, "influencerHub").mockResolvedValue(hubOf({ motions: [motion({ rights: "research_only", rights_label: "só pesquisa",
      compat: { ...motion().compat, usable: false, blockers: ["Só pesquisa: nunca vai para um post."] } })] })); // prettier-ignore
    const save = vi.spyOn(api, "updateInfluencerMotion");
    renderApp(<NewInfluencerVideo projectId={P} entityId={J} />);
    const user = userEvent.setup();
    await useMotion(user, /Dança dos ombros/);
    expect(screen.queryByTestId("video-next-2")).not.toBeInTheDocument();
    expect(screen.getByTestId("video-motion-problems")).toHaveTextContent("“Só pesquisa” nunca vira vídeo");
    expect(screen.getByTestId("video-motion-confirm")).toBeDisabled();
    expect(save).not.toHaveBeenCalled();
  });

  it("T44: vídeo ainda não conferido abre uma conferência única já preenchida; um clique grava tudo e vai ao passo 3", async () => {
    const unchecked = motion({ rights: "licensed", rights_label: "licenciado", rights_note: "Licença Pexels", performer: "",
      checks: { full_body: null, single_person: null, no_cuts: null, anonymous_person: null },
      compat: { ...motion().compat, usable: false, blockers: ["Confira se o corpo inteiro aparece no trecho (cabeça aos pés)."] } }); // prettier-ignore
    const confirmed = motion({ rights: "licensed", rights_label: "licenciado", rights_note: "Licença Pexels", performer: "", revision: 2 });
    vi.spyOn(api, "influencerHub").mockResolvedValueOnce(hubOf({ motions: [unchecked] })).mockResolvedValue(hubOf({ motions: [confirmed] }));
    vi.spyOn(api, "personSwaps").mockResolvedValue(FLOW_ENGINES);
    const save = vi.spyOn(api, "updateInfluencerMotion").mockResolvedValue(confirmed);
    renderApp(<NewInfluencerVideo projectId={P} entityId={J} />);
    const user = userEvent.setup();
    await useMotion(user, /Dança dos ombros/);
    const box = screen.getByTestId("video-motion-problems");
    for (const label of ["Aparece o corpo inteiro, da cabeça aos pés", "Só uma pessoa dançando", "Sem cortes no meio"]) {
      expect(within(box).getByRole("checkbox", { name: label })).toBeChecked();
    }
    expect(within(box).getByRole("combobox")).toHaveValue("licensed");
    expect(within(box).getByDisplayValue("Licença Pexels")).toBeInTheDocument();
    await user.click(within(box).getByTestId("video-motion-confirm"));
    expect(save).toHaveBeenCalledTimes(1);
    expect(save.mock.calls[0]![1]).toMatchObject({ expected_revision: 1, trim_start_us: 0, trim_end_us: 6_000_000, rights: "licensed",
      rights_note: "Licença Pexels", checks: { full_body: true, single_person: true, no_cuts: true } }); // prettier-ignore
    expect(await screen.findByTestId("video-engines")).toBeInTheDocument();
  });

  it("galeria: filtra por pessoas e formato; a prévia mostra duração, formato, origem, receita e o aviso com a resolução real", async () => {
    const fenaky = motion({ id: "m-2", title: "Troca de look", width: 360, height: 640, duration_us: 15_000_000, rights: "licensed",
      rights_label: "licenciado", origin: "Fenaky · 001-0", rights_note: "Fenaky, autorização de reuso do criador relatada por Coletex em 11/10/2026" }); // prettier-ignore
    const wide = motion({ id: "m-3", title: "Corrida", compat: { ...motion().compat, aspect_label: "16:9", aspect_ok: false } });
    vi.spyOn(api, "influencerHub").mockResolvedValue(hubOf({ motions: [motion(), fenaky, wide] }));
    vi.spyOn(api, "influencerMotionReferences").mockResolvedValue([{
      motion_id: "m-2", source: "fenaky", keys: ["fenaky:001-0"], page_url: null, author: null,
      recipes: [{ titulo: "Troca de look com o ventilador", categoria: "moda-transicao", formato: "9:16", pessoas_min: 2, pessoas_max: 2,
        papeis: [{ papel: "Personagem principal", acao: "deitado no tapete" }], prompt_visivel: "Vista de cima: @Imagem1 deitado" }],
    }]); // prettier-ignore
    renderApp(<NewInfluencerVideo projectId={P} entityId={J} />);
    const user = userEvent.setup();
    const grid = await screen.findByTestId("ref-grid");
    await waitFor(() => expect(within(grid).getByText(/Moda e transição/)).toBeInTheDocument());
    expect(within(grid).getByText("360×640 px: referência de movimento e ideia, não material final.")).toBeInTheDocument();
    expect(within(grid).getAllByText(/referência de movimento e ideia/)).toHaveLength(1);
    await user.selectOptions(screen.getByTestId("ref-filter-people"), "2");
    expect(within(grid).getAllByRole("listitem")).toHaveLength(1);
    await user.selectOptions(screen.getByTestId("ref-filter-people"), "");
    await user.selectOptions(screen.getByTestId("ref-filter-format"), "16:9");
    expect(within(grid).getByRole("button", { name: "Prévia de Corrida" })).toBeInTheDocument();
    expect(within(grid).getAllByRole("listitem")).toHaveLength(1);
    await user.selectOptions(screen.getByTestId("ref-filter-format"), "");
    await user.click(within(grid).getByRole("button", { name: "Prévia de Troca de look" }));
    const preview = screen.getByTestId("ref-preview");
    expect(preview).toHaveTextContent("Duração 15,0 s");
    expect(preview).toHaveTextContent("Formato 9:16 (360×640)");
    expect(within(preview).getByTestId("ref-origin")).toHaveTextContent("Fenaky · 001-0 · licenciado: Fenaky, autorização de reuso");
    const recipe = within(preview).getByTestId("ref-recipe");
    expect(recipe).toHaveTextContent("Troca de look com o ventilador");
    expect(recipe).toHaveTextContent("Personagem principaldeitado no tapete");
    expect(recipe).toHaveTextContent("Vista de cima: @Imagem1 deitado");
    await user.click(within(preview).getByTestId("ref-use"));
    expect(screen.queryByTestId("ref-preview")).not.toBeInTheDocument();
    expect(within(grid).getByRole("button", { name: "Prévia de Troca de look" }).closest("li")).toHaveClass("is-chosen");
    expect(screen.getByTestId("video-next-2")).toBeEnabled();
  });

  it("motores vêm do backend (um novo aparece sozinho); desligado e trecho fora da faixa dizem o porquê; grátis gera e envia", async () => {
    const hub = hubOf({ motions: [motion({ trim_end_us: 12_000_000 })] });
    const user = await toStep3(hub, engines([
      { id: "simulado", enabled: true, paid: false }, { id: "genjutsu", enabled: false, paid: true }, { id: "flow_omni", enabled: true, paid: true },
    ])); // prettier-ignore
    const box = await screen.findByTestId("video-engines");
    expect(within(box).getByRole("radio", { name: /Genjutsu/ })).toBeDisabled();
    expect(within(box).getByText(/desligado: falta a configuração/)).toBeInTheDocument();
    expect(within(box).getByRole("radio", { name: /Flow Omni/ })).toBeEnabled();
    const go = screen.getByTestId("video-generate");
    expect(go).toBeDisabled();
    expect(screen.getByText(/Diga quem trocar no vídeo\. Este motor aceita trecho de 4 a 10 s \(o seu tem 12/)).toBeInTheDocument();
    await user.type(screen.getByTestId("video-replace"), "a pessoa no centro");
    expect(go).toBeDisabled(); // 12 s no teste grátis
    vi.spyOn(api, "personSwapQuote").mockResolvedValue(flowQuote({ estimate_credits: 40, duration_s: 12, segments: 2 }));
    await user.click(within(box).getByRole("radio", { name: /Flow Omni/ }));
    await waitFor(() => expect(go).toBeEnabled()); // Flow Omni divide o trecho inteiro
    expect(go).toHaveTextContent("Confirmar e enviar (40 créditos)");
  });

  it("T60: Flow Omni sem “pessoa anônima” diz o porquê; um clique confere; o orçamento mostra as emendas", async () => {
    const unchecked = motion({ trim_end_us: 18_000_000, checks: { ...motion().checks, anonymous_person: null } });
    const checked = motion({ trim_end_us: 18_000_000, revision: 2 });
    vi.spyOn(api, "personSwapQuote").mockResolvedValue(flowQuote({ estimate_credits: 40, duration_s: 18, segments: 2,
      seams: [{ time_us: 8_600_000, face_visible: true, sharpness: 80.5, face_at_seam: true, sem_rosto: false }] })); // prettier-ignore
    const save = vi.spyOn(api, "updateInfluencerMotion").mockResolvedValue(checked);
    const user = await toStep3(hubOf({ motions: [unchecked] }), FLOW_ENGINES);
    await user.type(await screen.findByTestId("video-replace"), "a pessoa no centro");
    await user.click(screen.getByRole("radio", { name: /Flow Omni/ }));
    const go = screen.getByTestId("video-generate");
    expect(go).toBeDisabled();
    expect(screen.getByText(/Falta: Confira se a pessoa do vídeo é anônima \(não é figura pública\)/)).toBeInTheDocument();
    vi.mocked(api.influencerHub).mockResolvedValue(hubOf({ motions: [checked] }));
    await user.click(within(screen.getByTestId("video-public-figure")).getByTestId("video-anonymous-confirm"));
    expect(save).toHaveBeenCalledWith("m-1", expect.objectContaining({ expected_revision: 1, checks: { anonymous_person: true } }));
    await waitFor(() => expect(go).toBeEnabled());
    expect(screen.queryByTestId("video-public-figure")).not.toBeInTheDocument();
    expect(screen.getByTestId("video-seams")).toHaveTextContent("Emenda em 8,6 s (rosto de frente nítido).");
  });

  it("pago: o valor vem do backend; um único clique confirma, autoriza o teto só deste pedido e acompanha a fila", async () => {
    vi.spyOn(api, "personSwapQuote").mockResolvedValue(flowQuote());
    const created = vi.spyOn(api, "createInfluencerVideo").mockResolvedValue(flowSwap());
    const sent = flowSwap({ state: "sent", state_label: "enviado", flow_stage: "queued", confirmed_by: "Coletex", request_ceiling: 20, reserved_credits: 20 });
    const send = vi.spyOn(api, "sendPersonSwap").mockResolvedValue(sent);
    vi.spyOn(api, "personSwap").mockResolvedValue(sent);
    vi.spyOn(api, "bridgeStatus").mockResolvedValue(bridge(false));
    const user = await toStep3(hubOf(), FLOW_ENGINES);
    await user.type(await screen.findByTestId("video-replace"), "a pessoa no centro");
    await user.click(screen.getByRole("radio", { name: /Flow Omni/ }));
    await waitFor(() => expect(screen.getByTestId("video-cost")).toHaveTextContent("Custa 20 créditos do Flow (10 s · Omni 1.1 Flash · 720p)"));
    expect(screen.getByTestId("video-cost")).toHaveTextContent("O teto do projeto não cobre: o clique autoriza 20 créditos só para este pedido");
    const go = screen.getByTestId("video-generate");
    expect(go).toHaveTextContent("Confirmar e enviar (20 créditos)");
    expect(created).not.toHaveBeenCalled();
    expect(send).not.toHaveBeenCalled();
    await user.click(go);
    const track = await screen.findByTestId("video-track");
    expect(send).toHaveBeenCalledTimes(1);
    expect(send).toHaveBeenCalledWith("req", "20", true);
    expect(created.mock.calls[0]![1]).toMatchObject({ entity_id: J, motion_id: "m-1", engine: "flow_omni", replace: "a pessoa no centro" });
    expect(currentStage()).toHaveTextContent("na fila");
    expect(track).toHaveTextContent("20 créditos confirmados por Coletex · teto só deste pedido; o teto do projeto não mudou");
    expect(within(track).getByRole("link", { name: "Abrir a fila do Flow" })).toHaveAttribute("href", paths.flow);
    const off = await screen.findByTestId("video-extension-off");
    expect(within(off).getByRole("link", { name: "Conectar a extensão" })).toHaveAttribute("href", paths.flow);
  });

  it("o envio anda de “enviando ao Flow” a “gerando” e “pronto para conferir”; extensão conectada não mostra aviso", async () => {
    vi.spyOn(api, "personSwapQuote").mockResolvedValue(flowQuote({ project_covers: true }));
    vi.spyOn(api, "createInfluencerVideo").mockResolvedValue(flowSwap());
    const sent = (extra: Partial<SwapRequest>) => flowSwap({ state: "sent", state_label: "enviado", confirmed_by: "Coletex", ...extra });
    vi.spyOn(api, "sendPersonSwap").mockResolvedValue(sent({ flow_stage: "sending" }));
    vi.spyOn(api, "personSwap")
      .mockResolvedValueOnce(sent({ flow_stage: "generating" }))
      .mockResolvedValue(flowSwap({ state: "ready", state_label: "pronto", confirmed_by: "Coletex", video_url: "/v", sheet_url: "/s" }));
    vi.spyOn(api, "bridgeStatus").mockResolvedValue(bridge(true));
    const user = await toStep3(hubOf(), FLOW_ENGINES);
    await user.type(await screen.findByTestId("video-replace"), "a pessoa");
    await user.click(screen.getByRole("radio", { name: /Flow Omni/ }));
    await waitFor(() => expect(screen.getByTestId("video-cost")).toHaveTextContent("Cabe no teto do projeto."));
    await user.click(screen.getByTestId("video-generate"));
    await screen.findByTestId("video-track");
    expect(currentStage()).toHaveTextContent("enviando ao Flow");
    await waitFor(() => expect(currentStage()).toHaveTextContent("gerando"), { timeout: 4000 });
    await waitFor(() => expect(currentStage()).toHaveTextContent("pronto para conferir"), { timeout: 4000 });
    expect(screen.getByTestId("video-review")).toBeInTheDocument();
    expect(screen.queryByTestId("video-extension-off")).not.toBeInTheDocument();
  });

  it("valor mudou entre a cotação e o pedido: nada é enviado; o cartão mostra o valor do pedido e confirma esse", async () => {
    vi.spyOn(api, "personSwapQuote").mockResolvedValue(flowQuote());
    vi.spyOn(api, "createInfluencerVideo").mockResolvedValue(flowSwap({ estimate_credits: 40, segments: [segment(0), segment(1)] }));
    const send = vi.spyOn(api, "sendPersonSwap")
      .mockRejectedValueOnce(new Error("Digite exatamente os créditos estimados."))
      .mockResolvedValue(flowSwap({ state: "sent", state_label: "enviado", flow_stage: "queued", confirmed_by: "Coletex" }));
    vi.spyOn(api, "personSwap").mockResolvedValue(flowSwap({ state: "sent", state_label: "enviado", flow_stage: "queued", confirmed_by: "Coletex" }));
    vi.spyOn(api, "bridgeStatus").mockResolvedValue(bridge(true));
    const user = await toStep3(hubOf(), FLOW_ENGINES);
    await user.type(await screen.findByTestId("video-replace"), "a pessoa");
    await user.click(screen.getByRole("radio", { name: /Flow Omni/ }));
    await waitFor(() => expect(screen.getByTestId("video-generate")).toBeEnabled());
    await user.click(screen.getByTestId("video-generate"));
    const card = await screen.findByTestId("video-confirm");
    expect(send).toHaveBeenLastCalledWith("req", "20", true);
    expect(within(card).getByTestId("video-confirm-price")).toHaveTextContent("Custa 40 créditos do Flow (20 s · Omni 1.1 Flash · 720p)");
    expect(within(card).getByRole("alert")).toHaveTextContent("Digite exatamente os créditos estimados.");
    await user.click(within(card).getByTestId("video-confirm-send"));
    expect(send).toHaveBeenLastCalledWith("req", "40", true);
    expect(await screen.findByTestId("video-track")).toBeInTheDocument();
  });

  it("T44: falhou antes do envio ao Flow: mostra o passo e “Tentar de novo” reenvia o mesmo pedido com um clique", async () => {
    vi.spyOn(api, "personSwapQuote").mockResolvedValue(flowQuote());
    vi.spyOn(api, "createInfluencerVideo").mockResolvedValue(flowSwap());
    const step = "Falhou antes do envio ao Flow; nenhum crédito gasto e a reserva foi liberada. Passo 2 de 4 (anexar o vídeo-fonte source-caa313b6b0cc.mp4): …";
    vi.spyOn(api, "sendPersonSwap").mockResolvedValue(flowSwap({ state: "failed", state_label: "falhou", error: step, retryable: true, confirmed_by: "Coletex" }));
    const queued = flowSwap({ state: "sent", state_label: "enviado", flow_stage: "queued", confirmed_by: "Coletex", reserved_credits: 20 });
    const retry = vi.spyOn(api, "retryPersonSwap").mockResolvedValue(queued);
    vi.spyOn(api, "personSwap").mockResolvedValue(queued);
    vi.spyOn(api, "bridgeStatus").mockResolvedValue(bridge(true));
    const user = await toStep3(hubOf(), FLOW_ENGINES);
    await user.type(await screen.findByTestId("video-replace"), "a pessoa");
    await user.click(screen.getByRole("radio", { name: /Flow Omni/ }));
    await waitFor(() => expect(screen.getByTestId("video-generate")).toBeEnabled());
    await user.click(screen.getByTestId("video-generate"));
    const failed = await screen.findByTestId("video-failed");
    expect(failed).toHaveTextContent("Passo 2 de 4 (anexar o vídeo-fonte");
    await user.click(within(failed).getByTestId("video-retry"));
    expect(retry).toHaveBeenCalledWith("req", "20");
    expect(await screen.findByTestId("video-track")).toBeInTheDocument();
  });

  it("grátis propõe e envia sem valor nem teto", async () => {
    const created = vi.spyOn(api, "createInfluencerVideo").mockResolvedValue(swap());
    const send = vi.spyOn(api, "sendPersonSwap").mockResolvedValue(swap({ state: "sent", state_label: "enviado" }));
    vi.spyOn(api, "personSwap").mockResolvedValue(swap({ state: "sent", state_label: "enviado" }));
    const quote = vi.spyOn(api, "personSwapQuote");
    const user = await toStep3(hubOf(), FLOW_ENGINES);
    await user.type(await screen.findByTestId("video-replace"), "a pessoa no centro");
    expect(screen.queryByTestId("video-cost")).not.toBeInTheDocument();
    await user.click(screen.getByTestId("video-generate"));
    expect(await screen.findByTestId("video-generating")).toBeInTheDocument();
    expect(send).toHaveBeenCalledWith("req", "");
    expect(created).toHaveBeenCalledTimes(1);
    expect(quote).not.toHaveBeenCalled();
    expect(screen.queryByTestId("video-track")).not.toBeInTheDocument();
  });

  it("conferir exige comentário; aprovado mostra “Agendar na Publicação” desligado com o porquê", async () => {
    vi.spyOn(api, "createInfluencerVideo").mockResolvedValue(swap());
    vi.spyOn(api, "sendPersonSwap").mockResolvedValue(swap({ state: "ready", state_label: "pronto", video_url: "/v", sheet_url: "/s" }));
    const review = vi.spyOn(api, "reviewPersonSwap").mockResolvedValue(swap({ state: "ready", review: "approved", video_url: "/v", sheet_url: "/s" }));
    vi.spyOn(api, "personSwap").mockResolvedValue(swap({ state: "ready", review: "approved", video_url: "/v", sheet_url: "/s" }));
    const user = await toStep3(hubOf(), engines([{ id: "simulado", enabled: true, paid: false }]));
    await user.type(await screen.findByTestId("video-replace"), "a pessoa");
    await user.click(screen.getByTestId("video-generate"));
    const approve = await screen.findByTestId("review-approve-video");
    expect(approve).toBeDisabled();
    expect(screen.getByText("Escreva o comentário para decidir.")).toBeInTheDocument();
    await user.type(screen.getByTestId("review-note"), "rosto fiel");
    await user.click(approve);
    expect(review).toHaveBeenCalledWith("req", "approved", "rosto fiel");
    expect(await screen.findByTestId("video-schedule")).toBeDisabled();
    expect(screen.getByText(/a Publicação agenda hoje um MP4 por episódio/)).toBeInTheDocument();
  });
});

describe("Criar influencer", () => {
  const ref = (id: string, state: ReferenceView["review"]["state"], caption: string): ReferenceView => ({
    id, entity_id: J, variant_id: null, caption, asset: asset(id), revision: 1, review: { state }, created_at: `2026-10-10T10:00:0${id.length}Z`, updated_at: "",
  }); // prettier-ignore
  const entity = (references: ReferenceView[]): EntityView => ({
    id: J, project_id: P, kind: "character", name: "Jonny", identity_spec: "Homem adulto.", style_spec: "", notes: "", origin: "user",
    revision: 1, review: { state: "approved" }, variants: [], references, blocks: [], created_at: "", updated_at: "",
  }); // prettier-ignore
  const sheetExport = { id: "x-sheet", code: "abc123", project_id: P, items: [{ code: "R01", entity_id: J, preset: "ficha_3_paineis", support: [], label: "Ficha", text: "t" }] } as unknown as AssetExportView;
  const sheetResult = { id: "res", export_id: "x-sheet", reference_id: "r-sheet" } as ImageResult;
  const profile = { project_id: P, entity_id: J, entity_name: "Jonny", current: { revision: 1, status: "draft", look: { master_reference_id: "r-main", views: [], variant_id: null },
    fields: { adult_age: "uns 30", persona: "Dançarino.", niche: "dança", signature_trait: "ombros", catchphrases: ["a", "b", "c"], face: "", hair: "lilás", beard: "sem", skin: "clara", body: "largo",
      handle: "", language: "pt", signature_dance: "", recurring_bit: "", limits: "", voice: "", voice_rights: "", disclosure: "IA" } },
    shown: { revision: 1, status: "draft" }, approved: null, shown_needs_review: false, needs_review: false, changes: [], shown_changes: [], approval_blockers: [], revisions: [],
    options: { entity_revision: 1, entity_state: "approved", entity_state_label: "", entity_decision_id: "d", identity_spec: "", variants: [],
      references: [{ id: "r-main", revision: 1, state: "approved", decision_id: "d1" }, { id: "r-sheet", revision: 1, state: "approved", decision_id: "d2" }] },
  } as unknown as InfluencerProfileView; // prettier-ignore

  it("passo 1: nome basta para pedir a ficha sem digitar os campos", async () => {
    vi.spyOn(api, "influencerHub").mockResolvedValue(hubOf());
    vi.spyOn(api, "createEntity").mockResolvedValue(entity([]));
    vi.spyOn(api, "createAgentRequest").mockResolvedValue({ id: "request" } as never);
    const saveProfile = vi.spyOn(api, "saveInfluencerProfile");
    renderApp(<CreateInfluencer />);
    const user = userEvent.setup();
    const save = await screen.findByRole("button", { name: "Preencher automaticamente" });
    expect(save).toBeDisabled();
    await user.type(screen.getByTestId("field-name"), "Jonny");
    await user.click(save);
    await waitFor(() => expect(api.createAgentRequest).toHaveBeenCalledWith({ target_id: J, instruction: "" }));
    expect(saveProfile).not.toHaveBeenCalled();
  });

  it("passo 4: aprovar só com as três conferências e os campos; aprova a ficha gerada e grava mestra + ficha", async () => {
    vi.spyOn(api, "getLibrary").mockResolvedValue({ project_id: P, entities: [entity([ref("r-main", "approved", "principal"), ref("r-sheet", "draft", "ficha")])], counts: {} as never, suggestions_available: false });
    vi.spyOn(api, "agentRequests").mockResolvedValue([]);
    vi.spyOn(api, "influencerProfile").mockResolvedValue(profile);
    vi.spyOn(api, "listAssetExports").mockResolvedValue([sheetExport]);
    vi.spyOn(api, "listAssetResults").mockResolvedValue([sheetResult]);
    const decide = vi.spyOn(api, "decide").mockResolvedValue({} as never);
    const saved = vi.spyOn(api, "saveInfluencerProfile").mockResolvedValue({ ...profile, current: { ...profile.current!, revision: 2 } });
    const approved = vi.spyOn(api, "decideInfluencerProfile").mockResolvedValue(profile);
    renderApp(<CreateInfluencer projectId={P} entityId={J} />);
    const user = userEvent.setup();
    const go = await screen.findByTestId("review-approve");
    expect(go).toBeDisabled();
    expect(screen.getByText(/Falta: conferir rosto, conferir gênero, conferir traço-marca, rosto\./)).toBeInTheDocument();
    for (const id of ["check-face", "check-gender", "check-trait"]) await user.click(screen.getByTestId(id));
    expect(go).toBeDisabled();
    await user.type(screen.getByTestId("field-face"), "monocelha");
    await user.click(go);
    await waitFor(() => expect(approved).toHaveBeenCalledWith(J, expect.objectContaining({ expected_revision: 2, decision: "approved" })));
    expect(decide).toHaveBeenCalledWith(expect.objectContaining({ subject_type: "library_reference", subject_id: "r-sheet", decision: "approved" }));
    expect(saved.mock.calls[0]![1].look).toEqual({ variant_id: null, master_reference_id: "r-main", views: [{ reference_id: "r-sheet", view: "corpo_inteiro" }] });
  });
});

describe("T65: triagem corporal antes do gasto", () => {
  it("só compatíveis exclui escadaria e sem medida, sem impedir escolher a escadaria ao limpar", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "influencerHub").mockResolvedValue(hubOf());
    vi.mocked(api.motionBody).mockImplementation(async id => bodyNote({
      status: id === "truck" ? "compativel" : id === "stairs" ? "mais_magro" : "sem_medida",
      ratio: id === "truck" ? .999 : id === "stairs" ? .573 : null, valid_frames: id === "unknown" ? 0 : 6,
    }));
    const picked: string[] = [];
    renderApp(<MotionGallery projectId={P} influencer={person({})}
      motions={[motion({ id: "stairs", title: "Escadaria" }), motion({ id: "truck", title: "Caminhonete" }), motion({ id: "unknown", title: "De lado" })]}
      onUse={m => picked.push(m.id)} onChanged={async () => {}} />);
    await screen.findByText("Corpo compatível com Jonny ✓");
    await user.click(screen.getByTestId("ref-filter-body"));
    expect(screen.queryByRole("button", { name: "Prévia de Escadaria" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Prévia de De lado" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Prévia de Caminhonete" })).toBeInTheDocument();
    await user.click(screen.getByTestId("ref-filter-body"));
    await user.click(screen.getByRole("button", { name: "Prévia de Escadaria" }));
    await user.click(screen.getByTestId("ref-use"));
    expect(picked).toEqual(["stairs"]);
  });

  it("não reaproveita nota da pessoa anterior quando a medição chega atrasada", async () => {
    const user = userEvent.setup();
    const pending = Promise.withResolvers<BodyCompatibility>();
    vi.spyOn(api, "influencerHub").mockResolvedValue(hubOf({
      influencers: [person({}), person({ entity_id: N, entity_name: "Nilo" })],
    }));
    vi.mocked(api.motionBody).mockImplementation((_motion, entity) => entity === J
      ? pending.promise
      : Promise.resolve(bodyNote({ name: "Nilo", status: "mais_magro", ratio: .6, valid_frames: 4 })));
    renderApp(<MotionGallery projectId={P} motions={[motion()]} onUse={() => {}} onChanged={async () => {}} />);
    await screen.findByRole("option", { name: "Jonny" });
    await user.selectOptions(screen.getByTestId("ref-body-who"), J);
    await user.selectOptions(screen.getByTestId("ref-body-who"), N);
    await screen.findByText("Pessoa mais magra que Nilo: ele vai sair magro");
    pending.resolve(bodyNote({ status: "compativel", ratio: 1, valid_frames: 4 }));
    await waitFor(() => expect(screen.queryByText("Corpo compatível com Jonny ✓")).not.toBeInTheDocument());
    expect(screen.getByText("Pessoa mais magra que Nilo: ele vai sair magro")).toBeInTheDocument();
  });

  it("o orçamento avisa sem bloquear; resultado mostra 0–1 e 12–13 s e mantém a decisão humana", async () => {
    const user = userEvent.setup();
    const thin = bodyNote({ status: "mais_magro", ratio: .573, valid_frames: 6, reason: null });
    vi.spyOn(api, "influencerHub").mockResolvedValue(hubOf());
    vi.spyOn(api, "personSwaps").mockResolvedValue(FLOW_ENGINES);
    vi.spyOn(api, "personSwapQuote").mockResolvedValue(flowQuote({ body_compatibility: [thin] }));
    vi.spyOn(api, "createInfluencerVideo").mockResolvedValue(flowSwap({ body_compatibility: [thin] }));
    vi.spyOn(api, "sendPersonSwap").mockResolvedValue(flowSwap({
      state: "ready", state_label: "pronto", video_url: "/v", sheet_url: "/s",
      body_result: [{ ...thin, intervals: [{ start_s: 0, end_s: 1 }, { start_s: 12, end_s: 13 }] }],
    }));
    vi.spyOn(api, "bridgeStatus").mockResolvedValue(bridge(false));
    renderApp(<NewInfluencerVideo projectId={P} entityId={J} motionId="m-1" />);
    await user.click(await screen.findByRole("radio", { name: /Flow Omni/ }));
    await user.type(screen.getByTestId("video-replace"), "a pessoa no centro");
    expect(await within(screen.getByTestId("video-cost")).findByText("Pessoa mais magra que Jonny: ele vai sair magro")).toBeInTheDocument();
    const generate = screen.getByTestId("video-generate");
    expect(generate).toBeEnabled();
    await user.click(generate);
    expect(await screen.findByText("Ombros abaixo de Jonny em 0–1 s e 12–13 s")).toBeInTheDocument();
    expect(screen.getByTestId("review-approve-video")).toBeDisabled();
    await user.type(screen.getByTestId("review-note"), "Conferência humana do corpo");
    expect(screen.getByTestId("review-approve-video")).toBeEnabled();
  });
});

describe("galeria de referência numa instalação nova (13/10)", () => {
  it("Influencers vazio oferece importar o conjunto Fenaky e cria o projeto Influencers quando não há nenhum", async () => {
    const empty = hubOf({ influencers: [], motions: [], projects: [], home_project_id: null });
    vi.spyOn(api, "influencerHub").mockResolvedValueOnce(empty).mockResolvedValue(hubOf({ influencers: [] }));
    const created = vi.spyOn(api, "createProject").mockResolvedValue({ id: P } as Awaited<ReturnType<typeof api.createProject>>);
    const imported = vi.spyOn(api, "importFenakyMotions").mockResolvedValue({
      folder: "referencias/fenaky", total: 126, imported: 113, linked: 13, already: 0, failed: [], playback: [], upgraded: [],
    } as Awaited<ReturnType<typeof api.importFenakyMotions>>);
    renderApp(<InfluencersHome />);
    await userEvent.setup().click(await screen.findByRole("button", { name: "Importar conjunto Fenaky" }));
    await waitFor(() => expect(imported).toHaveBeenCalledWith(P));
    expect(created).toHaveBeenCalledWith({ name: "Influencers", language: "pt-BR", aspect_ratio: "9:16" });
    expect(await screen.findByTestId("hub-motions")).toBeInTheDocument();  // a galeria aparece com o que entrou
  });
});
