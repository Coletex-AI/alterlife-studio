// Esteira por cena: etapas e bloqueio visíveis, escolha no próprio percurso, resumo do lote antes de executar, a ação
// enviada é a que estava no resumo, e "pacote pronto para gerar" ≠ "vídeo gerado e validado".
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { PipelineScene, PipelineView } from "../src/api/types";
import { parseHash, paths } from "../src/navigation";
import { PipelinePage } from "../src/pages/pipeline/PipelinePage";
import { areaLink } from "../src/pages/pipeline/shared";
import { workspace } from "./fixtures";
import { renderApp } from "./render";

const PROJECT = "11111111-1111-4111-8111-111111111111";
const ok = (key: PipelineScene["stages"][number]["key"], label: string, summary: string) => ({ key, label, status: "ok" as const, summary, details: [], warnings: [] });

function scene(over: Partial<PipelineScene>): PipelineScene {
  return {
    block_id: "b6", position: 6, title: "A princesinha ganha presentes", start_us: 27_790_000, end_us: 37_600_000,
    stages: [ok("leitura", "Leitura", "Aceita"), ok("titulo", "Título", "ok")], blocker: null, next: null, choices: [],
    production: "sem_pacote", package: null, ...over,
  } as PipelineScene;
}

function view(scenes: PipelineScene[]): PipelineView {
  return { project_id: PROJECT, reading_version: "v1", scenes, export_defaults: { model: "video-omni", mode: "reconstruction", from_export: "68927f" }, counts: {} };
}

const six = scene({
  stages: [
    ok("leitura", "Leitura", "Aceita (029c261c)"), ok("titulo", "Título", "ok"),
    { key: "biblioteca", label: "Biblioteca", status: "escolha", summary: "1 escolha(s) antes de aplicar a prévia", details: ["Vincular “Luna (rosa negra)” à cena (aparência “Menina”)"], warnings: ["Alba (rosa imperial branca) [Menina]: sem imagem aprovada — vai só pelo texto (referência ausente)."] },
    { key: "prompt", label: "Prompt", status: "espera", summary: "Depende", details: [], warnings: [] },
  ],
  blocker: "Biblioteca: decidir “vassoura”",
  next: { kind: "aplicar_biblioteca", stage: "biblioteca", label: "Escolher e aplicar a prévia da Biblioteca", summary: ["Vincular “Luna (rosa negra)” à cena (aparência “Menina”)"], needs_choice: true },
  choices: [{
    kind: "biblioteca", key: "prop:vassoura", label: "vassoura (objeto)", question: "A leitura cita “vassoura”. É a mesma coisa que uma ficha existente?",
    options: [{ value: "reuse:e7", label: "Usar a ficha “Vassoura e balde” (50% parecido)" }, { value: "create", label: "Criar “vassoura” como item novo (rascunho)" }, { value: "skip", label: "Ignorar" }],
    context: ["A ficha “Vassoura e balde” traz no nome “balde”, que a leitura da cena 06 não cita."],
  }],
});
const seven = scene({
  block_id: "b7", position: 7, title: "O pai manda a rosa negra varrer",
  next: { kind: "aplicar_titulo", stage: "titulo", label: "Aplicar o título da leitura", summary: ["“A rosa negra varre” → “O pai manda a rosa negra varrer”"], needs_choice: false },
  blocker: "Título da leitura por aplicar",
});
const eight = scene({
  block_id: "b8", position: 8, title: "Arrumando a branca para o rei",
  stages: [ok("leitura", "Leitura", "Aceita"), { key: "producao", label: "Produção", status: "externo", summary: "Pacote pronto para gerar (abc123, B08) — vídeo ainda não gerado", details: [], warnings: [] }],
  blocker: "Gerar no Flow (fora do estúdio) e importar o vídeo na tela da cena", production: "pacote_pronto",
  package: { export_id: "x", code: "abc123", item_code: "B08", created_at: "2026-10-03T03:00:00Z", model: "Vídeo — Omni", mode: "reconstruction", reference_mode: "parcial", identity_gaps: [], duration: null },
});

function mockPage(v: PipelineView) {
  vi.spyOn(api, "getProject").mockResolvedValue(workspace());
  vi.spyOn(api, "pipelineRuns").mockResolvedValue([]);
  return vi.spyOn(api, "pipeline").mockResolvedValue(v);
}

