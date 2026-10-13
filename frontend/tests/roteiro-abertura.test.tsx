// Abertura do Roteiro (“Do que trata a história”) e roteiro em sequência — proposta rev. 2 aprovada por Coletex em
// 04/10/2026: a sinopse DA ADAPTAÇÃO com autoria, revisão e decisão; o original, o elenco e as fontes sob demanda;
// “precisa de revisão” quando um roteiro usado mudou (sem alterar nada sozinho); leitura compacta (ação e falas) com
// todos os campos sob demanda, inclusive continuidade; cena sem falas não é lacuna; cena desatualizada sinalizada.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { NarrativeView, PipelineScene, PipelineView, PromptsBoard, StorySynopsisView, SynopsisRevision } from "../src/api/types";
import { ScriptOverviewPage } from "../src/pages/script/ScriptOverviewPage";
import { workspace } from "./fixtures";
import { renderApp } from "./render";

const PROJECT = "11111111-1111-4111-8111-111111111111";
const ok = [{ key: "leitura", label: "Leitura", status: "ok", summary: "Aceita", details: [], warnings: [] }];
const scene = (n: number, production = "aguarda_quadro") =>
  ({ block_id: `b${n}`, position: n, title: `Rosa ${n}`, production_title: `Fruta ${n}`, start_us: 0, end_us: 1_000_000, stages: ok, blocker: null, choices: [], production, package: null, next: null }) as unknown as PipelineScene;
const view = { project_id: PROJECT, reading_version: "v", scenes: [scene(1), scene(2), scene(3, "video_validado")], export_defaults: {}, counts: {} } as unknown as PipelineView;

function entry(n: number, setting: string, extra: { dialogue?: string; state?: string; continuity?: string } = {}) {
  return {
    block_id: `b${n}`, position: n, revision: 1,
    cast: [{ entity_id: `s-${setting}`, kind: "setting", name: setting, entity_revision: 1, entity_state: "approved", references: [] }],
    prompt: {
      id: `p${n}`, revision: 4, text: `Bloco ${n}`, review: { state: extra.state ?? "approved" },
      fields: {
        identity: "Identidade da cena.", style: "Animação 3D.", composition: "Formato 9:16 (vertical).", still: "",
        action: `Onde: ${setting}.\nO que acontece: Acontece a cena ${n}.\nComeça: começo ${n}.\nTermina: fim ${n}.`,
        camera: "Plano médio.", dialogue: extra.dialogue ?? "", continuity: extra.continuity ?? "Mesma luz da cena anterior.", negatives: "Sem legendas.",
        planned_duration_us: 2_000_000,
      },
    },
  }; // prettier-ignore
}

const board = {
  project_id: PROJECT, counts: {}, without_prompt: 0, pending_proposals: 2, orphans: [],
  entries: [
    entry(1, "Porta da casa da família"),
    entry(2, "Porta da casa da família", { dialogue: "Mãe (goiaba): “Meu Deus.” (0,00–3,00 s nesta cena)" }),
    entry(3, "Sala da casa da família", { state: "stale", continuity: "As irmãs mantêm os mesmos vestidos." }),
  ],
} as unknown as PromptsBoard; // prettier-ignore

const narrative = {
  project_id: PROJECT, coverage: {}, proposals: [], blocks: [],
  context: { premise: "Duas irmãs criadas de forma desigual.", synopsis: "Uma figura deixa duas bebês-rosa na porta.", conflict: null, structure: null, characters: [], main_events: [], uncertainties: ["Só os blocos 01–08 foram vistos."] },
  context_sources: [{ proposal_id: "c", agent: "Leitura aceita copiada de “Novela — ensaio técnico”", accepted_by: "Claude Code — agente", actor_kind: "agent", accepted_at: "2026-10-03T05:49:54Z", mode: "x" }],
} as unknown as NarrativeView; // prettier-ignore

const revision = (extra: Partial<SynopsisRevision> = {}): SynopsisRevision => ({
  revision: 1, logline: "Duas irmãs deixadas bebês na porta de um casal de frutas comuns.", synopsis: "Numa noite de chuva, uma figura encapuzada deixa duas bebês na porta.",
  source_map: [{ excerpt: "figura encapuzada deixa duas bebês na porta", positions: [1, 2] }],
  sources: [1, 2, 3].map((n) => ({ block_id: `b${n}`, position: n, prompt_id: `p${n}`, prompt_revision: 4, review_state: n === 3 ? "stale" : "approved", text_sha256: "a".repeat(64) })),
  author: "Claude Code — agente", author_kind: "agent", note: null, created_at: "2026-10-04T22:00:00Z", status: "approved", status_label: "aprovada",
  decided_by: "Claude Code — agente", decided_kind: "agent", decided_at: "2026-10-04T22:05:00Z", decision_note: "Aprovada por Coletex na conversa de 04/10/2026 (registrado pelo agente).",
  ...extra,
}); // prettier-ignore

