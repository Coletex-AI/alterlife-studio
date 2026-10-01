// Etapa 3 na interface: rotas, textos da análise, progresso de tarefa, novo projeto por vídeo ou link, página
// Análise (pontos, limites, frames, comparação), estúdio sem blocos e ferramentas locais no Ambiente.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import { AnalysisOptions, DEFAULT_CHOICE, adjustChoice } from "../src/components/AnalysisOptions";
import { JobProgress } from "../src/components/JobProgress";
import { blockAt, boundarySummary, describeBoundary, describeEvidence, speechComparisonText, speechSummary } from "../src/lib/analysis";
import { nextStep } from "../src/lib/nextStep";
import { parseHash, paths } from "../src/navigation";
import { AnalysisPage } from "../src/pages/analysis/AnalysisPage";
import { Environment } from "../src/pages/Environment";
import { NewProject } from "../src/pages/NewProject";
import { Projects } from "../src/pages/Projects";
import { Workbench } from "../src/pages/Workbench";
import { diagnostics, media, workspace } from "./fixtures";
import { PROJECT, REAL_TVIDEO, REAL_VTOWER, RUN, UNCONFIGURED, job, run, runSummary, tools } from "./fixtures3";
import { renderApp, toastText } from "./render";

describe("rotas da etapa 3", () => {
  it("página Análise com a execução e o estúdio num instante", () => {
    expect(parseHash(`#/projeto/${PROJECT}/analise?execucao=${RUN}`)).toEqual({ page: "project", projectId: PROJECT, area: "analise", runId: RUN });
    expect(parseHash(`#/projeto/${PROJECT}/analise`)).toMatchObject({ area: "analise", runId: undefined });
    const at = paths.projectAt(PROJECT, 4_100_000, "b2");
    expect(at).toBe(`#/projeto/${PROJECT}?bloco=b2&t=4100000`);
    expect(parseHash(`#/projeto/${PROJECT}?t=4100000`)).toMatchObject({ area: "estudio", timeUs: 4_100_000 });
    expect(parseHash(`#/projeto/${PROJECT}?t=-5`)).toMatchObject({ timeUs: undefined });
  });

  it("projeto com vídeo e sem blocos pede a análise, não diz que está tudo aprovado", () => {
    const project = { ...workspace().project, block_count: 0, segment_count: 0, has_media: true };
    expect(nextStep(project).text).toMatch(/Analisar o vídeo/);
  });
});

describe("textos da análise", () => {
  it("evidências dos limites em português", () => {
    const view = run();
    expect(describeBoundary(view.boundaries[0]!)).toBe(
      "transição gradual de 3,90 a 4,30 s; a fala de 3,00 a 5,00 s atravessa este limite",
    );
    expect(describeEvidence({ kind: "moved_out_of_speech", from_us: 2_000_000, shift_us: 750_000, to: "intervalo entre falas" })).toBe(
      "levado 0,75 s para depois (intervalo entre falas), para não cortar uma fala",
    );
    expect(describeEvidence({ kind: "regular_split" })).toBe("divisão regular, sem pista visual nem pausa");
    expect(boundarySummary(view.comparison!)).toBe(
      "2 de 2 limites da referência têm um limite sugerido a até 0,5 s (2 a até 1 s); mediana da distância 0,05 s. Foram sugeridos 2 limites.",
    );
  });

  it("falas: método, idioma, tempo e memória, ou o motivo de não haver", () => {
    const transcribed = run({
      speech: {
        available: true,
        profile: "basic",
        method: { tool: "TVideo", model: "base" },
        language: "en",
        language_source: "detectado pela ferramenta",
        elapsed_s: 12.34,
        peak_memory_bytes: 1_610_612_736,
        words_available: true,
      },
    });
    expect(speechSummary(transcribed)).toBe(
      "TVideo · Whisper base · idioma en (detectado pela ferramenta) · 12,3 s · pico de memória 1,5 GB · com tempo por palavra",
    );
    expect(speechSummary(run({ speech: { available: false, reason: "TVideo não configurado." } }))).toBe(
      "Sem falas desta análise: TVideo não configurado.",
    );
    expect(blockAt(workspace().blocks, 4_500_000)?.id).toBe("b2");
  });
});

