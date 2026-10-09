// F2-34 — “continuar deste vídeo”: a ação no vídeo escolhido pelo revisor (criar a cena seguinte ou usar uma
// indicada), a origem do quadro de continuação na cena que continua (e o Frames sem o Quadro B), a corrente no cabeçalho
// da cena e, na montagem, a emenda (corte seco ou fusão de 2 a 4 quadros) com o salto medido e o aviso.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type {
  ContinuationView,
  ContinuationsView,
  GenerationResult,
  NarrativeView,
  PipelineScene,
  PipelineView,
  PromptView,
  PromptsBoard,
  SceneContinuation,
  TimelineClip,
  TimelineView,
} from "../src/api/types";
import { ContinuationJunctions } from "../src/pages/production/ContinuationJunctions";
import { SceneMediaCard } from "../src/pages/scene/SceneMediaCard";
import { ScenePage } from "../src/pages/scene/ScenePage";
import { workspace } from "./fixtures";
import { PROJECT } from "./fixtures3";
import { renderApp } from "./render";

const SHA = "a".repeat(64);

function scene(position: number, extra: Partial<PipelineScene> = {}): PipelineScene {
  return {
    block_id: `b${position}`, position, title: `Lia dança ${position}`, production_title: null, start_us: (position - 1) * 3_000_000,
    end_us: position * 3_000_000, blocker: null, choices: [], production: "video_provisorio", package: null, next: null,
    stages: [{ key: "leitura", label: "Roteiro autoral", status: "ok", summary: "Aprovado", details: [], warnings: [] }],
    ...extra,
  } as PipelineScene;
}

function view(scenes: PipelineScene[]): PipelineView {
  return { project_id: PROJECT, reading_version: "v", scenes, export_defaults: { model: null, mode: null }, counts: {}, adaptation: false,
           image_packages: [], image_results: [], appearance_decisions: [] } as unknown as PipelineView;
}

function result(extra: Partial<GenerationResult>): GenerationResult {
  return {
    id: "r1", project_id: PROJECT, media_kind: "video", original_name: "AL-x-B01.mp4", mime_type: "video/mp4", sha256: "c".repeat(64),
    size_bytes: 1, duration_us: 8_000_000, width: 720, height: 1280, has_audio: true, media_check: "ok", media_problem: null,
    export_id: "e1", export_code: "abc123", item_code: "B01", block_id: "b1", block_position: 1, prompt_id: "p1", prompt_revision: 1,
    planned_duration_us: 8_000_000, duration_delta_us: 0, association: "matched", association_note: null, status: "approved",
    status_label: "aprovado", stale: false, stale_reason: null, competing: 0, revision: 3, decided_by: "Coletex", decided_at: "2026-10-09T12:00:00Z",
    decision_note: "uso provisório", created_at: "2026-10-09T11:00:00Z", frame: null,
    stages: {
      received: { file_name: "AL-x-B01.mp4", sha256: "c".repeat(64), link: "prefixo", link_label: "prefixo", receipt_status: "nao_informado", unknown: [] },
      technical: { status: "ok", status_label: "ok", blocking: [], caveats: [], checks: [] },
      review: { status: "provisorio", status_label: "uso provisório", pending: [], caveats: [], criteria: [] },
    },
    ...extra,
  } as GenerationResult;
}

function continuation(extra: Partial<ContinuationView> = {}): ContinuationView {
  return {
    id: "k1", project_id: PROJECT, block_id: "b2", block_position: 2, block_title: "Lia dança 2", source_block_id: "b1", source_position: 1,
    source_title: "Lia dança 1", source_result_id: "r1aaaaaaaa", source_sha256: "c".repeat(64), source_current: true, frame_result_id: "f2",
    frame_sha256: "f".repeat(64), frame_time_us: 7_766_667, frame_url: "/api/flow-results/f2/content",
    selection: { window_us: 500_000, method: "m", candidates: [], chosen_time_us: 7_766_667, chosen_sharpness: 2.2, chosen_frames_from_end: 6, last_time_us: 7_966_667 },
    created_scene: true, active: true, inactive_reason: null, join: { mode: "cut", frames: null, label: "corte seco" }, actor: "Coletex",
    actor_kind: "human", created_at: "2026-10-09T12:00:00Z",
    ...extra,
  };
}

