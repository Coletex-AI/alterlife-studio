// Fechamento da etapa 3 na interface: aba Sons (fora das falas, sugestões com origem e incerteza) e relatório
// comparativo (concordância × precisão conferida, sem chamar referência parcial de humana).
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { AnalysisReport, SoundAnnotation } from "../src/api/types";
import { SoundAnnotations } from "../src/components/SoundAnnotations";
import { verifiedBoundariesText, verifiedSpeechText } from "../src/lib/analysis";
import { ReportSection } from "../src/pages/analysis/ReportSection";
import { PROJECT, RUN, runSummary } from "./fixtures3";
import { renderApp, renderStudio, toastText } from "./render";

function sound(extra: Partial<SoundAnnotation> = {}): SoundAnnotation {
  return {
    id: "s1",
    project_id: PROJECT,
    source_media_id: "m1",
    start_us: 15_200_000,
    end_us: 16_400_000,
    kind: "unknown",
    kind_label: "som não identificado",
    note: "",
    origin: "analysis",
    status: "suggested",
    status_label: "sugestão a conferir",
    analysis_run_id: RUN,
    method: "Análise local do áudio (FFmpeg): volume acima do fundo do próprio vídeo num trecho sem fala transcrita.",
    uncertainty: "O tipo do som não é identificado: pode ser riso, música, aplauso, ruído ou fala que a transcrição não reconheceu.",
    revision: 1,
    created_at: "2026-10-01T12:00:00Z",
    updated_at: "2026-10-01T12:00:00Z",
    ...extra,
  };
}

describe("aba Sons", () => {
  it("sugestão mostra origem e incerteza e só confirma depois de escolher o tipo", async () => {
    const human = sound({ id: "s2", kind: "laugh", kind_label: "riso", origin: "human", status: "confirmed", status_label: "conferida", analysis_run_id: null, method: null, uncertainty: null, start_us: 20_000_000, end_us: 21_000_000 });
    vi.spyOn(api, "listSounds").mockResolvedValue([sound(), human]);
    vi.spyOn(api, "listAnalyses").mockResolvedValue([runSummary()]);
    const update = vi.spyOn(api, "updateSound").mockResolvedValue(sound({ kind: "music", status: "confirmed", revision: 2 }));
    const user = userEvent.setup();
    renderStudio(<SoundAnnotations projectId={PROJECT} durationUs={69_400_000} />);

    const items = await screen.findAllByTestId("sound-item");
    expect(items).toHaveLength(2);
    const suggestion = items[0]!;
    expect(suggestion).toHaveTextContent("sugerido pela análise");
    expect(suggestion).toHaveTextContent("Origem");
    expect(suggestion).toHaveTextContent("volume acima do fundo");
    expect(suggestion).toHaveTextContent("Incerteza");
    expect(suggestion).toHaveTextContent("não é identificado");
    const confirm = within(suggestion).getByRole("button", { name: "Confirmar" });
    expect(confirm).toBeDisabled();
    await user.selectOptions(within(suggestion).getByLabelText("Tipo"), "music");
    await user.click(confirm);
    expect(update).toHaveBeenCalledWith("s1", 1, { status: "confirmed", kind: "music" });

    const manual = items[1]!;
    expect(manual).toHaveTextContent("marcado à mão");
    expect(manual).toHaveTextContent("conferida");
    expect(within(manual).queryByRole("button", { name: "Descartar" })).toBeNull();
    expect(within(manual).getByRole("button", { name: "Remover" })).toBeInTheDocument();
    expect(screen.getByText(/separados da transcrição/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /SRT com os sons conferidos/ })).toHaveAttribute(
      "href",
      `/api/projects/${PROJECT}/exports/transcript.srt?include_sounds=true`,
    );
  });

  it("marcar um som à mão e trazer sugestões da última análise", async () => {
    vi.spyOn(api, "listSounds").mockResolvedValue([]);
    vi.spyOn(api, "listAnalyses").mockResolvedValue([runSummary()]);
    const create = vi.spyOn(api, "createSound").mockResolvedValue(sound({ origin: "human", status: "confirmed", kind: "laugh" }));
    const suggest = vi.spyOn(api, "suggestSounds").mockResolvedValue({ run_id: RUN, created: 2, already_present: 0, annotations: [] });
    const user = userEvent.setup();
    renderStudio(<SoundAnnotations projectId={PROJECT} durationUs={69_400_000} />);

    expect(await screen.findByText("Nenhum som anotado.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Marcar um som" }));
    const form = screen.getByRole("form", { name: "Marcar um som" });
    await user.clear(within(form).getByLabelText("Início (s)"));
    await user.type(within(form).getByLabelText("Início (s)"), "15,5");
    await user.clear(within(form).getByLabelText("Fim (s)"));
    await user.type(within(form).getByLabelText("Fim (s)"), "16,3");
    await user.click(within(form).getByRole("button", { name: "Marcar" }));
    expect(create).toHaveBeenCalledWith(PROJECT, { start_us: 15_500_000, end_us: 16_300_000, kind: "laugh", note: "" });

    await user.click(screen.getByRole("button", { name: "Trazer sugestões da última análise" }));
    expect(suggest).toHaveBeenCalledWith(RUN);
    await waitFor(() => expect(toastText()).toMatch(/2 sugestão\(ões\) de som para conferir/));
  });
});