describe("esteira por cena", () => {
  it("obra autoral: a etapa do Roteiro autoral leva ao Roteiro e o motivo do bloqueio aparece", async () => {
    expect(areaLink(PROJECT, "roteiro")).toBe(paths.script(PROJECT));
    const authored = scene({
      block_id: "b1", position: 1, title: "Framboesa esconde a mãe",
      stages: [
        { key: "leitura", label: "Roteiro autoral", status: "bloqueado", area: "roteiro", summary: "Fonte alterada desde a aprovação (rev. 1): veja o Roteiro autoral", details: ["Cadastro do objeto “Caixa de bolo”: na revisão 2 (a leitura usou a 1)."], warnings: [] },
        { key: "titulo", label: "Título", status: "espera", summary: "Depende do roteiro autoral", details: [], warnings: [] },
      ],
      blocker: "Roteiro autoral: Cadastro do objeto “Caixa de bolo”: na revisão 2 (a leitura usou a 1). Renove as fontes no Roteiro autoral (mesmo texto) e aprove, ou ajuste a cena.",
    }); // prettier-ignore
    mockPage(view([authored]));
    const ws = workspace();
    vi.spyOn(api, "getProject").mockResolvedValue({ ...ws, project: { ...ws.project, origin_kind: "autoral" } });
    renderApp(<PipelinePage projectId={PROJECT} />);
    // obra autoral: a cena travada na origem aparece sem precisar de “mostrar também” (não há leitura a aceitar)
    const card = await screen.findByTestId("pipeline-scene");
    expect(screen.queryByText(/sem leitura aceita/)).not.toBeInTheDocument();
    expect(within(card).getByTestId("pipeline-blocker")).toHaveTextContent("Renove as fontes");
    // o link fica dentro de “Etapas em detalhe” (<details> fechado): procurar pelo texto, não pelo papel acessível
    expect(within(card).getByText("abrir").closest("a")).toHaveAttribute("href", paths.script(PROJECT));
  });

  it("EA3: na obra autoral, introdução e contagem falam do roteiro autoral aprovado e não há “Criar adaptação”", async () => {
    const authored = scene({ block_id: "b1", position: 1, title: "Framboesa esconde a mãe", stages: [ok("leitura", "Roteiro autoral", "Roteiro autoral aprovado (rev. 1)")] });
    mockPage(view([authored]));
    const ws = workspace();
    vi.spyOn(api, "getProject").mockResolvedValue({ ...ws, project: { ...ws.project, origin_kind: "autoral" } });
    renderApp(<PipelinePage projectId={PROJECT} />);
    await screen.findByTestId("pipeline-scene");
    const lead = document.querySelector(".page-header__lead")!;
    expect(lead).toHaveTextContent("Cada cena do roteiro autoral aprovado ao pacote para o Flow");
    expect(lead).not.toHaveTextContent("leitura");
    expect(screen.getByTestId("pipeline-counts")).toHaveTextContent("1 de 1 cenas em dia com o roteiro autoral aprovado");
    expect(screen.getByTestId("pipeline-counts")).not.toHaveTextContent("leitura");
    expect(screen.queryByRole("button", { name: /Criar adaptação/ })).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Nome do projeto derivado")).not.toBeInTheDocument();
  });

  it("EA3: no projeto com vídeo, os textos da leitura e a adaptação continuam", async () => {
    mockPage(view([six, seven, eight]));
    renderApp(<PipelinePage projectId={PROJECT} />);
    await screen.findAllByTestId("pipeline-scene");
    expect(document.querySelector(".page-header__lead")).toHaveTextContent("Cada cena da leitura aceita ao pacote para o Flow");
    expect(screen.getByTestId("pipeline-counts")).toHaveTextContent("3 de 3 cenas com leitura");
    expect(screen.getByRole("button", { name: /Criar adaptação \(projeto derivado\)/ })).toBeInTheDocument();
  });

  it("tem endereço próprio", () => {
    expect(parseHash(paths.pipeline(PROJECT))).toEqual({ page: "project", projectId: PROJECT, area: "esteira" });
  });

  it("mostra etapas, bloqueio, referências ausentes e distingue pacote pronto de vídeo validado", async () => {
    mockPage(view([six, seven, eight]));
    renderApp(<PipelinePage projectId={PROJECT} />);
    const cards = await screen.findAllByTestId("pipeline-scene");
    expect(cards).toHaveLength(3);
    expect(within(cards[0]!).getByTestId("pipeline-blocker")).toHaveTextContent("Biblioteca: decidir “vassoura”");
    expect(within(cards[0]!).getAllByTestId("pipeline-stage").map((s) => s.getAttribute("data-status"))).toEqual(["ok", "ok", "escolha", "espera"]);
    expect(cards[0]).toHaveTextContent("referência ausente");
    expect(within(cards[2]!).getByTestId("pipeline-production")).toHaveTextContent("Pacote pronto para gerar");
    expect(within(cards[2]!).getByTestId("pipeline-production")).toHaveTextContent("vídeo ainda não gerado");
    expect(within(cards[2]!).getByTestId("pipeline-production")).not.toHaveTextContent("validado");
  });

  it("a escolha fica na cena; o lote mostra o resumo e envia a ação vista e a escolha", async () => {
    const user = userEvent.setup();
    const load = mockPage(view([six, seven, eight]));
    const run = vi.spyOn(api, "runPipeline").mockResolvedValue({ run_id: "r", steps: [{ kind: "aplicar_titulo", scenes: [7], ok: true, message: "1 título trocado", details: [] }], skipped: [], message: "Esteira executada" });
    renderApp(<PipelinePage projectId={PROJECT} />);
    const batch = await screen.findByTestId("pipeline-batch");
    // Sem a escolha, a cena 06 não entra no lote.
    expect(batch).toHaveTextContent("Aplicar o título da leitura — cena 07");
    expect(batch).not.toHaveTextContent("cena 06");
    const card = (await screen.findAllByTestId("pipeline-scene"))[0]!;
    const choice = within(card).getByTestId("pipeline-choice");
    expect(choice).toHaveTextContent("traz no nome “balde”");
    await user.click(within(choice).getByLabelText("Criar “vassoura” como item novo (rascunho)"));
    await waitFor(() => expect(screen.getByTestId("pipeline-batch")).toHaveTextContent("Escolher e aplicar a prévia da Biblioteca — cena 06"));
    expect(screen.getByTestId("pipeline-batch")).toHaveTextContent("vassoura: Criar “vassoura” como item novo (rascunho)");
    await user.click(screen.getByRole("button", { name: /^Executar lote/ }));
    expect(run).toHaveBeenCalledWith(PROJECT, {
      block_ids: ["b6", "b7"],
      expected: { b6: "aplicar_biblioteca", b7: "aplicar_titulo" },
      choices: [{ block_id: "b6", kind: "biblioteca", key: "prop:vassoura", value: "create", note: null }],
      export_model: "video-omni",
      export_mode: "reconstruction",
      export_together: true,
      trecho_ids: ["b6", "b7", "b8"],
    });
    expect(await screen.findByTestId("pipeline-result")).toHaveTextContent("1 título trocado");
    await waitFor(() => expect(load).toHaveBeenCalledTimes(2));
  });
});

