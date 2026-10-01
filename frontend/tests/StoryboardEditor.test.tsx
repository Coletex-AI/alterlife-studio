import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api, ApiError } from "../src/api/client";
import { PlayerProvider } from "../src/components/player";
import { BlockDetails, BlockList } from "../src/components/StoryboardEditor";
import { block, workspace } from "./fixtures";
import { answerDialog, renderStudio, toastText } from "./render";

function renderDetails(ws = workspace(), index = 0, extra: { onGoToBlock?: (id: string) => void } = {}) {
  const onChanged = vi.fn(() => Promise.resolve());
  const onDirtyChange = vi.fn();
  const target = ws.blocks[index]!;
  const nextPending = ws.blocks.find((b, i) => i > index && b.review.state !== "approved") ?? null;
  renderStudio(
    <BlockDetails
      workspace={ws}
      block={target}
      onDirtyChange={onDirtyChange}
      onChanged={onChanged}
      onOpenSegment={vi.fn()}
      nextPending={nextPending}
      onGoToBlock={extra.onGoToBlock ?? vi.fn()}
    />,
  );
  return { onChanged, onDirtyChange, target };
}

describe("painel do bloco", () => {
  it("põe a revisão humana antes da edição e separa observado de interpretação", () => {
    renderDetails();
    const review = screen.getByRole("region", { name: "Revisão humana" });
    const form = screen.getByRole("form", { name: "Editar bloco 01" });
    expect(review.compareDocumentPosition(form) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(screen.getByLabelText(/Visual observado/)).toHaveValue("Visual 1");
    expect(screen.getByLabelText(/Leitura narrativa/)).toHaveValue("Leitura 1");
    expect(screen.getByText(/interpretação, não observação/)).toBeInTheDocument();
    expect(screen.getByText(/limites aproximados/)).toBeInTheDocument();
    expect(screen.getByText("Tudo salvo.")).toBeInTheDocument();
  });

  it("marca alterações não salvas e salva com a revisão esperada", async () => {
    const user = userEvent.setup();
    const update = vi.spyOn(api, "updateBlock").mockResolvedValue({ ...block(1, 0, 4_000_000), revision: 2 });
    const { onChanged, onDirtyChange, target } = renderDetails();
    const title = screen.getByLabelText("Título");
    await user.clear(title);
    await user.type(title, "Cartaz na rua");
    expect(screen.getByText("Alterações não salvas")).toBeInTheDocument();
    expect(onDirtyChange).toHaveBeenLastCalledWith(true);
    // Decisões ficam bloqueadas enquanto há edição pendente.
    expect(screen.queryByRole("button", { name: /Aprovar revisão/ })).not.toBeInTheDocument();
    expect(screen.getByText(/Salve ou descarte as alterações antes de decidir/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Salvar/ }));
    expect(update).toHaveBeenCalledWith(target.id, 1, { title: "Cartaz na rua" });
    await waitFor(() => expect(onChanged).toHaveBeenCalled());
    expect(toastText()).toContain("Bloco 01 salvo na revisão 2.");
  });

  it("Ctrl+S salva", async () => {
    const user = userEvent.setup();
    const update = vi.spyOn(api, "updateBlock").mockResolvedValue(block(1, 0, 4_000_000));
    renderDetails();
    await user.type(screen.getByLabelText(/Incertezas/), " Conferir.");
    await user.keyboard("{Control>}s{/Control}");
    expect(update).toHaveBeenCalledWith("b1", 1, { uncertainty_notes: "Incerteza 1 Conferir." });
  });

  it("avisa que mover o fim ajusta o bloco seguinte e desatualiza a aprovação dele", async () => {
    const user = userEvent.setup();
    const ws = workspace();
    ws.blocks[1] = { ...ws.blocks[1]!, review: { state: "approved", approved_revision: 1, last_decision: null } };
    renderDetails(ws);
    const end = screen.getByLabelText("Fim (s)");
    await user.clear(end);
    await user.type(end, "4,5");
    expect(screen.getByText(/o início do bloco 02 passa a 4,50 s \(a aprovação dele ficará desatualizada\)/)).toBeInTheDocument();
  });

  it("tempo inválido mostra erro e não deixa salvar", async () => {
    const user = userEvent.setup();
    renderDetails();
    const start = screen.getByLabelText("Início (s)");
    await user.clear(start);
    await user.type(start, "abc");
    expect(screen.getByText(/Início: use segundos/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Salvar/ })).toBeDisabled();
  });

  it("conflito de revisão não sobrescreve e oferece recarregar", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "updateBlock").mockRejectedValue(
      new ApiError(409, "revision_conflict", "Bloco 01 foi alterado (revisão atual 2, esperada 1).", { current_revision: 2 }),
    );
    const { onChanged } = renderDetails();
    await user.type(screen.getByLabelText("Título"), "!");
    await user.click(screen.getByRole("button", { name: /Salvar/ }));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Conflito de revisão");
    expect(alert).toHaveTextContent("revisão atual 2");
    expect(onChanged).not.toHaveBeenCalled();
    await user.click(within(alert).getByRole("button", { name: /Recarregar/ }));
    expect(onChanged).toHaveBeenCalled();
  });

  it("aprova exatamente a revisão exibida", async () => {
    const user = userEvent.setup();
    const decide = vi.spyOn(api, "decide").mockResolvedValue({
      recorded: true,
      decision: { id: "d", decision: "approved", subject_revision: 3, actor_kind: "human", actor_name: "Eu", created_at: "x" },
    });
    const ws = workspace();
    ws.blocks[0] = { ...ws.blocks[0]!, revision: 3 };
    renderDetails(ws);
    await user.click(screen.getByRole("button", { name: /Aprovar revisão 3/ }));
    expect(decide).toHaveBeenCalledWith({
      subject_type: "storyboard_block",
      subject_id: "b1",
      subject_revision: 3,
      decision: "approved",
      note: undefined,
    });
    await waitFor(() => expect(toastText()).toContain("Bloco 01 aprovado (revisão 3)."));
  });

  it("rejeita com motivo opcional", async () => {
    const user = userEvent.setup();
    const decide = vi.spyOn(api, "decide").mockResolvedValue({
      recorded: true,
      decision: { id: "d", decision: "rejected", subject_revision: 1, actor_kind: "human", actor_name: "Eu", created_at: "x" },
    });
    renderDetails();
    await user.click(screen.getByRole("button", { name: "Rejeitar…" }));
    await user.type(screen.getByLabelText(/Motivo da rejeição/), "Limite errado");
    await user.click(screen.getByRole("button", { name: "Confirmar rejeição da revisão 1" }));
    expect(decide).toHaveBeenCalledWith(expect.objectContaining({ decision: "rejected", note: "Limite errado" }));
  });

  it("leva ao próximo bloco pendente", async () => {
    const user = userEvent.setup();
    const onGoToBlock = vi.fn();
    renderDetails(workspace(), 0, { onGoToBlock });
    await user.click(screen.getByRole("button", { name: "Próximo pendente: bloco 02" }));
    expect(onGoToBlock).toHaveBeenCalledWith("b2");
  });

  it("mostra aprovação desatualizada com a revisão aprovada e a atual", () => {
    const ws = workspace();
    ws.blocks[0] = { ...ws.blocks[0]!, revision: 2, review: { state: "stale", approved_revision: 1, last_decision: null } };
    renderDetails(ws);
    expect(screen.getAllByText("Aprovação desatualizada").length).toBeGreaterThan(0);
    expect(screen.getByText(/a revisão 1 foi aprovada, mas o conteúdo agora está na revisão 2/)).toBeInTheDocument();
  });

  it("divide no instante informado só depois de confirmar no diálogo", async () => {
    const user = userEvent.setup();
    const split = vi
      .spyOn(api, "splitBlock")
      .mockResolvedValue({ first: block(1, 0, 2_500_000), second: block(2, 2_500_000, 4_000_000) });
    const { onChanged } = renderDetails();
    const at = screen.getByLabelText("Dividir em (s)");
    await user.clear(at);
    await user.type(at, "2,5");
    await user.click(screen.getByRole("button", { name: "Dividir bloco" }));
    const dialog = await screen.findByRole("dialog");
    expect(dialog).toHaveTextContent("Dividir o bloco 01 em 2,50 s?");
    expect(dialog).toHaveTextContent("Nada é apagado");
    // Cancelar não divide.
    await user.click(within(dialog).getByRole("button", { name: "Cancelar" }));
    expect(split).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: "Dividir bloco" }));
    await answerDialog(user, "Dividir bloco");
    expect(split).toHaveBeenCalledWith("b1", 1, 2_500_000);
    await waitFor(() => expect(onChanged).toHaveBeenCalledWith("b1"));
  });

  it("ponto de divisão fora do bloco é recusado antes de perguntar", async () => {
    const user = userEvent.setup();
    const split = vi.spyOn(api, "splitBlock");
    renderDetails();
    const at = screen.getByLabelText("Dividir em (s)");
    await user.clear(at);
    await user.type(at, "6");
    await user.click(screen.getByRole("button", { name: "Dividir bloco" }));
    expect(screen.getByRole("alert")).toHaveTextContent("precisa ficar dentro do bloco");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(split).not.toHaveBeenCalled();
  });

  it("une com o bloco seguinte usando as duas revisões", async () => {
    const user = userEvent.setup();
    const merge = vi.spyOn(api, "mergeWithNext").mockResolvedValue(block(1, 0, 7_000_000));
    renderDetails();
    await user.click(screen.getByRole("button", { name: "Unir com o bloco 02" }));
    await answerDialog(user, "Unir blocos");
    expect(merge).toHaveBeenCalledWith("b1", 1, "b2", 1);
  });

  it("lista as falas do intervalo e indica a que atravessa o limite", () => {
    renderDetails();
    expect(screen.getByText("Fala que cruza.")).toBeInTheDocument();
    expect(screen.getByText(/também no bloco 02 \(mesma fala\)/)).toBeInTheDocument();
  });
});

