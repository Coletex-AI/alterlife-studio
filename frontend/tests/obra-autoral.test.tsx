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
  mergeConflicts,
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
    project_revision: 1, speech_rate: 2.5, speech_budgets: [],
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

  it("unir cenas compatíveis conserva tudo: textos, passagem do meio, elenco, objetos e falas deslocadas", () => {
    const a = {
      ...scene("c01", "Na entrada", 4, [["oi", 1, 2]]),
      what: "Ela chega.",
      starts: "Abre a porta.",
      ends: "Para no degrau.",
      objects: "Caixa.",
    };
    const b = {
      ...scene("c02", "Na entrada", 3, [["tchau", 0.5, 1]]), what: "Ela sai.", starts: "Vira de costas.", ends: "Some na rua.", objects: "Laço.",
      cast: [{ entity_id: "fr", variant_id: "aluna" }, { entity_id: "me", variant_id: null }],
      props: [{ entity_id: "cx", variant_id: null }],
    }; // prettier-ignore
    expect(mergeConflicts([a, b], 0)).toEqual([]);
    const { scenes: out, pending } = mergeWithNext([a, b], 0);
    expect(pending).toEqual([]);
    expect(out).toHaveLength(1);
    expect(out[0]).toMatchObject({
      key: "c01",
      planned_duration_us: 7 * S,
      derived_from: ["c01", "c02"],
      starts: "Abre a porta.",
      ends: "Some na rua.",
      objects: "Caixa. Laço.",
    });
    expect(out[0]!.what).toBe(
      "Ela chega. Passagem no meio da cena: Para no degrau. → Vira de costas.. Ela sai.",
    );
    expect(out[0]!.cast.map((c) => c.entity_id)).toEqual(["fr", "me"]);
    expect(out[0]!.props.map((c) => c.entity_id)).toEqual(["cx"]);
    expect(out[0]!.lines[1]).toMatchObject({
      text: "tchau",
      start_us: 4.5 * S,
      end_us: 5 * S,
    });
  });

  it("caso do parecer: cenário, aparência e atuação distintos viram conflitos e as cenas ficam intactas", () => {
    const a: AuthoredScene = {
      ...scene("c01", "Jardim", 5), where: "Jardim", setting: { entity_id: "jardim", variant_id: null },
      cast: [{ entity_id: "fr", variant_id: "manha" }], acting: [{ entity_id: "fr", visible: "sorri", emotion: "alegria" }],
    }; // prettier-ignore
    const b: AuthoredScene = {
      ...scene("c02", "Cozinha", 5), where: "Cozinha", setting: { entity_id: "cozinha", variant_id: null },
      cast: [{ entity_id: "fr", variant_id: "tarde" }], acting: [{ entity_id: "fr", visible: "chora", emotion: "tristeza" }],
    }; // prettier-ignore
    const before = [a, b];
    const { scenes: same, pending } = mergeWithNext(before, 0);
    expect(same).toBe(before); // nada muda até decidir
    expect(pending.map((c) => c.id).sort()).toEqual([
      "acting:fr",
      "cast:fr",
      "setting",
      "title",
      "where",
    ]);
    expect(pending.find((c) => c.id === "setting")!.options).toEqual([
      "a",
      "b",
    ]); // uma cena tem um cenário: sem “os dois”
    // Faltando uma escolha, continua sem unir.
    expect(
      mergeWithNext(before, 0, {
        title: "ambos",
        where: "b",
        setting: "b",
        "cast:fr": "b",
      }).pending.map((c) => c.id),
    ).toEqual(["acting:fr"]);
    const { scenes: out } = mergeWithNext(before, 0, {
      title: "ambos",
      where: "b",
      setting: "b",
      "cast:fr": "b",
      "acting:fr": "ambos",
    });
    expect(out).toHaveLength(1);
    expect(out[0]).toMatchObject({
      title: "Jardim / Cozinha",
      where: "Cozinha",
      setting: { entity_id: "cozinha", variant_id: null },
      cast: [{ entity_id: "fr", variant_id: "tarde" }],
    });
    expect(out[0]!.acting).toEqual([
      {
        entity_id: "fr",
        visible: "sorri; depois, chora",
        emotion: "alegria → tristeza",
      },
    ]);
  });

  it("mesmo cenário com aparências diferentes e mesmo objeto com aparências diferentes são conflitos", () => {
    const a = {
      ...scene("c01", "T", 5),
      props: [{ entity_id: "cx", variant_id: "fechada" }],
    };
    const b = {
      ...scene("c02", "T", 5),
      setting: { entity_id: "en", variant_id: "tarde" },
      props: [{ entity_id: "cx", variant_id: "aberta" }],
    };
    expect(
      mergeConflicts([a, b], 0)
        .map((c) => c.id)
        .sort(),
    ).toEqual(["props:cx", "setting"]);
  });
});

