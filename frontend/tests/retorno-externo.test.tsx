// Retorno da geração externa: recebido, verificação técnica e revisão audiovisual separados; recibo com o pedido do
// pacote só como sugestão; importação pela Esteira (imagem, vídeo, recibo em JSON, sem prefixo → escolher o item);
// política de áudio na montagem (preservar o áudio aprovado em resultado novo, com o motivo e a origem).
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { ImageResult, PipelineScene, PipelineView, ResultStages, TimelineClip, TimelineView } from "../src/api/types";
import { ResultStagesPanel } from "../src/components/ResultStages";
import { PipelinePage } from "../src/pages/pipeline/PipelinePage";
import { ProductionPage } from "../src/pages/production/ProductionPage";
import { block, workspace } from "./fixtures";
import { renderApp, renderStudio } from "./render";

const PROJECT = "11111111-1111-4111-8111-111111111111";

function stages(extra: Partial<ResultStages["technical"]> = {}): ResultStages {
  return {
    received: {
      file_name: "saida.png", sha256: "ab".repeat(32), width: 72, height: 128, link: "manual", link_label: "ligada à mão na importação por Coletex",
      requested: { package: "f27150", item: "R02", target: "Personagem: Luna — aparência “Menina”", revision: "ficha revisão 3, aparência revisão 1",
                   model_suggestion: "Vídeo — Omni", references: [{ file: "apoio/AL-f27150-R02/1-luna.jpg", role: "Apoio de identidade" }],
                   aspect_ratio: "9:16", duration_us: null, has_dialogue: false },
      receipt: null, receipt_status: "nao_informado", unknown: ["recibo não informado"], name_attempt: 2,
    },
    technical: { status: "ok", status_label: "verificação técnica sem pendências", blocking: [], caveats: [],
                 checks: [{ key: "orientacao", label: "Orientação", level: "obrigatoria", status: "ok", detail: "vertical, como a tarefa pediu (9:16)" }], ...extra },
    review: { status: "pendente", status_label: "revisão audiovisual pendente", criteria: [
      { key: "identidade", label: "Identidade e aparência conforme a ficha", status: "nao_avaliado", note: "" },
      { key: "enquadramento", label: "Enquadramento pedido", status: "nao_avaliado", note: "" },
    ], pending: [], caveats: [] },
  } as ResultStages;
}

describe("três estados e recibo", () => {
  it("sem recibo, tudo aparece desconhecido; o previsto só preenche se a pessoa escolher", async () => {
    const user = userEvent.setup();
    const save = vi.fn().mockResolvedValue(true);
    renderApp(<ResultStagesPanel stages={stages()} mediaKind="video" busy={false} onReceipt={save} />);
    expect(screen.getByTestId("stage-received")).toHaveTextContent("Recibo da execução não informado");
    expect(screen.getByTestId("requested")).toHaveTextContent("Pedido pelo pacote (sugestão, não confirma o uso)");
    await user.click(screen.getByRole("button", { name: "Informar recibo" }));
    const form = screen.getByTestId("receipt-form");
    expect(within(form).getByLabelText("Modelo efetivamente usado")).toHaveValue("");
    expect(within(form).getByLabelText("Origem da voz/áudio")).toHaveValue("desconhecida");
    await user.type(within(form).getByLabelText("Executor"), "Antigravity");
    await user.click(within(form).getByRole("button", { name: "Usar a do nome do arquivo (2)" }));
    await user.selectOptions(within(form).getByLabelText("Tratamento do áudio"), "lip_sync");
    await user.click(within(form).getByRole("button", { name: "Gravar recibo (não aprova)" }));
    expect(save).toHaveBeenCalledWith({
      attempt: 2, executor: "Antigravity", model: null, workflow: null, references: "desconhecidas", references_used: [], other_references: "",
      audio_origin: "desconhecida", audio_treatment: "lip_sync", note: "",
    });
  });

  it("verificação técnica mostra exigência obrigatória e o motivo do bloqueio", () => {
    renderApp(
      <ResultStagesPanel
        busy={false}
        mediaKind="image"
        stages={stages({ status: "bloqueada", status_label: "verificação técnica bloqueia a aprovação",
                         blocking: ["Orientação: a tarefa pediu 9:16 (vertical); o arquivo é 128×72 (horizontal)"],
                         checks: [{ key: "orientacao", label: "Orientação", level: "obrigatoria", status: "falhou", detail: "a tarefa pediu 9:16 (vertical); o arquivo é 128×72 (horizontal)" }] })}
      />,
    );
    const tech = screen.getByTestId("stage-technical");
    expect(tech).toHaveTextContent("verificação técnica bloqueia a aprovação");
    expect(tech).toHaveTextContent("Orientação (obrigatória): falhou — a tarefa pediu 9:16 (vertical)");
  });
});

