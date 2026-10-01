import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import { PlayerProvider } from "../src/components/player";
import { TranscriptEditor } from "../src/components/TranscriptEditor";
import { segment, workspace } from "./fixtures";

function renderEditor(ws = workspace()) {
  const onChanged = vi.fn(() => Promise.resolve());
  render(
    <PlayerProvider>
      <TranscriptEditor workspace={ws} focusSegmentId={null} onDirtyChange={vi.fn()} onChanged={onChanged} announce={vi.fn()} />
    </PlayerProvider>,
  );
  return { onChanged };
}

describe("editor de falas", () => {
  beforeEach(() => {
    vi.spyOn(window, "confirm").mockReturnValue(true);
  });

  it("mostra cada fala uma vez, com os blocos que ela atravessa", () => {
    renderEditor();
    expect(screen.getAllByText("Fala que cruza.")).toHaveLength(1);
    const row = screen.getByTestId("segment-row-2");
    expect(row).toHaveTextContent("01, 02");
    expect(within(row).getByTitle(/Atravessa um limite/)).toBeInTheDocument();
    expect(screen.getByText(/ainda sem\s+revisão auditiva/)).toBeInTheDocument();
  });

  it("edita texto e quem fala com a revisão esperada", async () => {
    const user = userEvent.setup();
    const update = vi.spyOn(api, "updateSegment").mockResolvedValue({ ...segment(3, 5_000_000, 6_500_000, "x"), revision: 2 });
    const { onChanged } = renderEditor();
    const row = screen.getByTestId("segment-row-3");
    await user.click(within(row).getByRole("button", { name: "Editar" }));
    const text = within(row).getByLabelText("Texto da fala");
    await user.clear(text);
    await user.type(text, "Terceira fala corrigida.");
    await user.type(within(row).getByLabelText("Quem fala"), "7");
    await user.click(within(row).getByRole("button", { name: "Salvar" }));
    expect(update).toHaveBeenCalledWith("s3", 1, { text: "Terceira fala corrigida.", speaker_label: "7" });
    await waitFor(() => expect(onChanged).toHaveBeenCalled());
  });

  it("aprova a fala na revisão exibida", async () => {
    const user = userEvent.setup();
    const decide = vi.spyOn(api, "decide").mockResolvedValue({
      recorded: true,
      decision: { id: "d", decision: "approved", subject_revision: 1, actor_kind: "human", actor_name: "Eu", created_at: "x" },
    });
    renderEditor();
    await user.click(screen.getByRole("button", { name: "Aprovar fala 01 (revisão 1)" }));
    expect(decide).toHaveBeenCalledWith({
      subject_type: "transcript_segment",
      subject_id: "s1",
      subject_revision: 1,
      decision: "approved",
    });
  });

  it("excluir pede confirmação e informa a revisão", async () => {
    const user = userEvent.setup();
    const remove = vi.spyOn(api, "deleteSegment").mockResolvedValue(undefined);
    renderEditor();
    await user.click(screen.getByRole("button", { name: "Excluir fala 04" }));
    expect(window.confirm).toHaveBeenCalled();
    expect(remove).toHaveBeenCalledWith("s4", 1);
  });

  it("acrescenta fala digitada pelo revisor", async () => {
    const user = userEvent.setup();
    const create = vi.spyOn(api, "createSegment").mockResolvedValue(segment(5, 9_000_000, 9_500_000, "[risos]"));
    renderEditor();
    await user.click(screen.getByRole("button", { name: /Acrescentar fala/ }));
    const form = screen.getByRole("heading", { name: /Acrescentar fala/ }).closest("form")!;
    const [start, end] = within(form).getAllByRole("textbox");
    await user.clear(start!);
    await user.type(start!, "9");
    await user.clear(end!);
    await user.type(end!, "9,5");
    await user.type(within(form).getByLabelText("Texto"), "[[risos]"); // "[[" digita "[" literal
    await user.click(within(form).getByRole("button", { name: "Acrescentar" }));
    expect(create).toHaveBeenCalledWith("11111111-1111-4111-8111-111111111111", {
      expected_transcript_revision: 1,
      start_us: 9_000_000,
      end_us: 9_500_000,
      text: "[risos]",
      speaker_label: undefined,
    });
  });
});