describe("progresso de tarefa", () => {
  it("passos feitos, indisponível com motivo, o que vem a seguir, cancelar", async () => {
    vi.spyOn(api, "getJob").mockResolvedValue(job());
    const cancel = vi.spyOn(api, "cancelJob").mockResolvedValue(job({ cancel_requested: true }));
    renderApp(<JobProgress jobId={job().id} />);
    const panel = await screen.findByTestId("job-progress");
    expect(within(panel).getByRole("progressbar")).toHaveAttribute("aria-valuenow", "40");
    expect(panel).toHaveTextContent("TVideo (transcrever) não está configurado.");
    expect(panel).toHaveTextContent(/Sugerir blocos \(limites com evidência\)\s*a seguir/);
    expect(within(panel).getByTestId("job-status")).toHaveTextContent("Em andamento");
    await userEvent.setup().click(within(panel).getByRole("button", { name: "Cancelar" }));
    expect(cancel).toHaveBeenCalledWith(job().id);
  });

  it("falhou: mostra o erro, retoma e abre o projeto", async () => {
    const failed = job({ status: "failed", error_detail: "Sugerir blocos: falha proposital", outputs: { project_id: PROJECT } });
    vi.spyOn(api, "getJob").mockResolvedValue(failed);
    const retry = vi.spyOn(api, "retryJob").mockResolvedValue(job({ status: "queued", attempt: 2 }));
    const open = vi.fn();
    const settled = vi.fn();
    renderApp(<JobProgress jobId={failed.id} onOpenProject={open} onSettled={settled} />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Sugerir blocos: falha proposital");
    await waitFor(() => expect(settled).toHaveBeenCalledTimes(1));
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Abrir o projeto" }));
    expect(open).toHaveBeenCalledWith(PROJECT);
    await user.click(screen.getByRole("button", { name: "Retomar" }));
    expect(retry).toHaveBeenCalled();
  });

  it("interrompida num passo de rede espera o usuário", async () => {
    vi.spyOn(api, "getJob").mockResolvedValue(
      job({ kind: "import_url", status: "interrupted", needs_confirmation: true, message: "Interrompida durante “Baixar o vídeo pelo vTower”.", steps: [] }),
    );
    renderApp(<JobProgress jobId="x" />);
    expect(await screen.findByText("Interrompida num passo que usa a internet.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Retomar" })).toBeInTheDocument();
    expect(screen.getByText("Baixar o vídeo pelo vTower")).toBeInTheDocument();
  });
});

describe("texto da comparação de falas", () => {
  const base = {
    compared: true,
    reference_words: 150,
    analysis_words: 148,
    word_difference: 6,
    word_difference_rate: 0.04,
    reference_segments: 31,
    note: "Referência: as falas aprovadas por você.",
    method: { tool: "TVideo", model: "base", model_source: "configuração do TVideo" },
  };

  it("diz o que foi comparado, o que a diferença mede e de quantas falas", () => {
    const lines = speechComparisonText({ ...base, reference_human: true, matched_segments: 29, median_start_delta_us: 120_000, median_end_delta_us: 80_000 });
    expect(lines[0]).toBe("Transcrição desta análise (TVideo · Whisper base (configuração do TVideo)) comparada com as falas aprovadas por você.");
    expect(lines[1]).toBe("6 palavra(s) de diferença — trocadas, a mais ou a menos — para 150 palavras da referência (4,0%).");
    expect(lines[2]).toBe("29 de 31 falas da referência têm uma fala desta análise no mesmo intervalo; nelas, a mediana da diferença é 0,12 s no início e 0,08 s no fim.");
  });

  it("sem fala pareada não mostra desvio zero; referência automática é dita", () => {
    const lines = speechComparisonText({ ...base, reference_human: false, matched_segments: 0, median_start_delta_us: null, median_end_delta_us: null });
    expect(lines[0]).toContain("as falas atuais do projeto (nem todas aprovadas)");
    expect(lines[2]).toBe("Nenhuma fala da referência tem uma fala desta análise no mesmo intervalo: o desvio de tempo não foi medido.");
    expect(lines.join(" ")).not.toContain("0,00 s");
  });

  it("falas mantidas: o motivo, sem sugerir um perfil que pode não existir", () => {
    const reason = "Esta análise manteve as falas do projeto: não há transcrição nova para comparar. Para medir a transcrição, analise de novo com um perfil de transcrição disponível (veja Ambiente › Ferramentas locais).";
    expect(speechComparisonText({ compared: false, reason })).toEqual([reason]);
    expect(reason).not.toContain("preciso");
  });
});

