// Aba Influencer (F2-26, MVP1): ficha ligada à Biblioteca (gravar envia a leitura; aprovar só sem pendências),
// banco de movimentos (“só pesquisa” visível e impedido) e rascunho de post com rótulo de IA, sem envio.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type {
  ImageAsset,
  InfluencerFields,
  InfluencerListView,
  InfluencerPostView,
  InfluencerProfileView,
  InfluencerRevision,
  MotionView,
} from "../src/api/types";
import { InfluencerPage } from "../src/pages/influencer/InfluencerPage";
import { InfluencerProfile } from "../src/pages/influencer/InfluencerProfile";
import { parseHash, paths } from "../src/navigation";
import { renderApp } from "./render";

const P = "11111111-1111-4111-8111-111111111111";
const E = "22222222-2222-4222-8222-222222222222";

const asset = (id: string): ImageAsset => ({
  id, kind: "reference_image", file_name: `${id}.png`, mime_type: "image/png", sha256: id.repeat(8), size_bytes: 10,
  width: 9, height: 16, availability: "available", created_at: "2026-10-08T20:00:00Z",
}); // prettier-ignore

const FIELDS: InfluencerFields = {
  handle: "@bigode.do.teste", adult_age: "uns 40 anos", persona: "Professor de academia exagerado.", niche: "humor de academia",
  language: "português do Brasil", catchphrases: ["Mais uma série!", "O bigode não cansa.", "Isso é aquecimento."],
  signature_dance: "Gira o bigode.", recurring_bit: "Carrega geladeira como halter.", limits: "", face: "Rosto largo.",
  hair: "Preto, para trás.", beard: "Bigode gigante em espiral.", skin: "Morena clara.", body: "Ombros largos.",
  signature_trait: "Bigode gigante.", voice: "", voice_rights: "", disclosure: "Personagem virtual criado com IA.",
}; // prettier-ignore

const options: InfluencerProfileView["options"] = {
  entity_revision: 2, entity_state: "approved", entity_state_label: "aprovado", entity_decision_id: "d-e", identity_spec: "",
  variants: [],
  references: [
    { id: "r-frente", variant_id: null, caption: "frente", asset: asset("a1"), revision: 1, state: "approved", state_label: "aprovado", decision_id: "d-1" },
    { id: "r-corpo", variant_id: null, caption: "corpo inteiro", asset: asset("a2"), revision: 3, state: "approved", state_label: "aprovado", decision_id: "d-2" },
  ],
}; // prettier-ignore

const revision = (extra: Partial<InfluencerRevision> = {}): InfluencerRevision => ({
  revision: 1, fields: FIELDS, look: { variant_id: null, master_reference_id: "r-frente", views: [{ reference_id: "r-corpo", view: "corpo_inteiro" }] },
  sources: [], author: "Coletex", author_kind: "human", note: null, created_at: "2026-10-08T20:00:00Z", status: "draft",
  status_label: "rascunho", decided_by: null, decided_kind: null, decided_at: null, decision_note: null, ...extra,
}); // prettier-ignore

const profileOf = (extra: Partial<InfluencerProfileView> = {}): InfluencerProfileView => ({
  project_id: P, entity_id: E, entity_name: "Zeca Bigode", current: null, approved: null, shown: null, changes: [],
  needs_review: false, shown_changes: [], shown_needs_review: false, approval_blockers: [], options, revisions: [], ...extra,
}); // prettier-ignore

const motion = (extra: Partial<MotionView> = {}): MotionView => ({
  id: "m-1", project_id: P, title: "Giro do bigode", kind: "danca", kind_label: "dança", original_name: "giro.mp4",
  original_sha256: "f".repeat(64), original_bytes: 1000, duration_us: 6_000_000, width: 1080, height: 1920, fps: "30",
  has_audio: true, origin: "gravado por nós", performer: "Ana", rights: "own", rights_label: "gravado por nós", rights_note: "",
  keep_audio: false, trim_start_us: 0, trim_end_us: 6_000_000, checks: { full_body: true, single_person: true, no_cuts: true, anonymous_person: true },
  notes: "", derived: { revision: 2, trim_sha256: "e".repeat(64), trim_bytes: 500, trim_has_audio: false, sheet_frames: 12, sheet_fps: 2 },
  compat: { trim_duration_us: 6_000_000, duration_ok: true, aspect_label: "9:16", aspect_ok: true, blockers: [], warnings: [], usable: true },
  revision: 2, created_at: "2026-10-08T20:00:00Z", updated_at: "2026-10-08T20:00:00Z", ...extra,
}); // prettier-ignore

