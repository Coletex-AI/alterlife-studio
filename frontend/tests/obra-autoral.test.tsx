// Obra autoral (plano autoral, tarefa 7 e ponto 3): convite no projeto vazio, Roteiro autoral com conferências antes
// de enviar, proposta com as fontes lidas, “precisa de revisão” sem Aprovar, Estúdio sem player e Dividir pelo roteiro
// (rascunho de revisão; fala que atravessa o ponto fica marcada).
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type {
  AuthoredScene,
  AuthoredScriptRevision,
  AuthoredScriptView,
  LibraryView,
} from "../src/api/types";
import { Workbench } from "../src/pages/Workbench";
import { AuthoredScript } from "../src/pages/script/AuthoredScript";
import {
  mergeWithNext,
  splitScene,
  validateDraft,
} from "../src/pages/script/authoredDraft";
import { workspace } from "./fixtures";
import { renderApp, renderStudio } from "./render";

const PROJECT = "11111111-1111-4111-8111-111111111111";
const S = 1_000_000;

const library = {
  project_id: PROJECT, counts: {}, suggestions_available: false,
  entities: [
    { id: "fr", kind: "character", name: "Framboesa", review: { state: "approved" }, variants: [{ id: "aluna", name: "moça, aluna" }] },
    { id: "me", kind: "character", name: "Dona Melancia", review: { state: "draft" }, variants: [] },
    { id: "en", kind: "setting", name: "Entrada da escola", review: { state: "approved" }, variants: [{ id: "manha", name: "manhã" }] },
    { id: "cx", kind: "prop", name: "Caixa de bolo", review: { state: "approved" }, variants: [] },
  ],
} as unknown as LibraryView; // prettier-ignore

const sources = [
  {
    kind: "identidade" as const,
    ref_id: "fr",
    revision: 1,
    label: "Cadastro do personagem “Framboesa”",
    state: "approved",
    state_label: "aprovado",
    decision_id: "d1",
  },
];

function scene(
  key: string | null,
  title: string,
  seconds: number,
  lines: [string, number, number][] = [],
): AuthoredScene {
  return {
    key, title, planned_duration_us: seconds * S, where: "Entrada", what: title, starts: "", ends: "", acting: [], objects: "", camera: "Plano médio.",
    cast: [{ entity_id: "fr", variant_id: "aluna" }], setting: { entity_id: "en", variant_id: "manha" }, props: [], derived_from: [],
    lines: lines.map(([text, a, b], i) => ({ key: key ? `f0${i + 1}` : null, speaker_entity_id: "fr", speaker_label: null, text, start_us: a * S, end_us: b * S })),
  }; // prettier-ignore
}

function revision(
  extra: Partial<AuthoredScriptRevision> = {},
): AuthoredScriptRevision {
  const scenes = [
    scene("c01", "Framboesa esconde a mãe", 6, [
      ["Mãe, fica aqui fora.", 1, 2],
      ["Ninguém pode saber.", 2.5, 4],
    ]),
    scene("c02", "A caixa", 4),
  ];
  return {
    revision: 1, story: { title: "O bolo da mãe (ensaio)", logline: "", synopsis: "", cast: [] }, scenes, total_us: 10 * S, sources,
    author: "agente via MCP (Claude Code)", author_kind: "agent", note: null, created_at: "2026-10-05T12:00:00Z", status: "proposed",
    status_label: "proposta", decided_by: null, decided_kind: null, decided_at: null, decision_note: null, materialized_at: null, ...extra,
  }; // prettier-ignore
}

function view(extra: Partial<AuthoredScriptView> = {}): AuthoredScriptView {
  const current = extra.current === undefined ? revision() : extra.current;
  return {
    project_id: PROJECT, origin_kind: "vazio", current, approved: null, shown: current, changes: [], needs_review: false,
    shown_changes: [], shown_needs_review: false, current_sources: sources, revisions: current ? [current] : [], ...extra,
  }; // prettier-ignore
}

beforeEach(() => {
  vi.spyOn(api, "getLibrary").mockResolvedValue(library);
});