describe("Roteiro autoral", () => {
  it("estouro de fala avisa sem bloquear edição e desaparece ao encurtar", async () => {
    const user = userEvent.setup();
    const long = scene("c01", "Fala longa", 8, [[Array.from({ length: 24 }, (_, i) => `palavra${i}`).join(" "), 0, 7]]);
    vi.spyOn(api, "authoredScript").mockResolvedValue(view({ current: revision({ scenes: [long], total_us: 8 * S }), speech_rate: 2.5, project_revision: 1 }));
    renderApp(<AuthoredScript projectId={PROJECT} />);
    await screen.findByTestId("speech-budget-warning");
    expect(screen.getByRole("button", { name: /Aprovar a revisão/ })).toBeEnabled();
    await user.click(screen.getByRole("button", { name: /^Cena c01 ·/ }));
    const text = screen.getByRole("textbox", { name: "Texto da fala" });
    await user.clear(text);
    await user.type(text, "Uma fala curta.");
    expect(screen.queryByTestId("speech-budget-warning")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Propor esta revisão" })).toBeEnabled();
    await user.clear(text);
    await user.type(text, Array.from({ length: 21 }, (_, i) => `palavra${i}`).join(" "));
    expect(screen.getByTestId("speech-budget-warning")).toBeVisible();
    expect(screen.getByRole("button", { name: "Propor esta revisão" })).toBeEnabled();
  });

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

  describe("AF1: validade da revisão mostrada e renovação das fontes", () => {
    const change = {
      kind: "revisao" as const, source_kind: "identidade" as const, ref_id: "fr", label: "Cadastro", recorded_revision: 1,
      current_revision: 2, message: "Cadastro do personagem “Framboesa”: na revisão 2 (a leitura usou a 1).",
    }; // prettier-ignore
    const approved1 = revision({
      status: "approved",
      status_label: "aprovada",
      materialized_at: "x",
    });
    const rejected2 = revision({
      revision: 2,
      status: "rejected",
      status_label: "recusada",
    });
    const nowSources = [{ ...sources[0]!, revision: 2, decision_id: "d2" }];

    it("aprovada anterior desatualizada com a mais nova recusada: mostra a validade e os motivos da mostrada", async () => {
      const user = userEvent.setup();
      vi.spyOn(api, "authoredScript").mockResolvedValue(
        view({ origin_kind: "autoral", current: rejected2, approved: approved1, shown: approved1, changes: [], needs_review: false,
               shown_changes: [change], shown_needs_review: true, current_sources: nowSources, revisions: [rejected2, approved1] }),
      ); // prettier-ignore
      const propose = vi
        .spyOn(api, "proposeAuthoredScript")
        .mockResolvedValue(view({ current: revision({ revision: 3 }) }));
      const decide = vi.spyOn(api, "decideAuthoredScript");
      renderApp(<AuthoredScript projectId={PROJECT} />);
      expect(await screen.findByTestId("authored-status")).toHaveTextContent(
        "Revisão 2 recusada",
      );
      expect(screen.getByTestId("authored-shown-status")).toHaveTextContent(
        "Mostrada: revisão 1 aprovada",
      );
      expect(screen.getByTestId("authored-stale")).toHaveTextContent(
        "A revisão 1 precisa de revisão",
      );
      expect(screen.getByTestId("authored-needs-review")).toHaveTextContent(
        "na revisão 2 (a leitura usou a 1)",
      );
      // Fontes gravadas (da mostrada) e de agora, separadas.
      expect(screen.getByTestId("authored-recorded-sources")).toHaveTextContent(
        "Fontes gravadas na revisão 1",
      );
      expect(screen.getByTestId("authored-recorded-sources")).toHaveTextContent(
        "revisão 1 · aprovado",
      );
      expect(screen.getByTestId("authored-current-sources")).toHaveTextContent(
        "revisão 2 · aprovado",
      );
      // Renovar sem editar o texto: proposta nova com o mesmo texto e as fontes de agora; nada é aprovado.
      expect(
        screen.getByRole("button", { name: "Propor esta revisão" }),
      ).toBeDisabled();
      await user.click(screen.getByTestId("authored-renew"));
      await waitFor(() => expect(propose).toHaveBeenCalled());
      const body = propose.mock.calls[0]![1];
      expect(body.expected_revision).toBe(2);
      expect(body.sources_read).toEqual(nowSources);
      expect(body.scenes.map((s) => s.title)).toEqual(
        approved1.scenes.map((s) => s.title),
      );
      expect(decide).not.toHaveBeenCalled();
    });

    it("aprovada anterior em dia com a mais nova recusada: sem selo de revisão nem renovação", async () => {
      vi.spyOn(api, "authoredScript").mockResolvedValue(
        view({
          origin_kind: "autoral",
          current: rejected2,
          approved: approved1,
          shown: approved1,
          revisions: [rejected2, approved1],
        }),
      );
      renderApp(<AuthoredScript projectId={PROJECT} />);
      expect(
        await screen.findByTestId("authored-shown-status"),
      ).toHaveTextContent("Mostrada: revisão 1 aprovada");
      expect(screen.queryByTestId("authored-stale")).not.toBeInTheDocument();
      expect(screen.queryByTestId("authored-renew")).not.toBeInTheDocument();
    });

    it("sem aprovada anterior: a recusada é a referência, com a validade dela", async () => {
      const rejected1 = revision({
        status: "rejected",
        status_label: "recusada",
      });
      vi.spyOn(api, "authoredScript").mockResolvedValue(
        view({
          current: rejected1,
          shown: null,
          changes: [change],
          needs_review: true,
          revisions: [rejected1],
        }),
      );
      renderApp(<AuthoredScript projectId={PROJECT} />);
      expect(await screen.findByTestId("authored-rejected")).toHaveTextContent(
        "parte da recusada",
      );
      expect(screen.getByTestId("authored-stale")).toHaveTextContent(
        "Precisa de revisão",
      );
      expect(screen.getByTestId("authored-needs-review")).toHaveTextContent(
        "na revisão 2 (a leitura usou a 1)",
      );
      expect(screen.getByTestId("authored-renew")).toBeInTheDocument();
    });

    it("mais nova aprovada e desatualizada: motivos aparecem e a renovação propõe sem editar", async () => {
      const user = userEvent.setup();
      vi.spyOn(api, "authoredScript").mockResolvedValue(
        view({ origin_kind: "autoral", current: approved1, approved: approved1, shown: approved1, changes: [change], needs_review: true,
               shown_changes: [change], shown_needs_review: true, current_sources: nowSources }),
      ); // prettier-ignore
      const propose = vi
        .spyOn(api, "proposeAuthoredScript")
        .mockResolvedValue(view({ current: revision({ revision: 2 }) }));
      renderApp(<AuthoredScript projectId={PROJECT} />);
      expect(
        await screen.findByTestId("authored-needs-review"),
      ).toHaveTextContent("Nada é aprovado sozinho");
      expect(
        screen.queryByRole("button", { name: /Aprovar a revisão/ }),
      ).not.toBeInTheDocument();
      await user.click(screen.getByTestId("authored-renew"));
      await waitFor(() =>
        expect(propose).toHaveBeenCalledWith(
          PROJECT,
          expect.objectContaining({
            expected_revision: 1,
            sources_read: nowSources,
          }),
        ),
      );
    });
  });

  it("unir com conflito abre a decisão: nada vem escolhido e as cenas ficam até confirmar", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "authoredScript").mockResolvedValue(view());
    renderApp(<AuthoredScript projectId={PROJECT} splitKey="c01" />);
    await user.click(
      await screen.findByRole("button", { name: "Unir com a seguinte" }),
    );
    const panel = await screen.findByTestId("authored-merge");
    expect(
      within(panel).getAllByTestId("authored-merge-conflict"),
    ).toHaveLength(1); // os títulos diferem
    expect(
      within(panel).getByText(
        /De cima: “Framboesa esconde a mãe” · De baixo: “A caixa”/,
      ),
    ).toBeInTheDocument();
    expect(
      within(panel)
        .getAllByRole("radio")
        .every((r) => !(r as HTMLInputElement).checked),
    ).toBe(true);
    expect(
      within(panel).getByRole("button", { name: /Confirmar a união/ }),
    ).toBeDisabled();
    expect(screen.getAllByTestId("authored-scene")).toHaveLength(2);
    await user.click(
      within(panel).getByRole("radio", {
        name: "Manter os dois, em sequência",
      }),
    );
    await user.click(
      within(panel).getByRole("button", { name: "Confirmar a união" }),
    );
    const scenes = screen.getAllByTestId("authored-scene");
    expect(scenes).toHaveLength(1);
    expect(scenes[0]).toHaveTextContent("Framboesa esconde a mãe / A caixa");
    expect(scenes[0]).toHaveTextContent("(de c01 + c02)");
  });

  describe("AF2-F: escolhas da união valem só para o conteúdo mostrado", () => {
    async function openAndChooseBelow(
      user: ReturnType<typeof userEvent.setup>,
    ) {
      vi.spyOn(api, "authoredScript").mockResolvedValue(view());
      renderApp(<AuthoredScript projectId={PROJECT} splitKey="c01" />);
      await user.click(
        await screen.findByRole("button", { name: "Unir com a seguinte" }),
      );
      const panel = await screen.findByTestId("authored-merge");
      await user.click(
        within(panel).getByRole("radio", { name: "Manter o da cena de baixo" }),
      );
      expect(
        within(panel).getByRole("button", { name: "Confirmar a união" }),
      ).toBeEnabled();
    }
    const titles = () =>
      screen
        .getAllByTestId("authored-scene")
        .map(
          (s) => s.querySelector(".authored-scene__toggle")?.textContent ?? "",
        );

    it("controle sem mudanças: confirmar conserva a escolha", async () => {
      const user = userEvent.setup();
      await openAndChooseBelow(user);
      await user.click(
        screen.getByRole("button", { name: "Confirmar a união" }),
      );
      expect(screen.getAllByTestId("authored-scene")).toHaveLength(1);
      expect(titles()[0]).toContain("A caixa");
      expect(
        screen.queryByTestId("authored-merge-cancelled"),
      ).not.toBeInTheDocument();
    });

    it("editar a cena de baixo depois da escolha cancela a união; reabrir mostra o conteúdo atual sem escolha", async () => {
      const user = userEvent.setup();
      await openAndChooseBelow(user);
      await user.click(screen.getByRole("button", { name: /^Cena c02 ·/ }));
      const title = screen.getAllByRole("textbox", { name: "Título" }).at(-1)!;
      await user.clear(title);
      await user.type(title, "C");
      expect(screen.queryByTestId("authored-merge")).not.toBeInTheDocument();
      expect(screen.getByTestId("authored-merge-cancelled")).toHaveTextContent(
        "Nada foi unido",
      );
      expect(screen.getAllByTestId("authored-scene")).toHaveLength(2); // as cenas ficam intactas
      await user.click(screen.getByRole("button", { name: /^Cena c01 ·/ }));
      await user.click(
        screen.getAllByRole("button", { name: "Unir com a seguinte" })[0]!,
      );
      const panel = await screen.findByTestId("authored-merge");
      expect(within(panel).getByText(/De baixo: “C”/)).toBeInTheDocument();
      expect(
        within(panel)
          .getAllByRole("radio")
          .every((r) => !(r as HTMLInputElement).checked),
      ).toBe(true);
      expect(
        within(panel).getByRole("button", { name: /Confirmar a união/ }),
      ).toBeDisabled();
    });

    it("mover as cenas depois da escolha cancela a união e mantém as duas, na ordem nova", async () => {
      const user = userEvent.setup();
      await openAndChooseBelow(user);
      await user.click(screen.getByRole("button", { name: "Descer Cena c01" }));
      expect(screen.queryByTestId("authored-merge")).not.toBeInTheDocument();
      expect(
        screen.getByTestId("authored-merge-cancelled"),
      ).toBeInTheDocument();
      expect(titles().map((t) => t.slice(0, 8))).toEqual([
        "Cena c02",
        "Cena c01",
      ]);
    });

    it("dividir uma cena depois da escolha cancela a união; nada é unido", async () => {
      const user = userEvent.setup();
      await openAndChooseBelow(user);
      await user.click(screen.getByRole("button", { name: "Dividir aqui" }));
      expect(screen.queryByTestId("authored-merge")).not.toBeInTheDocument();
      expect(
        screen.getByTestId("authored-merge-cancelled"),
      ).toBeInTheDocument();
      expect(screen.getAllByTestId("authored-scene")).toHaveLength(3); // dividiu, não uniu
    });

    it("tirar uma cena depois da escolha cancela a união", async () => {
      const user = userEvent.setup();
      await openAndChooseBelow(user);
      await user.click(screen.getByRole("button", { name: "Tirar Cena c02" }));
      expect(screen.queryByTestId("authored-merge")).not.toBeInTheDocument();
      expect(
        screen.getByTestId("authored-merge-cancelled"),
      ).toBeInTheDocument();
      expect(titles()).toHaveLength(1);
      expect(titles()[0]).toContain("Framboesa esconde a mãe");
    });

    it("cena nova ainda sem chave: escolher e depois editar a cena nova também cancela", async () => {
      const user = userEvent.setup();
      vi.spyOn(api, "authoredScript").mockResolvedValue(view());
      renderApp(<AuthoredScript projectId={PROJECT} />);
      await user.click(
        await screen.findByRole("button", { name: "Acrescentar cena" }),
      );
      const fresh = screen.getAllByTestId("authored-scene")[2]!;
      await user.type(
        within(fresh).getByRole("textbox", { name: "Título" }),
        "Nova",
      );
      await user.click(screen.getByRole("button", { name: /^Cena c02 ·/ }));
      await user.click(
        screen.getAllByRole("button", { name: "Unir com a seguinte" })[0]!,
      );
      const panel = await screen.findByTestId("authored-merge");
      expect(
        within(panel).getByText(/De cima: “A caixa” · De baixo: “Nova”/),
      ).toBeInTheDocument();
      await user.click(
        within(panel).getByRole("radio", { name: "Manter o da cena de cima" }),
      );
      await user.click(screen.getByRole("button", { name: /^Cena nova 3 ·/ }));
      const title = within(
        screen.getAllByTestId("authored-scene")[2]!,
      ).getByRole("textbox", { name: "Título" });
      await user.type(title, " mudada");
      expect(screen.queryByTestId("authored-merge")).not.toBeInTheDocument();
      expect(
        screen.getByTestId("authored-merge-cancelled"),
      ).toBeInTheDocument();
      expect(screen.getAllByTestId("authored-scene")).toHaveLength(3);
    });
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

describe("EA1: fonte alterada × aprovação atualizada no Roteiro", () => {
  const approved1 = revision({ status: "approved", status_label: "aprovada", decided_by: "Revisor (agente)", decided_kind: "agent", materialized_at: "2026-10-05T12:10:00Z" }); // prettier-ignore
  const update = {
    kind: "estado" as const, source_kind: "identidade" as const, ref_id: "me", label: "Cadastro do personagem “Dona Melancia”",
    recorded_revision: 1, current_revision: 1, message: "Cadastro do personagem “Dona Melancia”: era a revisar e agora está aprovado (mesma revisão 1).",
  }; // prettier-ignore
  const removed = {
    kind: "retirado" as const, source_kind: "aparencia" as const, ref_id: "manha", label: "Aparência “manhã” de “Entrada da escola”",
    recorded_revision: 1, current_revision: null, message: "Aparência “manhã” de “Entrada da escola”: não está mais ativo na Biblioteca.",
  }; // prettier-ignore

  it("aprovação atualizada é aviso: sem “precisa de revisão” e sem Renovar", async () => {
    vi.spyOn(api, "authoredScript").mockResolvedValue(
      view({ origin_kind: "autoral", current: approved1, approved: approved1, shown: approved1, approval_updates: [update],
             shown_approval_updates: [update], approved_approval_updates: [update] }),
    ); // prettier-ignore
    renderApp(<AuthoredScript projectId={PROJECT} />);
    expect(
      await screen.findByTestId("authored-approval-updated"),
    ).toHaveTextContent("Aprovação atualizada em 1 fonte");
    expect(screen.getByTestId("authored-approval-updates")).toHaveTextContent(
      "Dona Melancia",
    );
    expect(screen.getByTestId("authored-approval-updates")).toHaveTextContent(
      "nada a renovar",
    );
    expect(screen.queryByTestId("authored-stale")).not.toBeInTheDocument();
    expect(screen.queryByTestId("authored-renew")).not.toBeInTheDocument();
  });

  it("item ou aparência retirados: mostra as cenas que citam e não oferece renovar com o mesmo texto", async () => {
    vi.spyOn(api, "authoredScript").mockResolvedValue(
      view({ origin_kind: "autoral", current: approved1, approved: approved1, shown: approved1, changes: [removed], needs_review: true,
             shown_changes: [removed], shown_needs_review: true, approved_changes: [removed], approved_needs_review: true }),
    ); // prettier-ignore
    renderApp(<AuthoredScript projectId={PROJECT} />);
    const box = await screen.findByTestId("authored-needs-review");
    expect(box).toHaveTextContent("cenas c01, c02");
    expect(box).toHaveTextContent("tire-o da cena ou escolha outro");
    expect(screen.queryByTestId("authored-renew")).not.toBeInTheDocument();
  });

  it("aprovada seguida pela Esteira com fonte alterada e proposta em dia: aprovar a proposta resolve", async () => {
    const proposed2 = revision({ revision: 2 });
    const changed = { ...update, kind: "revisao" as const, ref_id: "cx", label: "Cadastro do objeto “Caixa de bolo”", current_revision: 2,
                      message: "Cadastro do objeto “Caixa de bolo”: na revisão 2 (a leitura usou a 1)." }; // prettier-ignore
    vi.spyOn(api, "authoredScript").mockResolvedValue(
      view({ origin_kind: "autoral", current: proposed2, approved: approved1, shown: proposed2, approved_changes: [changed],
             approved_needs_review: true, revisions: [proposed2, approved1] }),
    ); // prettier-ignore
    renderApp(<AuthoredScript projectId={PROJECT} />);
    const box = await screen.findByTestId("authored-approved-stale");
    expect(box).toHaveTextContent(
      "A revisão aprovada 1, que a Esteira segue, tem fontes alteradas",
    );
    expect(box).toHaveTextContent("Aprovar a revisão 2 proposta resolve");
    expect(
      screen.getByRole("button", { name: /Aprovar a revisão 2/ }),
    ).toBeInTheDocument();
  });
});
