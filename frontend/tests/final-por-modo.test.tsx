// C12 (Parte 1 da novela): "Marcar como final" e o MP4 seguem os bloqueios do modo de áudio da entrega
// (`final_blockers_by_mode`); a ocorrência bruta continua em `issues`/`final_blockers`. Sem o campo novo, vale o
// comportamento de antes (`final_blockers`).
import { screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { TimelineClip, TimelineView } from "../src/api/types";
import { useResource } from "../src/lib/useResource";
import { AssemblySection } from "../src/pages/production/AssemblySection";
import { PROJECT } from "./fixtures3";
import { renderStudio } from "./render";

const SHA = "a".repeat(64);
const CORTE = "Bloco 01: a fala do vídeo gerado vai até 8,35 s, mas o bloco usa só 6,00 s: a última fala seria cortada na montagem.";

function clip(extra: Partial<TimelineClip> = {}): TimelineClip {
  return {
    block_id: "b1",
    block_position: 1,
    block_revision: 1,
    block_title: "Cena 1",
    timeline_start_us: 0,
    timeline_end_us: 6_000_000,
    status: "ready",
    status_label: "pronto",
    result_id: "r1",
    result_name: "cena-1.mp4",
    result_sha256: "d".repeat(64),
    media_kind: "video",
    clip_duration_us: 6_016_000,
    source_in_us: 0,
    source_out_us: 6_000_000,
    fill_us: 0,
    trimmed_us: 0,
    has_generated_audio: true,
    audio_policy: "preserve",
    audio_policy_label: "áudio aprovado do próprio clipe",
    audio_policy_is_default: true,
    speech_segment_ids: [],
    sound_status: "som_ate",
    sound_label: "som detectado até 4,8 s (energia; não reconhece fala)",
    sound_end_us: 4_800_000,
    fill_mode: null,
    review_mode: "concluido",
    decisions: [],
    planned_start_us: 0,
    planned_duration_us: 6_000_000,
    montage_duration_us: 6_000_000,
    gain_db: 0,
    gain_applied: false,
    edit: null,
    edits: [],
    edit_limits: { frame_rate: 30, max_out_us: 6_000_000, default_out_us: 6_000_000, min_frames: 15, gain_min_db: -24, gain_max_db: 12 },
    ...extra,
  };
}

function timeline(extra: Partial<TimelineView> = {}): TimelineView {
  return {
    project_id: PROJECT, duration_us: 6_000_000, planned_duration_us: 6_000_000,
    audio_source: { kind: "generated", label: "Áudio dos vídeos gerados (obra autoral, sem vídeo original)", duration_us: 6_000_000, has_audio: null, policy: "x" },
    clips: [clip()], issues: [], complete: true, label: "completa", speech: { total: 0, approved: 0 }, final_blockers: [],
    timeline_sha256: SHA, speech_items: [], speech_sha256: "b".repeat(64), outputs: [], final: null, origin_kind: "autoral",
    script_revision: 1, new_junctions: [], snapshots: { adaptation: "c".repeat(64) }, default_audio_mode: "adaptation",
    ...extra,
  };
}


function Harness() {
  const t = useResource(() => api.getTimeline(PROJECT), `${PROJECT}:timeline`);
  return <AssemblySection projectId={PROJECT} timeline={t} />;
}

function video(extra: Partial<TimelineView>): TimelineView {
  return timeline({
    origin_kind: "video",
    default_audio_mode: "original",
    audio_source: { media_id: "m1", file_name: "original.mp4", duration_us: 6_000_000, has_audio: true, policy: "x" },
    snapshots: { original: "c".repeat(64), adaptation: "d".repeat(64) },
    clips: [clip({ audio_policy: "mute", audio_policy_label: "mudo", speech_end_us: 8_350_000 } as Partial<TimelineClip>)],
    issues: [{ kind: "speech_cut", severity: "conflict", block_id: "b1", block_position: 1, message: CORTE, options: [] }],
    complete: false,
    label: "prévia incompleta",
    final_blockers: [CORTE],
    ...extra,
  });
}

async function marcar() {
  return (await screen.findAllByRole("button", { name: /Marcar como final/ }))[0]!;
}

describe("final do projeto conforme o modo de áudio (C12)", () => {
  it("original com o clipe mudo: a fala gerada cortada não bloqueia marcar", async () => {
    vi.spyOn(api, "getTimeline").mockResolvedValue(video({ final_blockers_by_mode: { original: [], adaptation: [CORTE] } }));
    renderStudio(<Harness />);
    expect(await marcar()).toBeEnabled();
    // C12-R2: o aviso bruto continua visível, com título que não contradiz o final disponível neste modo
    const issues = screen.getByTestId("assembly-issues");
    expect(issues).toHaveTextContent(CORTE);
    expect(issues).toHaveTextContent("nenhuma impede o final no modo de áudio da entrega");
    expect(issues).not.toHaveTextContent("a saída será uma prévia incompleta");
    expect(screen.getByTestId("assembly-issues-mode")).toHaveTextContent("isso não aprova áudio nem sincronia");
  });

  it("o bloqueio do modo continua valendo", async () => {
    vi.spyOn(api, "getTimeline").mockResolvedValue(video({ final_blockers_by_mode: { original: [CORTE], adaptation: [CORTE] } }));
    renderStudio(<Harness />);
    expect(await marcar()).toBeDisabled();
    expect(screen.getByTestId("assembly-issues")).toHaveTextContent("a saída será uma prévia incompleta");
  });

  it("sem o campo novo, vale final_blockers (comportamento de antes)", async () => {
    vi.spyOn(api, "getTimeline").mockResolvedValue(video({}));
    renderStudio(<Harness />);
    expect(await marcar()).toBeDisabled();
  });
});
