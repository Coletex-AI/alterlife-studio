// Página História (leitura narrativa): cobertura, base de cada afirmação, aceite em grupo e autoria × decisão.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { NarrativeProposal, NarrativeView } from "../src/api/types";
import { parseHash, paths } from "../src/navigation";
import { StoryPage } from "../src/pages/story/StoryPage";
import { workspace } from "./fixtures";
import { renderApp } from "./render";

const PROJECT = "11111111-1111-4111-8111-111111111111";

const reading = {
  block_id: "b1",
  title: "O cartaz e a semelhança",
  setting: { text: "Rua de terra.", basis: "observado" as const, confidence: "alta" as const, evidence: { frame_ids: ["f1"], segment_ids: [] } },
  characters: [
    {
      name: "personagem verde",
      emotion: { text: "Encanto.", basis: "inferido" as const, confidence: "media" as const, evidence: { frame_ids: [], segment_ids: [] } },
      behavior: [],
    },
  ],
  objects: [],
  dialogue: [{ segment_id: "s1", speaker: "personagem verde", basis: "inferido" as const, confidence: "baixa" as const }],
  uncertainties: ["Quem fala não é confirmado pela imagem."],
};

function proposal(over: Partial<NarrativeProposal> = {}): NarrativeProposal {
  return {
    id: "np1", project_id: PROJECT, agent: "Claude Code (MCP)", via: "mcp", status: "pending", created_at: "2026-10-02T20:00:00Z",
    has_context: true, block_ids: ["b1", "b2"], accepted_block_ids: [], context_accepted: false, warnings: ["Cobertura parcial: 2 de 3 blocos lidos."],
    document: {
      format: "alterlife.narrative-reading/1", project_id: PROJECT, agent: "Claude Code (MCP)",
      context: { synopsis: "Ela acha que se parece com o cartaz.", characters: [], main_events: [], uncertainties: [] },
      blocks: [reading, { ...reading, block_id: "b2", title: "A ideia", setting: null, characters: [], dialogue: [], uncertainties: [] }],
    },
    ...over,
  };
}

function view(over: Partial<NarrativeView> = {}): NarrativeView {
  return {
    project_id: PROJECT,
    context: null,
    blocks: [
      { block_id: "b1", position: 1, current_title: "Bloco 1", start_us: 0, end_us: 4_000_000, reading: null, pending_proposals: 1 },
      { block_id: "b2", position: 2, current_title: "Bloco 2", start_us: 4_000_000, end_us: 7_000_000, reading: null, pending_proposals: 1 },
      { block_id: "b3", position: 3, current_title: "Bloco 3", start_us: 7_000_000, end_us: 10_000_000, reading: null, pending_proposals: 0 },
    ],
    coverage: { blocos: 3, com_leitura: 0, pendentes: 2, sem_leitura: 1 },
    proposals: [proposal()],
    ...over,
  };
}

describe("página História", () => {
  it("endereço próprio entre Estúdio e Biblioteca", () => {
    expect(parseHash(paths.story(PROJECT))).toEqual({ page: "project", projectId: PROJECT, area: "historia" });
  });

  it("mostra cobertura, quem decide, e aceita em grupo só os blocos escolhidos", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "getProject").mockResolvedValue(workspace());
    vi.spyOn(api, "narrative").mockResolvedValue(view());
    vi.spyOn(api, "reviewer").mockResolvedValue({ name: "Claude Code — agente (ensaio técnico)", kind: "agent" });
    const accept = vi.spyOn(api, "acceptNarrative").mockResolvedValue(proposal({ status: "partial", accepted_block_ids: ["b1"] }));
    renderApp(<StoryPage projectId={PROJECT} />);
    expect(await screen.findByTestId("story-coverage")).toHaveTextContent("0 de 3 blocos lidos · 2 aguardando · 1 sem leitura");
    expect(await screen.findByTestId("story-reviewer")).toHaveTextContent("Claude Code — agente (ensaio técnico) (agente, por delegação)");
    const card = screen.getByTestId("narrative-proposal");
    expect(card).toHaveTextContent("Leitura de Claude Code (MCP)");
    expect(card).toHaveTextContent("Aviso: Cobertura parcial");
    await user.click(within(card).getByText("Ver o que a leitura diz"));
    expect(within(card).getAllByText("Visto").length).toBeGreaterThan(0);
    expect(within(card).getAllByText("Inferido").length).toBeGreaterThan(0);
    expect(within(card).getAllByText("“Primeira fala.”", { exact: false }).length).toBeGreaterThan(0);
    await user.click(within(card).getByRole("checkbox", { name: /Cena 02/ }));
    await user.click(within(card).getByRole("button", { name: "Aceitar contexto e 1 bloco(s)" }));
    expect(accept).toHaveBeenCalledWith("np1", { block_ids: ["b1"], include_context: true });
  });

  it("bloco com leitura aceita mostra autoria do agente separada de quem aceitou", async () => {
    vi.spyOn(api, "getProject").mockResolvedValue(workspace());
    vi.spyOn(api, "reviewer").mockResolvedValue({ name: "Coletex", kind: "human" });
    vi.spyOn(api, "narrative").mockResolvedValue(
      view({
        proposals: [],
        coverage: { blocos: 3, com_leitura: 1, pendentes: 0, sem_leitura: 2 },
        blocks: [
          { block_id: "b1", position: 1, current_title: "Bloco 1", start_us: 0, end_us: 4_000_000, reading, proposal_id: "np1",
            agent: "Claude Code (MCP)", accepted_by: "Coletex", accepted_actor_kind: "human", pending_proposals: 0 },
          { block_id: "b2", position: 2, current_title: "Bloco 2", start_us: 4_000_000, end_us: 7_000_000, reading: null, pending_proposals: 0 },
          { block_id: "b3", position: 3, current_title: "Bloco 3", start_us: 7_000_000, end_us: 10_000_000, reading: null, pending_proposals: 0 },
        ],
      }),
    );
    renderApp(<StoryPage projectId={PROJECT} />);
    const [first, second] = await screen.findAllByTestId("story-block");
    expect(first).toHaveTextContent("O cartaz e a semelhança");
    expect(first).toHaveTextContent("Leitura de Claude Code (MCP) · aceita por Coletex (usuário)");
    expect(first).toHaveTextContent("Dúvidas: Quem fala não é confirmado pela imagem.");
    expect(second).toHaveTextContent("Sem leitura.");
  });
});