const scene = {
  block_id: "b7", position: 7, title: "Sete", production_title: "Sete", start_us: 0, end_us: 9_000_000,
  stages: [{ key: "leitura", label: "Leitura", status: "ok", summary: "Aceita", details: [], warnings: [] }],
  blocker: null, next: null, choices: [], production: "pacote_pronto",
  package: { export_id: "x7", code: "73e425", item_code: "B07", created_at: "", model: null, mode: "adaptation", reference_mode: "parcial", identity_gaps: [], duration: null },
} as unknown as PipelineScene;

function attempt(extra: Partial<ImageResult> = {}): ImageResult {
  return { id: "a1", project_id: PROJECT, export_id: "e1", export_code: "47c94d", item_code: "R01", label: "Personagem: Luna — aparência “Menina”",
           entity_id: "luna", variant_id: "menina", reference_id: "ref1", reference_revision: 1, asset_id: "as1", attempt: 1, link: "prefix",
           actor: "Coletex", created_at: "2026-10-03T12:00:00Z", stages: stages(), ...extra };
}

function view(extra: Partial<PipelineView> = {}): PipelineView {
  return {
    project_id: PROJECT, reading_version: "v", scenes: [scene], export_defaults: { model: null, mode: "adaptation" }, counts: {}, adaptation: false,
    image_packages: [{ id: "e1", code: "47c94d", created_at: "2026-10-03T12:00:00Z", actor: "a",
                       items: [{ code: "R01", file_prefix: "AL-47c94d-R01", label: "Personagem: Luna — aparência “Menina”" }] }],
    image_results: [attempt()], ...extra,
  } as PipelineView;
}

function setup(data: PipelineView) {
  vi.spyOn(api, "getProject").mockResolvedValue(workspace());
  vi.spyOn(api, "pipelineRuns").mockResolvedValue([]);
  return vi.spyOn(api, "pipeline").mockResolvedValue(data);
}

