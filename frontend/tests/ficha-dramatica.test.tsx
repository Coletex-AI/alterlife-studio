// Ficha dramática do personagem (D2, 04/10/2026): seção no passo Conferir, ao lado do cadastro. Mostra a revisão em
// vigor com autoria e decisão; “precisa de revisão” quando uma fonte mudou (sem aprovar); propor envia as versões das
// fontes que a tela leu. Não altera o cadastro.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api, ApiError } from "../src/api/client";
import type {
  DramaticProfileView,
  EntityView,
  ProfileRevision,
  ProfileSource,
} from "../src/api/types";
import { DramaticProfile } from "../src/pages/library/DramaticProfile";
import { renderApp } from "./render";

const entity = {
  id: "e7",
  project_id: "p",
  kind: "character",
  name: "7 dourado",
  revision: 3,
} as unknown as EntityView;
const sources: ProfileSource[] = [
  {
    kind: "identidade",
    ref_id: "e7",
    revision: 3,
    label: "Cadastro “7 dourado”",
    position: null,
    state: "approved",
    state_label: "aprovado",
    decision_id: "d-e7",
  },
  {
    kind: "aparencia",
    ref_id: "v1",
    revision: 2,
    label: "Aparência “De smoking”",
    position: null,
    state: "approved",
    state_label: "aprovado",
    decision_id: "d-v1",
  },
  {
    kind: "roteiro",
    ref_id: "p2",
    revision: 4,
    label: "Cena 02: roteiro",
    position: 2,
    state: "stale",
    state_label: "desatualizado",
    decision_id: "d-p2",
  },
];
const FIELDS = {
  role: "Rival elegante que provoca a transformação.",
  wants: "Ser o mais admirado.",
  fear_secret: "",
  contradiction: "",
  voice: "Frases curtas e irônicas.",
  relationships: "",
  visual_note: "",
};

const revision = (extra: Partial<ProfileRevision> = {}): ProfileRevision => ({
  revision: 1, fields: FIELDS, field_sources: [{ field: "voice", positions: [2, 3], note: "falas das cenas 02 e 03" }], sources,
  author: "agente via MCP (Claude Code)", author_kind: "agent", note: null, created_at: "2026-10-04T22:00:00Z",
  status: "approved", status_label: "aprovada", decided_by: "Coletex", decided_kind: "human", decided_at: "2026-10-04T22:10:00Z", decision_note: null,
  ...extra,
}); // prettier-ignore

const viewOf = (extra: Partial<DramaticProfileView> = {}): DramaticProfileView => ({
  project_id: "p", entity_id: "e7", entity_name: "7 dourado", current: null, approved: null, shown: null, changes: [], needs_review: false,
  shown_changes: [], shown_needs_review: false, current_sources: sources, revisions: [], ...extra,
}); // prettier-ignore

function show(view: DramaticProfileView) {
  vi.spyOn(api, "dramaticProfile").mockResolvedValue(view);
  return renderApp(<DramaticProfile entity={entity} mark={() => {}} />);
}

beforeEach(() => vi.restoreAllMocks());

