import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { AssetRunView, BridgeStatus, PublicationView } from "../src/api/types";
import { FlowStatusIndicator } from "../src/components/FlowStatus";
import { ProjectDirectory } from "../src/pages/ProjectDirectory";
import { NewEpisode } from "../src/pages/newProject/NewEpisode";
import { workspace } from "./fixtures";
import { renderApp } from "./render";

const P = "11111111-1111-4111-8111-111111111111";
const Q = "22222222-2222-4222-8222-222222222222";
const run = { id: "fila", project_id: P, status: "ready", status_label: "pronta", items: [] } as unknown as AssetRunView;

it("a entrada global do Flow exclui projetos sem fila, mas a Biblioteca os mantém", async () => {
  vi.spyOn(api, "listProjects").mockResolvedValue([
    { ...workspace().project, id: P, name: "Com fila" },
    { ...workspace().project, id: Q, name: "Sem fila" },
  ]);
  vi.spyOn(api, "assetQueueCurrent").mockImplementation(async id => id === P ? run : null);
  const { unmount } = renderApp(<ProjectDirectory destination="flow" />);
  await screen.findByRole("heading", { name: "Com fila" });
  expect(screen.queryByRole("heading", { name: "Sem fila" })).not.toBeInTheDocument();
  unmount();
  renderApp(<ProjectDirectory destination="library" />);
  expect(await screen.findByRole("heading", { name: "Sem fila" })).toBeVisible();
  expect(screen.getByRole("heading", { name: "Com fila" })).toBeVisible();
});

it.each([true, false])("o selo continua navegável com extensão conectada=%s e respeita o projeto", async online => {
  vi.spyOn(api, "bridgeStatus").mockResolvedValue({ links: [{ id: "ponte", online }], requests: [], available: online } as unknown as BridgeStatus);
  vi.spyOn(api, "assetQueueCurrent").mockResolvedValue(run);
  const { unmount } = renderApp(<FlowStatusIndicator projectId={P} />);
  await screen.findByText(online ? "Flow conectado" : "Flow desconectado");
  await userEvent.setup().click(screen.getByRole("link"));
  expect(window.location.hash).toBe(`#/projeto/${P}/fila`);
  unmount();
  renderApp(<FlowStatusIndicator />);
  await userEvent.setup().click(screen.getByRole("link"));
  expect(window.location.hash).toBe("#/flow");
});

it("escolher uma série usa a ordem registrada, não o nome; a última escolha prevalece", async () => {
  vi.spyOn(api, "listProjects").mockResolvedValue([
    { ...workspace().project, id: P, name: "Nome que diz Ep. 99" },
    { ...workspace().project, id: Q, name: "Nome que diz Ep. 1" },
  ]);
  const draft = (episode: number) => ({ series: "Coroa", episode });
  vi.spyOn(api, "publicationQueue").mockResolvedValue({ series: [{ series: "Coroa", next_project_id: P, episodes: [
    { project_id: P, draft: draft(1) }, { project_id: Q, draft: draft(6) },
  ] }], goal: {} } as never);
  const delayed = Promise.withResolvers<PublicationView>();
  vi.spyOn(api, "publication").mockImplementation(id => id === Q ? delayed.promise : Promise.resolve({ draft: draft(1) } as never));
  renderApp(<NewEpisode initialOpen />);
  const user = userEvent.setup();
  await screen.findByRole("option", { name: "Coroa" });
  await user.selectOptions(screen.getByLabelText("Escolha a série"), "Coroa");
  expect(screen.getByLabelText("Episódio anterior")).toHaveValue(Q);
  await user.selectOptions(screen.getByLabelText("Episódio anterior"), P);
  await waitFor(() => expect(screen.getByLabelText("Número do novo episódio")).toHaveValue(2));
  delayed.resolve({ draft: draft(6) } as never);
  await waitFor(() => expect(screen.getByLabelText("Série")).toHaveValue("Coroa"));
  expect(screen.getByLabelText("Episódio anterior")).toHaveValue(P);
  expect(screen.getByLabelText("Número do novo episódio")).toHaveValue(2);
});
