import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { EpisodeTiming, TimingPart } from "../src/api/timing";
import { PipelinePage } from "../src/pages/pipeline/PipelinePage";
import { TimingView } from "../src/pages/pipeline/TimingPanel";
import { PublicationPage } from "../src/pages/publication/PublicationPage";
import { largeEpisode } from "./fixtures-paginas-curtas";
import { renderApp } from "./render";

function timeline(): EpisodeTiming {
  const parts: TimingPart[] = [
    { key: "agente", seconds: null, intervals: 0 }, { key: "provedor", seconds: 3600, intervals: 2 },
    { key: "recuperacao", seconds: 1, intervals: 1 }, { key: "humano", seconds: 86400, intervals: 2 },
    { key: "testes", seconds: null, intervals: 0 },
  ];
  const span = { started_at: "2026-10-01T08:00:00Z", finished_at: "2026-10-02T10:00:00Z", elapsed_seconds: 93600, measured_seconds: 90001, unmeasured_seconds: 3599, parts };
  return { ...span, project_id: "episode", project_name: "Temporário", completed: false, completion_at: null,
    stages: [{ ...span, key: "videos", label: "Vídeos", missing: ["Agente não medido; revisão inclui a noite."] }],
    slowest_stage: "videos", slowest_basis: "comparação parcial", evidence: [{ stage: "videos", part: "humano", started_at: span.started_at, finished_at: span.finished_at, source: "history:42", reason: "Importação → decisão humana." }], notes: [] };
}

it("o gráfico diferencia parcelas desconhecidas de durações positivas curtas e conserva a espera de um dia", async () => {
  renderApp(<TimingView data={timeline()} />);
  const graph = screen.getByRole("img", { name: /^Vídeos:/ });
  expect(graph).toHaveAccessibleName(/Agente não medido/);
  expect(graph).toHaveAccessibleName(/Espera do Flow 1 h/);
  expect(graph).toHaveAccessibleName(/Até decisão humana 24 h/);
  expect(graph).toHaveAccessibleName(/Recuperação\/refação <0,01 h/);
  const stage = graph.closest("li")!;
  const details = within(stage).getByText(/^Limites e evidências/);
  await userEvent.setup().click(details);
  expect(stage.querySelector("details")).toHaveAttribute("open");
  expect(within(stage).getByText("history:42")).toBeInTheDocument();
});

it("não destaca uma etapa aparentemente lenta se não há nenhuma parcela medida", () => {
  const data = timeline();
  data.slowest_stage = null;
  data.stages[0]!.parts = data.stages[0]!.parts.map(p => ({ ...p, seconds: null, intervals: 0 }));
  renderApp(<TimingView data={data} />);
  const status = within(screen.getByTestId("timing-view")).getByRole("status");
  expect(status).toHaveTextContent(/não medido/);
  expect(status).not.toHaveTextContent("Vídeos");
});

it("falha de medição não impede abrir a cena pendente nem virar aprovação em duração", async () => {
  const data = largeEpisode();
  vi.spyOn(api, "getProject").mockResolvedValue(data.workspace);
  vi.spyOn(api, "pipeline").mockResolvedValue(data.pipeline);
  vi.spyOn(api, "pipelineRuns").mockResolvedValue([]);
  vi.spyOn(api, "listFlowExports").mockResolvedValue([]);
  vi.spyOn(api, "listResults").mockResolvedValue([]);
  vi.spyOn(api, "episodeTiming").mockRejectedValue(new Error("Cronologia indisponível"));
  renderApp(<PipelinePage projectId={data.workspace.project.id} />);
  expect(await screen.findByRole("alert")).toHaveTextContent("Cronologia indisponível");
  const action = within(screen.getByTestId("current-work")).getByRole("link");
  await userEvent.setup().click(action);
  expect(window.location.hash).toContain(data.workspace.blocks[12]!.id);
});

it("a média de uma amostra parcial explicita seu tamanho e some quando não há dados", async () => {
  vi.spyOn(api, "publicationQueue").mockResolvedValue({ series: [], goal: { start_date: "2026-10-01", end_date: "2026-10-30", followers: null, followers_date: null, followers_target: 10000, views_30_days: 0, views_target: 100000, incomplete: true, notes: [] } });
  vi.spyOn(api, "publicationAgenda").mockResolvedValue({ today: "2026-10-01", days: [], streak_days: 0, streak_last_day: null, covered_until: null, missing_days: 7, ready_without_slot: 0, warnings: [] });
  vi.spyOn(api, "listProjects").mockResolvedValue([]);
  vi.spyOn(api, "reviewer").mockResolvedValue({ name: "Pessoa", kind: "human" });
  const mean = vi.spyOn(api, "episodeTimingAverage").mockResolvedValue({ count: 1, window: 5, mean_elapsed_seconds: 14.9 * 3600, episode_ids: ["ep1"], missing_episode_ids: ["ep2"], note: "Parcial" });
  renderApp(<PublicationPage />);
  const line = await screen.findByTestId("publication-timing-average");
  expect(line).toHaveTextContent("14,9 h");
  expect(line).toHaveTextContent("1 com dados");
  expect(line).toHaveTextContent("1 não medido(s)");
  mean.mockResolvedValue({ count: 0, window: 5, mean_elapsed_seconds: null, episode_ids: [], missing_episode_ids: [], note: "Sem dados" });
  await userEvent.setup().click(screen.getByRole("button", { name: "Atualizar fila" }));
  await waitFor(() => expect(screen.queryByTestId("publication-timing-average")).toBeNull());
});
