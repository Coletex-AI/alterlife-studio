// Etapa 5 (Flow assistido): a página não gera nada; resultados voltam para a pessoa escolher, e trocar o aprovado pede
// confirmação (o anterior fica como substituído, não some).
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api, ApiError } from "../src/api/client";
import type { FlowExport, GenerationResult, TimelineClip, TimelineView } from "../src/api/types";
import { ProductionPage } from "../src/pages/production/ProductionPage";
import { block, workspace } from "./fixtures";
import { PROJECT } from "./fixtures3";
import { answerDialog, renderStudio } from "./render";

const BLOCK = block(1, 0, 5);

const EXPORT: FlowExport = {
  id: "e1",
  project_id: PROJECT,
  code: "3f9a2c",
  media_kind: "video",
  created_at: "2026-10-02T12:00:00Z",
  actor: "Coletex",
  items: [
    {
      code: "B01",
      file_prefix: "AL-3f9a2c-B01",
      block_id: BLOCK.id,
      block_position: 1,
      block_revision: 1,
      block_title: "Abertura",
      prompt_id: "p1",
      prompt_revision: 2,
      planned_duration_us: 5_000_000,
      text: "Plano médio.",
      reference_versions: [],
      composition_frame: null,
    },
  ],
  skipped: [{ block_id: "b2", block_position: 2, block_title: "Meio", reason: "prompt ainda não aprovado" }],
  package_sha256: "ab".repeat(32),
  note: "Pacote para gerar fora do estúdio: nada foi gerado e nenhum crédito foi gasto.",
};

function result(extra: Partial<GenerationResult> = {}): GenerationResult {
  return {
    id: "r1",
    project_id: PROJECT,
    media_kind: "video",
    original_name: "AL-3f9a2c-B01_a.mp4",
    mime_type: "video/mp4",
    sha256: "cd".repeat(32),
    size_bytes: 1000,
    duration_us: 4_000_000,
    width: 720,
    height: 1280,
    has_audio: true,
    media_check: "ok",
    media_problem: null,
    export_id: "e1",
    export_code: "3f9a2c",
    item_code: "B01",
    block_id: BLOCK.id,
    block_position: 1,
    prompt_id: "p1",
    prompt_revision: 2,
    planned_duration_us: 5_000_000,
    duration_delta_us: -1_000_000,
    association: "matched",
    association_note: null,
    status: "needs_review",
    status_label: "a revisar",
    stale: false,
    stale_reason: null,
    competing: 1,
    revision: 1,
    decided_by: null,
    decided_at: null,
    decision_note: null,
    created_at: "2026-10-02T12:00:00Z",
    stages: stages(extra.media_check === "invalid", extra.original_name ?? "AL-3f9a2c-B01_a.mp4"),
    ...extra,
  };
}

function stages(invalid: boolean, name: string): NonNullable<GenerationResult["stages"]> {
  return {
    received: { file_name: name, sha256: "cd".repeat(32), link: "prefixo", link_label: "ligado pelo prefixo", receipt_status: "nao_informado", unknown: [] },
    technical: invalid
      ? { status: "bloqueada", status_label: "verificação técnica bloqueia a aprovação", blocking: ["Arquivo: não é um vídeo"], caveats: [],
          checks: [{ key: "arquivo", label: "Arquivo", level: "obrigatoria", status: "falhou", detail: "não é um vídeo" }] }
      : { status: "ok", status_label: "verificação técnica sem pendências", blocking: [], caveats: [], checks: [] },
    review: { status: "pendente", status_label: "revisão audiovisual pendente", pending: [], caveats: [],
              criteria: [{ key: "identidade", label: "Personagens e aparências conforme as fichas", status: "nao_avaliado", note: "" }] },
  };
}

