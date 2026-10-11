/// <reference lib="es2024.promise" />
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api, ApiError, type PersonaImportResult } from "../src/api/client";
import { PersonaExport, PersonaImport } from "../src/pages/library/PersonaPackage";
import { renderApp } from "./render";

const reload = async () => undefined;

describe("Pacote portátil de personagem", () => {
  it("orienta a escolha do arquivo antes de importar", async () => {
    const send = vi.spyOn(api, "importPersonaPackage");
    renderApp(<PersonaImport projectId="temporario" onImported={reload} />);
    await userEvent.click(screen.getByRole("button", { name: "Importar pacote de personagem" }));
    await userEvent.click(screen.getByRole("button", { name: "Importar neste projeto" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Escolher .persona.zip");
    expect(send).not.toHaveBeenCalled();
    expect(screen.getByLabelText("Escolher .persona.zip")).toBeEnabled();
  });

  it("bloqueia troca e duplo envio enquanto confere e mantém o arquivo para corrigir uma recusa", async () => {
    const pending = Promise.withResolvers<PersonaImportResult>();
    vi.spyOn(api, "importPersonaPackage").mockReturnValue(pending.promise);
    renderApp(<PersonaImport projectId="temporario" onImported={reload} />);
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Importar pacote de personagem" }));
    const input = screen.getByLabelText("Escolher .persona.zip") as HTMLInputElement;
    await user.upload(input, new File(["zip adulterado"], "Jonny.persona.zip", { type: "application/zip" }));
    await user.click(screen.getByRole("button", { name: "Importar neste projeto" }));
    expect(input).toBeDisabled();
    expect(screen.getByRole("button", { name: "Conferindo e importando…" })).toBeDisabled();
    pending.reject(new ApiError(422, "persona_invalid", "Pacote recusado: uma imagem foi alterada."));
    expect(await screen.findByRole("alert")).toHaveTextContent("uma imagem foi alterada");
    expect(input).toBeEnabled();
    expect(input.files?.[0]?.name).toBe("Jonny.persona.zip");
    expect(screen.getByRole("button", { name: "Importar neste projeto" })).toBeEnabled();
    await user.upload(input, new File(["outro zip"], "Jonny-corrigido.persona.zip", { type: "application/zip" }));
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(input.files?.[0]?.name).toBe("Jonny-corrigido.persona.zip");
  });

  it("não baixa com catálogo indisponível e permite reler os objetos", async () => {
    vi.spyOn(api, "getLibrary").mockRejectedValueOnce(new Error("Catálogo indisponível")).mockResolvedValue({
      project_id: "temporario", entities: [], counts: { draft: 0, needs_review: 0, approved: 0, rejected: 0, stale: 0 }, suggestions_available: false,
    });
    renderApp(<PersonaExport projectId="temporario" entityId="jonny" name="Jonny" />);
    await userEvent.click(screen.getByRole("button", { name: "Baixar pacote do personagem" }));
    await screen.findByRole("alert");
    expect(screen.getByRole("button", { name: "Baixar .persona.zip" })).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "Tentar de novo" }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Baixar .persona.zip" })).toBeEnabled());
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });
});
