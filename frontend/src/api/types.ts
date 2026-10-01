// Tipos espelhando os modelos do backend (backend/src/alterlife/domain/models.py e api/schemas.py).
// Tempos são inteiros em microssegundos.

export type ReviewState = "draft" | "needs_review" | "approved" | "rejected" | "stale";
export type Decision = "approved" | "rejected" | "revoked";
export type SubjectType =
  | "storyboard_block"
  | "transcript_segment"
  | "storyboard"
  | "transcript"
  | "library_entity"
  | "library_variant"
  | "library_reference"
  | "prompt";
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

// ------------------------------------------------------------------ etapa 2: biblioteca
// Espelha backend/src/alterlife/domain/library.py.

export type EntityKind = "character" | "setting" | "prop";
export type LibraryOrigin = "user" | "pilot_suggestion";

export interface ImageAsset {
  id: string;
  kind: "reference_image";
  file_name: string;
  original_name?: string | null;
  mime_type: string;
  sha256: string;
  size_bytes: number;
  width?: number | null;
  height?: number | null;
  availability: Availability;
  created_at: string;
}

export interface UploadResult {
  asset: ImageAsset;
  created: boolean;
}

export interface ReferenceView {
  id: string;
  entity_id: string;
  variant_id?: string | null;
  caption: string;
  asset: ImageAsset;
  revision: number;
  review: ReviewInfo;
  created_at: string;
  updated_at: string;
}

export interface VariantView {
  id: string;
  entity_id: string;
  name: string;
  variant_spec: string;
  notes: string;
  origin: LibraryOrigin;
  revision: number;
  review: ReviewInfo;
  created_at: string;
  updated_at: string;
}

export interface EntityBlock {
  block_id: string;
  position: number;
  title: string;
  variant_id?: string | null;
}

export interface EntityView {
  id: string;
  project_id: string;
  kind: EntityKind;
  name: string;
  identity_spec: string;
  style_spec: string;
  notes: string;
  origin: LibraryOrigin;
  suggestion_key?: string | null;
  revision: number;
  review: ReviewInfo;
  variants: VariantView[];
  references: ReferenceView[];
  blocks: EntityBlock[];
  created_at: string;
  updated_at: string;
}

export interface LibraryView {
  project_id: string;
  entities: EntityView[];
  counts: Record<ReviewState, number>;
  suggestions_available: boolean;
}

export interface EntityPatch {
  kind?: EntityKind;
  name?: string;
  identity_spec?: string;
  style_spec?: string;
  notes?: string;
}

export interface VariantPatch {
  name?: string;
  variant_spec?: string;
  notes?: string;
}

export interface ReferencePatch {
  asset_id?: string;
  caption?: string;
  /** null: a imagem vale para o item todo. */
  variant_id?: string | null;
}

export interface ReferenceBrief {
  id: string;
  asset_id: string;
  revision: number;
  state: ReviewState;
  caption: string;
  variant_id?: string | null;
}

export interface CastMember {
  entity_id: string;
  kind: EntityKind;
  name: string;
  entity_revision: number;
  entity_state: ReviewState;
  variant_id?: string | null;
  variant_name?: string | null;
  variant_revision?: number | null;
  variant_state?: ReviewState | null;
  references: ReferenceBrief[];
}

export interface BlockCast {
  block_id: string;
  members: CastMember[];
}

export interface CastLink {
  entity_id: string;
  variant_id?: string | null;
}

export interface SuggestionView {
  key: string;
  kind: EntityKind;
  name: string;
  identity_spec: string;
  style_spec: string;
  notes: string;
  variants: { key: string; name: string; variant_spec: string }[];
  block_labels: string[];
  already_added: boolean;
}

/** Frame observado do vídeo de referência usado para explicar um conceito (não é imagem da adaptação). */
export interface PilotExampleFrame {
  label: string;
  time_us: number;
  file_name: string;
  asset_id?: string | null;
  availability: Availability;
}

export interface PilotExampleView {
  entity_key: string;
  frames: PilotExampleFrame[];
}

export interface PilotSuggestionsView {
  available: boolean;
  reason?: string | null;
  items: SuggestionView[];
  /** Só no projeto do piloto: frames da referência que mostram duas aparências do mesmo personagem. */
  example?: PilotExampleView | null;
}

