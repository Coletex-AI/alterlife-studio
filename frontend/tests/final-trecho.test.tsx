// F2-20: final de um trecho (projeto com vídeo), ao lado da prévia do trecho: conferência só do trecho, silêncio do
// original no fim com as falas que ficam fora e o motivo, marcação e MP4 do trecho.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent, { type UserEvent } from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api } from "../src/api/client";
import type { AssemblyOutput, SegmentFinalCheck, SpeechItem, TimelineClip, TimelineView } from "../src/api/types";
import { useResource } from "../src/lib/useResource";
import { AssemblySection } from "../src/pages/production/AssemblySection";
import { PROJECT } from "./fixtures3";
import { answerDialog, renderStudio } from "./render";

const SHA = "a".repeat(64);
const SNAP = "c".repeat(64);
const SNAP_SILENCE = "9".repeat(64);
const CRUZA: SpeechItem = { id: "s34", number: 34, revision: 1, start_us: 5_000_000, end_us: 7_500_000, text: "Então era verdade.", text_sha256: "f".repeat(64) };

function Harness() {
  const timeline = useResource(() => api.getTimeline(PROJECT), `${PROJECT}:timeline`);
  return <AssemblySection projectId={PROJECT} timeline={timeline} />;
}

function clip(position: number): TimelineClip {
  return {
    block_id: `b${position}`,
    block_position: position,
    block_revision: 1,
    block_title: `Cena ${position}`,
    timeline_start_us: (position - 1) * 3_000_000,
    timeline_end_us: position * 3_000_000,
    status: "ready",
    status_label: "pronto",
    result_id: `r${position}`,
    result_name: `cena-${position}.mp4`,
    result_sha256: "d".repeat(64),
    media_kind: "video",
    clip_duration_us: 3_000_000,
    source_in_us: 0,
    source_out_us: 3_000_000,
    fill_us: 0,
    trimmed_us: 0,
    has_generated_audio: true,
    audio_policy: "mute",
    audio_policy_label: "mudo",
    audio_policy_is_default: true,
    speech_segment_ids: [],
    decisions: [],
  };
}

function video(extra: Partial<TimelineView> = {}): TimelineView {
  return {
    project_id: PROJECT,
    duration_us: 9_000_000,
    audio_source: { media_id: "m1", file_name: "original.mp4", duration_us: 9_000_000, has_audio: true, policy: "áudio original inteiro" },
    clips: [clip(1), clip(2), clip(3)],
    issues: [],
    complete: false,
    label: "prévia incompleta",
    speech: { total: 3, approved: 2 },
    final_blockers: ["Falas: 2 de 3 aprovadas."],
    timeline_sha256: SHA,
    speech_items: [CRUZA],
    speech_sha256: "b".repeat(64),
    outputs: [],
    final: null,
    origin_kind: "video",
    snapshots: { original: "e".repeat(64) },
    default_audio_mode: "original",
    ...extra,
  };
}

function mark(extra: Partial<AssemblyOutput> = {}): AssemblyOutput {
  return {
    id: "sf1",
    project_id: PROJECT,
    kind: "segment_final",
    complete: true,
    label: "final do trecho · blocos 01–02 · original em silêncio a partir de 5 s",
    timeline_sha256: SHA,
    speech_sha256: null,
    current: true,
    file_name: null,
    sha256: null,
    size_bytes: null,
    job_id: null,
    measured: {},
    actor: "Coletex",
    created_at: "2026-10-07T12:00:00Z",
    snapshot_sha256: SNAP_SILENCE,
    segment: { start_us: 0, end_us: 6_000_000, block_ids: ["b1", "b2"], block_positions: [1, 2], tail_silence_from_us: 5_000_000, silenced_speech: [CRUZA], note: "fica na parte 2" },
    ...extra,
  };
}

function checked(extra: Partial<SegmentFinalCheck> = {}): SegmentFinalCheck {
  return {
    ok: false,
    block_ids: ["b1", "b2"],
    block_positions: [1, 2],
    start_us: 0,
    end_us: 6_000_000,
    duration_us: 6_000_000,
    audio_start_us: 0,
    pre_roll_us: 0,
    recovery: null,
    recovered_speech: [],
    audio_mode: "original",
    tail_silence_from_us: null,
    suggested_tail_silence_from_us: 5_000_000,
    speech: { total: 2, approved: 2 },
    silenced_speech: [],
    crossing_start: [],
    crossing_end: [CRUZA],
    blockers: ["A fala “Então era verdade.” (5–7,5 s) continua 1,5 s depois do fim do trecho: com o áudio original, sairia cortada no fim."],
    codes: ["speech_cut_end"],
    snapshot_sha256: SNAP,
    timeline_sha256: SHA,
    final: null,
    mp4: null,
    ...extra,
  };
}

