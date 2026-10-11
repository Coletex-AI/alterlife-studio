import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import { CurrentWork } from "../src/components/CurrentWork";
import { PipelinePage } from "../src/pages/pipeline/PipelinePage";
import { ProductionPage } from "../src/pages/production/ProductionPage";
import { paths } from "../src/navigation";
import { largeEpisode } from "./fixtures-paginas-curtas";
import { renderApp } from "./render";

const P = largeEpisode().workspace.project.id;

beforeEach(() => {
  Object.defineProperty(HTMLElement.prototype, "scrollIntoView", { configurable: true, value: vi.fn() });
  vi.spyOn(api, "pipelineRuns").mockResolvedValue([]);
  vi.spyOn(api, "flowCapabilities").mockResolvedValue([]);
  vi.spyOn(api, "bridgeStatus").mockResolvedValue({ available: false, flow_open: false, links: [], requests: [] });
  vi.spyOn(api, "currentQueue").mockResolvedValue(null);
  vi.spyOn(api, "playwrightStatus").mockRejectedValue(new Error("Sem conexão no teste"));
});

function mockEpisode() {
  const data = largeEpisode();
  vi.spyOn(api, "getProject").mockResolvedValue(data.workspace);
  vi.spyOn(api, "pipeline").mockResolvedValue(data.pipeline);
  vi.spyOn(api, "listFlowExports").mockResolvedValue(data.exports);
  vi.spyOn(api, "listResults").mockResolvedValue(data.results);
  vi.spyOn(api, "getTimeline").mockResolvedValue(data.timeline);
  vi.spyOn(api, "getEpisode").mockResolvedValue(data.episode);
  vi.spyOn(api, "editing").mockResolvedValue(data.editing);
  return data;
}

