import type { BlockView, Diagnostics, FrameInfo, MediaInfo, ReviewInfo, SegmentView, Workspace } from "../src/api/types";

const review = (state: ReviewInfo["state"] = "needs_review"): ReviewInfo => ({ state, last_decision: null, approved_revision: null });

export function block(position: number, start: number, end: number, extra: Partial<BlockView> = {}): BlockView {
  return {
    id: `b${position}`,
    position,
    original_label: String(position),
    revision: 1,
    title: `Bloco ${position}`,
    source_start_us: start,
    source_end_us: end,
    observed_visual: `Visual ${position}`,
    narrative_inference: `Leitura ${position}`,
    uncertainty_notes: `Incerteza ${position}`,
    boundary_kind: "approximate_editorial_group",
    frame_asset_ids: [],
    transcript_segment_ids: [],
    review: review(),
    updated_at: "2026-10-01T12:00:00.000Z",
    ...extra,
  };
}

export function segment(position: number, start: number, end: number, text: string, extra: Partial<SegmentView> = {}): SegmentView {
  return {
    id: `s${position}`,
    position,
    source_index: position,
    revision: 1,
    start_us: start,
    end_us: end,
    text,
    speaker_label: null,
    source_method: "whisper",
    review: review(),
    block_ids: [],
    crosses_boundary: false,
    updated_at: "2026-10-01T12:00:00.000Z",
    ...extra,
  };
}

export function media(extra: Partial<MediaInfo> = {}): MediaInfo {
  return {
    id: "m1",
    role: "original",
    storage: "project",
    file_name: "referencia.mp4",
    sha256: "bd04",
    size_bytes: 5_159_930,
    duration_us: 10_000_000,
    mime_type: "video/mp4",
    video_codec: "hevc",
    audio_codec: "aac",
    codecs: "hvc1.1.6.L186, mp4a.40.5",
    availability: "available",
    provenance: { kind: "reference_original" },
    created_at: "2026-10-01T12:00:00.000Z",
    ...extra,
  };
}

export function frame(index: number, time: number): FrameInfo {
  return {
    id: `f${index}`,
    time_us: time,
    file_name: `frame_${index}.jpg`,
    availability: "available",
    provenance: { observed_in_final_video: true },
  };
}

/** Workspace pequeno: 3 blocos contíguos (0–4–7–10 s), 4 falas, uma cruzando o limite 4 s. */
export function workspace(overrides: Partial<Workspace> = {}): Workspace {
  const blocks = [
    block(1, 0, 4_000_000, { frame_asset_ids: ["f1"], transcript_segment_ids: ["s1", "s2"] }),
    block(2, 4_000_000, 7_000_000, { frame_asset_ids: ["f3"], transcript_segment_ids: ["s2", "s3"] }),
    block(3, 7_000_000, 10_000_000, { transcript_segment_ids: ["s4"] }),
  ];
  const segments = [
    segment(1, 0, 2_000_000, "Primeira fala.", { block_ids: ["b1"] }),
    segment(2, 3_000_000, 5_000_000, "Fala que cruza.", { block_ids: ["b1", "b2"], crosses_boundary: true }),
    segment(3, 5_000_000, 6_500_000, "Terceira fala.", { block_ids: ["b2"] }),
    segment(4, 8_000_000, 9_000_000, "Quarta fala.", { block_ids: ["b3"] }),
  ];
  const counts = { draft: 0, needs_review: 3, approved: 0, rejected: 0, stale: 0 };
  return {
    project: {
      id: "11111111-1111-4111-8111-111111111111",
      name: "Projeto de teste",
      language: "en",
      aspect_ratio: "9:16",
      revision: 1,
      speech_rate: 2.5,
      storyboard_revision: 1,
      transcript_revision: 1,
      created_at: "2026-10-01T12:00:00.000Z",
      updated_at: "2026-10-01T12:00:00.000Z",
      block_count: 3,
      segment_count: 4,
      frame_count: 3,
      blocks_approved: 0,
      segments_approved: 0,
      duration_us: 10_000_000,
      has_media: true,
      storyboard_counts: counts,
      transcript_counts: { ...counts, needs_review: 4 },
      storyboard_state: "needs_review",
      transcript_state: "needs_review",
      cover_frame_id: "f1",
    },
    media: [media()],
    frames: [frame(1, 2_000_000), frame(2, 4_000_000), frame(3, 6_000_000)],
    blocks,
    segments,
    storyboard_review: {
      subject_type: "storyboard",
      subject_id: "p",
      revision: 1,
      state: "needs_review",
      total: 3,
      counts,
      can_approve: false,
    },
    transcript_review: {
      subject_type: "transcript",
      subject_id: "p",
      revision: 1,
      state: "needs_review",
      total: 4,
      counts: { ...counts, needs_review: 4 },
      can_approve: false,
    },
    imports: [
      {
        id: "i1",
        package_kind: "pilot_v1",
        package_root: "/pacote/piloto",
        mode: "copy",
        source_url: null,
        method: "teste",
        flags: { original_anchor_images_recovered: false },
        notes: ["3 blocos editoriais aproximados: não são contagem comprovada de planos."],
        diagnostics: [],
        created_at: "2026-10-01T12:00:00.000Z",
      },
    ],
    ...overrides,
  };
}

export function diagnostics(ffmpegAvailable = true): Diagnostics {
  return {
    version: "0.1.0",
    python: "3.11",
    platform: "teste",
    sqlite: "3.45",
    schema_version: 1,
    data_dir: "/dados",
    db_path: "/dados/studio.sqlite3",
    config_file: null,
    host: "127.0.0.1",
    port: 8742,
    loopback: true,
    reviewer_name: "Revisor",
    import_roots: [{ path: "/pacote/piloto", exists: true }],
    max_import_file_mb: 100,
    frontend_built: true,
    ffmpeg: ffmpegAvailable
      ? { name: "ffmpeg", available: true, path: "/usr/bin/ffmpeg", version: "6.1", origin: "PATH", encoders: { libx264: true } }
      : {
          name: "ffmpeg",
          available: false,
          origin: "não encontrado",
          problem: "FFmpeg não encontrado no PATH.",
          encoders: {},
        },
  };
}