const COM_SILENCIO = { ok: true, tail_silence_from_us: 5_000_000, silenced_speech: [CRUZA], crossing_end: [], blockers: [], codes: [], snapshot_sha256: SNAP_SILENCE };

async function escolherTrecho(user: UserEvent) {
  await user.selectOptions(await screen.findByRole("combobox", { name: "Trecho: do bloco" }), "b1");
  await user.selectOptions(screen.getByRole("combobox", { name: "até o bloco" }), "b2");
}

describe("Final de um trecho (projeto com vídeo)", () => {
  it("só aparece com um trecho escolhido; silêncio no fim exige ver as falas que ficam fora e o motivo", async () => {
    vi.spyOn(api, "getTimeline").mockResolvedValue(video());
    const check = vi.spyOn(api, "checkSegmentFinal").mockImplementation(async (_p, body) => (body.tail_silence_from_us != null ? checked(COM_SILENCIO) : checked()));
    const finalize = vi.spyOn(api, "finalizeSegment").mockResolvedValue(mark());
    const user = userEvent.setup();
    renderStudio(<Harness />);
    await screen.findByTestId("assembly-summary");
    expect(screen.queryByTestId("segment-final")).toBeNull(); // vídeo inteiro: só o final do projeto
    await escolherTrecho(user);
    const panel = await screen.findByTestId("segment-final");
    expect(check).toHaveBeenLastCalledWith(PROJECT, { block_ids: ["b1", "b2"], audio_mode: "original" });
    expect(within(panel).getByTestId("segment-final-blockers")).toHaveTextContent("sairia cortada no fim");
    const markButton = within(panel).getByRole("button", { name: "Marcar trecho como final" });
    expect(markButton).toBeDisabled();

    await user.click(within(panel).getByRole("checkbox", { name: /Silenciar o áudio original a partir de 5,00 s/ }));
    await waitFor(() => expect(check).toHaveBeenLastCalledWith(PROJECT, { block_ids: ["b1", "b2"], audio_mode: "original", tail_silence_from_us: 5_000_000 }));
    expect(await within(panel).findByTestId("segment-final-silenced")).toHaveTextContent("Fica fora deste trecho: “Então era verdade.”");
    expect(within(panel).queryByTestId("segment-final-blockers")).toBeNull();
    expect(markButton).toBeDisabled(); // falta o motivo
    await user.type(within(panel).getByRole("textbox", { name: /Motivo/ }), "fica na parte 2");
    expect(markButton).toBeEnabled();
    await user.click(markButton);
    await answerDialog(user, "Marcar trecho como final");
    await waitFor(() =>
      expect(finalize).toHaveBeenCalledWith(PROJECT, {
        block_ids: ["b1", "b2"],
        audio_mode: "original",
        tail_silence_from_us: 5_000_000,
        note: "fica na parte 2",
        expected_timeline_sha256: SHA,
        acknowledged_silenced_speech: ["s34"],
      }),
    );
  });

  it("marcação atual com o silêncio gravado reabre a mesma escolha e libera o MP4 do trecho", async () => {
    const atual = mark();
    vi.spyOn(api, "getTimeline").mockResolvedValue(video({ outputs: [atual] }));
    vi.spyOn(api, "checkSegmentFinal").mockImplementation(async (_p, body) =>
      body.tail_silence_from_us != null ? checked({ ...COM_SILENCIO, final: atual }) : checked({ final: atual }),
    );
    const start = vi.spyOn(api, "startSegmentFinalExport").mockResolvedValue({ job_id: "jt", reused: false });
    vi.spyOn(api, "getJob").mockResolvedValue({ id: "jt", kind: "render_final", project_id: PROJECT, status: "running", progress: 0.1, steps: [], outputs: {} } as never);
    const user = userEvent.setup();
    renderStudio(<Harness />);
    await screen.findByTestId("assembly-summary");
    await escolherTrecho(user);
    const panel = await screen.findByTestId("segment-final");
    expect(await within(panel).findByRole("checkbox", { name: /Silenciar/ })).toBeChecked();
    expect(within(panel).getByTestId("segment-final-mark")).toHaveTextContent("motivo: fica na parte 2");
    const exportButton = await within(panel).findByRole("button", { name: "Exportar MP4 final do trecho (720p)" });
    expect(within(panel).getByRole("button", { name: "Marcar trecho como final" })).toBeDisabled();
    await user.click(exportButton);
    await waitFor(() => expect(start).toHaveBeenCalledWith(PROJECT, "sf1", SNAP_SILENCE));
  });
});
