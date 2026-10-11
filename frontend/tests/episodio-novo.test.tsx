/// <reference lib="es2024.promise" />
import { screen, waitFor } from "@testing-library/react";
import userEvent, { type UserEvent } from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api, ApiError, type NewEpisodeResult } from "../src/api/client";
import { NewEpisode } from "../src/pages/newProject/NewEpisode";
import { renderApp } from "./render";
import { workspace } from "./fixtures";

function projects() {
  vi.spyOn(api, "listProjects").mockResolvedValue([{ ...workspace().project, id: "ep6", name: "A Herança — Ep. 6" }]);
  vi.spyOn(api, "publication").mockRejectedValue(new Error("sem ficha"));
  vi.spyOn(api, "publicationQueue").mockResolvedValue({ series: [], goal: {} as never });
}

async function fill(user: UserEvent) {
  await user.click(screen.getByRole("button", { name: "Novo episódio" }));
  await screen.findByRole("option", { name: "A Herança — Ep. 6" });
  await user.selectOptions(screen.getByLabelText("Episódio anterior"), "ep6");
  await user.type(screen.getByLabelText("Série"), "A Herança");
  await user.type(screen.getByLabelText("Número do novo episódio"), "7");
}

describe("Novo episódio", () => {
  it("orienta o primeiro projeto quando não existe episódio anterior", async () => {
    vi.spyOn(api, "listProjects").mockResolvedValue([]);
    renderApp(<NewEpisode />);
    await userEvent.click(screen.getByRole("button", { name: "Novo episódio" }));
    expect(await screen.findByText("Ainda não há episódio anterior.")).toBeVisible();
    expect(screen.getByRole("link", { name: "Novo projeto" })).toHaveAttribute("href", "#/novo");
    expect(screen.queryByRole("button", { name: "Preparar episódio" })).not.toBeInTheDocument();
  });

  it("recusa texto inválido sem gravar e deixa corrigir pelo arquivo", async () => {
    projects();
    const send = vi.spyOn(api, "newEpisode").mockRejectedValue(new ApiError(422, "invalid_operation", "A fala ficou fora da cena."));
    const user = userEvent.setup();
    renderApp(<NewEpisode />);
    await fill(user);
    await user.click(screen.getByText("Colar o conteúdo do arquivo em vez de escolher"));
    await user.type(screen.getByLabelText("Conteúdo do arquivo de roteiro"), "não é JSON");
    await user.click(screen.getByRole("button", { name: "Preparar episódio" }));
    expect(screen.getByRole("alert")).toBeVisible();
    expect(send).not.toHaveBeenCalled();
    const content = JSON.stringify({ expected_revision: 0, story: { title: "Sete" }, scenes: [] });
    await user.upload(screen.getByLabelText("Escolher arquivo de roteiro"), new File([content], "roteiro.json", { type: "application/json" }));
    expect(screen.getByLabelText("Conteúdo do arquivo de roteiro")).toHaveValue(content);
    await user.click(screen.getByRole("button", { name: "Preparar episódio" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("A fala ficou fora da cena.");
    expect(screen.getByLabelText("Conteúdo do arquivo de roteiro")).toHaveValue(content);
    expect(screen.getByRole("button", { name: "Preparar episódio" })).toBeEnabled();
  });

  it("bloqueia duplo envio durante o preparo e abre a proposta sem aprová-la", async () => {
    projects();
    const { promise, resolve: finish } = Promise.withResolvers<NewEpisodeResult>();
    vi.spyOn(api, "newEpisode").mockReturnValue(promise);
    const user = userEvent.setup();
    renderApp(<NewEpisode />);
    await fill(user);
    await user.upload(screen.getByLabelText("Escolher arquivo de roteiro"), new File(['{"story":{"title":"Sete"}}'], "roteiro.json", { type: "application/json" }));
    await user.click(screen.getByRole("button", { name: "Preparar episódio" }));
    expect(screen.getByRole("button", { name: "Preparando episódio…" })).toBeDisabled();
    expect(screen.getByLabelText("Série")).toBeDisabled();
    finish({ project_id: "ep7", episode: {} as never, script_revision: 1 });
    expect(await screen.findByText("Episódio preparado — falta aprovar o roteiro")).toBeVisible();
    await user.click(screen.getByRole("button", { name: "Abrir roteiro" }));
    await waitFor(() => expect(window.location.hash).toBe("#/projeto/ep7/roteiro"));
  });
  it("Cancelar fecha o formulário sem preparar um episódio", async () => {
    projects();
    const prepare = vi.spyOn(api, "newEpisode");
    renderApp(<NewEpisode />);
    const user = userEvent.setup();
    await fill(user);
    await user.click(screen.getByRole("button", { name: "Cancelar" }));
    expect(screen.queryByLabelText("Episódio anterior")).not.toBeInTheDocument();
    expect(prepare).not.toHaveBeenCalled();
  });
});