const chain = { label: "continua de C01 → C02 → C03", links: [] };

function media(props: { scene: PipelineScene; results: GenerationResult[]; continuation?: SceneContinuation | null; authored?: boolean; mode?: "Elementos" | "Frames" }) {
  const prompt = { id: "p", revision: 1, text: "Bloco", fields: {} } as unknown as PromptView;
  return renderApp(
    <SceneMediaCard
      projectId={PROJECT}
      scene={props.scene}
      data={view([scene(1), scene(2), scene(3)])}
      prompt={prompt}
      exports={[]}
      results={props.results}
      flow={{ last: [], history: [] }}
      mode={props.mode ?? "Elementos"}
      clip={undefined}
      castIds={[]}
      onChanged={() => undefined}
      continuation={props.continuation ?? null}
      authored={props.authored ?? true}
    />,
  );
}

describe("continuar deste vídeo", () => {
  it("no vídeo escolhido pelo revisor: cria a cena seguinte (obra autoral) e abre a cena nova", async () => {
    const user = userEvent.setup();
    const run = vi.spyOn(api, "continueFromVideo").mockResolvedValue({
      continuation: continuation(), chain: null, warnings: ["Confira a identidade."], message: "C02 continua de C01.",
    });
    media({ scene: scene(1), results: [result({})] });
    const box = await screen.findByTestId("scene-continue");
    expect(within(box).getByRole("combobox", { name: "Cena que continua deste vídeo" })).toHaveValue("");
    await user.click(within(box).getByRole("button", { name: "Continuar deste vídeo" }));
    await waitFor(() => expect(run).toHaveBeenCalledWith("r1", { expected_revision: 3 }));
    await waitFor(() => expect(window.location.hash).toBe(`#/projeto/${PROJECT}/cena/b2`));
  });

  it("cena indicada com quadro inicial aprovado: só com a troca confirmada; vídeo ainda a revisar não oferece a ação", async () => {
    const user = userEvent.setup();
    const run = vi.spyOn(api, "continueFromVideo").mockResolvedValue({ continuation: continuation(), chain: null, warnings: [], message: "ok" });
    const start = result({ id: "q3", media_kind: "image", frame: "inicio", block_id: "b3" });
    media({ scene: scene(1), results: [result({}), start], authored: false });
    const box = await screen.findByTestId("scene-continue");
    const select = within(box).getByRole("combobox", { name: "Cena que continua deste vídeo" });
    expect(select).toHaveValue("b2"); // projeto com vídeo: a seguinte, nunca criada
    await user.selectOptions(select, "b3");
    const button = within(box).getByRole("button", { name: "Continuar deste vídeo" });
    expect(button).toBeDisabled();
    await user.click(within(box).getByRole("checkbox"));
    await user.click(button);
    await waitFor(() => expect(run).toHaveBeenCalledWith("r1", { expected_revision: 3, target_block_id: "b3", replace: true }));

    media({ scene: scene(1), results: [result({ id: "r9", status: "needs_review" })] });
    expect(screen.getAllByTestId("scene-continue")).toHaveLength(1); // só o do render anterior
  });

  it("na cena que continua: a origem do quadro e, em Frames, o pacote sai sem o Quadro B", async () => {
    const start = result({ id: "f2", media_kind: "image", frame: "inicio", block_id: "b2", original_name: "AL-k-B02-continuacao.png" });
    media({ scene: scene(2), results: [start], continuation: { continues_from: continuation(), continued_by: [], chain }, mode: "Frames" });
    const origin = await screen.findByTestId("scene-frame-continuation");
    expect(origin).toHaveTextContent("Continuação de C01");
    expect(origin).toHaveTextContent("7,77 s");
    expect(origin).toHaveTextContent("6 quadro(s) antes do fim, o mais nítido dos últimos 0,5 s");
    expect(origin).toHaveTextContent("continua exatamente desta pose, sem corte");
    expect(screen.getByTestId("scene-frame-fim-badge")).toHaveTextContent("Opcional na continuação");
    expect(screen.getByTestId("scene-video-build")).toBeEnabled();
  });

  it("a corrente aparece no cabeçalho da cena", async () => {
    vi.spyOn(api, "getProject").mockResolvedValue(workspace({ project: { ...workspace().project, origin_kind: "autoral" } as never }));
    vi.spyOn(api, "pipeline").mockResolvedValue(view([scene(1), scene(2), scene(3)]));
    vi.spyOn(api, "promptsBoard").mockResolvedValue({ project_id: PROJECT, entries: [], counts: {}, without_prompt: 0, pending_proposals: 0, orphans: [] } as unknown as PromptsBoard);
    vi.spyOn(api, "narrative").mockResolvedValue({ project_id: PROJECT, coverage: {}, proposals: [], blocks: [] } as unknown as NarrativeView);
    vi.spyOn(api, "getLibrary").mockResolvedValue({ project_id: PROJECT, counts: {}, suggestions_available: false, entities: [] } as never);
    vi.spyOn(api, "listResults").mockResolvedValue([]);
    vi.spyOn(api, "listFlowExports").mockResolvedValue([]);
    vi.spyOn(api, "getTimeline").mockRejectedValue(new Error("sem montagem"));
    const read = vi.spyOn(api, "sceneContinuation").mockResolvedValue({ continues_from: continuation(), continued_by: [], chain });
    renderApp(<ScenePage projectId={PROJECT} blockId="b2" />);
    expect(await screen.findByTestId("scene-chain")).toHaveTextContent("Corrente: continua de C01 → C02 → C03");
    expect(read).toHaveBeenCalledWith(PROJECT, "b2");
  });
});