describe("Produção e Esteira: pendências antes do histórico", () => {
  it("Produção abre a primeira cena pendente e conserva prontas e tentativas anteriores sob demanda", async () => {
    const data = mockEpisode();
    renderApp(<ProductionPage projectId={P} />);
    const current = await screen.findByTestId("current-work");
    const user = userEvent.setup();
    await user.click(await within(current).findByRole("link"));
    expect(window.location.hash).toBe(paths.scene(P, data.workspace.blocks[12]!.id));
    const completed = screen.getByTestId("production-completed");
    expect(completed).not.toHaveAttribute("open");
    expect(within(completed).getAllByRole("link", { hidden: true })).toHaveLength(12);
    await user.click(completed.querySelector("summary")!);
    await user.click(within(completed).getAllByRole("link")[0]!);
    expect(window.location.hash).toBe(paths.scene(P, data.workspace.blocks[0]!.id));
    await user.click(within(screen.getByRole("navigation", { name: "Etapas da Produção" })).getByRole("button", { name: "Resultados" }));
    expect(document.getElementById("production-results")).toHaveAttribute("open");
    const readyResults = screen.getByTestId("results-completed");
    expect(readyResults).not.toHaveAttribute("open");
    const pendingGroup = screen.getByRole("region", { name: "Bloco 13" });
    const history = pendingGroup.querySelector("details")!;
    expect(history).not.toHaveAttribute("open");
    await user.click(history.querySelector("summary")!);
    expect(history).toHaveAttribute("open");
    expect(within(history).getAllByTestId("result-card")).toHaveLength(11);
  });

  it("Esteira não confunde pacote, uso provisório nem etapa desatualizada com cena pronta", async () => {
    const data = mockEpisode();
    const scenes = data.pipeline.scenes;
    scenes[0] = { ...scenes[0]!, production: "pacote_pronto", blocker: "Gerar fora", stages: scenes[0]!.stages.map(s => s.key === "producao" ? { ...s, status: "externo" } : s) };
    scenes[1] = { ...scenes[1]!, production: "video_provisorio", blocker: "Concluir revisão" };
    scenes[2] = { ...scenes[2]!, stages: scenes[2]!.stages.map(s => s.key === "prompt" ? { ...s, status: "bloqueado", summary: "Fonte alterada" } : s) };
    renderApp(<PipelinePage projectId={P} />);
    const completed = await screen.findByTestId("pipeline-completed");
    expect(completed).not.toHaveAttribute("open");
    expect(within(completed).getAllByTestId("pipeline-scene")).toHaveLength(9);
    const prompt = await screen.findByRole("region", { name: "Prompt" });
    expect(within(prompt).getByTestId("pipeline-scene-title")).toHaveTextContent(scenes[2]!.title);
    await userEvent.setup().click(within(screen.getByRole("navigation", { name: "Etapas do episódio" })).getByRole("button", { name: /^Prompt/ }));
    expect(window.location.hash).toBe("");
    await userEvent.setup().click(completed.querySelector("summary")!);
    expect(completed).toHaveAttribute("open");
  });

  it("uma nova tentativa pendente impede recolher resultados mesmo se o resumo da cena ainda está pronto", async () => {
    const data = mockEpisode();
    data.results[0] = { ...data.results[0]!, status: "needs_review" };
    data.results[13] = { ...data.results[13]!, status: "superseded", stale: true };
    renderApp(<ProductionPage projectId={P} />);
    const ready = await screen.findByTestId("results-completed");
    expect(within(ready).getAllByTestId("result-group")).toHaveLength(11);
    expect(within(ready).getByRole("region", { name: "Bloco 2", hidden: true })).toBeInTheDocument();
    const pending = screen.getByRole("region", { name: "Bloco 1", hidden: true });
    expect(pending.closest('[data-testid="results-completed"]')).toBeNull();
  });

  it("quando as cenas estão prontas, a ação abre Montagem sem mudar de página", async () => {
    const data = mockEpisode();
    data.pipeline.scenes = data.pipeline.scenes.slice(0, 12);
    renderApp(<ProductionPage projectId={P} />);
    const current = await screen.findByTestId("current-work");
    await userEvent.setup().click(await within(current).findByRole("button"));
    expect(document.getElementById("production-assembly")).toHaveAttribute("open");
    expect(window.location.hash).toBe("");
  });

  it("uma ação local real precede esperas externas e o resumo não inventa conclusão na falha de consulta", async () => {
    const data = largeEpisode();
    const scene = data.pipeline.scenes[14]!;
    scene.next = { kind: "decidir_prompt", stage: "prompt", label: "Decidir o prompt", summary: [], needs_choice: true };
    scene.stages[0] = { ...scene.stages[0]!, key: "imagens", status: "externo", blocking: false };
    const view = renderApp(<CurrentWork projectId={P} pipeline={data.pipeline} error={null} />);
    await userEvent.setup().click(screen.getByTestId("current-work").querySelector("a")!);
    expect(window.location.hash).toBe(paths.scene(P, scene.block_id));
    view.rerender(<CurrentWork projectId={P} pipeline={data.pipeline} error={new Error("Consulta indisponível")} />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Consulta indisponível");
    expect(within(screen.getByTestId("current-work")).queryByRole("link")).toBeNull();
  });

  it("lote e escolhas permanecem operáveis após expansão das cenas prontas", async () => {
    const data = mockEpisode();
    const scene = data.pipeline.scenes[12]!;
    scene.next = { kind: "decidir_prompt", stage: "prompt", label: "Decidir o prompt", summary: ["Gravar direção"], needs_choice: true };
    scene.choices = [{ kind: "campo", key: "style", label: "Estilo", question: "Qual estilo?", context: [], options: [{ value: "realista", label: "Realista" }] }];
    const run = vi.spyOn(api, "runPipeline").mockResolvedValue({ run_id: "temp", steps: [], skipped: [], message: "Executado" });
    renderApp(<PipelinePage projectId={P} />);
    const user = userEvent.setup();
    const completed = await screen.findByTestId("pipeline-completed");
    await user.click(completed.querySelector("summary")!);
    const batch = screen.getByTestId("pipeline-batch");
    expect(within(batch).getByRole("button", { name: /^Executar lote/ })).toBeDisabled();
    await user.click(screen.getByRole("radio", { name: "Realista" }));
    await user.click(within(batch).getByRole("button", { name: /^Executar lote/ }));
    await waitFor(() => expect(run).toHaveBeenCalledWith(P, expect.objectContaining({ block_ids: [scene.block_id], choices: [{ block_id: scene.block_id, kind: "campo", key: "style", value: "realista", note: null }] })));
  });
});