describe("opções de análise", () => {
  it("sem TVideo, os perfis de transcrição ficam indisponíveis e a tela diz por quê", () => {
    renderApp(<AnalysisOptions value={{ ...DEFAULT_CHOICE, transcription: "none" }} onChange={() => undefined} tools={tools({}, UNCONFIGURED)} idPrefix="t" />);
    expect(screen.getByRole("radio", { name: /perfil básico/ })).toBeDisabled();
    expect(screen.getByRole("radio", { name: /Sem transcrição/ })).toBeChecked();
    expect(screen.getByText(/TVideo indisponível/)).toHaveTextContent("Não configurado e não encontrado na Área de Trabalho.");
  });

  it("com TVideo, mostra os modelos já no computador; projeto com falas pode mantê-las", () => {
    renderApp(<AnalysisOptions value={DEFAULT_CHOICE} onChange={() => undefined} tools={tools()} canKeep idPrefix="t" />);
    expect(screen.getByText(/TVideo disponível/)).toHaveTextContent("base (138 MB)");
    expect(screen.getByRole("radio", { name: /Manter as falas atuais/ })).toBeEnabled();
  });

  it("perfil sem modelo no computador ou não configurado fica indisponível, com o motivo", () => {
    const report = tools({}, {
      profiles: [
        { profile: "basic", model: "base", present: true },
        { profile: "precise", model: null, present: false },
      ],
    });
    const { unmount } = renderApp(<AnalysisOptions value={DEFAULT_CHOICE} onChange={() => undefined} tools={report} idPrefix="t" />);
    expect(screen.getByRole("radio", { name: /perfil básico/ })).toBeEnabled();
    expect(screen.getByRole("radio", { name: /perfil preciso/ })).toBeDisabled();
    expect(screen.getByText(/Não configurado: defina tvideo_modelo_preciso/)).toBeInTheDocument();
    unmount();

    const missing = tools({}, {
      profiles: [
        { profile: "basic", model: "base", present: false },
        { profile: "precise", model: "small", present: true },
      ],
    });
    expect(adjustChoice(DEFAULT_CHOICE, missing).transcription).toBe("none");
    expect(adjustChoice({ ...DEFAULT_CHOICE, transcription: "keep" }, missing).transcription).toBe("keep");
    renderApp(<AnalysisOptions value={adjustChoice(DEFAULT_CHOICE, missing)} onChange={() => undefined} tools={missing} idPrefix="u" />);
    expect(screen.getByRole("radio", { name: /perfil básico/ })).toBeDisabled();
    expect(screen.getByText(/O modelo “base” não está no computador, e o estúdio não baixa modelos/)).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: /perfil preciso/ })).toBeEnabled();
    expect(screen.getByText(/Modelo “small” pelo TVideo, já no computador/)).toBeInTheDocument();
  });
});