function report(extra: Partial<AnalysisReport> = {}): AnalysisReport {
  return {
    schema: "alterlife.relatorio-comparativo/1",
    generated_at: "2026-10-01T12:00:00Z",
    project: { id: PROJECT, name: "Piloto", duration_us: 69_400_000, source_url: null, media_sha256: "abc", blocks: 12, segments: 31 },
    reference: {
      kind: "partial",
      label: "Referência parcial: 3 de 12 blocos e 5 de 31 falas aprovados; o resto ainda é automático ou rascunho.",
      blocks: 12,
      approved_blocks: 3,
      segments: 31,
      approved_segments: 5,
    },
    runs: [
      {
        id: RUN,
        created_at: "2026-10-01T12:00:00Z",
        mode: "proposal",
        context: "Esta análise ficou como proposta: o projeto não mudou.",
        method: {
          profile: "basic",
          profile_label: "básico (Whisper base pelo TVideo)",
          tool: "TVideo",
          model: "base",
          function: "app.transcricao.transcribe_audio",
          language: "pt",
          language_source: "detectado pela ferramenta",
          words_available: false,
          visual: "FFmpeg",
          params: {},
        },
        time: { steps_ms: { "Transcrever (TVideo)": 30_000 }, total_ms: 41_000, transcription_s: 30, media_duration_us: 69_400_000 },
        resources: { peak_memory_bytes: 524_288_000, device: null, device_note: "Não informado: o TVideo decide e não informa." },
        coverage: {
          visual: { project_blocks: 12, blocks_with_good_frame: 12, blocks_without_good_frame: [], frames: 58, groups: 38, similar_extra: 20, dark: 2, blurry: 0, in_transition: 2 },
          speech: { segments: 30, covered_us: 60_000_000, duration_us: 69_400_000, ratio: 0.8646 },
          attention_points: { sound_without_speech: 1 },
          suggested_blocks: 10,
        },
        agreement: {
          label: "Concordância com o conteúdo atual do projeto (aprovado ou não): não é taxa de erro.",
          boundaries: { reference_count: 11, proposed_count: 10, within_500ms: 7, within_1s: 7, median_abs_delta_us: 260_000 },
          speech: { compared: true, reference_words: 200, analysis_words: 198, word_difference: 14, word_difference_rate: 0.07 },
        },
        verified: {
          label: "Precisão conferida: só o que está aprovado por humano na revisão atual.",
          boundaries: { verified: true, approved_blocks: 3, edges: 4, within_500ms: 3, within_1s: 4, median_abs_delta_us: 120_000, max_abs_delta_us: 900_000, measure: "" },
          speech: {
            verified: true,
            approved_segments: 5,
            reference_words: 40,
            analysis_words: 41,
            word_difference: 3,
            word_difference_rate: 0.075,
            segments_without_analysis: 0,
            median_start_delta_us: 100_000,
            median_end_delta_us: 200_000,
            measure: "",
          },
        },
        inspection: [{ id: "riso_16s", title: "Riso não transcrito (perto de 16 s)", finding: "Confirme ouvindo." }],
        failures: { limitations: ["Tempos por palavra indisponíveis."], job: { attempts: 2, status: "succeeded", steps_not_done: [] } },
        human_adjustments: null,
      },
    ],
    jobs_with_problems: [],
    sounds: {
      label: "",
      total: 1,
      human: 1,
      suggestions: 0,
      suggestions_pending: 0,
      suggestions_confirmed: 0,
      suggestions_dismissed: 0,
      by_kind: { riso: 1 },
      note: "Uma sugestão confirmada só diz que havia um som ali.",
    },
    integration_limitations: ["Perfil preciso indisponível."],
    deferred: ["Tradução sob pedido: adiada formalmente.", "OCR (texto na imagem): adiado formalmente."],
    notes: ["Concordância compara com o conteúdo atual do projeto, aprovado ou não: diferença ali não é erro."],
    ...extra,
  };
}

describe("relatório comparativo", () => {
  it("separa concordância de precisão conferida e não chama referência parcial de humana", async () => {
    vi.spyOn(api, "analysisReport").mockResolvedValue(report());
    renderApp(<ReportSection projectId={PROJECT} stamp="1" />);
    const body = await screen.findByTestId("analysis-report");
    expect(within(body).getByText("Referência parcial")).toBeInTheDocument();
    expect(within(body).queryByText("Referência humana")).toBeNull();
    const verified = within(body).getByTestId("report-verified");
    expect(verified).toHaveTextContent("só o que está aprovado por humano");
    expect(verified).toHaveTextContent("nas 5 fala(s) aprovada(s), 3 palavra(s) de diferença para 40 (7,5%)");
    expect(verified).toHaveTextContent("Limites: 3 de 4 bordas dos 3 bloco(s) aprovado(s)");
    expect(body).toHaveTextContent("Falas: 14 palavra(s) de diferença para 200 (7,0%)");
    expect(body).toHaveTextContent("não é taxa de erro");
    expect(body).toHaveTextContent("memória de pico da transcrição 500 MB");
    expect(body).toHaveTextContent("Tarefa com 2 tentativa(s)");
    expect(within(body).getByTestId("report-sounds")).toHaveTextContent("1 marcada(s) à mão");
    expect(body).toHaveTextContent("Tradução sob pedido: adiada formalmente.");
    expect(screen.getByRole("link", { name: /Baixar \(Markdown\)/ })).toHaveAttribute(
      "href",
      `/api/projects/${PROJECT}/exports/relatorio-comparativo.md`,
    );
  });

  it("sem nada aprovado, diz que a precisão não foi verificada", () => {
    expect(verifiedSpeechText({ verified: false, reason: "Nenhuma fala está aprovada na revisão atual." })).toBe(
      "Nenhuma fala está aprovada na revisão atual.",
    );
    expect(verifiedBoundariesText({ verified: false, reason: "Nenhum bloco aprovado." })).toBe("Precisão conferida: Nenhum bloco aprovado.");
  });
});