const approvedView: StorySynopsisView = {
  project_id: PROJECT, current: revision(), approved: revision(), changes: [], needs_review: false,
  shown: revision(), shown_changes: [], shown_needs_review: false, revisions: [revision()],
}; // prettier-ignore

function setup(synopsis: StorySynopsisView) {
  vi.spyOn(api, "getProject").mockResolvedValue(workspace());
  vi.spyOn(api, "pipeline").mockResolvedValue(view);
  vi.spyOn(api, "promptsBoard").mockResolvedValue(board);
  vi.spyOn(api, "narrative").mockResolvedValue(narrative);
  vi.spyOn(api, "flowOccurrences").mockResolvedValue({ project_id: PROJECT, last: [], history: [] });
  vi.spyOn(api, "storySynopsis").mockResolvedValue(synopsis);
  vi.spyOn(api, "adaptationRoles").mockResolvedValue({
    project_id: PROJECT, derived_from: null, decided: 1, undecided: 0, glossary: [{ original: "a negra", replacement: "a jabuticaba", note: "", actor: "a", actor_kind: "agent", created_at: "x" }],
    roles: [{ role_key: "character:rosa negra luna", kind: "character", original_name: "rosa negra (Luna)", decision: "project", decision_label: "usar item deste projeto", entity_id: "luna", entity_name: "Luna (jabuticaba)" }],
  } as never); // prettier-ignore
  vi.spyOn(api, "getLibrary").mockResolvedValue({ project_id: PROJECT, counts: {}, suggestions_available: false, entities: [] } as never);
}

beforeEach(() => sessionStorage.clear());