function clip(position: number, extra: Partial<TimelineClip> = {}): TimelineClip {
  return {
    block_id: `b${position}`, block_position: position, block_revision: 1, block_title: `Cena ${position}`,
    timeline_start_us: (position - 1) * 3_000_000, timeline_end_us: position * 3_000_000, status: "ready", status_label: "pronto",
    result_id: `r${position}`, result_name: null, result_sha256: null, media_kind: "video", clip_duration_us: 3_000_000, source_in_us: 0,
    source_out_us: 3_000_000, fill_us: 0, trimmed_us: 0, has_generated_audio: true, audio_policy: "preserve", audio_policy_label: "",
    audio_policy_is_default: true, speech_segment_ids: [],
    ...extra,
  };
}

describe("emenda de continuação na montagem", () => {
  it("mostra o salto medido com o aviso e grava corte seco ou fusão contra a montagem vista", async () => {
    const user = userEvent.setup();
    const report: ContinuationsView = {
      project_id: PROJECT, continuations: [], chains: [chain],
      junctions: [{
        continuation_id: "k1", before_block_id: "b1", after_block_id: "b2", before_position: 1, after_position: 2, adjacent: true, exact: true,
        join: { mode: "cut", frames: null, label: "corte seco" }, measure: { jump: 0.23, level: "grande" },
        warning: "Salto grande na emenda C01 → C02 (diferença 23%): assista à passagem.", cut_hint: null,
      }],
    };
    vi.spyOn(api, "listContinuations").mockResolvedValue(report);
    const save = vi.spyOn(api, "setContinuationJoin").mockResolvedValue(continuation());
    const changed = vi.fn();
    const timeline = { timeline_sha256: SHA, clips: [clip(1), clip(2, { continues_from: { continuation_id: "k1", from_block_id: "b1", mode: "cut", frames: null, label: "corte seco", exact: true } })] } as unknown as TimelineView;
    renderApp(<ContinuationJunctions projectId={PROJECT} timeline={timeline} disabled={false} onChanged={changed} />);
    const row = await screen.findByTestId("assembly-junction");
    expect(row).toHaveTextContent("C01 → C02");
    expect(row).toHaveTextContent("salto grande (23%)");
    expect(within(row).getByRole("status")).toHaveTextContent("Salto grande na emenda C01 → C02");
    expect(screen.getByTestId("assembly-chain")).toHaveTextContent("continua de C01 → C02 → C03");
    await user.selectOptions(within(row).getByRole("combobox", { name: "Emenda C01 → C02" }), "3");
    await waitFor(() => expect(save).toHaveBeenCalledWith("k1", { mode: "dissolve", frames: 3, expected_timeline_sha256: SHA }));
    expect(changed).toHaveBeenCalled();
  });
});