describe("regras do rascunho", () => {
  it("dividir mantém a chave, cria a cena nova com origem e marca a fala que atravessa o ponto", () => {
    const scenes = [
      scene("c01", "A", 6, [
        ["um", 0.5, 1.5],
        ["dois", 2.5, 3.5],
        ["três", 4, 5],
      ]),
    ];
    const { scenes: out, crossing } = splitScene(scenes, 0, 3 * S);
    expect(
      out.map((s) => [s.key, s.planned_duration_us, s.derived_from]),
    ).toEqual([
      ["c01", 3 * S, []],
      [null, 3 * S, ["c01"]],
    ]);
    expect(out[1]!.lines).toEqual([
      expect.objectContaining({ text: "três", start_us: 1 * S, end_us: 2 * S }),
    ]);
    expect(crossing).toEqual([1]); // “dois” atravessa 3 s: fica na primeira, marcada
    expect(
      validateDraft(
        { title: "T", logline: "", synopsis: "", cast: [] },
        out,
      ).some((p) => p.message.includes("fala 2: fica fora da cena")),
    ).toBe(true);
  });

  it("unir soma as durações, desloca as falas da de baixo e registra as duas origens", () => {
    const merged = mergeWithNext(
      [
        scene("c01", "A", 4, [["oi", 1, 2]]),
        scene("c02", "B", 3, [["tchau", 0.5, 1]]),
      ],
      0,
    );
    expect(merged).toHaveLength(1);
    expect(merged[0]).toMatchObject({
      key: "c01",
      planned_duration_us: 7 * S,
      derived_from: ["c01", "c02"],
    });
    expect(merged[0]!.lines[1]).toMatchObject({
      text: "tchau",
      start_us: 4.5 * S,
      end_us: 5 * S,
    });
  });
});

describe("Roteiro autoral", () => {
  it("confere duração e fala fora da cena antes de enviar", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "authoredScript").mockResolvedValue(view({ current: null }));
    const propose = vi.spyOn(api, "proposeAuthoredScript");
    renderApp(<AuthoredScript projectId={PROJECT} />);
    await screen.findByTestId("authored-script");
    expect(screen.getByTestId("authored-status")).toHaveTextContent(
      "Ainda sem revisão",
    );
    await user.click(screen.getByRole("button", { name: "Acrescentar cena" }));
    const duration = screen.getByTestId("authored-duration");
    await user.clear(duration);
    await user.type(duration, "25");
    fireEvent.blur(duration);
    const problems = await screen.findByTestId("authored-problems");
    expect(problems).toHaveTextContent("Dê um título à história.");
    expect(problems).toHaveTextContent(
      "a duração precisa ficar entre 1 e 20 s",
    );
    expect(
      screen.getByRole("button", { name: "Propor esta revisão" }),
    ).toBeDisabled();
    expect(propose).not.toHaveBeenCalled();
  });

  it("propor envia as fontes lidas e a revisão esperada", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "authoredScript").mockResolvedValue(view());
    const propose = vi
      .spyOn(api, "proposeAuthoredScript")
      .mockResolvedValue(view({ current: revision({ revision: 2 }) }));
    renderApp(<AuthoredScript projectId={PROJECT} />);
    await screen.findByTestId("authored-script");
    expect(screen.getByTestId("authored-total")).toHaveTextContent(
      "10,00 s de 180 s",
    );
    await user.click(screen.getByRole("button", { name: /^Cena c02 ·/ }));
    const title = screen.getAllByRole("textbox", { name: "Título" }).at(-1)!;
    await user.clear(title);
    await user.type(title, "A mãe entrega a caixa");
    await user.click(
      screen.getByRole("button", { name: "Propor esta revisão" }),
    );
    await waitFor(() =>
      expect(propose).toHaveBeenCalledWith(
        PROJECT,
        expect.objectContaining({
          expected_revision: 1,
          sources_read: sources,
        }),
      ),
    );
    const body = propose.mock.calls[0]![1];
    expect(body.scenes.map((s) => s.key)).toEqual(["c01", "c02"]);
    expect(body.scenes[1]!.title).toBe("A mãe entrega a caixa");
  });

  it("“precisa de revisão” esconde Aprovar e mostra o que mudou", async () => {
    const change = {
      kind: "revisao" as const,
      source_kind: "identidade" as const,
      ref_id: "fr",
      label: "Cadastro",
      recorded_revision: 1,
      current_revision: 2,
      message:
        "Cadastro do personagem “Framboesa”: na revisão 2 (a leitura usou a 1).",
    };
    vi.spyOn(api, "authoredScript").mockResolvedValue(
      view({ changes: [change], needs_review: true }),
    );
    renderApp(<AuthoredScript projectId={PROJECT} />);
    expect(
      await screen.findByTestId("authored-needs-review"),
    ).toHaveTextContent("na revisão 2 (a leitura usou a 1)");
    expect(
      screen.queryByRole("button", { name: /Aprovar a revisão/ }),
    ).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Recusar" })).toBeInTheDocument();
  });

  it("aprovar decide a revisão mais nova e avisa a página para recarregar as cenas", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "authoredScript").mockResolvedValue(view());
    const approved = revision({
      status: "approved",
      status_label: "aprovada",
      materialized_at: "x",
    });
    const decide = vi
      .spyOn(api, "decideAuthoredScript")
      .mockResolvedValue(
        view({ origin_kind: "autoral", current: approved, approved }),
      );
    const onMaterialized = vi.fn();
    renderApp(
      <AuthoredScript projectId={PROJECT} onMaterialized={onMaterialized} />,
    );
    await user.click(
      await screen.findByRole("button", { name: "Aprovar a revisão 1" }),
    );
    await waitFor(() =>
      expect(decide).toHaveBeenCalledWith(PROJECT, {
        expected_revision: 1,
        decision: "approved",
        note: null,
      }),
    );
    expect(onMaterialized).toHaveBeenCalled();
    expect(screen.getByTestId("authored-status")).toHaveTextContent(
      "Revisão 1 aprovada",
    );
  });

  it("recusar a primeira revisão mantém o rascunho para ajustar e propor de novo", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "authoredScript").mockResolvedValue(view());
    const rejected = revision({ status: "rejected", status_label: "recusada" });
    vi.spyOn(api, "decideAuthoredScript").mockResolvedValue(
      view({ current: rejected, shown: null, revisions: [rejected] }),
    );
    renderApp(<AuthoredScript projectId={PROJECT} />);
    await user.click(await screen.findByRole("button", { name: "Recusar" }));
    expect(await screen.findByTestId("authored-rejected")).toHaveTextContent(
      "o rascunho abaixo parte da recusada",
    );
    expect(screen.getAllByTestId("authored-scene")).toHaveLength(2);
  });

  it("dividir vindo do Estúdio abre a cena; a fala que atravessa o ponto fica marcada", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "authoredScript").mockResolvedValue(view());
    renderApp(<AuthoredScript projectId={PROJECT} splitKey="c01" />);
    const at = await screen.findByTestId("authored-split-at"); // a cena c01 já abre expandida
    await user.clear(at);
    await user.type(at, "3");
    fireEvent.blur(at);
    await user.click(screen.getByRole("button", { name: "Dividir aqui" }));
    const scenes = screen.getAllByTestId("authored-scene");
    expect(scenes).toHaveLength(3);
    expect(scenes[1]).toHaveTextContent("Cena nova 2");
    expect(scenes[1]).toHaveTextContent("(de c01)");
    expect(
      within(scenes[0]!).getByText(/Atravessa o ponto da divisão/),
    ).toBeInTheDocument();
    expect(screen.getByTestId("authored-problems")).toHaveTextContent(
      "Cena c01, fala 2: fica fora da cena",
    );
  });
});