describe("novo projeto por vídeo ou link", () => {
  it("vídeo do computador: escolhe, confirma, envia e acompanha a análise", async () => {
    vi.spyOn(api, "listPackages").mockResolvedValue([]);
    vi.spyOn(api, "tools").mockResolvedValue(tools());
    const upload = vi.spyOn(api, "uploadVideo").mockImplementation(async (_file, _options, onProgress) => {
      onProgress(0.5);
      return { project_id: PROJECT, created: true, diagnostics: [{ level: "info", code: "media_identified", message: "video.mp4: 6,0 s" }], job: job({ status: "queued", steps: [] }) };
    });
    vi.spyOn(api, "getJob").mockResolvedValue(job({ status: "queued", steps: [], progress: 0 }));
    const user = userEvent.setup();
    const open = vi.fn();
    renderApp(<NewProject onOpen={open} />);
    await user.click(await screen.findByRole("radio", { name: /Vídeo do computador/ }));
    await user.click(screen.getByRole("button", { name: "Continuar" }));
    expect(screen.getByRole("heading", { name: "Vídeo e análise" })).toBeInTheDocument();
    const file = new File(["dados"], "Meu vídeo.mp4", { type: "video/mp4" });
    await user.upload(screen.getByTestId("video-file"), file);
    expect(screen.getByLabelText("Nome do projeto")).toHaveValue("Meu vídeo");
    await user.click(screen.getByRole("button", { name: "Continuar" }));
    expect(screen.getByRole("heading", { name: "Confirme o envio" })).toBeInTheDocument();
    expect(screen.getByText(/Nada é aprovado: blocos, falas e frames entram como “Precisa revisar”/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Enviar e analisar" }));
    expect(upload).toHaveBeenCalledWith(file, { name: "Meu vídeo", profile: "basico", speechLanguage: null, allowDuplicate: false }, expect.any(Function), expect.anything());
    expect(await screen.findByRole("heading", { name: "Vídeo recebido: análise em andamento" })).toBeInTheDocument();
    expect(await screen.findByTestId("job-progress")).toHaveTextContent("Na fila");
    await user.click(screen.getByRole("button", { name: "Abrir o projeto" }));
    expect(open).toHaveBeenCalledWith(PROJECT);
  });

  it("link: sem vTower não continua; com vTower baixa e analisa", async () => {
    vi.spyOn(api, "listPackages").mockResolvedValue([]);
    const toolsSpy = vi.spyOn(api, "tools").mockResolvedValue(tools(UNCONFIGURED));
    const user = userEvent.setup();
    const first = renderApp(<NewProject onOpen={() => undefined} />);
    await user.click(await screen.findByRole("radio", { name: /Link público/ }));
    await user.click(screen.getByRole("button", { name: "Continuar" }));
    expect(await screen.findByText("O vTower não está disponível, então links não podem ser baixados agora.")).toBeInTheDocument();
    await user.type(screen.getByLabelText("Link do vídeo"), "https://www.exemplo.com/v/1");
    expect(screen.getByRole("button", { name: "Continuar" })).toBeDisabled();
    first.unmount();

    toolsSpy.mockResolvedValue(tools());
    const importUrl = vi.spyOn(api, "importUrl").mockResolvedValue(job({ kind: "import_url", status: "queued", project_id: null, steps: [] }));
    vi.spyOn(api, "getJob").mockResolvedValue(job({ kind: "import_url", status: "queued", project_id: null, steps: [], progress: 0 }));
    renderApp(<NewProject onOpen={() => undefined} />);
    await user.click(await screen.findByRole("radio", { name: /Link público/ }));
    await user.click(screen.getByRole("button", { name: "Continuar" }));
    expect(await screen.findByText(/vTower disponível/)).toHaveTextContent("yt-dlp 2026.8.19");
    await user.type(screen.getByLabelText("Link do vídeo"), "https://www.exemplo.com/v/1");
    await user.click(screen.getByRole("button", { name: "Continuar" }));
    expect(screen.getByText(/Se a plataforma pedir login ou cookies, o estúdio para e explica; não contorna/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Baixar e analisar" }));
    expect(importUrl).toHaveBeenCalledWith({ url: "https://www.exemplo.com/v/1", name: undefined, analysis: { transcription: "basic", speech_language: null, audio_track: 0 } });
    expect(await screen.findByTestId("job-progress")).toHaveTextContent("Baixar o vídeo pelo vTower");
  });
});

describe("página Análise", () => {
  function mockPage(extra: { jobs?: ReturnType<typeof job>[] } = {}) {
    vi.spyOn(api, "getProject").mockResolvedValue(workspace());
    vi.spyOn(api, "listAnalyses").mockResolvedValue([runSummary()]);
    vi.spyOn(api, "listJobs").mockResolvedValue(extra.jobs ?? []);
    vi.spyOn(api, "getAnalysis").mockResolvedValue(run());
    vi.spyOn(api, "tools").mockResolvedValue(tools());
  }

  it("proposta: nada muda no Estúdio; pontos com ir ao trecho; limites com evidência; comparação rotulada", async () => {
    mockPage();
    const user = userEvent.setup();
    renderApp(<AnalysisPage projectId={PROJECT} />);
    const detail = await screen.findByTestId("analysis-run");
    expect(detail).toHaveTextContent("Proposta para comparar.");
    expect(detail).toHaveTextContent("nada no Estúdio mudou");
    expect(window.location.hash).toBe(`#/projeto/${PROJECT}/analise?execucao=${RUN}`);
    const points = within(detail).getByTestId("analysis-points");
    expect(points).toHaveTextContent("Fala atravessa o limite");
    expect(points).toHaveTextContent("3,00–5,00 s");
    const table = within(detail).getByTestId("analysis-boundaries");
    expect(within(table).getAllByRole("row")).toHaveLength(3);
    expect(table).toHaveTextContent("fala atravessa");
    expect(table).toHaveTextContent("transição gradual de 3,90 a 4,30 s");
    const comparison = within(detail).getByTestId("comparison");
    expect(comparison).toHaveTextContent("Sem referência humana");
    expect(comparison).toHaveTextContent("não é referência humana");
    expect(within(comparison).getByTestId("inspection")).toHaveTextContent("16,50 s");
    expect(screen.getByRole("navigation", { name: "Páginas do projeto" })).toHaveTextContent("Análise");

    await user.click(within(points).getAllByRole("button", { name: /Ir ao trecho/ })[0]!);
    expect(window.location.hash).toBe(`#/projeto/${PROJECT}?bloco=b1&t=3000000`);
  });

  it("adotar frames de uma proposta acrescenta aos frames do projeto", async () => {
    mockPage();
    const adopt = vi.spyOn(api, "adoptFrames").mockResolvedValue(run());
    const user = userEvent.setup();
    renderApp(<AnalysisPage projectId={PROJECT} />);
    const frames = await screen.findByTestId("analysis-frames");
    expect(frames).toHaveTextContent("nos frames do projeto");
    expect(frames).toHaveTextContent("escuro");
    await user.click(within(frames).getByRole("checkbox", { name: "adotar" }));
    await user.click(screen.getByRole("button", { name: "Acrescentar 1 ao projeto" }));
    expect(adopt).toHaveBeenCalledWith(RUN, ["af1"]);
    await waitFor(() => expect(toastText()).toContain("1 frame(s) acrescentado(s)"));
  });

  it("muitos frames: abre com os representativos dos blocos e mostra todos a pedido; pouco nítido, não desfocado", async () => {
    const base = run().frames[0]!;
    const many = Array.from({ length: 20 }, (_, i) => ({
      ...base,
      id: `m${i}`,
      time_us: i * 500_000,
      block_position: i % 10 === 0 ? i / 10 + 1 : null,
      measures: { ...base.measures, blurry: i === 0 },
    }));
    mockPage();
    vi.spyOn(api, "getAnalysis").mockResolvedValue(run({ frames: many }));
    const user = userEvent.setup();
    renderApp(<AnalysisPage projectId={PROJECT} />);
    const frames = await screen.findByTestId("analysis-frames");
    expect(within(frames).getAllByRole("listitem")).toHaveLength(2);
    expect(frames).toHaveTextContent("pouco nítido");
    expect(frames).not.toHaveTextContent("desfocado");
    expect(screen.getByText("Mostrando o frame representativo de cada bloco (2 de 20).")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Mostrar todos (20)" }));
    expect(within(frames).getAllByRole("listitem")).toHaveLength(20);
    expect(screen.getByRole("button", { name: "Mostrar só os representativos" })).toHaveAttribute("aria-expanded", "true");
  });

  it("proposta: a comparação vem antes dos pontos de atenção", async () => {
    mockPage();
    renderApp(<AnalysisPage projectId={PROJECT} />);
    const detail = await screen.findByTestId("analysis-run");
    const comparison = within(detail).getByTestId("comparison");
    const points = within(detail).getByTestId("analysis-points");
    expect(comparison.compareDocumentPosition(points) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("analisar de novo com as falas atuais; mesma análise já feita oferece forçar", async () => {
    mockPage();
    const analyze = vi
      .spyOn(api, "analyzeProject")
      .mockResolvedValueOnce(job({ status: "succeeded", outputs: { analysis_id: RUN } }))
      .mockResolvedValueOnce(job({ status: "queued" }));
    const user = userEvent.setup();
    renderApp(<AnalysisPage projectId={PROJECT} />);
    await screen.findByTestId("analysis-run");
    await user.click(screen.getByText("Analisar de novo"));
    expect(screen.getByRole("radio", { name: /Manter as falas atuais/ })).toBeChecked();
    await user.click(screen.getByRole("button", { name: "Analisar" }));
    expect(analyze).toHaveBeenCalledWith(PROJECT, { transcription: "keep", speech_language: null, audio_track: 0 }, false);
    expect(await screen.findByText("Esta análise já foi feita com o mesmo vídeo e as mesmas opções.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Analisar de novo mesmo assim" }));
    expect(analyze).toHaveBeenLastCalledWith(PROJECT, { transcription: "keep", speech_language: null, audio_track: 0 }, true);
  });
});

describe("estúdio, projetos e ambiente na etapa 3", () => {
  it("projeto com vídeo e sem blocos mostra a análise em andamento", async () => {
    vi.spyOn(api, "diagnostics").mockResolvedValue(diagnostics());
    vi.spyOn(api, "getProject").mockResolvedValue(workspace({ blocks: [], segments: [], frames: [], media: [media()] }));
    vi.spyOn(api, "listJobs").mockResolvedValue([job()]);
    vi.spyOn(api, "getJob").mockResolvedValue(job());
    renderApp(<Workbench projectId={PROJECT} />);
    expect(await screen.findByTestId("job-progress")).toHaveTextContent("Análise do vídeo");
    expect(screen.getByRole("navigation", { name: "Páginas do projeto" })).toHaveTextContent("em andamento");
  });

  it("projetos lista o download em andamento que ainda não virou projeto", async () => {
    vi.spyOn(api, "listProjects").mockResolvedValue([]);
    vi.spyOn(api, "listPackages").mockResolvedValue([]);
    const download = job({ kind: "import_url", project_id: null, step: "download", step_label: "Baixar o vídeo pelo vTower", steps: [] });
    vi.spyOn(api, "listJobs").mockResolvedValue([download]);
    vi.spyOn(api, "getJob").mockResolvedValue(download);
    renderApp(<Projects onOpen={() => undefined} />);
    const tasks = await screen.findByRole("region", { name: "Tarefas em andamento" });
    expect(await within(tasks).findByTestId("job-progress")).toHaveTextContent("Baixar o link e analisar");
  });

  it("ambiente mostra as ferramentas locais com o que fazer quando faltam", async () => {
    vi.spyOn(api, "diagnostics").mockResolvedValue(diagnostics());
    const toolsSpy = vi.spyOn(api, "tools").mockResolvedValue(tools(UNCONFIGURED));
    const user = userEvent.setup();
    renderApp(<Environment />);
    const vtower = await screen.findByRole("region", { name: "vTower (baixar link)" });
    expect(vtower).toHaveTextContent("Não configurado");
    expect(vtower).toHaveTextContent("Informe a pasta em alterlife.toml");
    const tvideo = screen.getByRole("region", { name: "TVideo (transcrever)" });
    expect(tvideo).toHaveTextContent("Disponível");
    expect(tvideo).toHaveTextContent("app.transcricao.transcribe_audio(audio_path, model='base')");
    expect(tvideo).toHaveTextContent("base (138 MB)");
    await user.click(screen.getByRole("button", { name: "Verificar as ferramentas" }));
    await waitFor(() => expect(toolsSpy).toHaveBeenLastCalledWith(true));
  });

  it("ambiente com os contratos reais: vTower sem cookies, TVideo com o modelo dele e sem tempos por palavra", async () => {
    vi.spyOn(api, "diagnostics").mockResolvedValue(diagnostics());
    vi.spyOn(api, "tools").mockResolvedValue(tools(REAL_VTOWER, REAL_TVIDEO));
    renderApp(<Environment />);
    const vtower = await screen.findByRole("region", { name: "vTower (baixar link)" });
    expect(vtower).toHaveTextContent("destino: arquivo final (Path) · cookies: o estúdio passa um arquivo vazio");
    const tvideo = screen.getByRole("region", { name: "TVideo (transcrever)" });
    expect(tvideo).toHaveTextContent("modelo escolhido pelo estúdio: não · idioma: sim · tempos por palavra: não");
    expect(tvideo).toHaveTextContent("base (configuração do TVideo: tvideo.config.whisper_model; o estúdio não o escolhe)");
    expect(tvideo).toHaveTextContent("base (Hugging Face, 138 MB)");
    expect(tvideo).not.toHaveTextContent("data_level0");
    expect(tvideo).toHaveTextContent("preciso: indisponível (o TVideo não recebe o modelo)");
    expect(tvideo).toHaveTextContent("CTranslate2 vê 1 GPU(s) CUDA (detecção");
  });
});

describe("opções com o TVideo real", () => {
  it("perfil básico usa o modelo da configuração do TVideo; preciso indisponível com o motivo", () => {
    renderApp(<AnalysisOptions value={DEFAULT_CHOICE} onChange={() => undefined} tools={tools({}, REAL_TVIDEO)} idPrefix="r" />);
    expect(screen.getByRole("radio", { name: /perfil básico/ })).toBeEnabled();
    expect(screen.getByText(/com o modelo da configuração dele \(base\): o estúdio não escolhe o modelo/)).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: /perfil preciso/ })).toBeDisabled();
    expect(screen.getByText(/O TVideo instalado não recebe o modelo/)).toBeInTheDocument();
    expect(screen.getByText(/TVideo disponível/)).toHaveTextContent("sem tempos por palavra (a função do TVideo não oferece)");
  });
});