describe("lista de blocos", () => {
  it("navega com as setas e informa a seleção", async () => {
    const user = userEvent.setup();
    const onSelect = vi.fn();
    const ws = workspace();
    render(
      <PlayerProvider>
        <BlockList workspace={ws} selectedId="b1" onSelect={onSelect} />
      </PlayerProvider>,
    );
    const options = screen.getAllByRole("option");
    expect(options).toHaveLength(3);
    expect(options[0]).toHaveAttribute("aria-selected", "true");
    options[0]!.focus();
    await user.keyboard("{ArrowDown}");
    expect(onSelect).toHaveBeenCalledWith("b2");
    await user.keyboard("{End}");
    expect(onSelect).toHaveBeenCalledWith("b3");
  });

  it("estado aparece com texto, não só com cor", () => {
    const ws = workspace();
    ws.blocks[2] = { ...ws.blocks[2]!, review: { state: "approved", approved_revision: 1, last_decision: null } };
    render(
      <PlayerProvider>
        <BlockList workspace={ws} selectedId="b1" onSelect={vi.fn()} />
      </PlayerProvider>,
    );
    expect(within(screen.getByTestId("block-item-3")).getByText("Aprovado")).toBeInTheDocument();
    expect(within(screen.getByTestId("block-item-1")).getByText("Precisa revisar")).toBeInTheDocument();
  });
});