function clip(position: number, extra: Partial<TimelineClip> = {}): TimelineClip {
  return {
    block_id: `b${position}`,
    block_position: position,
    block_revision: 1,
    block_title: `Cena ${position}`,
    timeline_start_us: (position - 1) * 5_000_000,
    timeline_end_us: position * 5_000_000,
    status: "missing",
    status_label: "sem resultado aprovado",
    result_id: null,
    result_name: null,
    result_sha256: null,
    media_kind: null,
    clip_duration_us: null,
    source_in_us: 0,
    source_out_us: 0,
    fill_us: 5_000_000,
    trimmed_us: 0,
    has_generated_audio: false,
    audio_policy: "mute",
    audio_policy_label: "áudio gerado mudo (padrão)",
    audio_policy_is_default: true,
    speech_segment_ids: [],
    ...extra,
  };
}

function timeline(extra: Partial<TimelineView> = {}): TimelineView {
  return {
    project_id: PROJECT,
    duration_us: 10_000_000,
    audio_source: { media_id: "m1", file_name: "original.mp4", duration_us: 10_000_000, has_audio: true, policy: "áudio original inteiro" },
    clips: [
      clip(1, {
        status: "short",
        status_label: "mais curto que o bloco",
        result_id: "r1",
        result_name: "AL-3f9a2c-B01_a.mp4",
        media_kind: "video",
        clip_duration_us: 4_000_000,
        source_out_us: 4_000_000,
        fill_us: 1_000_000,
        has_generated_audio: true,
      }),
      clip(2),
    ],
    issues: [
      { kind: "speech_uncovered", severity: "conflict", block_id: "b1", block_position: 1, message: "Bloco 01: o clip acaba antes da fala. A fala não é esticada.", options: ["Gerar de novo com pelo menos 5 s"] },
      { kind: "missing", severity: "conflict", block_id: "b2", block_position: 2, message: "Bloco 02 sem resultado aprovado: a cena falta (5 s).", options: [] },
    ],
    complete: false,
    label: "prévia incompleta",
    speech: { total: 3, approved: 1 },
    final_blockers: ["Bloco 02 sem resultado aprovado: a cena falta (5 s).", "Falas: 1 de 3 aprovadas."],
    timeline_sha256: "a".repeat(64),
    speech_items: [],
    speech_sha256: "b".repeat(64),
    outputs: [],
    final: null,
    ...extra,
  };
}

