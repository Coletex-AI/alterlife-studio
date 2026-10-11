import type { EpisodeView } from "../src/api/client";
import type { EditingView, FlowExport, GenerationResult, PipelineScene, PipelineView, TimelineClip, TimelineView } from "../src/api/types";
import { block, workspace } from "./fixtures";

/** Quinze cenas como o Ep. 6: doze validadas, três a revisar, com histórico de pacotes e tentativas. */
export function largeEpisode() {
  const base = workspace();
  const projectId = base.project.id;
  const blocks = Array.from({ length: 15 }, (_, i) => block(i + 1, i * 8_000_000, (i + 1) * 8_000_000, {
    id: `${String(i + 1).padStart(8, "0")}-1111-4111-8111-111111111111`, title: `Cena ${i + 1} — O segredo da família`,
    frame_asset_ids: [], transcript_segment_ids: [], review: { state: "approved", approved_revision: 1, last_decision: null },
  }));
  const ws = { ...base, project: { ...base.project, name: "Série sintética — Ep. 6", origin_kind: "autoral" as const, has_media: false, block_count: 15, segment_count: 0, frame_count: 0, blocks_approved: 15, cover_frame_id: null, duration_us: 120_000_000 }, blocks, media: [], frames: [], segments: [] };
  const scenes: PipelineScene[] = blocks.map((b, i) => ({
    block_id: b.id, position: b.position, title: b.title, start_us: b.source_start_us, end_us: b.source_end_us,
    stages: [
      { key: "leitura", label: "Roteiro autoral", area: "roteiro", status: "ok", summary: "Roteiro aprovado", details: [], warnings: [] },
      { key: "biblioteca", label: "Biblioteca", area: "biblioteca", status: "ok", summary: "Elenco aprovado", details: [], warnings: [] },
      { key: "prompt", label: "Prompt", area: "prompts", status: "ok", summary: "Texto aprovado", details: [], warnings: [] },
      { key: "aprovacao", label: "Aprovação", status: "ok", summary: "Revisão aprovada", details: [], warnings: [] },
      { key: "producao", label: "Produção", area: "producao", status: i < 12 ? "ok" : "externo", summary: i < 12 ? "Vídeo validado" : "Vídeo importado aguardando revisão audiovisual", details: [], warnings: [] },
    ],
    blocker: i < 12 ? null : "Revisar o vídeo importado na tela da cena", next: null, choices: [],
    production: i < 12 ? "video_validado" : "video_em_revisao",
    package: { export_id: "export-0", code: "a00000", item_code: `B${String(b.position).padStart(2, "0")}`, created_at: base.project.created_at, model: "Vídeo", mode: "adaptation", reference_mode: "completo", identity_gaps: [], duration: null },
  }));
  const pipeline: PipelineView = { project_id: projectId, reading_version: "sintetico", scenes, export_defaults: {}, counts: { video_validado: 12, video_em_revisao: 3 } };
  const exports: FlowExport[] = Array.from({ length: 12 }, (_, index) => ({
    id: `export-${index}`, project_id: projectId, code: `a${String(index).padStart(5, "0")}`, media_kind: "video", created_at: base.project.created_at, actor: "Dados sintéticos",
    items: blocks.map(b => ({ code: `B${String(b.position).padStart(2, "0")}`, file_prefix: `AL-a${String(index).padStart(5, "0")}-B${String(b.position).padStart(2, "0")}`,
      block_id: b.id, block_position: b.position, block_revision: 1, block_title: b.title, prompt_id: `prompt-${b.position}`, prompt_revision: 1,
      planned_duration_us: 8_000_000, text: "Plano médio da família, atuação conforme o roteiro aprovado.", reference_versions: [], composition_frame: null,
      reference_mode: "completo", identity_gaps: [],
    })), skipped: [], package_sha256: "a".repeat(64), note: "Dados sintéticos; nenhuma geração.",
    ...(index ? { superseded_by: "export-0", superseded_by_code: "a00000" } : {}),
  }));
  const results: GenerationResult[] = blocks.flatMap((b, i) => Array.from({ length: 12 }, (_, attempt): GenerationResult => {
    const current = attempt === 0;
    const approved = current && i < 12;
    const name = `AL-a00000-B${String(b.position).padStart(2, "0")}_tentativa${attempt + 1}.mp4`;
    return {
      id: `result-${b.position}-${attempt}`, project_id: projectId, media_kind: "video", original_name: name, mime_type: "video/mp4", sha256: "b".repeat(64), size_bytes: 1000,
      duration_us: 8_000_000, width: 720, height: 1280, has_audio: true, media_check: "ok", media_problem: null,
      export_id: "export-0", export_code: "a00000", item_code: `B${String(b.position).padStart(2, "0")}`, block_id: b.id, block_position: b.position,
      prompt_id: `prompt-${b.position}`, prompt_revision: 1, planned_duration_us: 8_000_000, duration_delta_us: 0, association: "matched", association_note: null,
      status: approved ? "approved" : current ? "needs_review" : "rejected", status_label: approved ? "aprovado" : current ? "a revisar" : "rejeitado",
      stale: false, stale_reason: null, competing: 0, revision: 1, decided_by: current && !approved ? null : "Dados sintéticos", decided_at: null,
      decision_note: current ? null : "Tentativa preservada no histórico.", created_at: base.project.created_at,
      stages: {
        received: { file_name: name, sha256: "b".repeat(64), link: "prefixo", link_label: "ligado pelo prefixo", receipt_status: "nao_informado", unknown: [] },
        technical: { status: "ok", status_label: "verificação técnica sem pendências", blocking: [], caveats: [], checks: [] },
        review: { status: approved ? "aprovado" : current ? "pendente" : "rejeitado", status_label: approved ? "revisão concluída" : current ? "revisão pendente" : "rejeitado", pending: [], caveats: [],
          criteria: [{ key: "identidade", label: "Personagens e aparências conforme as fichas", status: approved ? "ok" : "nao_avaliado", note: "" }] },
      },
    };
  }));
  const clips: TimelineClip[] = blocks.map((b, i) => ({
    block_id: b.id, block_position: b.position, block_revision: 1, block_title: b.title, timeline_start_us: b.source_start_us, timeline_end_us: b.source_end_us,
    status: i < 12 ? "ready" : "missing", status_label: i < 12 ? "em dia" : "sem resultado aprovado", result_id: i < 12 ? `result-${b.position}-0` : null,
    result_name: i < 12 ? results[i * 12]!.original_name : null, result_sha256: i < 12 ? "b".repeat(64) : null, media_kind: i < 12 ? "video" : null,
    clip_duration_us: i < 12 ? 8_000_000 : null, source_in_us: 0, source_out_us: i < 12 ? 8_000_000 : 0, fill_us: i < 12 ? 0 : 8_000_000, trimmed_us: 0,
    has_generated_audio: i < 12, audio_policy: "preserve", audio_policy_label: "áudio preservado", audio_policy_is_default: true, speech_segment_ids: [],
  }));
  const timeline: TimelineView = {
    project_id: projectId, duration_us: 120_000_000, origin_kind: "autoral", audio_source: { kind: "generated", label: "Áudio dos próprios clipes", duration_us: 120_000_000, has_audio: true, policy: "preserve" },
    clips, issues: clips.filter(c => c.status === "missing").map(c => ({ kind: "missing", severity: "conflict", block_id: c.block_id, block_position: c.block_position, message: `Cena ${c.block_position} sem resultado aprovado`, options: [] })),
    complete: false, label: "prévia incompleta", speech: { total: 0, approved: 0 }, final_blockers: ["Três cenas ainda a revisar"], timeline_sha256: "a".repeat(64),
    speech_items: [], speech_sha256: "b".repeat(64), outputs: [], final: null, new_junctions: [], default_audio_mode: "adaptation",
  };
  const episode: EpisodeView = { revision: 1, stage: "videos", completed: ["roteiro", "quadros"], status: "espera", waiting: { code: "aprovacao_pendente", message: "Confira os vídeos pendentes", gate: "videos" }, config: { ceiling: 200, flow_project: "sintetico", model: "video", allow_copy: false, required_lines: [] }, credits: { spent: 0, read: null }, steps: [{ key: "roteiro", status: "feito" }, { key: "videos", status: "agora" }, { key: "edicao", status: "espera" }], scenes: {}, redos: [] };
  const editing: EditingView = { project_id: projectId, plan: null, revisions: [], sources: [], tracks: [], renders: [], problems: [], review_items: [], sfx: [], limits: { zoom_max: 1.2, tremor_max: 10, tremor_max_s: 1 } };
  return { workspace: ws, pipeline, exports, results, timeline, episode, editing };
}