export interface SuggestionsApplied {
  created: EntityView[];
  skipped: string[];
  links_created: number;
  missing_block_labels: string[];
}

// ------------------------------------------------------------------ etapa 2: prompts
// Espelha backend/src/alterlife/domain/prompts.py.

export type PromptTextField = "identity" | "style" | "composition" | "action" | "camera" | "continuity" | "negatives";
export type PromptField = PromptTextField | "planned_duration_us";

export interface PromptFields {
  identity: string;
  style: string;
  composition: string;
  action: string;
  camera: string;
  continuity: string;
  negatives: string;
  planned_duration_us: number;
}

export type PromptFieldsPatch = Partial<PromptFields>;

export interface ReferenceVersion {
  reference_id: string;
  reference_revision: number;
  asset_id: string;
  sha256: string;
  caption: string;
}

export interface CastVersion {
  entity_id: string;
  entity_revision: number;
  entity_kind: EntityKind;
  entity_name: string;
  variant_id?: string | null;
  variant_revision?: number | null;
  variant_name?: string | null;
  references: ReferenceVersion[];
}

export interface PromptDependencies {
  block_id: string;
  block_revision: number;
  block_position: number;
  block_title: string;
  block_start_us: number;
  block_end_us: number;
  cast: CastVersion[];
  composition_frame_id?: string | null;
}

export interface DependencyChange {
  kind: "block" | "entity" | "variant" | "reference" | "cast";
  subject_id?: string | null;
  label: string;
  recorded_revision?: number | null;
  current_revision?: number | null;
  message: string;
}

export interface ApprovalBlocker {
  kind: "block" | "entity" | "variant" | "reference" | "field" | "dependencies";
  subject_id?: string | null;
  label: string;
  message: string;
}

export interface PromptView {
  id: string;
  project_id: string;
  block_id: string;
  revision: number;
  fields: PromptFields;
  text: string;
  dependencies: PromptDependencies;
  changes: DependencyChange[];
  blockers: ApprovalBlocker[];
  can_approve: boolean;
  review: ReviewInfo;
  provenance: Record<string, unknown>;
  pending_proposals: number;
  created_at: string;
  updated_at: string;
}

export interface PromptRevisionEntry {
  revision: number;
  change_kind: string;
  changed_fields: string[];
  fields: PromptFields;
  text: string;
  dependencies: PromptDependencies;
  provenance: Record<string, unknown>;
  actor: string;
  note?: string | null;
  created_at: string;
}

export interface CastVersionRef {
  entity_id: string;
  entity_revision: number;
  variant_id?: string | null;
  variant_revision?: number | null;
}

export interface BlockPromptEntry {
  block_id: string;
  position: number;
  revision: number;
  cast: CastMember[];
  prompt?: PromptView | null;
}

export interface PromptsBoard {
  project_id: string;
  entries: BlockPromptEntry[];
  counts: Record<ReviewState, number>;
  without_prompt: number;
  pending_proposals: number;
  orphans: PromptView[];
}

export type ProposalStatus = "pending" | "accepted" | "discarded";

export interface ProposalView {
  id: string;
  import_id: string;
  prompt_id: string;
  block_id: string;
  base_revision: number;
  current_revision: number;
  based_on_old_revision: boolean;
  fields: Partial<PromptFields>;
  differences: string[];
  rationale?: string | null;
  status: ProposalStatus;
  resolved_revision?: number | null;
  resolved_fields?: string[] | null;
  resolved_by?: string | null;
  resolved_at?: string | null;
  agent?: string | null;
  file_name?: string | null;
  imported_at: string;
}

export interface ProposalImportResult {
  import_id: string;
  created: boolean;
  agent?: string | null;
  proposals: ProposalView[];
}

export interface BlockAdaptation {
  block_id: string;
  cast: { entity_id: string; kind: EntityKind; name: string; variant_name?: string | null }[];
  prompt_id?: string | null;
  prompt_revision?: number | null;
  prompt_state?: ReviewState | null;
}

export interface AdaptationOverview {
  project_id: string;
  library: {
    items: number;
    counts: Record<ReviewState, number>;
    pending: number;
    stale: number;
    suggestions_available: boolean;
  };
  prompts: {
    blocks: number;
    counts: Record<ReviewState, number>;
    without_prompt: number;
    pending_proposals: number;
  };
}