describe("Esteira: importar e revisar o que voltou", () => {
  it("encaminha imagem, vídeo e recibo; sem prefixo pede o item e importa ligado a ele", async () => {
    const user = userEvent.setup();
    setup(view());
    const image = vi.spyOn(api, "importAssetResult").mockResolvedValue({ export_code: "47c94d", item_code: "R01", entity_id: "luna", entity_name: "Luna",
                                                                            reference_id: "r", created: true, message: "ok imagem", link: "manual" });
    const video = vi.spyOn(api, "importResult").mockResolvedValue({ created: true, result: { block_position: 7, item_code: "B07" } as never });
    const receipt = vi.spyOn(api, "applyReceiptDocument").mockResolvedValue({ media_kind: "video", result_id: "v", message: "Recibo aplicado." });
    renderApp(<PipelinePage projectId={PROJECT} />);
    const input = await screen.findByLabelText("Importar resultados gerados");
    const files = [
      new File(["{}"], "AL-73e425-B07_tentativa1.json", { type: "application/json" }),
      new File(["v"], "AL-73e425-B07_tentativa1.mp4", { type: "video/mp4" }),
      new File(["i"], "AL-47c94d-R01_tentativa1.png", { type: "image/png" }),
      new File(["s"], "saida-antigravity.png", { type: "image/png" }),
    ];
    await user.upload(input, files);
    await waitFor(() => expect(receipt).toHaveBeenCalledTimes(1));
    expect(video).toHaveBeenCalledWith(PROJECT, files[1]);
    expect(image).toHaveBeenCalledWith(PROJECT, files[2]);
    expect(screen.getByTestId("pipeline-image-import")).toHaveTextContent("saida-antigravity.png: sem o prefixo do item");
    const pending = screen.getByTestId("pipeline-unlinked");
    expect(within(pending).getByRole("button", { name: "Importar ligado a este item" })).toBeDisabled();
    await user.selectOptions(within(pending).getByLabelText("Item de saida-antigravity.png"), "47c94d|R01");
    await user.click(within(pending).getByRole("button", { name: "Importar ligado a este item" }));
    await waitFor(() => expect(image).toHaveBeenLastCalledWith(PROJECT, files[3], undefined, { package: "47c94d", item: "R01" }));
  });

  it("tentativa de imagem: aprovar só com a revisão concluída; uso provisório com nota; bloqueada mostra o motivo", async () => {
    const user = userEvent.setup();
    setup(view({ image_results: [attempt(), attempt({ id: "a2", attempt: 2, reference_id: "ref2", stages: stages({ status: "bloqueada", status_label: "bloqueia",
      blocking: ["Ligação à tarefa: o prompt de imagem mudou depois deste pacote"] }) })] }));
    const review = vi.spyOn(api, "reviewAssetResult").mockResolvedValue(attempt());
    renderApp(<PipelinePage projectId={PROJECT} />);
    const cards = await screen.findAllByTestId("image-attempt");
    expect(cards).toHaveLength(2);
    const approve = within(cards[0]!).getByRole("button", { name: "Aprovar (revisão concluída)" });
    await user.selectOptions(within(cards[0]!).getByLabelText("Critério: Identidade e aparência conforme a ficha"), "ok");
    expect(approve).toBeDisabled(); // falta o enquadramento
    await user.selectOptions(within(cards[0]!).getByLabelText("Critério: Enquadramento pedido"), "ok");
    expect(approve).toBeEnabled();
    await user.click(approve);
    await waitFor(() =>
      expect(review).toHaveBeenCalledWith("a1", {
        expected_revision: 1, decision: "approved", note: null,
        criteria: { identidade: { status: "ok", note: "" }, enquadramento: { status: "ok", note: "" } },
      }),
    );
    expect(within(cards[1]!).getByRole("button", { name: "Aprovar (revisão concluída)" })).toBeDisabled();
    expect(within(cards[1]!).getByRole("button", { name: "Autorizar uso provisório" })).toBeDisabled();
    expect(within(cards[1]!).getByTestId("attempt-blocked")).toHaveTextContent("Não aprova: Ligação à tarefa: o prompt de imagem mudou");
  });
});

