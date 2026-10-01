// Tipos espelhando os modelos do backend (backend/src/alterlife/domain/models.py e api/schemas.py).
// Tempos são inteiros em microssegundos.

export type ReviewState = "draft" | "needs_review" | "approved" | "rejected" | "stale";
export type Decision = "approved" | "rejected" | "revoked";
export type SubjectType = "storyboard_block" | "transcript_segment" | "storyboard" | "transcript";
export type BoundaryKind = "approximate_editorial_group" | "human_adjusted";
export type Availability = "available" | "missing";

export interface Diagnostic {
  level: "info" | "warning" | "error";
  code: string;
  message: string;
  path?: string | null;
}

export interface DecisionInfo {
  id: string;
  decision: Decision;
  subject_revision: number;
  actor_kind: "human";
  actor_name: string;
  note?: string | null;
  created_at: string;
}

export interface ReviewInfo {
  state: ReviewState;
  last_decision?: DecisionInfo | null;
  approved_revision?: number | null;
}

export interface AggregateReview {
  subject_type: SubjectType;
  subject_id: string;
  revision: number;
  state: ReviewState;
  total: number;
  counts: Record<ReviewState, number>;
  can_approve: boolean;
  /** Por que o conjunto em si não pode ser aprovado (ex.: trecho do vídeo fora dos blocos). */
  problems?: string[];
  last_decision?: DecisionInfo | null;
}

export interface ProjectSummary {
  id: string;
  name: string;
  language: string;
  aspect_ratio: string;
  revision: number;
  storyboard_revision: number;
  transcript_revision: number;
  created_at: string;
  updated_at: string;
  block_count: number;
  segment_count: number;
  frame_count: number;
  blocks_approved: number;
  segments_approved: number;
  duration_us?: number | null;
  has_media: boolean;
  storyboard_counts: Record<ReviewState, number>;
  transcript_counts: Record<ReviewState, number>;
  storyboard_state?: ReviewState | null;
  transcript_state?: ReviewState | null;
  cover_frame_id?: string | null;
}

export interface MediaInfo {
  id: string;
  role: "original" | "compat_copy";
  derived_from_id?: string | null;
  source_url?: string | null;
  storage: "project" | "linked";
  file_name: string;
  sha256?: string | null;
  declared_sha256?: string | null;
  size_bytes?: number | null;
  duration_us: number;
  measured_duration_us?: number | null;
  width?: number | null;
  height?: number | null;
  fps?: string | null;
  container?: string | null;
  mime_type: string;
  video_codec?: string | null;
  audio_codec?: string | null;
  codecs?: string | null;
  availability: Availability;
  provenance: Record<string, unknown>;
  created_at: string;
}

export interface FrameInfo {
  id: string;
  time_us: number;
  file_name: string;
  sha256?: string | null;
  size_bytes?: number | null;
  width?: number | null;
  height?: number | null;
  availability: Availability;
  provenance: Record<string, unknown>;
}

export interface BlockView {
  id: string;
  position: number;
  original_label?: string | null;
  revision: number;
  title: string;
  source_start_us: number;
  source_end_us: number;
  observed_visual: string;
  narrative_inference: string;
  uncertainty_notes: string;
  boundary_kind: BoundaryKind;
  frame_asset_ids: string[];
  transcript_segment_ids: string[];
  review: ReviewInfo;
  updated_at: string;
}

export interface SegmentView {
  id: string;
  position: number;
  source_index?: number | null;
  revision: number;
  start_us: number;
  end_us: number;
  text: string;
  speaker_label?: string | null;
  source_method: string;
  review: ReviewInfo;
  block_ids: string[];
  crosses_boundary: boolean;
  updated_at: string;
}

export interface ImportInfo {
  id: string;
  package_kind: string;
  package_root: string;
  mode: "copy" | "link";
  source_url?: string | null;
  method?: string | null;
  flags: Record<string, unknown>;
  notes: string[];
  diagnostics: Diagnostic[];
  created_at: string;
}

export interface Workspace {
  project: ProjectSummary;
  media: MediaInfo[];
  frames: FrameInfo[];
  blocks: BlockView[];
  segments: SegmentView[];
  storyboard_review: AggregateReview;
  transcript_review: AggregateReview;
  imports: ImportInfo[];
}

export interface RevisionEntry {
  revision: number;
  change_kind: string;
  changed_fields: string[];
  snapshot: Record<string, unknown>;
  actor: string;
  note?: string | null;
  created_at: string;
}

export interface HistoryEntry {
  id: number;
  event_kind: string;
  subject_type?: string | null;
  subject_id?: string | null;
  subject_revision?: number | null;
  summary: string;
  details: Record<string, unknown>;
  actor: string;
  created_at: string;
}

export interface ToolInfo {
  name: string;
  available: boolean;
  path?: string | null;
  version?: string | null;
  origin: string;
  problem?: string | null;
  encoders: Record<string, boolean>;
}

export interface Diagnostics {
  version: string;
  python: string;
  platform: string;
  sqlite: string;
  schema_version: number;
  data_dir: string;
  db_path: string;
  config_file?: string | null;
  host: string;
  port: number;
  loopback: boolean;
  reviewer_name: string;
  import_roots: { path: string; exists: boolean }[];
  max_import_file_mb: number;
  frontend_built: boolean;
  ffmpeg: ToolInfo;
}

export interface PackageView {
  package_id: string;
  name: string;
  suggested_name: string;
  display_path: string;
  readable: boolean;
  problem?: string | null;
  source_url?: string | null;
  duration_us?: number | null;
  scene_count?: number | null;
  segment_count?: number | null;
  frame_count?: number | null;
  imported_projects: { id: string; name: string }[];
}

export interface ImportResult {
  project_id: string;
  created: boolean;
  import_id?: string | null;
  diagnostics: Diagnostic[];
}

export interface BlockPatch {
  title?: string;
  source_start_us?: number;
  source_end_us?: number;
  observed_visual?: string;
  narrative_inference?: string;
  uncertainty_notes?: string;
  frame_asset_ids?: string[];
}

export interface SegmentPatch {
  start_us?: number;
  end_us?: number;
  text?: string;
  speaker_label?: string | null;
}

export interface DecisionResult {
  recorded: boolean;
  decision: DecisionInfo;
  review?: ReviewInfo | null;
  aggregate?: AggregateReview | null;
}

export type CompatFormat = "h264_aac_mp4" | "vp9_opus_webm";

export interface CompatCopyResult {
  media: MediaInfo;
  created: boolean;
}
