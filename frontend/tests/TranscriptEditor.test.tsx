import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import { TranscriptEditor } from "../src/components/TranscriptEditor";
import { segment, workspace } from "./fixtures";
import { answerDialog, renderStudio, toastText } from "./render";

function renderEditor(ws = workspace(), focusSegmentId: string | null = null) {
  const onChanged = vi.fn(() => Promise.resolve());
  renderStudio(<TranscriptEditor workspace={ws} focusSegmentId={focusSegmentId} onDirtyChange={vi.fn()} onChanged={onChanged} />);
  return { onChanged };
}

const rows = () => screen.getAllByTestId(/^segment-row-/);

describe("editor de falas", () => {
  it("mostra cada fala uma vez, com os blocos que ela atravessa", () => {
    renderEditor();
    expect(screen.getAllByText("Fala que cruza.")).toHaveLength(1);
    const row = screen.getByTestId("segment-row-2");
    expect(row).toHaveTextContent("01, 02");
    expect(within(row).getByTitle(/Atravessa o limite entre blocos/)).toBeInTheDocument();
    expect(within(row).getByText("atravessa o limite entre blocos")).toBeInTheDocument();
    expect(screen.getByText(/ainda\s+sem revisão auditiva/)).toBeInTheDocument();
  });

  it("edita texto e quem fala com a revisão esperada", async () => {
    const user = userEvent.setup();
    const update = vi.spyOn(api, "updateSegment").mockResolvedValue({ ...segment(3, 5_000_000, 6_500_000, "x"), revision: 2 });
    const { onChanged } = renderEditor();
    const row = screen.getByTestId("segment-row-3");
    await user.click(within(row).getByRole("button", { name: "Editar fala 03" }));
    const text = within(row).getByLabelText("Texto da fala");
    await user.clear(text);
    await user.type(text, "Terceira fala corrigida.");
    await user.type(within(row).getByLabelText("Quem fala"), "7");
    await user.click(within(row).getByRole("button", { name: "Salvar" }));
    expect(update).toHaveBeenCalledWith("s3", 1, { text: "Terceira fala corrigida.", speaker_label: "7" });
    await waitFor(() => expect(onChanged).toHaveBeenCalled());
    expect(toastText()).toContain("Fala 03 salva na revisão 2.");
  });

  it("trocar de fala com edição pendente pede confirmação", async () => {
    const user = userEvent.setup();
    renderEditor();
    await user.click(screen.getByRole("button", { name: "Editar fala 01" }));
    await user.type(screen.getByLabelText("Texto da fala"), " mudou");
    await user.click(screen.getByRole("button", { name: "Editar fala 02" }));
    await answerDialog(user, "Continuar editando");
    expect(within(screen.getByTestId("segment-row-1")).getByLabelText("Texto da fala")).toHaveValue("Primeira fala. mudou");
    await user.click(screen.getByRole("button", { name: "Editar fala 02" }));
    await answerDialog(user, "Descartar e editar outra");
    expect(within(screen.getByTestId("segment-row-2")).getByLabelText("Texto da fala")).toHaveValue("Fala que cruza.");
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

  it("excluir pede confirmação no diálogo e informa a revisão", async () => {
    const user = userEvent.setup();
    const remove = vi.spyOn(api, "deleteSegment").mockResolvedValue(undefined);
    renderEditor();
    await user.click(screen.getByRole("button", { name: "Excluir fala 04" }));
    const dialog = await screen.findByRole("dialog");
    expect(dialog).toHaveTextContent("“Quarta fala.” sai da transcrição e do SRT");
    expect(remove).not.toHaveBeenCalled();
    await answerDialog(user, "Excluir fala");
    expect(remove).toHaveBeenCalledWith("s4", 1);
  });

  it("filtra por estado e mantém visível a fala recém-decidida", async () => {
    const user = userEvent.setup();
    const ws = workspace();
    ws.segments[3] = { ...ws.segments[3]!, review: { state: "approved", approved_revision: 1, last_decision: null } };
    vi.spyOn(api, "decide").mockResolvedValue({
      recorded: true,
      decision: { id: "d", decision: "approved", subject_revision: 1, actor_kind: "human", actor_name: "Eu", created_at: "x" },
    });
    renderEditor(ws);
    const filters = screen.getByRole("group", { name: "Filtrar falas por estado" });
    expect(within(filters).getByRole("button", { name: /Todas 4/ })).toHaveAttribute("aria-pressed", "true");
    await user.click(within(filters).getByRole("button", { name: /Aprovadas 1/ }));
    expect(rows()).toHaveLength(1);
    expect(rows()[0]).toHaveTextContent("Quarta fala.");
    await user.click(within(filters).getByRole("button", { name: /Precisam revisar 3/ }));
    expect(rows()).toHaveLength(3);
    // A fala aprovada agora continua na lista até o filtro mudar (não "some" do nada).
    await user.click(screen.getByRole("button", { name: "Aprovar fala 01 (revisão 1)" }));
    expect(rows()).toHaveLength(3);
  });

  it("abrir uma fala a partir do bloco já entra em edição", () => {
    renderEditor(workspace(), "s3");
    expect(within(screen.getByTestId("segment-row-3")).getByLabelText("Texto da fala")).toHaveValue("Terceira fala.");
  });

  it("acrescenta fala digitada pelo revisor", async () => {
    const user = userEvent.setup();
    const create = vi.spyOn(api, "createSegment").mockResolvedValue(segment(5, 9_000_000, 9_500_000, "[risos]"));
    renderEditor();
    await user.click(screen.getByRole("button", { name: /Acrescentar fala/ }));
    const form = screen.getByRole("heading", { name: /Acrescentar fala/ }).closest("form")!;
    const start = within(form).getByLabelText("Início (s)");
    const end = within(form).getByLabelText("Fim (s)");
    await user.clear(start);
    await user.type(start, "9");
    await user.clear(end);
    await user.type(end, "9,5");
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