describe("dúvidas da leitura: nota visível e decisão revista", () => {
  it("mostra a nota registrada e permite rever a decisão com nova nota", async () => {
    const user = userEvent.setup();
    const { DoubtsPanel } = await import("../src/pages/prompts/ReadingChecks");
    const decide = vi.spyOn(api, "decideDoubt").mockResolvedValue({ id: "p6" } as never);
    const p = {
      id: "p6", revision: 4, block_id: "b6",
      reading_doubts: [
        { key: "duvida:0@029c261c", kind: "duvida", label: "Dúvida da leitura", text: "A menina de rosa negra na borda direita é tomada como Luna criança.",
          decision: { decision: "assumida", note: "Locutor incerto.", actor: "Claude Code — agente", actor_kind: "agent", at: "2026-10-03T04:00:00Z" } },
      ],
      reading_notes: [],
    } as never;
    renderApp(<DoubtsPanel prompt={p} blockId="b6" busy={false} run={(fn) => void fn()} onChanged={() => Promise.resolve()} />);
    const row = screen.getByTestId("reading-doubt");
    expect(row).toHaveTextContent("Nota: Locutor incerto.");
    await user.click(within(row).getByRole("button", { name: "Rever decisão" }));
    await user.type(within(row).getByRole("textbox", { name: "Nota da decisão" }), "Luna Menina vinculada à cena 06.");
    await user.click(within(row).getByRole("button", { name: "Resolvi no texto" }));
    expect(decide).toHaveBeenCalledWith("p6", { doubt_key: "duvida:0@029c261c", decision: "resolvida", note: "Luna Menina vinculada à cena 06." });
    // Depois de decidir, a linha volta ao estado fechado (sem os botões de decisão abertos).
    expect(within(row).queryByRole("button", { name: "Resolvi no texto" })).toBeNull();
    expect(within(row).getByRole("button", { name: "Rever decisão" })).toBeInTheDocument();
  });
});