describe("abertura do Roteiro", () => {
  it("explica a história pela sinopse da adaptação aprovada; o original, o elenco e as fontes ficam recolhidos", async () => {
    setup(approvedView);
    renderApp(<ScriptOverviewPage projectId={PROJECT} />);
    const opening = await screen.findByTestId("story-opening");
    expect(within(opening).getByTestId("story-logline")).toHaveTextContent("Duas irmãs deixadas bebês na porta de um casal de frutas comuns.");
    expect(within(opening).getByTestId("story-synopsis-text")).toHaveTextContent("uma figura encapuzada deixa duas bebês na porta");
    expect(within(opening).getByText("aprovada · revisão 1")).toBeInTheDocument();
    expect(within(opening).getByTestId("story-synopsis-meta")).toHaveTextContent("escrita por Claude Code — agente (agente)");
    expect(within(opening).getByTestId("story-synopsis-meta")).toHaveTextContent("Aprovada por Coletex na conversa");
    expect(within(opening).getByTestId("story-numbers")).toHaveTextContent("3 cenas");
    expect(within(opening).getByTestId("story-numbers")).toHaveTextContent("cena 03: roteiro desatualizado");
    expect(within(opening).getByTestId("story-numbers")).toHaveTextContent("2 proposta(s) de correção dos roteiros aguardam sua avaliação");
    expect(within(opening).getByTestId("story-characters")).toHaveTextContent("Luna (jabuticaba)");
    // Sob demanda: tudo recolhido, mas presente.
    for (const id of ["story-original", "story-cast-map", "story-sources", "story-synopsis-history"]) expect(within(opening).getByTestId(id)).not.toHaveAttribute("open");
    expect(within(opening).getByTestId("story-original")).toHaveTextContent("bebês-rosa");
    expect(within(opening).getByTestId("story-original")).toHaveTextContent("aceita por Claude Code — agente (agente)");
    expect(within(opening).getByTestId("story-cast-map")).toHaveTextContent("rosa negra (Luna)Luna (jabuticaba)");
    expect(within(opening).getByTestId("story-sources")).toHaveTextContent("figura encapuzada deixa duas bebês na porta01, 02");
    expect(within(opening).getByTestId("story-sources")).toHaveTextContent("03 rev. 4 (desatualizado)");
  });

  it("roteiro usado mudou: precisa de revisão; registrar revisão nova com o mesmo texto não aprova nem altera roteiros", async () => {
    const user = userEvent.setup();
    const change = { kind: "revisao" as const, block_id: "b2", position: 2, prompt_id: "p2", recorded_revision: 4, current_revision: 5, message: "Cena 02: roteiro na revisão 5 (a sinopse usou a 4)." };
    const changed: StorySynopsisView = { ...approvedView, changes: [change], needs_review: true, shown_changes: [change], shown_needs_review: true };
    setup(changed);
    const two = revision({ revision: 2, status: "proposed", status_label: "proposta", decided_by: null, decided_kind: null, decided_at: null, decision_note: null });
    const proposed = { ...approvedView, current: two, shown: two };
    const propose = vi.spyOn(api, "proposeStorySynopsis").mockResolvedValue(proposed);
    const decide = vi.spyOn(api, "decideStorySynopsis").mockResolvedValue({ ...proposed, current: revision({ revision: 2 }), approved: revision({ revision: 2 }) });
    renderApp(<ScriptOverviewPage projectId={PROJECT} />);
    const alert = await screen.findByTestId("story-synopsis-changes");
    expect(alert).toHaveTextContent("Cena 02: roteiro na revisão 5 (a sinopse usou a 4).");
    expect(screen.getByText("aprovada · revisão 1 · precisa de revisão")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Aprovar a sinopse" })).not.toBeInTheDocument();
    await user.click(within(alert).getByRole("button", { name: /Registrar revisão nova com os roteiros atuais/ }));
    await waitFor(() =>
      expect(propose).toHaveBeenCalledWith(PROJECT, expect.objectContaining({ expected_revision: 1, logline: revision().logline, synopsis: revision().synopsis })),
    );
    // A revisão nova fica proposta: aprovar é outra decisão, explícita, e acontece em Para aprovar (12/10).
    const link = await screen.findByRole("link", { name: "Decidir a sinopse em Para aprovar (revisão 2)" });
    expect(link.getAttribute("href")).toMatch(/^#\/para-aprovar\?origem=roteiro&pedido=/);
    expect(screen.queryByRole("button", { name: "Aprovar a sinopse" })).not.toBeInTheDocument();
    expect(decide).not.toHaveBeenCalled();
  });

  it("sem sinopse: diz isso, sem inventar, e mantém o original sob demanda", async () => {
    setup({ project_id: PROJECT, current: null, approved: null, changes: [], needs_review: false, shown: null, shown_changes: [], shown_needs_review: false, revisions: [] });
    renderApp(<ScriptOverviewPage projectId={PROJECT} />);
    expect(await screen.findByTestId("story-synopsis-empty")).toHaveTextContent("Ainda não há sinopse da adaptação.");
    expect(screen.queryByTestId("story-logline")).not.toBeInTheDocument();
    expect(screen.getByTestId("story-original")).toBeInTheDocument();
  });
});

describe("S1 (revisão do Codex de 03d3a04): o selo e o aviso descrevem o texto mostrado", () => {
  const rejected = revision({ revision: 2, synopsis: "Outra sinopse, recusada.", status: "rejected", status_label: "recusada", decision_note: "não serve", decided_by: "Coletex", decided_kind: "human" });
  const change = { kind: "revisao" as const, block_id: "b1", position: 1, prompt_id: "p1", recorded_revision: 4, current_revision: 5, message: "Cena 01: roteiro na revisão 5 (a sinopse usou a 4)." };

  it("mais nova recusada + aprovada anterior desatualizada: mostra a 1 com o aviso dela e propõe com o texto dela, sem aprovar", async () => {
    const user = userEvent.setup();
    setup({ project_id: PROJECT, current: rejected, approved: revision(), changes: [], needs_review: false, shown: revision(), shown_changes: [change], shown_needs_review: true, revisions: [rejected, revision()] });
    const propose = vi.spyOn(api, "proposeStorySynopsis").mockResolvedValue(approvedView);
    const decide = vi.spyOn(api, "decideStorySynopsis");
    renderApp(<ScriptOverviewPage projectId={PROJECT} />);
    expect(await screen.findByTestId("story-synopsis-text")).toHaveTextContent("uma figura encapuzada deixa duas bebês na porta");
    expect(screen.getByText("aprovada · revisão 1 · precisa de revisão")).toBeInTheDocument();
    expect(screen.queryByText(/revisão 2 recusada/)).not.toBeInTheDocument();
    expect(screen.getByTestId("story-synopsis-shown")).toHaveTextContent("Mostrando a revisão 1 (aprovada). A revisão 2, mais nova, foi recusada por Coletex");
    expect(screen.getByTestId("story-synopsis-shown")).toHaveTextContent("(nota: não serve)");
    const alert = screen.getByTestId("story-synopsis-changes");
    expect(alert).toHaveTextContent("O texto mostrado (revisão 1, aprovada) precisa de revisão");
    expect(alert).toHaveTextContent("Cena 01: roteiro na revisão 5 (a sinopse usou a 4).");
    // Histórico preservado, com a recusa e quem decidiu.
    expect(screen.getByTestId("story-synopsis-history")).toHaveTextContent("Revisão 2 · recusada");
    expect(screen.getByTestId("story-synopsis-history")).toHaveTextContent("decidida por Coletex")
    await user.click(within(alert).getByRole("button", { name: /Registrar revisão nova com os roteiros atuais \(texto da revisão 1\)/ }));
    await waitFor(() =>
      expect(propose).toHaveBeenCalledWith(PROJECT, expect.objectContaining({ expected_revision: 2, synopsis: revision().synopsis, logline: revision().logline })),
    );
    expect(decide).not.toHaveBeenCalled();
  });

  it("controle: mais nova recusada + aprovada anterior ainda válida: mostra a 1 aprovada, sem aviso de revisão", async () => {
    setup({ project_id: PROJECT, current: rejected, approved: revision(), changes: [], needs_review: false, shown: revision(), shown_changes: [], shown_needs_review: false, revisions: [rejected, revision()] });
    renderApp(<ScriptOverviewPage projectId={PROJECT} />);
    expect(await screen.findByText("aprovada · revisão 1")).toBeInTheDocument();
    expect(screen.getByTestId("story-synopsis-shown")).toHaveTextContent("Mostrando a revisão 1 (aprovada)");
    expect(screen.queryByTestId("story-synopsis-changes")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Aprovar a sinopse" })).not.toBeInTheDocument();
  });

  it("recusada sem aprovada anterior: nenhum texto mostrado, o selo diz isso", async () => {
    const only = revision({ revision: 1, status: "rejected", status_label: "recusada" });
    setup({ project_id: PROJECT, current: only, approved: null, changes: [], needs_review: false, shown: null, shown_changes: [], shown_needs_review: false, revisions: [only] });
    renderApp(<ScriptOverviewPage projectId={PROJECT} />);
    expect(await screen.findByTestId("story-synopsis-empty")).toHaveTextContent("A última revisão da sinopse foi recusada e não há outra aprovada.");
    expect(screen.getByText("revisão 1 recusada · nenhuma aprovada")).toBeInTheDocument();
    expect(screen.queryByTestId("story-synopsis-text")).not.toBeInTheDocument();
    expect(screen.queryByTestId("story-synopsis-changes")).not.toBeInTheDocument();
  });
});

describe("roteiro em sequência", () => {
  it("as sequências (agrupadas pelo cenário) levam à leitura compacta; todos os campos sob demanda, com continuidade", async () => {
    const user = userEvent.setup();
    setup(approvedView);
    renderApp(<ScriptOverviewPage projectId={PROJECT} />);
    const sequences = await screen.findByTestId("story-sequences");
    expect(within(sequences).getAllByRole("button").map((b) => b.textContent)).toEqual(["01–02 · Porta da casa da família", "03 · Sala da casa da família"]);
    expect(screen.getByText(/agrupadas pelo cenário de cada cena/)).toBeInTheDocument();
    await user.click(within(sequences).getByRole("button", { name: /03 · Sala/ }));
    const reading = await screen.findByTestId("script-reading");
    expect(screen.getByRole("button", { name: "Roteiro em sequência" })).toHaveAttribute("aria-pressed", "true");
    const scenes = within(reading).getAllByTestId("reading-scene");
    expect(scenes).toHaveLength(3);
    // Compacta: o que acontece e as falas; cena sem falas é só “sem falas”, sem aviso de lacuna.
    expect(within(scenes[0]!).getByTestId("reading-action")).toHaveTextContent("Acontece a cena 1.");
    expect(within(scenes[0]!).getByTestId("reading-dialogue")).toHaveTextContent("Cena sem falas.");
    expect(scenes[0]).not.toHaveTextContent(/lacuna/i);
    expect(within(scenes[1]!).getByTestId("reading-dialogue")).toHaveTextContent("Mãe (goiaba): “Meu Deus.” 0,00–3,00 s");
    expect(within(scenes[0]!).queryByText("começo 1.")).not.toBeInTheDocument();
    // Cena 03 desatualizada: sinalizada, com o texto atual.
    expect(within(scenes[2]!).getByTestId("reading-stale")).toHaveTextContent("Roteiro desatualizado");
    // Todos os campos sob demanda, inclusive continuidade.
    const all = within(scenes[2]!).getByTestId("reading-all-fields");
    expect(all).not.toHaveAttribute("open");
    expect(all).toHaveTextContent("ContinuidadeAs irmãs mantêm os mesmos vestidos.");
    expect(all).toHaveTextContent("Evitar");
    await user.click(within(reading).getByRole("button", { name: "Ver todos os campos de todas as cenas" }));
    expect(within(reading).getAllByTestId("reading-all-fields").every((d) => d.hasAttribute("open"))).toBe(true);
  });
});
