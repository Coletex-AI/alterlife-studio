import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api, ApiError } from "../src/api/client";
import type { AnalysisRunSummary, AnalysisRunView } from "../src/api/types";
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

  it("“Ajustar início e fim”: abrir não muda nada; mover o fim mostra o vizinho, aprovações e prompts afetados", async () => {
    const user = userEvent.setup();
    const ws = workspace();
    ws.blocks[1] = { ...ws.blocks[1]!, review: { state: "approved", approved_revision: 1, last_decision: null } };
    vi.spyOn(api, "adaptation").mockResolvedValue([{ block_id: "b2", cast: [], prompt_id: "p2", prompt_revision: 1, prompt_state: "approved" }]);
    const update = vi.spyOn(api, "updateBlock").mockResolvedValue({ ...block(1, 0, 4_500_000), revision: 2 });
    const { onChanged, onDirtyChange } = renderDetails(ws);
    await user.click(screen.getByRole("button", { name: "Ajustar início e fim" }));
    const editor = screen.getByRole("region", { name: "Ajustar início e fim do bloco 01" });
    expect(update).not.toHaveBeenCalled();
    expect(within(editor).getByRole("button", { name: "Salvar limites" })).toBeDisabled();
    // O primeiro início é travado no começo do vídeo.
    expect(within(editor).getByRole("region", { name: "Início do bloco" })).toHaveTextContent("O primeiro bloco começa sempre no começo do vídeo.");
    const end = within(editor).getByLabelText("Fim (s)");
    await user.clear(end);
    await user.type(end, "4,5");
    expect(onDirtyChange).toHaveBeenLastCalledWith(true);
    const effects = await screen.findByTestId("boundary-effects");
    expect(effects).toHaveTextContent("O início do bloco 02 passa de 4,00 s para 4,50 s (ele perde 0,50 s).");
    expect(effects).toHaveTextContent("A aprovação do bloco 02 ficará desatualizada.");
    await waitFor(() => expect(effects).toHaveTextContent("O prompt aprovado da cena 02 ficará desatualizado."));
    // Pelos tempos novos, a fala 3–5 s passa a cruzar o limite em 0,50 s (antes era o limite de 4 s).
    expect(within(editor).getByRole("region", { name: /Fim do bloco/ })).toHaveTextContent(
      "Pelos tempos registrados, esta fala passa do limite de 4,50 s em 0,50 s (começa 1,50 s antes dele).",
    );
    await user.click(within(editor).getByRole("button", { name: "Salvar limites" }));
    expect(update).toHaveBeenCalledWith("b1", 1, { source_end_us: 4_500_000 });
    await waitFor(() => expect(onChanged).toHaveBeenCalled());
  });

  it("mostra o corte de imagem que a análise detectou perto do limite; usar o corte só preenche o campo", async () => {
    const user = userEvent.setup();
    const ws = workspace();
    ws.frames = [...ws.frames, { ...ws.frames[0]!, id: "f-entre", time_us: 4_200_000 }];
    vi.spyOn(api, "adaptation").mockResolvedValue([]);
    const update = vi.spyOn(api, "updateBlock");
    vi.spyOn(api, "listAnalyses").mockResolvedValue([
      { id: "r1", source_media_id: ws.media[0]!.id, created_at: "2026-10-02T16:00:00Z" } as unknown as AnalysisRunSummary,
    ]);
    vi.spyOn(api, "getAnalysis").mockResolvedValue({
      boundaries: [
        {
          position: 1, time_us: 4_000_000, method: "visual_change", crosses_speech: false,
          evidence: [
            { kind: "visual_change", time_us: 4_400_000, transition: "cut" },
            { kind: "moved_out_of_speech", shift_us: -400_000, to: "intervalo entre falas" },
          ],
        },
      ],
    } as unknown as AnalysisRunView);
    renderDetails(ws);
    await user.click(screen.getByRole("button", { name: "Ajustar início e fim" }));
    const editor = screen.getByRole("region", { name: "Ajustar início e fim do bloco 01" });
    const evidence = await within(editor).findByTestId("limit-cut-evidence");
    expect(evidence).toHaveTextContent("A análise detectou um corte seco em 4,400 s. O limite foi levado 0,400 s para antes (intervalo entre falas)");
    expect(evidence).toHaveTextContent("Entre 4,000 s e 4,400 s, o bloco 02 ainda mostra o plano do bloco 01.");
    expect(evidence).toHaveTextContent("Frames nesse trecho: 4,00 s, 4,20 s");
    expect(evidence).toHaveTextContent("Nada foi movido.");
    expect(within(editor).getAllByTestId("frame-other-shot").map((e) => e.textContent)).toContain("plano do bloco 01");
    await user.click(within(evidence).getByTestId("limit-use-cut"));
    expect(within(editor).getByLabelText("Fim (s)")).toHaveValue("4,40");
    expect(await screen.findByTestId("boundary-effects")).toHaveTextContent("O início do bloco 02 passa de 4,00 s para 4,40 s");
    expect(update).not.toHaveBeenCalled();
  });

  it("tempo inválido ou que engole o vizinho não deixa salvar", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "adaptation").mockResolvedValue([]);
    renderDetails(workspace(), 1);
    await user.click(screen.getByRole("button", { name: "Ajustar início e fim" }));
    const start = screen.getByLabelText("Início (s)");
    await user.clear(start);
    await user.type(start, "abc");
    expect(screen.getByTestId("boundary-effects")).toHaveTextContent("Início: use segundos");
    expect(screen.getByRole("button", { name: "Salvar limites" })).toBeDisabled();
    await user.clear(start);
    await user.type(start, "0");
    expect(screen.getByTestId("boundary-effects")).toHaveTextContent("O início precisa ficar depois do começo do bloco 01 (0,00 s).");
    expect(screen.getByRole("button", { name: "Salvar limites" })).toBeDisabled();
  });

  it("com alterações não salvas no bloco, o ajuste de limites espera", async () => {
    const user = userEvent.setup();
    renderDetails();
    await user.type(screen.getByLabelText("Título"), "!");
    expect(screen.getByRole("button", { name: "Ajustar início e fim" })).toBeDisabled();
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

  it("lista as falas do intervalo e diz quanto a listrada passa do limite, pelos tempos registrados", () => {
    renderDetails();
    expect(screen.getByText("Fala que cruza.")).toBeInTheDocument();
    expect(
      screen.getByText("Pelos tempos registrados, esta fala passa do limite de 4,00 s em 1,00 s (começa 1,00 s antes dele). É a mesma fala no bloco 02."),
    ).toBeInTheDocument();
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