describe("Estúdio", () => {
  it("projeto vazio convida para o roteiro autoral", async () => {
    const empty = workspace({
      blocks: [],
      segments: [],
      media: [],
      frames: [],
    });
    vi.spyOn(api, "getProject").mockResolvedValue({
      ...empty,
      project: { ...empty.project, origin_kind: "vazio" },
    });
    vi.spyOn(api, "diagnostics").mockResolvedValue({ checks: [] } as never);
    vi.spyOn(api, "adaptationOverview").mockResolvedValue(null as never);
    renderStudio(<Workbench projectId={PROJECT} />);
    expect(
      await screen.findByRole("button", { name: "Começar o roteiro autoral" }),
    ).toBeInTheDocument();
  });

  it("obra autoral mostra as cenas planejadas, sem player, e leva ao roteiro para dividir", async () => {
    const base = workspace({ media: [], frames: [] });
    const blocks = base.blocks.map((b, i) => ({
      ...b,
      scene_key: `c0${i + 1}`,
      frame_asset_ids: [],
    }));
    vi.spyOn(api, "getProject").mockResolvedValue({
      ...base,
      blocks,
      project: { ...base.project, origin_kind: "autoral", duration_us: 10 * S },
    });
    vi.spyOn(api, "diagnostics").mockResolvedValue({ checks: [] } as never);
    vi.spyOn(api, "adaptationOverview").mockResolvedValue(null as never);
    const { container } = renderStudio(<Workbench projectId={PROJECT} />);
    expect(await screen.findByTestId("authored-studio")).toHaveTextContent(
      "Obra autoral, sem vídeo de origem",
    );
    expect(screen.getAllByTestId("authored-studio-scene")).toHaveLength(3);
    expect(container.querySelector("video")).toBeNull();
    const user = userEvent.setup();
    await user.click(
      screen.getAllByRole("button", { name: "Dividir no Roteiro autoral" })[1]!,
    );
    await waitFor(() =>
      expect(window.location.hash).toBe(
        `#/projeto/${PROJECT}/roteiro?dividir=c02`,
      ),
    );
  });
});
