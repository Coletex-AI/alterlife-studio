// Conclusão da rodada de leitura narrativa: motivo ao descartar (e leituras descartadas com o motivo) e o aviso de
// frame provavelmente de outro plano também na leitura ACEITA da cena (pelo corte visual, qualquer origem).
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { NarrativeProposal, NarrativeView } from "../src/api/types";
import { StoryPage } from "../src/pages/story/StoryPage";
import { workspace } from "./fixtures";
import { renderApp } from "./render";

const PROJECT = "11111111-1111-4111-8111-111111111111";
const claim = (text: string, frames: string[]) => ({
  text, basis: "observado" as const, confidence: "alta" as const, evidence: { frame_ids: frames, segment_ids: [] },
});
const reading = { block_id: "b2", title: "A rosa negra varre", setting: claim("Sala da casa.", ["fOutro"]), characters: [], objects: [], dialogue: [], uncertainties: [] };

function proposal(over: Partial<NarrativeProposal> = {}): NarrativeProposal {
  return {
    id: "np-velha", project_id: PROJECT, agent: "Claude (pacote L-d0db5b)", via: "arquivo", status: "pending", created_at: "2026-10-03T00:05:00Z",
    has_context: false, block_ids: ["b2"], accepted_block_ids: [], context_accepted: false, warnings: [], stale_blocks: [],
    document: { format: "alterlife.narrative-reading/1", project_id: PROJECT, agent: "Claude", context: null, blocks: [{ ...reading, setting: claim("Sala.", ["fBom"]) }] },
    ...over,
  } as NarrativeProposal;
}

function view(over: Partial<NarrativeView> = {}): NarrativeView {
  return {
    project_id: PROJECT, context: null,
    blocks: [
      { block_id: "b2", position: 7, current_title: "Sete", start_us: 37_600_000, end_us: 47_820_000, reading: reading as never,
        proposal_id: "aceita", agent: "Claude Code (MCP)", accepted_by: "Claude Code — agente", accepted_actor_kind: "agent", pending_proposals: 0, versions: 1 },
    ],
    coverage: { blocos: 1, com_leitura: 1, pendentes: 0, sem_leitura: 0, leituras_aguardando: 0, blocos_aguardando: 0 },
    proposals: [],
    ...over,
  };
}

function mockPage() {
  vi.spyOn(api, "getProject").mockResolvedValue(workspace());
  vi.spyOn(api, "reviewer").mockResolvedValue({ name: "Claude Code — agente (ensaio técnico)", kind: "agent" });
  vi.spyOn(api, "analysisPackages").mockResolvedValue([]);
}

describe("descartar com motivo", () => {
  it("o motivo digitado vai com o descarte", async () => {
    const user = userEvent.setup();
    mockPage();
    vi.spyOn(api, "narrative").mockResolvedValue(view({ proposals: [proposal()], coverage: { ...view().coverage, leituras_aguardando: 1 } }));
    const discard = vi.spyOn(api, "discardNarrative").mockResolvedValue(proposal({ status: "discarded" }));
    renderApp(<StoryPage projectId={PROJECT} />);
    const card = await screen.findByTestId("narrative-proposal");
    await user.click(within(card).getByRole("button", { name: "Descartar" }));
    await user.type(await screen.findByRole("textbox", { name: "Motivo do descarte (opcional)" }), "Superada pela leitura aceita.");
    await user.click(screen.getByRole("button", { name: "Descartar leitura" }));
    await waitFor(() => expect(discard).toHaveBeenCalledWith("np-velha", "Superada pela leitura aceita."));
  });

  it("leituras descartadas aparecem com quem descartou e o motivo", async () => {
    mockPage();
    vi.spyOn(api, "narrative").mockResolvedValue(
      view({
        proposals: [
          proposal({ status: "discarded", resolved_by: "Claude Code — agente (ensaio técnico)", resolved_actor_kind: "agent", resolved_at: "2026-10-03T12:00:00Z",
                     resolution_note: "Superada; o que faltava entrou na revisão das cenas 01–05." }),
        ],
      }),
    );
    renderApp(<StoryPage projectId={PROJECT} />);
    const list = await screen.findByTestId("discarded-proposals");
    expect(list).toHaveTextContent("Leituras descartadas (1)");
    expect(list).toHaveTextContent("Claude (pacote L-d0db5b)");
    expect(list).toHaveTextContent("descartada por Claude Code — agente (ensaio técnico) (agente)");
    expect(list).toHaveTextContent("Motivo: Superada; o que faltava entrou na revisão das cenas 01–05.");
  });
});

describe("leitura aceita com frame de outro plano", () => {
  it("a cena mostra o aviso e marca a miniatura", async () => {
    mockPage();
    vi.spyOn(api, "narrative").mockResolvedValue(
      view({
        blocks: [
          { ...view().blocks[0]!, other_shot_evidence: [
            { block_id: "b2", position: 7, field: "Onde", basis: "observado", text: "Sala da casa.", frame_id: "fOutro", time: "37,73 s",
              mark: "antes do corte de imagem em 38,00 s: provavelmente ainda o plano da cena 06" } ] },
        ],
      }),
    );
    renderApp(<StoryPage projectId={PROJECT} />);
    const warn = await screen.findByTestId("block-other-shot");
    expect(warn).toHaveTextContent("Onde (Visto): “Sala da casa.” — frame de 37,73 s");
    expect(warn).toHaveTextContent("provavelmente ainda o plano da cena 06");
    expect(warn).toHaveTextContent("provável, não certa");
    const block = screen.getAllByTestId("story-block")[0]!;
    expect(within(block).getByTestId("frame-other-shot")).toHaveTextContent("outro plano?");
  });
});