describe("página Produção", () => {
  it("mostra o pacote, avisa vídeo mais curto e pede confirmação para trocar o aprovado", async () => {
    vi.spyOn(api, "getProject").mockResolvedValue(workspace({ blocks: [BLOCK] }));
    vi.spyOn(api, "listFlowExports").mockResolvedValue([EXPORT]);
    const approved = result({ id: "r0", original_name: "AL-3f9a2c-B01_ok.mp4", status: "approved", status_label: "aprovado", duration_delta_us: 0 });
    vi.spyOn(api, "listResults").mockResolvedValue([approved, result()]);
    vi.spyOn(api, "getTimeline").mockResolvedValue(timeline());
    const decide = vi
      .spyOn(api, "decideResult")
      .mockRejectedValueOnce(new ApiError(422, "already_approved", "Já há um aprovado."))
      .mockResolvedValueOnce(result({ status: "approved", status_label: "aprovado", revision: 2 }));
    const user = userEvent.setup();
    renderStudio(<ProductionPage projectId={PROJECT} />);

    expect(await screen.findByRole("heading", { name: "Produção", level: 1 })).toBeInTheDocument();
    expect(screen.getByText(/não abre o Flow nem gasta créditos sozinho/)).toBeInTheDocument();
    expect(await screen.findByTestId("flow-export")).toHaveTextContent("AL-3f9a2c-B01");
    const cards = await screen.findAllByTestId("result-card");
    expect(cards).toHaveLength(2);
    const pending = cards.find((c) => c.textContent?.includes("_a.mp4"))!;
    expect(pending).toHaveTextContent("Mais curto que o planejado em");
    expect(pending).toHaveTextContent("tem áudio (fica mudo na montagem)");

    // Sem os critérios avaliados, só uso provisório (com nota): “Aprovar (revisão concluída)” fica desabilitado.
    expect(within(pending).getByRole("button", { name: "Aprovar (revisão concluída)" })).toBeDisabled();
    expect(within(pending).getByTestId("review-missing")).toHaveTextContent("Personagens e aparências conforme as fichas");
    expect(within(pending).getByRole("button", { name: "Autorizar uso provisório" })).toBeDisabled();
    await user.type(within(pending).getByRole("textbox", { name: /^Nota da decisão/ }), "Prévia antes da revisão");
    await user.click(within(pending).getByRole("button", { name: "Autorizar uso provisório" }));
    await answerDialog(user, "Trocar");
    await waitFor(() => expect(decide).toHaveBeenCalledTimes(2));
    expect(decide).toHaveBeenNthCalledWith(1, "r1", 1, "provisional", { note: "Prévia antes da revisão" });
    expect(decide).toHaveBeenNthCalledWith(2, "r1", 1, "provisional", { note: "Prévia antes da revisão", replace: true });
  });

  it("montagem: pendências viram prévia incompleta, áudio do clip mudo por padrão e final bloqueado", async () => {
    vi.spyOn(api, "getProject").mockResolvedValue(workspace({ blocks: [BLOCK] }));
    vi.spyOn(api, "listFlowExports").mockResolvedValue([EXPORT]);
    vi.spyOn(api, "listResults").mockResolvedValue([]);
    vi.spyOn(api, "getTimeline").mockResolvedValue(timeline());
    const audio = vi.spyOn(api, "setTimelineAudio").mockResolvedValue(timeline());
    const final = vi.spyOn(api, "finalizeAssembly");
    const user = userEvent.setup();
    renderStudio(<ProductionPage projectId={PROJECT} />);

    const summary = await screen.findByTestId("assembly-summary");
    expect(summary).toHaveTextContent("prévia incompleta");
    expect(summary).toHaveTextContent("falas aprovadas 1 de 3");
    const issues = screen.getByTestId("assembly-issues");
    expect(issues).toHaveTextContent("Conflito: Bloco 01: o clip acaba antes da fala. A fala não é esticada.");
    expect(issues).toHaveTextContent("Saídas: Gerar de novo com pelo menos 5 s.");
    const rows = screen.getAllByTestId("assembly-row");
    expect(rows[0]).toHaveTextContent("usa 4,0 s, faltam 1,0 s");
    const select = within(rows[0]!).getByLabelText("Áudio do clip do bloco 1");
    expect(select).toHaveValue("mute");
    await user.selectOptions(select, "generated");
    expect(audio).toHaveBeenCalledWith(PROJECT, "b1", "generated");
    expect(screen.getByRole("button", { name: "Montar prévia incompleta" })).toBeEnabled();
    expect(screen.getByText("Não é um projeto (draft) do CapCut", { exact: false })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Marcar como final" })).toBeDisabled();
    expect(screen.getByText("Falas: 1 de 3 aprovadas.")).toBeInTheDocument();
    expect(final).not.toHaveBeenCalled();
  });

  it("prévia: escolhe só o áudio da adaptação e o trecho do bloco 01; o padrão continua original e inteiro", async () => {
    vi.spyOn(api, "getProject").mockResolvedValue(workspace({ blocks: [BLOCK] }));
    vi.spyOn(api, "listFlowExports").mockResolvedValue([EXPORT]);
    vi.spyOn(api, "listResults").mockResolvedValue([]);
    const silent = { audio_mode: "adaptation" as const, silent_blocks: [1], segment: { start_us: 0, end_us: 5_000_000, block_ids: ["b1"], block_positions: [1] } };
    vi.spyOn(api, "getTimeline").mockResolvedValue(
      timeline({
        outputs: [
          { id: "o1", project_id: PROJECT, kind: "preview", complete: false, label: "prévia incompleta · bloco 01 · só áudio da adaptação", timeline_sha256: "a".repeat(64), speech_sha256: null, current: true, file_name: "p.mp4", sha256: null, size_bytes: 1, job_id: "j0", measured: { audio_us: 5_000_000, video_us: 5_000_000 }, actor: "Coletex", created_at: "2026-10-02T12:00:00Z", ...silent },
        ],
      }),
    );
    const start = vi.spyOn(api, "startPreview").mockResolvedValue({ job_id: "j1", reused: false });
    vi.spyOn(api, "getJob").mockImplementation(() => new Promise(() => {}));
    const user = userEvent.setup();
    renderStudio(<ProductionPage projectId={PROJECT} />);
    const preview = await screen.findByTestId("assembly-preview");
    expect(preview).toHaveTextContent("só áudio da adaptação");
    expect(preview).toHaveTextContent("Sem áudio da adaptação (silêncio): bloco(s) 01.");
    expect(screen.getByLabelText("Áudio")).toHaveValue("original");
    await user.selectOptions(screen.getByLabelText("Áudio"), "adaptation");
    await user.selectOptions(screen.getByLabelText("Trecho: do bloco"), "b1");
    await user.click(screen.getByRole("button", { name: "Montar prévia do trecho" }));
    await waitFor(() => expect(start).toHaveBeenCalledWith(PROJECT, { audio_mode: "adaptation", block_ids: ["b1"] }));
  });

  it("arquivo inválido mostra o motivo e não deixa aprovar", async () => {
    vi.spyOn(api, "getProject").mockResolvedValue(workspace({ blocks: [BLOCK] }));
    vi.spyOn(api, "listFlowExports").mockResolvedValue([EXPORT]);
    vi.spyOn(api, "listResults").mockResolvedValue([
      result({ media_check: "invalid", media_problem: "Não é um vídeo que o FFmpeg reconheça. Substitua o arquivo: este não pode ser aprovado.", duration_us: null, duration_delta_us: null }),
    ]);
    renderStudio(<ProductionPage projectId={PROJECT} />);
    const card = await screen.findByTestId("result-card");
    expect(within(card).getByTestId("result-invalid")).toHaveTextContent("Substitua o arquivo");
    expect(within(card).getByRole("button", { name: "Aprovar (revisão concluída)" })).toBeDisabled();
    expect(within(card).getByRole("button", { name: "Autorizar uso provisório" })).toBeDisabled();
    expect(within(card).getByRole("button", { name: "Rejeitar" })).toBeEnabled();
  });
  it("montagem: arquivo ausente ou mídia inválida aparece como bloco de fora, sem trecho usado nem áudio", async () => {
    vi.spyOn(api, "getProject").mockResolvedValue(workspace({ blocks: [BLOCK] }));
    vi.spyOn(api, "listFlowExports").mockResolvedValue([EXPORT]);
    vi.spyOn(api, "listResults").mockResolvedValue([]);
    const message = "Bloco 01: o arquivo aprovado “AL-3f9a2c-B01_a.mp4” não está mais na pasta do projeto; o bloco fica de fora.";
    vi.spyOn(api, "getTimeline").mockResolvedValue(
      timeline({
        clips: [
          clip(1, { status: "unusable", status_label: "arquivo ausente ou inválido", result_id: "r1", result_name: "AL-3f9a2c-B01_a.mp4", media_kind: "video", clip_duration_us: 4_000_000 }),
        ],
        issues: [{ kind: "file_missing", severity: "conflict", block_id: "b1", block_position: 1, message, options: ["Importar o arquivo de novo e aprovar"] }],
        final_blockers: [message],
      }),
    );
    renderStudio(<ProductionPage projectId={PROJECT} />);

    const row = (await screen.findAllByTestId("assembly-row"))[0]!;
    expect(row).toHaveTextContent("arquivo ausente ou inválido");
    expect(row).not.toHaveTextContent("usa ");
    expect(within(row).queryByLabelText("Áudio do clip do bloco 1")).not.toBeInTheDocument();
    expect(screen.getByTestId("assembly-issues")).toHaveTextContent(`Conflito: ${message}`);
    expect(screen.getByRole("button", { name: "Marcar como final" })).toBeDisabled();
  });
});

describe("Produção: pacote só de texto e duração do modelo", () => {
  it("mostra que o item vai sem imagens de identidade e as opções quando a cena não cabe no clipe", async () => {
    vi.spyOn(api, "getProject").mockResolvedValue(workspace({ blocks: [BLOCK] }));
    vi.spyOn(api, "listFlowExports").mockResolvedValue([
      {
        ...EXPORT,
        items: [
          {
            ...EXPORT.items[0]!,
            reference_mode: "parcial",
            identity_gaps: ["Luna (rosa negra) — aparência “Moça”: sem imagem aprovada desta aparência; vai só pelo texto."],
            duration_fit: {
              model_label: "Vídeo — Omni", clip_us: 8_000_000, planned_us: 10_220_000, fits: false,
              message: "A cena tem 10,22 s e o clipe do Vídeo — Omni tem 8,00 s: não cabe. Nada é cortado nem acelerado sozinho.",
              options: ["Dividir em 2 cortes nas pausas entre falas (no Estúdio, “Dividir bloco”): corte 1: 0,00 s–6,18 s."],
            },
          },
        ],
      },
    ]);
    vi.spyOn(api, "listResults").mockResolvedValue([]);
    vi.spyOn(api, "getTimeline").mockResolvedValue(timeline());
    renderStudio(<ProductionPage projectId={PROJECT} />);
    const card = await screen.findByTestId("flow-export");
    expect(within(card).getByTestId("reference-mode")).toHaveTextContent("referências PARCIAIS: alguns personagens só pelo texto");
    expect(card).toHaveTextContent("Luna (rosa negra) — aparência “Moça”: sem imagem aprovada desta aparência; vai só pelo texto.");
    expect(card).toHaveTextContent("Consistência visual não validada.");
    expect(within(card).getByTestId("duration-fit")).toHaveTextContent("Nada é cortado nem acelerado sozinho");
    expect(card).toHaveTextContent("Opção: Dividir em 2 cortes nas pausas entre falas");
    // Registro gravado antes de separar confirmada × máxima: fica como foi exportado, com a ressalva.
    expect(within(card).getByTestId("duration-legacy")).toHaveTextContent("os 8 s eram a duração confirmada nos testes, não o máximo do modelo");
  });
});

describe("selo do resultado em uso provisório", () => {
  it("não diz “aprovado” quando a revisão audiovisual não foi concluída", async () => {
    vi.spyOn(api, "getProject").mockResolvedValue(workspace({ blocks: [BLOCK] }));
    vi.spyOn(api, "listFlowExports").mockResolvedValue([EXPORT]);
    const base = stages(false, "AL-3f9a2c-B01_a.mp4");
    const provisional = result({
      status: "approved", status_label: "aprovado",
      stages: {
        ...base,
        review: { ...base.review, status: "provisorio", status_label: "uso provisório (revisão audiovisual não concluída)", pending: ["Personagens e aparências conforme as fichas"] },
      },
    });
    vi.spyOn(api, "listResults").mockResolvedValue([provisional]);
    vi.spyOn(api, "getTimeline").mockResolvedValue(timeline());
    const user = userEvent.setup();
    renderStudio(<ProductionPage projectId={PROJECT} />);
    expect(await screen.findByTestId("result-badge")).toHaveTextContent(/^uso provisório$/);
    // Critérios recolhidos, com a ação de concluir à vista; a avaliação só abre ao clicar.
    const card = screen.getByTestId("result-card");
    expect(within(card).getByTestId("review-criteria-folded")).not.toHaveAttribute("open");
    expect(within(card).getByTestId("review-criteria-folded")).toHaveTextContent("Critérios: 0 de 1 avaliados");
    expect(within(card).queryByRole("combobox", { name: /^Critério:/ })).toBeNull();
    expect(within(card).queryByRole("button", { name: "Autorizar uso provisório" })).toBeNull();
    await user.click(within(card).getByRole("button", { name: "Concluir a revisão" }));
    expect(within(card).getByRole("combobox", { name: "Critério: Personagens e aparências conforme as fichas" })).toBeInTheDocument();
    expect(within(card).getByRole("button", { name: "Aprovar (revisão concluída)" })).toBeDisabled();
  });
});