describe("Montagem: política de áudio", () => {
  it("resultado novo preserva o áudio aprovado; mostra o motivo, a origem e permite voltar ao padrão", async () => {
    const user = userEvent.setup();
    const B = block(1, 0, 5);
    const clip = {
      block_id: "b1", block_position: 1, block_revision: 1, block_title: "Cena 1", timeline_start_us: 0, timeline_end_us: 5_000_000,
      status: "ready", status_label: "pronto", result_id: "r1", result_name: "AL-x-B01.mp4", result_sha256: "c", media_kind: "video",
      clip_duration_us: 5_000_000, source_in_us: 0, source_out_us: 5_000_000, fill_us: 0, trimmed_us: 0, has_generated_audio: true,
      audio_policy: "mute", audio_policy_label: "áudio do vídeo mudo (fica o áudio original)", audio_policy_is_default: false,
      audio_policy_reason: "escolhido por Coletex", audio_origin: "origem desconhecida", audio_treatment: "tratamento desconhecido", speech_segment_ids: [],
    } as TimelineClip;
    const timeline = {
      project_id: PROJECT, duration_us: 5_000_000, audio_source: { media_id: "m", file_name: "o.mp4", duration_us: 5_000_000, has_audio: true, policy: "" },
      clips: [clip], issues: [], complete: true, label: "completa", speech: { total: 0, approved: 0 }, final_blockers: [],
      timeline_sha256: "a".repeat(64), speech_items: [], speech_sha256: "b".repeat(64), outputs: [], final: null,
    } as unknown as TimelineView;
    vi.spyOn(api, "getProject").mockResolvedValue(workspace({ blocks: [B] }));
    vi.spyOn(api, "listFlowExports").mockResolvedValue([]);
    vi.spyOn(api, "listResults").mockResolvedValue([]);
    vi.spyOn(api, "getTimeline").mockResolvedValue(timeline);
    const audio = vi.spyOn(api, "setTimelineAudio").mockResolvedValue(timeline);
    renderStudio(<ProductionPage projectId={PROJECT} />);
    const row = (await screen.findAllByTestId("assembly-row"))[0]!;
    const select = within(row).getByLabelText("Áudio do clip do bloco 1");
    expect(within(select).getAllByRole("option").map((o) => o.textContent)).toEqual([
      "Preservar o áudio aprovado (no lugar do original)", "Mudo (fica o áudio original)", "Somar ao original (risco de dupla voz)",
    ]);
    expect(within(row).getByTestId("audio-policy-reason")).toHaveTextContent("escolha: escolhido por Coletex · origem: origem desconhecida");
    await user.click(within(row).getByRole("button", { name: "Voltar ao padrão" }));
    expect(audio).toHaveBeenCalledWith(PROJECT, "b1", "default");
  });
});

describe("exigências da tarefa e uso provisório", () => {
  it("o pacote leva as exigências só quando informadas", async () => {
    const user = userEvent.setup();
    vi.spyOn(api, "getProject").mockResolvedValue(workspace({ blocks: [block(1, 0, 5)] }));
    vi.spyOn(api, "listFlowExports").mockResolvedValue([]);
    vi.spyOn(api, "listResults").mockResolvedValue([]);
    vi.spyOn(api, "getTimeline").mockRejectedValue(new Error("sem montagem"));
    const create = vi.spyOn(api, "createFlowExport").mockResolvedValue({ code: "abc123", items: [] } as never);
    renderStudio(<ProductionPage projectId={PROJECT} />);
    const fields = await screen.findByTestId("task-requirements");
    await user.click(screen.getByRole("button", { name: "Montar pacote (não gasta créditos)" }));
    await waitFor(() => expect(create).toHaveBeenCalledTimes(1));
    expect(create.mock.calls[0]![1].requirements).toBeNull(); // sem exigência informada, nada é exigido
    await user.type(within(fields).getByLabelText("Largura exigida"), "720");
    await user.type(within(fields).getByLabelText("Altura exigida"), "1280");
    await user.type(within(fields).getByLabelText("Duração máxima exigida (s)"), "10");
    await user.click(screen.getByRole("button", { name: "Montar pacote (não gasta créditos)" }));
    await waitFor(() => expect(create).toHaveBeenCalledTimes(2));
    expect(create.mock.calls[1]![1].requirements).toEqual({ width: 720, height: 1280, max_duration_s: 10 });
  });

  it("a Esteira mostra uso provisório, não “validado”", async () => {
    setup(view({ scenes: [{ ...scene, production: "video_provisorio" }], image_results: [] }));
    renderApp(<PipelinePage projectId={PROJECT} />);
    const production = await screen.findByTestId("pipeline-production");
    expect(production).toHaveTextContent("Vídeo em uso provisório (revisão audiovisual não concluída)");
    expect(screen.getByTestId("pipeline-counts")).toHaveTextContent("0 vídeo(s) validado(s)");
  });
});
