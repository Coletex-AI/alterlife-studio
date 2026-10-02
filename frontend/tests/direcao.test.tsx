// Etapa 4 (voz): a transcrição só preenche um rascunho; o texto é conferido antes de confirmar; nada é gerado.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { DirectionNote } from "../src/api/types";
import { DirectionNotes } from "../src/components/DirectionNotes";
import { block } from "./fixtures";
import { PROJECT } from "./fixtures3";
import { renderStudio, toastText } from "./render";

const BLOCKS = [block(1, 0, 5), block(2, 5, 10)];

function note(extra: Partial<DirectionNote> = {}): DirectionNote {
  return {
    id: "n1",
    project_id: PROJECT,
    block_id: BLOCKS[1]!.id,
    block_position: 2,
    origin: "voice",
    text: "Deixe o bloco dois mais lento.",
    status: "draft",
    status_label: "rascunho (ainda não é instrução)",
    has_audio: true,
    audio_bytes: 20_000,
    job_id: "j1",
    machine_text: "Deixe o bloco dois mais lento.",
    edited_from_machine: false,
    transcription: { state: "done", message: null, method: { tool: "TVideo" } },
    revision: 2,
    confirmed_by: null,
    confirmed_at: null,
    created_at: "2026-10-02T12:00:00Z",
    updated_at: "2026-10-02T12:00:00Z",
    ...extra,
  };
}

describe("aba Direção", () => {
  it("rascunho da voz é editável e só confirma depois de salvo", async () => {
    vi.spyOn(api, "listDirectionNotes").mockResolvedValue([note()]);
    const update = vi.spyOn(api, "updateDirectionNote").mockResolvedValue(note({ revision: 3, text: "Bloco 2 mais lento." }));
    const confirm = vi.spyOn(api, "confirmDirectionNote").mockResolvedValue(note({ status: "confirmed", revision: 3 }));
    const user = userEvent.setup();
    renderStudio(<DirectionNotes projectId={PROJECT} blocks={BLOCKS} />);

    const item = await screen.findByTestId("direction-note");
    expect(item).toHaveTextContent("rascunho (ainda não é instrução)");
    expect(item).toHaveTextContent("por voz");
    expect(item).toHaveTextContent("confira o texto antes de confirmar");
    expect(screen.getByText(/nada é gerado nem executado/)).toBeInTheDocument();
    const field = within(item).getByLabelText(/Texto da instrução/);
    await user.clear(field);
    await user.type(field, "Bloco 2 mais lento.");
    const confirmButton = within(item).getByRole("button", { name: "Confirmar como instrução" });
    expect(confirmButton).toBeDisabled();
    await user.click(within(item).getByRole("button", { name: "Salvar texto" }));
    expect(update).toHaveBeenCalledWith("n1", 2, { text: "Bloco 2 mais lento.", block_id: BLOCKS[1]!.id });
    expect(confirm).not.toHaveBeenCalled();
  });

  it("confirma a instrução sem gerar nada e mostra a transcrição original quando editada", async () => {
    vi.spyOn(api, "listDirectionNotes").mockResolvedValue([note({ text: "Bloco 2 mais lento.", edited_from_machine: true })]);
    const confirm = vi.spyOn(api, "confirmDirectionNote").mockResolvedValue(note({ status: "confirmed", revision: 3 }));
    const user = userEvent.setup();
    renderStudio(<DirectionNotes projectId={PROJECT} blocks={BLOCKS} />);
    const item = await screen.findByTestId("direction-note");
    expect(item).toHaveTextContent("Transcrição original: “Deixe o bloco dois mais lento.”");
    await user.click(within(item).getByRole("button", { name: "Confirmar como instrução" }));
    expect(confirm).toHaveBeenCalledWith("n1", 2);
    await waitFor(() => expect(toastText()).toMatch(/Instrução confirmada. Nada foi gerado./));
  });

  it("transcrição em andamento bloqueia a edição; sem TVideo pede para digitar", async () => {
    vi.spyOn(api, "listDirectionNotes").mockResolvedValue([
      note({ id: "a", text: "", machine_text: null, transcription: { state: "pending", message: null, method: {} } }),
      note({
        id: "b",
        text: "",
        machine_text: null,
        transcription: { state: "unavailable", message: "TVideo indisponível: pasta não encontrada", method: {} },
      }),
    ]);
    renderStudio(<DirectionNotes projectId={PROJECT} blocks={BLOCKS} />);
    const [pending, missing] = await screen.findAllByTestId("direction-note");
    expect(pending!).toHaveTextContent("Transcrevendo no seu computador");
    expect(within(pending!).getByLabelText(/Texto da instrução/)).toBeDisabled();
    expect(within(pending!).getByRole("button", { name: "Confirmar como instrução" })).toBeDisabled();
    expect(missing!).toHaveTextContent("Sem transcrição: TVideo indisponível");
    expect(within(missing!).getByLabelText(/Texto da instrução/)).toBeEnabled();
  });

  it("escrever uma instrução cria rascunho", async () => {
    vi.spyOn(api, "listDirectionNotes").mockResolvedValue([]);
    const create = vi.spyOn(api, "createDirectionNote").mockResolvedValue(note({ origin: "typed", has_audio: false }));
    const user = userEvent.setup();
    renderStudio(<DirectionNotes projectId={PROJECT} blocks={BLOCKS} />);
    expect(await screen.findByText("Nenhuma nota de direção.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Escrever instrução" }));
    const form = screen.getByRole("region", { name: "Escrever instrução" });
    await user.type(within(form).getByLabelText("Instrução"), "Mais close no 6.");
    await user.selectOptions(within(form).getByLabelText("Vale para"), BLOCKS[0]!.id);
    await user.click(within(form).getByRole("button", { name: "Salvar rascunho" }));
    expect(create).toHaveBeenCalledWith(PROJECT, { text: "Mais close no 6.", block_id: BLOCKS[0]!.id });
  });

  it("texto digitado e não salvo conta como alteração pendente para o Estúdio", async () => {
    vi.spyOn(api, "listDirectionNotes").mockResolvedValue([]);
    const onDirty = vi.fn();
    const user = userEvent.setup();
    renderStudio(<DirectionNotes projectId={PROJECT} blocks={BLOCKS} onDirtyChange={onDirty} />);
    await user.click(await screen.findByRole("button", { name: "Escrever instrução" }));
    const form = screen.getByRole("region", { name: "Escrever instrução" });
    await user.type(within(form).getByLabelText("Instrução"), "Texto que ainda não salvei");
    await waitFor(() => expect(onDirty).toHaveBeenLastCalledWith(true));
    await user.clear(within(form).getByLabelText("Instrução"));
    await waitFor(() => expect(onDirty).toHaveBeenLastCalledWith(false));
  });
});