describe("ficha dramática", () => {
  it("sem ficha: convida a escrever e propõe com as versões das fontes lidas", async () => {
    const user = userEvent.setup();
    show(viewOf());
    expect(
      await screen.findByTestId("dramatic-profile-empty"),
    ).toHaveTextContent("Ainda não há ficha dramática");
    const propose = vi.spyOn(api, "proposeDramaticProfile").mockResolvedValue(
      viewOf({
        current: revision({
          status: "proposed",
          status_label: "proposta",
          decided_by: null,
          decided_kind: null,
          decided_at: null,
        }),
      }),
    );
    await user.type(
      screen.getByLabelText("Função na história"),
      "Rival elegante.",
    );
    await user.click(
      screen.getByRole("button", { name: "Propor esta revisão" }),
    );
    await waitFor(() => expect(propose).toHaveBeenCalledTimes(1));
    const [entityId, body] = propose.mock.calls[0]!;
    expect(entityId).toBe("e7");
    expect(body.expected_revision).toBe(0);
    expect(body.fields.role).toBe("Rival elegante.");
    expect(body.sources_read).toEqual(
      sources.map(({ kind, ref_id, revision, state, decision_id }) => ({
        kind,
        ref_id,
        revision,
        state,
        decision_id,
      })),
    );
  });

  it("aprovada: mostra os campos, quem escreveu e quem aprovou", async () => {
    show(
      viewOf({
        current: revision(),
        approved: revision(),
        shown: revision(),
        revisions: [revision()],
      }),
    );
    const shown = await screen.findByTestId("dramatic-profile-shown");
    expect(shown).toHaveTextContent(
      "Rival elegante que provoca a transformação.",
    );
    expect(shown).toHaveTextContent("Frases curtas e irônicas.");
    expect(screen.getByTestId("dramatic-profile-meta")).toHaveTextContent(
      "agente via MCP (Claude Code) (agente)",
    );
    expect(screen.getByTestId("dramatic-profile-meta")).toHaveTextContent(
      "aprovada por Coletex",
    );
    expect(screen.getByText("aprovada · revisão 1")).toBeInTheDocument();
    expect(
      screen.queryByTestId("dramatic-profile-decide"),
    ).not.toBeInTheDocument();
  });

  it("fonte mudou: avisa, não oferece aprovar e permite registrar revisão nova com as fontes atuais", async () => {
    const user = userEvent.setup();
    const change = {
      kind: "revisao" as const,
      source_kind: "aparencia" as const,
      ref_id: "v1",
      label: "Aparência “De smoking”",
      recorded_revision: 1,
      current_revision: 2,
      message: "Aparência “De smoking”: na revisão 2 (a ficha usou a 1).",
    };
    const proposed = revision({
      status: "proposed",
      status_label: "proposta",
      decided_by: null,
      decided_kind: null,
      decided_at: null,
    });
    show(
      viewOf({
        current: proposed,
        shown: proposed,
        changes: [change],
        needs_review: true,
        shown_changes: [change],
        shown_needs_review: true,
        revisions: [proposed],
      }),
    );
    const alert = await screen.findByTestId("dramatic-profile-changes");
    expect(alert).toHaveTextContent("na revisão 2 (a ficha usou a 1)");
    const decide = screen.getByTestId("dramatic-profile-decide");
    expect(
      within(decide).queryByRole("button", { name: /Aprovar/ }),
    ).not.toBeInTheDocument();
    expect(
      within(decide).getByRole("button", { name: "Recusar" }),
    ).toBeInTheDocument();
    const propose = vi
      .spyOn(api, "proposeDramaticProfile")
      .mockResolvedValue(viewOf());
    await user.click(
      within(alert).getByRole("button", { name: /Registrar revisão nova/ }),
    );
    await waitFor(() => expect(propose).toHaveBeenCalledTimes(1));
    expect(propose.mock.calls[0]![1].expected_revision).toBe(1);
    expect(propose.mock.calls[0]![1].fields).toEqual(FIELDS);
  });

  it("proposta em dia: aprova pela revisão exata", async () => {
    const user = userEvent.setup();
    const proposed = revision({
      status: "proposed",
      status_label: "proposta",
      decided_by: null,
      decided_kind: null,
      decided_at: null,
    });
    show(viewOf({ current: proposed, shown: proposed, revisions: [proposed] }));
    const decide = vi.spyOn(api, "decideDramaticProfile").mockResolvedValue(
      viewOf({
        current: revision(),
        approved: revision(),
        shown: revision(),
        revisions: [revision()],
      }),
    );
    await user.click(
      await screen.findByRole("button", {
        name: "Aprovar a ficha (revisão 1)",
      }),
    );
    await waitFor(() =>
      expect(decide).toHaveBeenCalledWith("e7", {
        expected_revision: 1,
        decision: "approved",
        note: null,
      }),
    );
    expect(await screen.findByText("aprovada · revisão 1")).toBeInTheDocument();
  });

  it("fonte mudou entre a leitura e o envio: mostra o motivo e relê, sem perder o texto", async () => {
    const user = userEvent.setup();
    const reads = vi.spyOn(api, "dramaticProfile").mockResolvedValue(viewOf());
    renderApp(<DramaticProfile entity={entity} mark={() => {}} />);
    await screen.findByTestId("dramatic-profile-empty");
    vi.spyOn(api, "proposeDramaticProfile").mockRejectedValue(
      new ApiError(
        422,
        "profile_sources_changed",
        "As fontes mudaram depois da leitura em que a ficha se baseou.",
      ),
    );
    await user.type(screen.getByLabelText("Função na história"), "Rival.");
    await user.click(
      screen.getByRole("button", { name: "Propor esta revisão" }),
    );
    expect(
      await screen.findByText(/As fontes mudaram depois da leitura/),
    ).toBeInTheDocument();
    await waitFor(() => expect(reads).toHaveBeenCalledTimes(2));
    expect(screen.getByLabelText("Função na história")).toHaveValue("Rival.");
  });

  it("fontes mostram o estado lido; revisão proposta substituída aparece no histórico", async () => {
    const user = userEvent.setup();
    const older = revision({
      revision: 1,
      status: "proposed",
      status_label: "proposta",
      decided_by: null,
      decided_kind: null,
      decided_at: null,
    });
    const newer = revision({
      revision: 2,
      status: "proposed",
      status_label: "proposta",
      decided_by: null,
      decided_kind: null,
      decided_at: null,
    });
    show(viewOf({ current: newer, shown: newer, revisions: [newer, older] }));
    const sourcesFold = await screen.findByTestId("dramatic-profile-sources");
    await user.click(within(sourcesFold).getByText(/Fontes da revisão 2/));
    expect(sourcesFold).toHaveTextContent(
      "Cena 02: roteiro · rev. 4 · desatualizado",
    );
    expect(sourcesFold).toHaveTextContent(
      "Cadastro “7 dourado” · rev. 3 · aprovado",
    );
    const history = screen.getByTestId("dramatic-profile-history");
    await user.click(within(history).getByText(/Histórico da ficha/));
    expect(history).toHaveTextContent(
      "Revisão 1 · proposta (sem decisão; substituída pela revisão 2)",
    );
  });
});