const research = motion({
  id: "m-2", title: "Reel de referência", rights: "research_only", rights_label: "só pesquisa", revision: 1,
  compat: { ...motion().compat, usable: false, blockers: ["Só pesquisa: guardado para estudo, nunca vai para um post."] },
}); // prettier-ignore

const listOf = (extra: Partial<InfluencerListView> = {}): InfluencerListView => ({
  project_id: P, project_name: "Influencer — teste",
  influencers: [{ entity_id: E, entity_name: "Zeca Bigode", handle: "@bigode.do.teste", niche: "humor de academia",
    signature_trait: "Bigode gigante.", status: "approved", status_label: "aprovada", revision: 1, approved_revision: 1,
    needs_review: false, master: asset("a1"), posts: 0, ready_posts: 0 }],
  candidates: [], ...extra,
}); // prettier-ignore

beforeEach(() => vi.restoreAllMocks());

describe("rota", () => {
  it("abre a aba e a ficha pelo endereço", () => {
    expect(parseHash(paths.influencer(P))).toMatchObject({ area: "influencer", projectId: P, entityId: undefined });
    expect(parseHash(paths.influencer(P, E))).toMatchObject({ area: "influencer", entityId: E });
  });
});

describe("ficha do influencer", () => {
  it("grava revisão em rascunho enviando a leitura da Biblioteca; aprovar só sem pendências", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "influencerProfile").mockResolvedValue(profileOf());
    const save = vi.spyOn(api, "saveInfluencerProfile").mockResolvedValue(
      profileOf({ current: revision({ fields: { ...FIELDS, catchphrases: ["Mais uma série!"] } }), shown: revision(), revisions: [revision()],
        approval_blockers: ["Escreva os 3 bordões (há 1)."] }), // prettier-ignore
    );
    renderApp(<InfluencerProfile projectId={P} entityId={E} />);
    const card = await screen.findByTestId("influencer-profile");
    expect(within(card).getByText("sem ficha")).toBeInTheDocument();

    await user.click(within(screen.getByTestId("influencer-look-refs")).getAllByRole("radio", { name: "Imagem-mestra" })[0]!);
    await user.selectOptions(screen.getByRole("combobox", { name: "Vista de corpo inteiro" }), "corpo_inteiro");
    await user.type(screen.getByRole("textbox", { name: /Traço absurdo-marca/ }), "Bigode gigante.");
    await user.type(screen.getByRole("textbox", { name: "Bordão 1" }), "Mais uma série!");
    await user.click(screen.getByRole("button", { name: "Gravar revisão (rascunho)" }));

    await waitFor(() => expect(save).toHaveBeenCalledTimes(1));
    const [entityId, body] = save.mock.calls[0]!;
    expect(entityId).toBe(E);
    expect(body.expected_revision).toBe(0);
    expect(body.look).toEqual({ variant_id: null, master_reference_id: "r-frente", views: [{ reference_id: "r-corpo", view: "corpo_inteiro" }] });
    expect(body.fields.signature_trait).toBe("Bigode gigante.");
    expect(body.fields.catchphrases).toEqual(["Mais uma série!"]);
    expect(body.sources_read).toEqual([
      { kind: "identidade", ref_id: E, revision: 2, state: "approved", decision_id: "d-e" },
      { kind: "imagem", ref_id: "r-frente", revision: 1, state: "approved", decision_id: "d-1" },
      { kind: "imagem", ref_id: "r-corpo", revision: 3, state: "approved", decision_id: "d-2" },
    ]);
    // Pendência impede aprovar, com o motivo visível.
    expect(await screen.findByTestId("influencer-profile-blockers")).toHaveTextContent("Escreva os 3 bordões");
    expect(screen.getByRole("button", { name: "Aprovar ficha (revisão 1)" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Aprovar ficha (revisão 1)" })).toHaveAccessibleDescription("Escreva os 3 bordões (há 1).");
  });

  it("mostra o que mudou na Biblioteca e não oferece aprovar a revisão antiga", async () => {
    const approved = revision({ status: "approved", status_label: "aprovada", decided_by: "Coletex", decided_at: "2026-10-08T21:00:00Z" });
    vi.spyOn(api, "influencerProfile").mockResolvedValue(
      profileOf({
        current: approved, approved, shown: approved, revisions: [approved], shown_needs_review: true, needs_review: true,
        shown_changes: [{ kind: "revisao", source_kind: "identidade", ref_id: E, label: "Cadastro “Zeca Bigode”", recorded_revision: 1,
          current_revision: 2, message: "Cadastro “Zeca Bigode”: na revisão 2 (a ficha usou a 1)." }],
      }),
    ); // prettier-ignore
    renderApp(<InfluencerProfile projectId={P} entityId={E} />);
    const alert = await screen.findByTestId("influencer-profile-changes");
    expect(alert).toHaveTextContent("na revisão 2 (a ficha usou a 1)");
    expect(alert).toHaveTextContent("nenhum rosto é trocado sozinho");
    expect(screen.getByText(/aprovada · revisão 1 · precisa de revisão/)).toBeInTheDocument();
    expect(screen.queryByTestId("influencer-profile-decide")).not.toBeInTheDocument();
    // Sem editar nada, gravar continua disponível para registrar a Biblioteca de agora.
    expect(screen.getByRole("button", { name: "Gravar revisão (rascunho)" })).toBeEnabled();
  });
});

describe("aba Influencer", () => {
  function mockPage(posts: InfluencerPostView[] = []) {
    vi.spyOn(api, "influencers").mockResolvedValue(listOf());
    vi.spyOn(api, "influencerMotions").mockResolvedValue([motion(), research]);
    vi.spyOn(api, "influencerPosts").mockResolvedValue(posts);
    vi.spyOn(api, "influencerProfile").mockResolvedValue(
      profileOf({ current: revision({ status: "approved" }), approved: revision({ status: "approved" }), shown: revision({ status: "approved" }), revisions: [revision({ status: "approved" })] }),
    ); // prettier-ignore
  }

  it("lista o influencer e mostra o movimento só de pesquisa impedido, com o motivo", async () => {
    mockPage();
    renderApp(<InfluencerPage projectId={P} />);
    const list = await screen.findByTestId("influencer-list");
    expect(within(list).getByRole("link", { name: "Zeca Bigode" })).toHaveAttribute("href", paths.influencer(P, E));
    const blocked = await screen.findByTestId("motion-m-2");
    expect(blocked).toHaveTextContent("só pesquisa · nunca vai para post");
    expect(blocked).toHaveTextContent("Só pesquisa: guardado para estudo, nunca vai para um post.");
    expect(screen.getByTestId("motion-m-1")).toHaveTextContent("pode ir para post");
  });

  it("referência de terceiro permite origem e post sem exigir licença ou aviso adicional", async () => {
    const user = userEvent.setup();
    mockPage();
    vi.mocked(api.influencerMotions).mockResolvedValue([
      motion({ rights: "third_party", rights_label: "referência de terceiro", performer: "", rights_note: "",
        origin: "https://exemplo.invalid/video — Autor — 10/10/2026" }),
      research,
    ]);
    renderApp(<InfluencerPage projectId={P} />);
    const form = await screen.findByTestId("motion-import");
    await user.click(within(form).getByRole("radio", { name: "Referência de terceiro" }));
    expect(within(form).getByRole("textbox", { name: "Origem (link, autor, data)" })).toBeEnabled();
    expect(within(form).queryByRole("textbox", { name: /Licença/ })).not.toBeInTheDocument();
    expect(within(form).queryByText(/música pode não ter direito/)).not.toBeInTheDocument();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Novo rascunho" }));
    const editor = screen.getByTestId("post-editor");
    await user.selectOptions(within(editor).getByRole("combobox", { name: "Influencer" }), E);
    await user.click(within(editor).getByRole("radio", { name: /Movimento guiado/ }));
    const choices = screen.getByTestId("post-motions");
    expect(within(choices).getByRole("radio", { name: /Giro do bigode/ })).toBeEnabled();
    expect(within(choices).getByRole("radio", { name: /Reel de referência/ })).toBeDisabled();
  });

  it("rascunho de movimento guiado: só pesquisa não é selecionável; salva com rótulo de IA e sem envio", async () => {
    const user = userEvent.setup();
    mockPage();
    const saved: InfluencerPostView = {
      id: "post-1", project_id: P, entity_id: E, entity_name: "Zeca Bigode", profile_revision: 1, title: "Gira o bigode", route: "guided_motion",
      route_label: "movimento guiado", motion_id: "m-1", motion_revision: 2, motion_title: "Giro do bigode", hook: "Gira o bigode",
      caption: "Desafio", ai_label: "Conteúdo criado com IA · personagem virtual.", full_caption: "", status: "draft", ready: true,
      blockers: [], revision: 1, created_at: "", updated_at: "",
    }; // prettier-ignore
    const save = vi.spyOn(api, "saveInfluencerPost").mockResolvedValue(saved);
    renderApp(<InfluencerPage projectId={P} />);
    await user.click(await screen.findByRole("button", { name: "Novo rascunho" }));
    const editor = screen.getByTestId("post-editor");
    await user.selectOptions(within(editor).getByRole("combobox", { name: "Influencer" }), E);
    await user.click(within(editor).getByRole("radio", { name: /Movimento guiado/ }));
    const choices = within(screen.getByTestId("post-motions"));
    expect(choices.getByRole("radio", { name: /Reel de referência/ })).toBeDisabled();
    await user.click(choices.getByRole("radio", { name: /Giro do bigode/ }));
    await user.type(within(editor).getByRole("textbox", { name: "Gancho dos 0–2 s" }), "Gira o bigode");
    await user.type(within(editor).getByRole("textbox", { name: "Legenda" }), "Desafio");
    expect(screen.getByTestId("post-caption-preview")).toHaveTextContent("Desafio Conteúdo criado com IA · personagem virtual.");
    expect(await screen.findByTestId("post-compare")).toBeInTheDocument();

    vi.mocked(api.influencerPosts).mockResolvedValue([saved]);
    await user.click(within(editor).getByRole("button", { name: "Salvar rascunho" }));
    await waitFor(() => expect(save).toHaveBeenCalledTimes(1));
    const [projectId, postId, body] = save.mock.calls[0]!;
    expect([projectId, postId]).toEqual([P, null]);
    expect(body).toMatchObject({
      expected_revision: 0, entity_id: E, profile_revision: 1, route: "guided_motion", motion_id: "m-1", motion_revision: 2,
      hook: "Gira o bigode", caption: "Desafio", ai_label: "Conteúdo criado com IA · personagem virtual.",
    }); // prettier-ignore
    const post = await screen.findByTestId("post-post-1");
    expect(post).toHaveTextContent("entradas prontas · nada enviado");
    expect(within(post).getByRole("link", { name: /Pacote de entrada/ })).toHaveAttribute("href", "/api/influencer-posts/post-1/package.zip");
  });

  it("post com pendência mostra o motivo e não oferece o pacote", async () => {
    mockPage([
      {
        id: "post-2", project_id: P, entity_id: E, entity_name: "Zeca Bigode", profile_revision: 1, title: "Antigo", route: "image_to_video",
        route_label: "imagem → vídeo", motion_id: null, motion_revision: null, motion_title: null, hook: "G", caption: "", ai_label: "IA",
        full_caption: "IA", status: "draft", ready: false, revision: 1, created_at: "", updated_at: "",
        blockers: ["A ficha em vigor é a revisão 2; este post usa a 1. Troque para a revisão nova se quiser (o rosto não muda sozinho)."],
      },
    ]); // prettier-ignore
    renderApp(<InfluencerPage projectId={P} />);
    const post = await screen.findByTestId("post-post-2");
    expect(post).toHaveTextContent("rascunho com pendências");
    expect(post).toHaveTextContent("o rosto não muda sozinho");
    expect(within(post).queryByRole("link", { name: /Pacote de entrada/ })).not.toBeInTheDocument();
  });
});
