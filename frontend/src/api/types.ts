// Tipos espelhando os modelos do backend (backend/src/alterlife/domain/models.py e api/schemas.py).
// Tempos são inteiros em microssegundos.
import type { HubSwapRequest } from "./swaps";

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
  /** "agent" quando a decisão foi do agente (numa delegação); o resto é humano. */
  /** not_recorded = decisão antiga, sem registro de quem decidiu (pessoa ou agente). */
  actor_kind: "human" | "agent" | "not_recorded";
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
  /** Projeto de origem quando este é uma adaptação derivada. */
  derived_from_project_id?: string | null;
  derived_from_name?: string | null;
  language: string;
  aspect_ratio: string;
  revision: number;
  speech_rate: number;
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
  /** video: há mídia de origem; autoral: obra autoral com roteiro aprovado; vazio: nenhuma das duas. */
  origin_kind?: OriginKind;
}

export type OriginKind = "video" | "autoral" | "vazio";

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
  /** Chave estável da cena no roteiro autoral (obra autoral). */
  scene_key?: string | null;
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
  /** Chave estável da fala no roteiro autoral (obra autoral). */
  line_key?: string | null;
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

export type PromptTextField =
  | "identity"
  | "style"
  | "composition"
  | "action"
  | "still"
  | "camera"
  | "dialogue"
  | "continuity"
  | "negatives";
export type PromptField = PromptTextField | "planned_duration_us";

export interface PromptFields {
  identity: string;
  style: string;
  composition: string;
  action: string;
  /** Quadro inicial da cena (texto de imagem); opcional. */
  still?: string;
  camera: string;
  /** Falas da adaptação em pt-BR (opcional; prompts antigos podem não ter). */
  dialogue?: string;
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
  /** Vídeo em Elementos: imagens do elenco que vão JUNTO do quadro inicial aprovado (vazio = só o quadro). */
  video_reference_ids?: string[] | null;
}

export interface DependencyChange {
  kind: "block" | "entity" | "variant" | "reference" | "cast";
  subject_id?: string | null;
  label: string;
  recorded_revision?: number | null;
  current_revision?: number | null;
  message: string;
}

export interface FlowReference {
  reference_id: string;
  reference_revision: number;
  asset_id: string;
  sha256: string;
  caption: string;
  entity_id: string;
  entity_name: string;
  entity_kind: EntityKind;
  variant_name?: string | null;
  role_label: string;
  /** O item é essencial nesta cena (vai primeiro e entra no começo do texto). */
  essential?: boolean;
  /** Imagem da aparência da cena, ou imagem de outra aparência que vai só como apoio de identidade. */
  use?: "aparencia" | "apoio_identidade";
}

/** Quantas imagens uma operação/modelo do Flow aceita: limite conhecido e quantas já funcionaram num teste real. */
export interface FlowCapability {
  key: string;
  operation: MediaKind;
  label: string;
  /** null = máximo ainda não conhecido. */
  max_references: number | null;
  confirmed_references: number;
  note: string;
  /** Duração que já funcionou numa geração real (µs); não é o máximo do modelo. */
  confirmed_clip_us?: number | null;
  /** Máximo conhecido do modelo (µs); null = não conhecido. */
  max_clip_us?: number | null;
  clip_note?: string;
  /** Nome do modelo como o Flow mostra (vídeo: “Omni 1.1 Flash”, “Veo 3.1 Lite”…). */
  flow_label?: string | null;
  /** Vídeo: durações que o Flow oferece (s). */
  durations_s?: number[];
  /** Vídeo a 720p, x1: créditos por duração (s → créditos), informados pelo usuário. Imagem é grátis. */
  costs_720p?: Record<string, number>;
}

export interface DurationFit {
  model_label: string;
  confirmed_clip_us?: number | null;
  max_clip_us?: number | null;
  /** Pacotes antigos (antes de separar confirmada × máxima). */
  clip_us?: number | null;
  planned_us: number;
  /** cabe | acima_do_confirmado (máximo desconhecido) | nao_cabe (passa do máximo conhecido) | nao_confirmada */
  status?: "cabe" | "acima_do_confirmado" | "nao_cabe" | "nao_confirmada";
  /** true cabe; false passa do máximo conhecido; null não confirmado. */
  fits: boolean | null;
  message: string;
  options: string[];
}

export interface ApprovalBlocker {
  kind: "block" | "entity" | "variant" | "reference" | "field" | "dependencies" | "doubt" | "technical" | "appearance";
  subject_id?: string | null;
  label: string;
  message: string;
}

/** Origem da escolha das imagens do vídeo em vigor (F2-21). */
export interface VideoReferenceChoice {
  origin: "manual" | "regra_padrao";
  actor: string;
  revision: number | null;
  at: string | null;
  requested_by: string | null;
  requested_by_kind: string | null;
  reasons: string[];
}

/** Escolha padrão proposta (regra do agente): candidatos em ordem, sem corte; o limite do modelo vale ao aplicar. */
export interface VideoReferenceDefault {
  rule: string;
  rule_label: string;
  candidates: { reference_id: string; entity_id: string; entity_name: string; role_label: string; reason: string }[];
  pending: string[];
}

export interface PromptView {
  id: string;
  project_id: string;
  block_id: string;
  revision: number;
  fields: PromptFields;
  speech_budget: SpeechBudget | null;
  /** Texto para vídeo (com as falas pt-BR). */
  text: string;
  /** Texto para imagem: sem câmera nem falas. */
  image_text?: string;
  /** Imagens escolhidas para o Flow, na ordem, com a função de cada uma. O limite vale por operação/modelo na exportação. */
  flow_references?: FlowReference[];
  flow_references_auto?: boolean;
  /** Vídeo em Elementos: imagens do elenco que vão junto do quadro inicial. */
  video_references?: FlowReference[];
  /** Imagens escolhidas para o vídeo que deixaram de existir ou de ser utilizáveis (com o motivo). */
  video_reference_problems?: string[];
  /** De onde veio a escolha das imagens do vídeo (pessoa ou regra padrão do agente); null = sem escolha (só o Quadro A). */
  video_reference_choice?: VideoReferenceChoice | null;
  /** Cena sem escolha: a escolha padrão proposta (regra do agente), aplicada só por ação explícita. */
  video_reference_default?: VideoReferenceDefault | null;
  /** Itens marcados como essenciais nesta cena. */
  essential_entity_ids?: string[];
  /** Nomes dos essenciais sem imagem na escolha (vão só pelo texto). */
  missing_essentials?: string[];
  dependencies: PromptDependencies;
  changes: DependencyChange[];
  blockers: ApprovalBlocker[];
  can_approve: boolean;
  review: ReviewInfo;
  provenance: Record<string, unknown>;
  pending_proposals: number;
  /** O texto veio de uma leitura narrativa que já não é a atual da cena. */
  reading_notice?: string | null;
  /** Duração planejada (direção) diferente da cena, com a estratégia decidida (ou pendente). */
  duration_divergence?: DurationDivergence | null;
  /** Dúvidas essenciais da leitura: resolver ou assumir antes de aprovar. */
  reading_doubts?: ReadingDoubt[];
  /** Notas técnicas da leitura: só revisão, não vão ao texto de geração. */
  reading_notes?: string[];
  /** Notas da análise encontradas no texto de geração (bloqueiam a aprovação e a exportação). */
  technical_markers?: string[];
  /** A Composição cita o tempo e o bloco do frame do original: o texto sem essa nota, para a direção aplicar. */
  composition_without_origin?: string | null;
  /** A cena cabe no clipe de cada modelo de vídeo com duração confirmada? */
  duration_fits?: DurationFit[];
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

export type ProposalStatus = "pending" | "accepted" | "discarded" | "superseded";

export interface ReadingDoubt {
  key: string;
  kind: "locutor" | "identidade" | "acao" | "leitura" | string;
  label: string;
  text: string;
  decision?: { decision: "resolvida" | "assumida"; note?: string | null; actor: string; actor_kind: string; at: string } | null;
}

export interface DurationDivergence {
  planned_us: number;
  scene_us: number;
  decision?: { strategy: "adaptar" | "dividir"; label: string; note?: string | null; actor: string; actor_kind: string; at: string } | null;
  message: string;
}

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
  /** Proposta mais nova que propõe todos os campos desta: esta fica no histórico, superada. */
  superseded_by?: string | null;
  superseded_at?: string | null;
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

// ---------------------------------------------------------------- etapa 3: tarefas, ferramentas e análise

export type JobStatus = "queued" | "running" | "succeeded" | "failed" | "cancelled" | "interrupted";
export type StepStatus = "running" | "done" | "failed" | "unavailable" | "interrupted" | "cancelled";

export interface JobStepView {
  step: string;
  position: number;
  label: string;
  status: StepStatus;
  message: string | null;
  attempt: number;
  network: boolean;
  output: Record<string, unknown>;
  started_at: string;
  finished_at: string | null;
  duration_ms: number | null;
}

export interface JobView {
  id: string;
  kind: "import_url" | "analyze" | string;
  project_id: string | null;
  idempotency_key: string;
  input_revision: number | null;
  params: Record<string, unknown>;
  status: JobStatus;
  attempt: number;
  progress: number;
  step: string | null;
  step_label: string | null;
  message: string | null;
  lease_until: string | null;
  cancel_requested: boolean;
  needs_confirmation: boolean;
  outputs: { project_id?: string; analysis_id?: string } & Record<string, unknown>;
  error_code: string | null;
  error_detail: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  updated_at: string;
  steps: JobStepView[];
}

export interface ModelFile {
  name: string;
  file: string;
  folder: string;
  size_bytes: number;
  /** openai-whisper | whisper.cpp | Hugging Face | CTranslate2 (só modelos de transcrição Whisper). */
  kind?: string | null;
}

export interface ProfileModel {
  profile: "basic" | "precise";
  /** null = não configurado (estúdio) ou não informado (TVideo). */
  model: string | null;
  /** null = não dá para conferir. */
  present: boolean | null;
  usable?: boolean;
  reason?: string | null;
  /** "estúdio" (parâmetro da função) ou "TVideo" (configuração da própria ferramenta). */
  source?: string;
}

export interface ToolReport {
  name: "vtower" | "tvideo" | string;
  label: string;
  state: "available" | "unavailable" | "not_configured";
  origin: string | null;
  folder: string | null;
  python: string | null;
  python_version: string | null;
  module: string | null;
  function: string | null;
  signature: string | null;
  parameters: string[];
  versions: Record<string, string>;
  models: ModelFile[];
  /** Perfis de transcrição e se podem rodar com o TVideo instalado. */
  profiles?: ProfileModel[];
  /** vTower: destination, destination_type, cookies_controllable; TVideo: model, language, word_timestamps. */
  capabilities?: Record<string, unknown>;
  config_model?: string | null;
  config_model_source?: string | null;
  /** Detecção pelas bibliotecas instaladas; não é o dispositivo usado de fato. */
  gpu: string | null;
  problem: string | null;
  next_action: string | null;
  elapsed_ms: number | null;
}

export interface LocalToolsReport {
  tools: ToolReport[];
  checked_at: number;
}

export type TranscriptionProfile = "basic" | "precise" | "none" | "keep";

export interface AnalysisParams {
  transcription?: TranscriptionProfile;
  speech_language?: string | null;
  audio_track?: number;
  sample_interval_s?: number | null;
  min_block_s?: number;
  target_block_s?: number;
  max_block_s?: number;
  ocr?: boolean;
}

export interface VideoImportView {
  project_id: string;
  created: boolean;
  diagnostics: Diagnostic[];
  job: JobView | null;
}

export interface AnalysisSegmentView {
  position: number;
  start_us: number;
  end_us: number;
  text: string;
  words: { word: string; start_us: number; end_us: number; probability?: number }[] | null;
  quality: Record<string, number>;
  segment_id: string | null;
}

export interface FrameMeasures {
  exposure: number;
  contrast: number;
  sharpness: number;
  sharpness_relative: number | null;
  dark: boolean;
  blurry: boolean;
  in_transition: boolean;
  scan_time_us: number;
}

export interface AnalysisFrameView {
  id: string;
  time_us: number;
  reasons: string[];
  measures: FrameMeasures;
  group: number;
  block_position: number | null;
  width: number | null;
  height: number | null;
  asset_id: string | null;
}

export interface BoundaryEvidence {
  kind: "visual_change" | "moved_out_of_speech" | "crosses_speech" | "speech_gap" | "pause" | "regular_split" | string;
  [key: string]: unknown;
}

export interface AnalysisBoundaryView {
  position: number;
  time_us: number;
  method: "visual_change" | "speech_gap" | "pause" | "regular_split" | string;
  crosses_speech: boolean;
  evidence: BoundaryEvidence[];
}

export interface AnalysisPointView {
  position: number;
  kind: string;
  level: "attention" | "info";
  start_us: number;
  end_us: number;
  message: string;
  details: Record<string, unknown>;
}

export interface AnalysisRunSummary {
  id: string;
  project_id: string;
  job_id: string | null;
  source_media_id: string;
  mode: "initial" | "proposal";
  params: AnalysisParams & Record<string, unknown>;
  created_at: string;
  counts: { segments: number; frames: number; boundaries: number; points: number; blocks: number; attention: number };
  speech_available: boolean;
  speech_method: Record<string, unknown>;
  has_comparison: boolean;
}

export interface AudioTrackInfo {
  position: number;
  stream_index: number;
  codec: string | null;
  channels: number | null;
  sample_rate: number | null;
  language: string | null;
  title: string | null;
  default: boolean;
}

export interface ComparisonReport {
  reference: { kind: "human" | "partial" | "automatic"; label: string; blocks: number; approved_blocks: number; segments: number; approved_segments: number };
  boundaries: {
    reference: { time_us: number; nearest_us: number | null; delta_us: number | null; nearest_method: string | null }[];
    proposed_count: number;
    reference_count: number;
    within_500ms: number;
    within_1s: number;
    median_abs_delta_us: number | null;
    max_abs_delta_us: number | null;
    unmatched_proposed_us: number[];
    /** Só os limites dos blocos aprovados (ausente em análises antigas). */
    verified?: VerifiedBoundaries;
  };
  frames: {
    reference_blocks: number;
    blocks_with_good_frame: number;
    blocks_without_good_frame: number[];
    candidates: number;
    groups: number;
    similar_extra: number;
    dark: number;
    blurry: number;
    in_transition: number;
  };
  speech: {
    compared: boolean;
    reason?: string;
    reference_words?: number;
    analysis_words?: number;
    word_difference?: number;
    word_difference_rate?: number;
    matched_segments?: number;
    median_start_delta_us?: number | null;
    median_end_delta_us?: number | null;
    /** Falas da referência (para dizer "N de M pareadas"). */
    reference_segments?: number;
    reference_human?: boolean;
    /** O que a diferença mede, por extenso. */
    measure?: string;
    note?: string;
    method?: Record<string, unknown>;
    /** Só as falas aprovadas (ausente em análises antigas). */
    verified?: VerifiedSpeech;
  };
  inspection: { id: string; title: string; finding: string }[];
  proposed_blocks: number;
  notes: string[];
  timings_ms?: Record<string, number>;
}

export interface AnalysisRunView extends AnalysisRunSummary {
  media: {
    duration_us: number;
    container: string;
    width: number | null;
    height: number | null;
    fps: string | null;
    video_codec: string | null;
    audio_tracks: AudioTrackInfo[];
    audio_track: number | null;
  };
  speech: {
    available: boolean;
    reason?: string | null;
    code?: string | null;
    profile?: TranscriptionProfile;
    language?: string | null;
    language_source?: string;
    words_available?: boolean;
    words_requested?: boolean;
    words_unavailable_reason?: string | null;
    notes?: string[];
    method?: Record<string, unknown>;
    elapsed_s?: number;
    peak_memory_bytes?: number | null;
  };
  audio: {
    available: boolean;
    reason?: string | null;
    params: Record<string, unknown>;
    pauses: { start_us: number; end_us: number; mean_db: number }[];
    sounds_without_speech: { start_us: number; end_us: number; mean_db: number }[];
  };
  visual: {
    params: Record<string, unknown>;
    stats: Record<string, number>;
    changes: { time_us: number; kind: "cut" | "gradual"; window_start_us: number; window_end_us: number; strength: number }[];
    analysis_fps: number;
    selection: Record<string, unknown>;
    weak_blocks: number[];
  };
  blocks: [number, number][];
  limitations: string[];
  timings: Record<string, number>;
  comparison: ComparisonReport | null;
  segments: AnalysisSegmentView[];
  frames: AnalysisFrameView[];
  boundaries: AnalysisBoundaryView[];
  points: AnalysisPointView[];
}

// ------------------------------------------------------------------ precisão conferida (só o aprovado)

export type VerifiedSpeech =
  | { verified: false; reason: string }
  | {
      verified: true;
      approved_segments: number;
      reference_words: number;
      analysis_words: number;
      word_difference: number;
      word_difference_rate: number;
      segments_without_analysis: number;
      median_start_delta_us: number | null;
      median_end_delta_us: number | null;
      measure: string;
    };

export type VerifiedBoundaries =
  | { verified: false; reason: string }
  | {
      verified: true;
      approved_blocks: number;
      edges: number;
      within_500ms: number;
      within_1s: number;
      median_abs_delta_us: number | null;
      max_abs_delta_us: number | null;
      measure: string;
    };

// ------------------------------------------------------------------ relatório comparativo por vídeo

export interface ReportRun {
  id: string;
  created_at: string;
  mode: "initial" | "proposal";
  context: string;
  method: {
    profile: string | null;
    profile_label: string | null;
    tool: string | null;
    model: string | null;
    function: string | null;
    language: string | null;
    language_source: string | null;
    words_available: boolean;
    visual: string;
    params: Record<string, number | null>;
  };
  time: { steps_ms: Record<string, number>; total_ms: number; transcription_s: number | null; media_duration_us: number | null };
  resources: { peak_memory_bytes: number | null; device: string | null; device_note: string };
  coverage: {
    visual: {
      project_blocks: number;
      blocks_with_good_frame: number;
      blocks_without_good_frame: number[];
      frames: number;
      groups: number;
      similar_extra: number;
      dark: number;
      blurry: number;
      in_transition: number;
    };
    speech: { segments: number; covered_us: number; duration_us: number | null; ratio: number | null } | null;
    attention_points: Record<string, number>;
    suggested_blocks: number;
  };
  agreement: {
    label: string;
    boundaries: { reference_count: number; proposed_count: number; within_500ms: number; within_1s: number; median_abs_delta_us: number | null };
    speech:
      | { compared: false; reason: string }
      | { compared: true; reference_words: number; analysis_words: number; word_difference: number; word_difference_rate: number };
  };
  verified: { label: string; boundaries: VerifiedBoundaries; speech: VerifiedSpeech };
  inspection: { id: string; title: string; finding: string }[];
  failures: {
    limitations: string[];
    job: {
      attempts: number;
      status: string;
      steps_not_done: { step: string; label: string; status: string; message: string | null; attempt: number }[];
    } | null;
  };
  human_adjustments: {
    since: string;
    segments: {
      changes: Record<string, number>;
      analysis_words: number;
      words_changed: number;
      words_changed_rate: number;
      edited_text: number;
      deleted: number;
      measure: string;
    };
    blocks: { changes: Record<string, number>; suggested_boundaries: number; current_boundaries: number; kept_boundaries: number; measure: string };
    decisions: { blocks_approved: number; blocks_rejected: number; segments_approved: number; segments_rejected: number };
  } | null;
}

export interface AnalysisReport {
  schema: string;
  generated_at: string;
  project: { id: string; name: string; duration_us: number | null; source_url: string | null; media_sha256: string | null; blocks: number; segments: number };
  reference: ComparisonReport["reference"];
  runs: ReportRun[];
  jobs_with_problems: { id: string; kind: string; status: string; attempts: number; error_code: string | null; error_detail: string | null; step_label: string | null; created_at: string }[];
  sounds: {
    label: string;
    total: number;
    human: number;
    suggestions: number;
    suggestions_pending: number;
    suggestions_confirmed: number;
    suggestions_dismissed: number;
    by_kind: Record<string, number>;
    note: string;
  };
  integration_limitations: string[];
  deferred: string[];
  notes: string[];
}

// ------------------------------------------------------------------ anotações de sons (fora das falas)

export type SoundKind = "laugh" | "music" | "applause" | "noise" | "other" | "unknown";
export type SoundStatus = "suggested" | "confirmed" | "dismissed";

export interface SoundAnnotation {
  id: string;
  project_id: string;
  source_media_id: string;
  start_us: number;
  end_us: number;
  kind: SoundKind;
  kind_label: string;
  note: string;
  origin: "human" | "analysis";
  status: SoundStatus;
  status_label: string;
  analysis_run_id: string | null;
  method: string | null;
  uncertainty: string | null;
  revision: number;
  created_at: string;
  updated_at: string;
}

export interface SoundPatch {
  start_us?: number;
  end_us?: number;
  kind?: SoundKind;
  note?: string;
  status?: SoundStatus;
}

export interface SoundSuggestionsResult {
  run_id: string;
  created: number;
  already_present: number;
  annotations: SoundAnnotation[];
}

// ------------------------------------------------------------------ notas de direção (etapa 4, voz)

export type DirectionNoteStatus = "draft" | "confirmed" | "discarded";
export type TranscriptionState = "pending" | "done" | "unavailable" | "failed" | "cancelled" | "interrupted";

export interface DirectionNote {
  id: string;
  project_id: string;
  block_id: string | null;
  block_position: number | null;
  origin: "voice" | "typed";
  text: string;
  status: DirectionNoteStatus;
  status_label: string;
  has_audio: boolean;
  audio_bytes: number | null;
  job_id: string | null;
  machine_text: string | null;
  edited_from_machine: boolean;
  transcription: { state: TranscriptionState; message: string | null; method: Record<string, unknown> } | null;
  revision: number;
  confirmed_by: string | null;
  confirmed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface VoiceNoteCreated {
  note: DirectionNote;
  job_id: string;
}

// ------------------------------------------------------------------ produção: Flow assistido (etapa 5)

export type MediaKind = "image" | "video";
export type ResultStatus = "needs_review" | "approved" | "rejected" | "superseded";

export interface ExportedReference {
  reference_id: string;
  reference_revision: number;
  entity_id: string;
  entity_name: string;
  entity_revision: number;
  variant_name: string | null;
  asset_id: string;
  sha256: string;
  caption: string;
  file: string | null;
  role_label?: string;
  /** aparencia: imagem da aparência da cena | apoio_identidade: imagem de outra aparência, só apoio. */
  use?: string;
  /** De que aparência é a imagem (“principal” ou o nome da aparência). */
  appearance_of?: string | null;
}

/** Aparência sem imagem própria: a decisão sobre a imagem principal registrada no pacote. */
export interface AppearanceReferenceRecord {
  entity_id: string;
  entity_name: string;
  variant_id: string;
  variant_name: string;
  images: string[];
  decision: "apoio" | "remover" | "preparar" | null;
  decision_label: string | null;
  actor: string | null;
  actor_kind: string | null;
  at: string | null;
  note: string;
}

export interface FlowExportItem {
  /** completo | parcial | texto | sem_personagens — personagens com imagem de identidade no pacote. */
  reference_mode?: string;
  identity_gaps?: string[];
  appearance_references?: AppearanceReferenceRecord[];
  /** O estúdio não valida consistência visual: só o resultado gerado e revisado. */
  visual_consistency?: string;
  duration_fit?: DurationFit | null;
  /** O prompt mudou ou perdeu a aprovação depois desta exportação. */
  stale_reason?: string | null;
  code: string;
  file_prefix: string;
  block_id: string;
  block_position: number;
  block_revision: number;
  block_title: string;
  prompt_id: string;
  prompt_revision: number;
  planned_duration_us: number;
  text: string;
  reference_versions: ExportedReference[];
  /** Escolhidas no prompt, mas fora desta operação pelo limite do modelo. */
  excluded_references?: ExportedReference[];
  reference_warnings?: string[];
  composition_frame: string | null;
  /** Quadros fixados no pacote, na versão exata (vazio nos pacotes anteriores a 04/10/2026). */
  pinned_frames?: PinnedFrame[];
  /** Transformações registradas do texto aprovado (Elementos: abertura; declarações de apoio retiradas). */
  text_changes?: string[];
}

/** Quadro da cena fixado no pacote de vídeo (ou o inicial de partida no quadro final). */
export interface PinnedFrame {
  role: FrameSlot;
  result_id: string;
  sha256: string;
  export_code: string;
  item_code: string;
  attempt_id?: string | null;
  decided_at?: string | null;
  decided_by?: string | null;
  decision: string;
  review?: string | null;
  /** F2-34: o quadro é o último quadro nítido do vídeo de outra cena (o vídeo continua dele, sem corte). */
  continuation?: ContinuationProvenance | null;
}

/** F2-34: proveniência do quadro de continuação (gravada no pacote do quadro). */
export interface ContinuationProvenance {
  source_block_id: string;
  source_position: number;
  source_title: string;
  source_result_id: string;
  source_sha256: string;
  frame_time_us: number;
  frame_sha256: string;
  created_scene: boolean;
}

export type VideoMode = "Frames" | "Elementos";

export type FlowExportMode = "reconstruction" | "adaptation";

export interface FlowExport {
  id: string;
  project_id: string;
  code: string;
  media_kind: MediaKind;
  created_at: string;
  actor: string;
  items: FlowExportItem[];
  skipped: { block_id: string; block_position: number; block_title: string; reason: string }[];
  package_sha256: string;
  mode?: FlowExportMode;
  flow_model?: Omit<FlowCapability, "operation"> & { operation: MediaKind } | null;
  note: string;
  /** Pacote mais novo que cobre todos os itens atuais deste: não use este para gerar. */
  superseded_by?: string | null;
  superseded_by_code?: string | null;
  superseded_at?: string | null;
  /** Pacote de QUADRO da cena (imagem parada do início ou do fim): o aprovado vai ao vídeo em Frames. */
  frame?: FrameSlot | null;
  /** Vídeo: modo registrado no pacote (Elementos é o padrão desde 04/10/2026). */
  video_mode?: VideoMode | null;
  /** pacote: escolhido ao montar; fila: pacotes anteriores pelo modo das filas; os outros: sem modo, sinalizados. */
  video_mode_origin?: "pacote" | "fila" | "filas_divergentes" | "sem_registro" | null;
  /** F2-34: pacote do quadro registrado pelo “continuar deste vídeo”: não vai ao Flow, nada a gerar. */
  continuation?: ContinuationProvenance | null;
}

/** Sinopse da adaptação (04/10/2026): autoria, revisões, decisão e as versões exatas dos roteiros usados. */
export interface SynopsisExcerpt {
  excerpt: string;
  positions: number[];
}
export interface SynopsisSource {
  block_id: string;
  position: number;
  prompt_id: string;
  prompt_revision: number;
  review_state: string;
  text_sha256: string;
}
export interface SynopsisRevision {
  revision: number;
  logline: string;
  synopsis: string;
  source_map: SynopsisExcerpt[];
  sources: SynopsisSource[];
  author: string;
  author_kind: "human" | "agent";
  note: string | null;
  created_at: string;
  status: "proposed" | "approved" | "rejected";
  status_label: string;
  decided_by: string | null;
  decided_kind: "human" | "agent" | null;
  decided_at: string | null;
  decision_note: string | null;
}
export interface SynopsisSourceChange {
  kind: "revisao" | "retirado" | "novo";
  block_id: string;
  position: number | null;
  prompt_id: string | null;
  recorded_revision: number | null;
  current_revision: number | null;
  message: string;
}
export interface StorySynopsisView {
  project_id: string;
  current: SynopsisRevision | null;
  approved: SynopsisRevision | null;
  /** Roteiros que mudaram desde a revisão mais nova: a sinopse precisa de revisão. */
  changes: SynopsisSourceChange[];
  needs_review: boolean;
  /** O texto que a abertura mostra (a mais nova; se recusada, a aprovada anterior) e a validade DELE (revisão S1). */
  shown?: SynopsisRevision | null;
  shown_changes?: SynopsisSourceChange[];
  shown_needs_review?: boolean;
  revisions: SynopsisRevision[];
}

/** Ficha dramática do personagem (D2, 04/10/2026): registro próprio ao lado do item da Biblioteca, com revisões,
 * autoria, decisão e as versões exatas das fontes, conferidas ao propor e de novo ao aprovar. */
export type ProfileFieldKey = "role" | "wants" | "fear_secret" | "contradiction" | "voice" | "relationships" | "visual_note";
export type ProfileFields = Record<ProfileFieldKey, string>;
export type ProfileSourceKind = "identidade" | "aparencia" | "roteiro" | "papel" | "sinopse";
export interface ProfileFieldSource {
  field: ProfileFieldKey;
  positions: number[];
  note: string | null;
}
export interface ProfileSource {
  kind: ProfileSourceKind;
  ref_id: string;
  revision: number;
  label: string;
  position: number | null;
  /** Estado na leitura (aprovado, a revisar, desatualizado; na sinopse, se está em dia). null = não registrado. */
  state: string | null;
  state_label: string | null;
  /** A decisão que produziu o estado, se houver. */
  decision_id: string | null;
}
export interface ProfileSourceRef {
  kind: ProfileSourceKind;
  ref_id: string;
  revision: number;
  state: string | null;
  decision_id: string | null;
}
export interface ProfileChange {
  kind: "revisao" | "estado" | "retirado" | "novo";
  source_kind: ProfileSourceKind;
  ref_id: string;
  label: string;
  recorded_revision: number | null;
  current_revision: number | null;
  message: string;
}
export interface ProfileRevision {
  revision: number;
  fields: ProfileFields;
  field_sources: ProfileFieldSource[];
  sources: ProfileSource[];
  author: string;
  author_kind: "human" | "agent";
  note: string | null;
  created_at: string;
  status: "proposed" | "approved" | "rejected";
  status_label: string;
  decided_by: string | null;
  decided_kind: "human" | "agent" | null;
  decided_at: string | null;
  decision_note: string | null;
}
export interface DramaticProfileView {
  project_id: string;
  entity_id: string;
  entity_name: string;
  current: ProfileRevision | null;
  approved: ProfileRevision | null;
  /** A mostrada: a mais nova; se ela foi recusada, a aprovada mais nova. */
  shown: ProfileRevision | null;
  changes: ProfileChange[];
  needs_review: boolean;
  shown_changes: ProfileChange[];
  shown_needs_review: boolean;
  /** As fontes de agora: uma proposta nova as envia em `sources_read`. */
  current_sources: ProfileSource[];
  revisions: ProfileRevision[];
}
export interface ProfileProposeBody {
  expected_revision: number;
  fields: ProfileFields;
  sources_read: ProfileSourceRef[];
  field_sources?: ProfileFieldSource[];
  note?: string | null;
}

/** Ocorrências do Flow por cena (só leitura): a última tentativa de cada operação e o histórico (L4, 04/10/2026). */
export type FlowOperation = "quadro_a" | "quadro_b" | "video" | "imagem";
export interface FlowOccurrence {
  block_id: string;
  operation: FlowOperation;
  operation_label: string;
  run_id: string;
  run_source: "scene_image" | "scene_video";
  export_id: string;
  export_code: string;
  item_code: string;
  prompt_revision: number | null;
  attempt_id: string;
  attempt_number: number;
  /** Estado gravado da tentativa, como está (failed = “o Flow recusou ou falhou”, sem classificação inventada). */
  state: string;
  state_label: string;
  stage: string | null;
  may_have_spent: boolean;
  message: string | null;
  /** Vazio = não é ocorrência. enter_incerto: o envio pode ter acontecido (nunca “nada enviado”). */
  occurrence: "falhou" | "incerto" | "enter_incerto" | "erro" | "nao_aceito" | "nao_localizada" | null;
  occurrence_label: string | null;
  created_at: string;
  updated_at: string;
}
export interface FlowOccurrencesView {
  project_id: string;
  last: FlowOccurrence[];
  history: FlowOccurrence[];
}

/** Mídia já no projeto do Flow (gerada lá ou enviada pela fila), por versão da imagem. */
export interface FlowMedia {
  id: string;
  project_id: string;
  flow_project: string;
  file_id: string;
  sha256: string;
  origin: "gerada" | "enviada";
  copy_of?: string | null;
  edit_id?: string | null;
  flow_title?: string | null;
  attempt_id?: string | null;
  result_id?: string | null;
  preferred: boolean;
  preference_reason?: string | null;
  preference_actor?: string | null;
  last_found_at?: string | null;
  last_search?: Record<string, unknown> | null;
  source: "resultado" | "anexo" | "carga_inicial" | "copia_autorizada";
  created_at: string;
}

/** Recuperação de um item da fila (imagem não localizada nesta busca e as saídas escolhidas). */
export interface AssetItemRecovery {
  not_located?: {
    index: number;
    reason: string;
    terms: string[];
    candidates: { title?: string | null; file_id?: string | null }[];
    entity_name?: string;
    at?: string;
  } | null;
  terms?: Record<string, string[]>;
  copy_allowed?: Record<string, { by: string; at: string; sha256: string; consumed_at?: string; file_id?: string }>;
  manual_pick?: Record<string, { by: string; at: string }>;
}

export type AssetItemActionKind =
  | "retry" | "verify" | "skip" | "not_sent" | "sent_by_hand" | "search_again" | "allow_copy" | "manual_pick"
  | "search_result";

/** Quadro da cena: início ou fim (Frames do Flow). */
export type FrameSlot = "inicio" | "fim";

export interface GenerationResult {
  id: string;
  project_id: string;
  media_kind: MediaKind;
  original_name: string | null;
  mime_type: string;
  sha256: string;
  size_bytes: number;
  duration_us: number | null;
  width: number | null;
  height: number | null;
  has_audio: boolean | null;
  /** Onde termina a última fala (medida ao importar); null = não medida. */
  speech_end_us?: number | null;
  media_check: "ok" | "invalid" | "unchecked";
  media_problem: string | null;
  export_id: string | null;
  export_code: string | null;
  item_code: string | null;
  block_id: string | null;
  block_position: number | null;
  prompt_id: string | null;
  prompt_revision: number | null;
  planned_duration_us: number | null;
  duration_delta_us: number | null;
  association: "matched" | "chosen" | "unassigned";
  association_note: string | null;
  status: ResultStatus;
  status_label: string;
  stale: boolean;
  stale_reason: string | null;
  competing: number;
  revision: number;
  decided_by: string | null;
  decided_at: string | null;
  decision_note: string | null;
  created_at: string;
  /** human | agent | null (decisão antiga: tipo não registrado). */
  decided_kind?: string | null;
  /** Política de áudio padrão na montagem: preserve (resultado novo), mute (vídeo da fila: áudio original) ou null (anterior). */
  audio_default?: string | null;
  stages?: ResultStages | null;
  /** Resultado de um pacote de QUADRO da cena (início ou fim): não é o resultado final nem entra na montagem. */
  frame?: FrameSlot | null;
}

// ------------------------------------------------------------------ montagem (etapa 6)

export type ClipStatus = "ready" | "short" | "missing" | "stale" | "unusable";
export type AudioPolicy = "mute" | "generated" | "preserve";

export interface TimelineIssue {
  kind:
    | "missing"
    | "stale"
    | "file_missing"
    | "invalid_media"
    | "short"
    | "speech_uncovered"
    | "speech_cut"
    | "double_voice"
    | "image_still"
    | "coverage"
    | "speech_crosses"
    // obra autoral (Fase 2)
    | "no_audio"
    | "speech_unmeasured"
    | "trimmed"
    | "new_junction"
    | "filled"
    | "sound_declared"
    | "edited"
    | "edit_not_applied";
  severity: "conflict" | "warning" | "info";
  block_id: string | null;
  block_position: number | null;
  message: string;
  options: string[];
}

export interface TimelineClip {
  block_id: string;
  block_position: number;
  block_revision: number;
  block_title: string;
  timeline_start_us: number;
  timeline_end_us: number;
  status: ClipStatus;
  status_label: string;
  result_id: string | null;
  result_name: string | null;
  result_sha256: string | null;
  media_kind: MediaKind | null;
  clip_duration_us: number | null;
  source_in_us: number;
  source_out_us: number;
  fill_us: number;
  trimmed_us: number;
  has_generated_audio: boolean;
  speech_end_us?: number | null;
  audio_policy: AudioPolicy;
  audio_policy_label: string;
  audio_policy_is_default: boolean;
  /** Por que esta política vale (padrão do resultado ou escolha de alguém). */
  audio_policy_reason?: string;
  /** Origem da voz/áudio pelo recibo (desconhecida sem recibo). */
  audio_origin?: string | null;
  audio_treatment?: string | null;
  speech_segment_ids: string[];
  // obra autoral (Fase 2); nos projetos com vídeo ficam vazios
  /** Classificação do som (MF1): sem_trilha, nao_medido, muda, continuo ou som_ate; null = não medido (anterior). */
  sound_status?: SoundMeasureStatus | null;
  /** “som detectado até X s (energia; não reconhece fala)”, “trilha muda”… */
  sound_label?: string | null;
  sound_end_us?: number | null;
  /** Como o fim que falta é preenchido, por decisão (D-F2-1); null = ainda não decidido. */
  fill_mode?: "freeze" | "black" | null;
  /** Revisão audiovisual do resultado: concluido ou provisorio (D-F2-3). */
  review_mode?: string | null;
  /** Decisões por bloco, vigentes e históricas (MF4). */
  decisions?: BlockDecision[];
  // montagem fina (obra autoral): corte de entrada/saída e ganho por cena
  planned_start_us?: number | null;
  /** Duração planejada no roteiro autoral. */
  planned_duration_us?: number | null;
  /** Duração na montagem (o trecho escolhido; sem corte, a planejada). */
  montage_duration_us?: number | null;
  /** Ganho do ajuste aplicado (0 = neutro). */
  gain_db?: number;
  /** O ganho tem efeito (áudio do clipe preservado e diferente de 0). */
  gain_applied?: boolean;
  /** O ajuste aplicado agora; null = a cena usa o padrão. */
  edit?: ClipEdit | null;
  /** Histórico de ajustes, do mais novo ao mais antigo. */
  edits?: ClipEdit[];
  /** Limites do painel (vazio sem vídeo utilizável). */
  edit_limits?: { frame_rate?: number; max_out_us?: number; default_out_us?: number; min_frames?: number; gain_min_db?: number; gain_max_db?: number };
  /** F2-34: este clipe continua do anterior (último quadro do vídeo dele): corte seco ou fusão. */
  continues_from?: ClipJoin | null;
}

export interface ClipEdit {
  id: string;
  block_id: string;
  action: "set" | "restore";
  in_frame: number | null;
  out_frame: number | null;
  source_in_us: number | null;
  source_out_us: number | null;
  gain_db: number | null;
  audio_shift_us?: number;
  note: string | null;
  acknowledged_risks: string[];
  actor: string;
  actor_kind: string;
  created_at: string;
  superseded_at: string | null;
  /** É o vigente e se aplica agora. */
  applied: boolean;
  not_applied_reason: string | null;
  result_id: string | null;
  result_revision: number | null;
}

export interface ClipEditProposal {
  source_in_us?: number;
  source_out_us?: number;
  gain_db: number;
  audio_shift_us?: number;
}

export interface EditRisk {
  key: string;
  kind: "speech_planned" | "sound_removed";
  message: string;
}

export interface ClipEditCheck {
  ok: boolean;
  /** Impressão da proposta conferida (MF-P1): vai no salvar; outra proposta não a reaproveita. */
  proposal_sha256: string | null;
  timeline_sha256: string;
  base_edit_id: string | null;
  problems: string[];
  codes: string[];
  in_frame: number | null;
  out_frame: number | null;
  source_in_us: number;
  source_out_us: number;
  planned_duration_us: number;
  source_duration_us: number;
  montage_duration_us: number;
  removed_head_us: number;
  removed_tail_us: number;
  gain_tenths_db: number;
  /** Teto para AUMENTAR, pelo pico de amostra medido (não é true peak); null = não medido. */
  gain_max_by_peak_db: number | null;
  peak_dbfs: number | null;
  source_above_ceiling: boolean;
  risks: EditRisk[];
  notices: string[];
}

export interface ClipEditBody extends ClipEditProposal {
  action: "set" | "restore";
  note?: string;
  acknowledged_risks?: string[];
  expected_timeline_sha256: string;
  base_edit_id: string | null;
  expected_proposal_sha256?: string;
}

export interface LipSyncMeasurement {
  id: string;
  measured: boolean;
  message: string;
  correlation: number | null;
  audio_delay_ms: number | null;
  correction_ms: number | null;
  resolution_ms: number | null;
}

export type SoundMeasureStatus = "sem_trilha" | "nao_medido" | "muda" | "continuo" | "som_ate";
export type BlockDecisionKind = "fill_freeze" | "fill_black" | "not_speech_after" | "speech_checked";

export interface BlockDecision {
  id: string;
  block_id: string;
  kind: BlockDecisionKind;
  label: string;
  value_us: number | null;
  note: string | null;
  actor: string;
  actor_kind: string;
  created_at: string;
  superseded_at: string | null;
  /** Vigente e com os insumos (clipe, duração, medição, cena) iguais aos de agora. */
  valid: boolean;
  invalid_reason: string | null;
}

export interface BlockDecisionBody {
  kind: BlockDecisionKind;
  /** Só em not_speech_after: µs relativos ao início do clipe. */
  value_us?: number;
  note?: string;
  expected_timeline_sha256: string;
}

/** Emenda nova (obra autoral): dois clipes vizinhos agora que nunca foram aprovados vizinhos. */
export interface Junction {
  key: string;
  before_block_id: string;
  after_block_id: string;
  before_position: number;
  after_position: number;
  message: string;
  /** ordem: vizinhos nunca aprovados juntos; corte: a passagem mudou por um corte de montagem. */
  reason?: "ordem" | "corte";
}

export interface AssemblyOutput {
  id: string;
  project_id: string;
  kind: "preview" | "capcut" | "final" | "final_mp4" | "segment_final" | "segment_final_mp4";
  complete: boolean;
  label: string;
  timeline_sha256: string;
  /** Falas exportadas quando a saída foi feita; pacote e final deixam de ser atuais se elas mudam. */
  speech_sha256: string | null;
  current: boolean;
  file_name: string | null;
  sha256: string | null;
  size_bytes: number | null;
  job_id: string | null;
  measured: { video_us?: number | null; audio_us?: number | null };
  /** Prévia: "original" (áudio original inteiro) ou "adaptation" (só o áudio dos vídeos gerados). */
  audio_mode?: PreviewAudioMode;
  /** Prévia de trecho e final de um trecho (F2-20: silêncio do original no fim, falas que ficam fora e motivo). */
  segment?: {
    start_us: number;
    end_us: number;
    block_ids: string[];
    block_positions: number[];
    audio_start_us?: number;
    pre_roll_us?: number;
    recovery?: SegmentFinalCheck["recovery"];
    recovered_speech?: { id: string; text: string; start_us: number; end_us: number }[];
    tail_silence_from_us?: number | null;
    silenced_speech?: { id: string; text: string; start_us: number; end_us: number }[];
    note?: string | null;
  } | null;
  silent_blocks?: number[];
  /** Falas que começam antes ou terminam depois do trecho da prévia (o texto e o tempo originais não mudam). */
  speech_notes?: string[];
  actor: string;
  created_at: string;
  /** Snapshot usado (saídas da Fase 2); null = regra antiga (anteriores e prévias dos projetos com vídeo). */
  snapshot_sha256?: string | null;
  /** MF3: marcação anterior à conferência completa, marcação nova ou o MP4 final. */
  final_kind?: "marcacao_antiga" | "marcacao_nova" | "mp4" | null;
  actor_kind?: string | null;
  changed_during_render?: boolean;
  /** D-F2-3: blocos em uso provisório (revisão audiovisual não concluída). */
  provisional_blocks?: number[];
  /** MP4 final: conferência por ffprobe (ok, problems, width, height…). */
  checks?: { ok?: boolean; problems?: string[]; width?: number; height?: number; fps?: string; faststart?: boolean };
  /** P30: pedido de limpeza e intervalos efetivamente processados (µs relativos ao clipe usado). */
  audio_cleanup?: { requested: boolean; filter: string; speech_intervals_us: Record<string, [number, number][]> } | null;
  /** Saída com arquivo e snapshot: bytes relidos agora (só nas compatíveis) ou arquivo ausente (MF-P3-C). */
  file_state?: "ok" | "ausente" | "alterado" | "ilegivel" | null;
}

export type PreviewAudioMode = "original" | "adaptation";

export interface PreviewOptions {
  audio_mode: PreviewAudioMode;
  /** Trecho: blocos vizinhos; omitido = vídeo inteiro. */
  block_ids?: string[];
}

/** F2-20: pedido de conferência do final de um trecho (projeto com vídeo). */
export interface SegmentFinalRequest {
  block_ids: string[];
  audio_mode: PreviewAudioMode;
  /** Só no modo original: silencia o original deste instante (µs do original, dentro do último bloco) até o fim. */
  tail_silence_from_us?: number | null;
}

export interface SegmentFinalCheck {
  ok: boolean;
  block_ids: string[];
  block_positions: number[];
  start_us: number;
  end_us: number;
  duration_us: number;
  audio_start_us: number;
  pre_roll_us: number;
  recovery: { previous_final_id: string; audio_start_us: number; speech_ids: string[] } | null;
  recovered_speech: SpeechItem[];
  audio_mode: PreviewAudioMode;
  tail_silence_from_us: number | null;
  suggested_tail_silence_from_us: number | null;
  speech: { total: number; approved: number };
  silenced_speech: SpeechItem[];
  crossing_start: SpeechItem[];
  crossing_end: SpeechItem[];
  blockers: string[];
  codes: string[];
  snapshot_sha256: string;
  timeline_sha256: string;
  final: AssemblyOutput | null;
  mp4: AssemblyOutput | null;
}

export interface SpeechItem {
  id: string;
  number: number;
  revision: number;
  start_us: number;
  end_us: number;
  text: string;
  text_sha256: string;
}

export interface TimelineView {
  project_id: string;
  duration_us: number;
  /** Projeto com vídeo: o original (media_id, file_name…). Obra autoral: kind "generated" e label, sem original. */
  audio_source: { media_id?: string; file_name?: string; kind?: string; label?: string; duration_us: number; has_audio: boolean | null; policy: string };
  clips: TimelineClip[];
  issues: TimelineIssue[];
  complete: boolean;
  label: string;
  speech: { total: number; approved: number };
  final_blockers: string[];
  /** Bloqueios do final por modo de áudio (C12): sem o que não é ouvido naquele modo. Ausente = vale final_blockers. */
  final_blockers_by_mode?: Record<string, string[]>;
  timeline_sha256: string;
  speech_items: SpeechItem[];
  speech_sha256: string;
  outputs: AssemblyOutput[];
  final: AssemblyOutput | null;
  origin_kind?: "video" | "autoral";
  script_revision?: number | null;
  /** Obra autoral: emendas novas a confirmar no “Marcar como final”. */
  new_junctions?: Junction[];
  /** Snapshot de agora por modo de áudio (para pedir a exportação). */
  snapshots?: Partial<Record<PreviewAudioMode, string>>;
  default_audio_mode?: PreviewAudioMode;
  /** Obra autoral: soma planejada no roteiro (duration_us é a da montagem). */
  planned_duration_us?: number | null;
}

export interface PackageCheck {
  format_ok: boolean;
  project_matches: boolean;
  same_timeline: boolean;
  files_ok: boolean;
  clips_checked: number;
  differences: string[];
}

// ------------------------------------------------------------------ fila do Flow pela extensão (complemento etapa 5)

export interface FlowAccount {
  indice: number;
  email_mascarado: string | null;
}

export interface BridgeLink {
  id: string;
  label: string;
  origin: string;
  created_at: string;
  last_seen_at: string | null;
  online: boolean;
  flow_open: boolean | null;
  flow_project?: string | null;
  conta_flow?: FlowAccount | null;
  conta_gemini?: number | null;
  extension_version: string | null;
  /** Que fila este navegador atende (página Flow). */
  role?: LinkRole;
  /** Edge, Chrome… informado pela extensão. */
  browser?: string | null;
  /** O que está fazendo agora (envio do Flow / imagem do Gemini). */
  activity?: string | null;
}

export type LinkRole = "flow" | "gemini" | "both";
export const LINK_ROLE_LABELS: Record<LinkRole, string> = {
  flow: "Flow (vídeos)",
  gemini: "Gemini (imagens)",
  both: "os dois",
};

export interface BridgeRequest {
  id: string;
  origin: string;
  extension_id: string;
  check_code: string;
  label: string;
  created_at: string;
  expires_at: string;
}

export interface BridgeStatus {
  links: BridgeLink[];
  requests: BridgeRequest[];
  available: boolean;
  flow_open: boolean;
}

export interface PairingCode {
  code: string;
  expires_at: string;
}

export type ReferenceRole = "character" | "setting" | "prop";

export interface QueueReference {
  index: number;
  reference_id: string;
  reference_revision: number;
  entity_id: string;
  entity_name: string;
  role: ReferenceRole;
  role_label: string;
  variant_name: string | null;
  caption: string;
  asset_id: string;
  sha256: string;
  file_ok: boolean;
  problem: string | null;
}

export interface PreflightItem {
  block_id: string;
  block_position: number;
  block_title: string;
  prompt_id: string | null;
  prompt_revision: number | null;
  text: string | null;
  references: QueueReference[];
  composition_frame_asset_id: string | null;
  ok: boolean;
  problems: string[];
  warnings: string[];
}

export type RunStatus = "ready" | "running" | "paused" | "stopped" | "done";
export type QueueItemState = "waiting" | "retry" | "skipped" | "blocked" | "finished";
export type AttemptState =
  | "claimed"
  | "attaching"
  | "ready_to_send"
  | "sending"
  | "sent"
  | "generating"
  | "retrieving"
  | "importing"
  | "done"
  | "failed"
  | "uncertain"
  | "needs_choice"
  | "error"
  | "abandoned";
export type QueueItemAction = "retry" | "verify" | "skip";

export interface QueueAttempt {
  id: string;
  number: number;
  file_stem: string;
  state: AttemptState;
  state_label: string;
  may_have_spent: boolean;
  message: string | null;
  stage: string | null;
  attached: Record<string, unknown>[];
  result_ids: string[];
  updated_at: string;
}

export interface QueueItem {
  id: string;
  item_code: string;
  file_prefix: string;
  block_id: string;
  block_position: number | null;
  block_title: string;
  prompt_id: string;
  prompt_revision: number;
  state: QueueItemState;
  label: string;
  blocked_reason: string | null;
  references: QueueReference[];
  attempts: QueueAttempt[];
  actions: QueueItemAction[];
}

export interface QueueRun {
  id: string;
  project_id: string;
  export_id: string;
  export_code: string;
  status: RunStatus;
  status_label: string;
  pause_reason: string | null;
  max_attempts: number;
  revision: number;
  transport?: QueueTransport | null;
  flow_project?: string | null;
  items: QueueItem[];
  created_at: string;
  updated_at: string;
}

export type QueueTransport = "extension" | "cdp";

// ── Playwright CDP (sem extensão) ──────────────────────────────────

export interface PlaywrightStatus {
  chrome_available: boolean;
  flow_open: boolean;
  project_id: string | null;
  open_projects?: string[];
  worker_running: boolean;
  error: string | null;
  how_to_enable: string;
}

// ---------------------------------------------------------------- imagens de referência (pacote para o Flow)

export interface SupportImage {
  reference_id: string;
  reference_revision: number;
  asset_id: string;
  sha256: string;
  entity_id: string;
  entity_name: string;
  variant_id?: string | null;
  variant_name?: string | null;
  role_label: string;
  /** Gerada a partir de um pacote de referências (não um desenho provisório). */
  generated: boolean;
  file?: string | null;
}

export interface AssetPromptItem {
  key: string;
  entity_id: string;
  entity_name: string;
  entity_kind: EntityKind;
  entity_revision: number;
  variant_id?: string | null;
  variant_name?: string | null;
  variant_revision?: number | null;
  label: string;
  text: string;
  support: SupportImage[];
  generated_count: number;
  ready: boolean;
  blockers: string[];
  warnings: string[];
  /** Itens (chaves) que precisam de imagem gerada e aprovada antes deste (ex.: a aparência principal). */
  depends_on?: string[];
  /** Contradições da ficha que só a Biblioteca corrige (ex.: “Quem é” fixa uma idade que a aparência contradiz). */
  conflicts?: string[];
}

export interface AssetSupportCandidate {
  reference_id: string;
  entity_id: string;
  entity_name: string;
  variant_id?: string | null;
  variant_name?: string | null;
  caption: string;
  asset_id: string;
  generated: boolean;
}

export interface AssetPromptsView {
  project_id: string;
  art_direction: string;
  items: AssetPromptItem[];
  candidates: AssetSupportCandidate[];
}

export interface AssetExportItem {
  code: string;
  file_prefix: string;
  entity_id: string;
  entity_name: string;
  entity_kind: EntityKind;
  entity_revision: number;
  variant_id?: string | null;
  variant_name?: string | null;
  variant_revision?: number | null;
  label: string;
  text: string;
  support: SupportImage[];
  warnings: string[];
  /** Texto fixo (ex.: ficha de 3 painéis do influencer); vazio = o prompt sai da ficha aprovada. */
  preset?: AssetPreset | null;
  /** O prompt deste item mudou depois do pacote: não gere por ele. */
  stale_reason?: string | null;
  /** Pacote mais novo que leva este item com o texto atual. */
  replaced_by?: string | null;
}

export interface AssetExportView {
  id: string;
  project_id: string;
  code: string;
  created_at: string;
  actor: string;
  art_direction: string;
  items: AssetExportItem[];
  package_sha256: string;
  superseded_by?: string | null;
  superseded_at?: string | null;
  superseded_by_code?: string | null;
  /** Exigências do arquivo gravadas no pacote (resolução exata); vazio = nada exigido. */
  requirements?: TaskRequirements | null;
  note: string;
}

/**
 * Configurações da caixa da grade do Flow (modo direto, Agente desligado): a extensão só LÊ e confere.
 * Imagem é grátis; vídeo é sempre 720p, x1, com o custo da tabela conferido com o rótulo do Flow.
 */
export interface FlowSettings {
  mode?: "Imagem" | "Vídeo";
  /** Vídeo: Frames (quadro inicial/final como Início/Fim) — o padrão — ou Elementos. */
  video_mode?: "Frames" | "Elementos" | null;
  aspect: "16:9" | "4:3" | "1:1" | "3:4" | "9:16";
  count: number;
  model: string;
  resolution?: "720p" | null;
  duration_s?: number | null;
  /** Calculado pelo estúdio: imagem 0; vídeo pela tabela. */
  cost_credits?: number | null;
}

/** De onde vêm os itens da fila do Flow. */
export type QueueSource = "asset" | "scene_image" | "scene_video";

/** Leitura da caixa pela extensão, sem enviar: configurações, Agente e custo indicado pelo Flow. */
export interface FlowSeen {
  settings: Partial<FlowSettings> | null;
  agent_on: boolean | null;
  cost_credits: number | null;
  cost_text: string | null;
  flow_project: string | null;
  conta_flow?: FlowAccount | null;
  message: string | null;
}

/** Um resultado trazido do Flow: editor (/edit/<id>), arquivo exibido (/image/<uuid>) e bytes conferidos. */
export interface AssetResultView {
  file_name: string | null;
  edit_id: string | null;
  file_id: string | null;
  sha256: string | null;
  width: number | null;
  height: number | null;
  mime: string | null;
  history_check: string | null;
  /** Vídeo: contrato do arquivo conferido com ffprobe (resolução, duração, áudio). */
  contract?: string | null;
}

export interface AssetAttemptView {
  id: string;
  conta_flow?: FlowAccount | null;
  number: number;
  state: string;
  state_label: string;
  may_have_spent: boolean;
  message: string | null;
  stage: string | null;
  settings_seen: Record<string, unknown> | null;
  /** Anexos conferidos na caixa: nome, id do arquivo e como entraram (`metodo`). */
  attached: {
    index?: number; name?: string; file_id?: string | null; metodo?: string; sha256?: string;
    como?: "reusada" | "enviada" | "escolha_manual"; position?: number; slot?: FrameSlot | null;
  }[];
  results: AssetResultView[];
  /** clique, aceitacao, primeiro_resultado, fim, download (ISO). */
  timings: Record<string, string | null>;
  updated_at: string;
}

export interface AssetRunItemView {
  id: string;
  conta_flow?: FlowAccount | null;
  item_code: string;
  file_prefix: string;
  label: string;
  entity_name: string;
  variant_name: string | null;
  /** Item do elenco (para a tela da cena mostrar o andamento e os resultados deste item). */
  entity_id?: string | null;
  variant_id?: string | null;
  /** Quadro ou vídeo da cena: a cena do item. */
  block_id?: string | null;
  block_position?: number | null;
  references: number;
  state: string;
  status_label: string;
  blocked_reason: string | null;
  /** start_frame_not_approved: o quadro anexado não está aprovado agora (nada foi enviado). */
  blocked_code?: string | null;
  attempts: AssetAttemptView[];
  actions: AssetItemActionKind[];
  recovery?: AssetItemRecovery | null;
}

/** Vez global do Flow (F2-29): o último pedido de vez da fila — quem pediu, quando e, na espera, a posição. */
export interface AssetTurnView {
  waiting: boolean;
  /** Na espera: 1 = a próxima a receber a vez. */
  position?: number | null;
  waiting_total?: number | null;
  requested_at: string;
  requested_by: string;
  requested_kind: "human" | "agent";
  allow_copy: boolean;
  flow_project?: string | null;
  granted_at?: string | null;
  outcome?: { code: string; message: string; at: string } | null;
}

/** Fila do Flow a partir de um pacote de imagens (modo direto do Flow, pela extensão). */
export interface AssetRunView {
  id: string;
  project_id: string;
  export_id: string;
  export_code: string;
  source?: QueueSource;
  source_label?: string;
  /** queued = aguardando a vez; turn = na vez (a extensão lê a caixa, sem enviar). */
  status: "ready" | "queued" | "turn" | "running" | "paused" | "stopped" | "done";
  status_label: string;
  pause_reason: string | null;
  max_attempts: number;
  expected: FlowSettings;
  flow_seen: FlowSeen | null;
  flow_seen_at: string | null;
  flow_project: string | null;
  conta_flow?: FlowAccount | null;
  human_wait?: string | null;
  revision: number;
  items: AssetRunItemView[];
  created_at: string;
  updated_at: string;
  turn?: AssetTurnView | null;
}

/** Uma fila na vez global do Flow (de qualquer projeto). */
export interface FlowTurnEntry {
  run_id: string;
  project_id: string;
  project_name: string;
  export_code: string;
  source: QueueSource;
  source_label: string;
  status: AssetRunView["status"];
  status_label: string;
  revision: number;
  position?: number | null;
  requested_at?: string | null;
  requested_by?: string | null;
  requested_kind?: "human" | "agent" | null;
  granted_at?: string | null;
  flow_project?: string | null;
  allow_copy: boolean;
  in_flight: boolean;
}

/** A vez global do Flow: a fila ativa agora e as que aguardam, na ordem de chegada. */
export interface FlowTurnOverview {
  active: FlowTurnEntry | null;
  active_note?: string | null;
  waiting: FlowTurnEntry[];
}

/** Painel global: inclui filas prontas/pausadas e contas de todo o histórico. */
export interface FlowDashboard {
  queues: (FlowTurnEntry & { pause_reason: string | null })[];
  accounts: FlowAccount[];
}

/** Inspeção da tela do Flow (só leitura) recebida da extensão e gravada em arquivo. */
export interface FlowInspection {
  id: string;
  received_at: string;
  page: string | null;
  extension: string | null;
  counts: Record<string, number>;
  capture: boolean;
  folder: string;
}

export interface AssetImportResult {
  export_code: string;
  item_code: string;
  entity_id: string;
  entity_name: string;
  variant_id?: string | null;
  variant_name?: string | null;
  reference_id: string;
  created: boolean;
  /** Modelo usado no Flow, como informado por quem gerou. */
  model?: string | null;
  message: string;
  result_id?: string | null;
  link?: string;
}

// ---------------------------------------------------------------- leitura narrativa (página História)

export type NarrativeBasis = "observado" | "dito" | "inferido" | "proposto";
export type NarrativeConfidence = "alta" | "media" | "baixa";

export interface NarrativeClaim {
  text: string;
  basis: NarrativeBasis;
  confidence: NarrativeConfidence;
  evidence: { frame_ids: string[]; segment_ids: string[] };
}

export interface NarrativeCharacter {
  name: string;
  appearance_label?: string | null;
  appearance?: NarrativeClaim | null;
  emotion?: NarrativeClaim | null;
  intention?: NarrativeClaim | null;
  behavior: NarrativeClaim[];
  change?: NarrativeClaim | null;
}

export interface NarrativeDialogueLink {
  segment_id: string;
  speaker?: string | null;
  basis: NarrativeBasis;
  confidence: NarrativeConfidence;
  note?: string | null;
}

export interface NarrativeBlockReading {
  block_id: string;
  title: string;
  setting_name?: string | null;
  setting?: NarrativeClaim | null;
  characters: NarrativeCharacter[];
  objects: (NarrativeClaim & { name?: string | null })[];
  action?: NarrativeClaim | null;
  initial_state?: NarrativeClaim | null;
  final_state?: NarrativeClaim | null;
  dialogue: NarrativeDialogueLink[];
  narrative_function?: NarrativeClaim | null;
  atmosphere?: NarrativeClaim | null;
  audience_effect?: NarrativeClaim | null;
  uncertainties: string[];
}

export interface NarrativeStoryContext {
  /** Numa proposta, ausente = não informado (o contexto aceito fica). */
  synopsis?: string | null;
  premise?: string | null;
  conflict?: string | null;
  structure?: string | null;
  characters: { name: string; description: string; basis: NarrativeBasis; identity?: string | null }[];
  main_events: NarrativeClaim[];
  uncertainties: string[];
  /** Campos que a leitura propõe apagar (pedido explícito). */
  remove?: string[];
  remove_characters?: string[];
}

/** Uma mudança que a leitura propõe no contexto aceito (acréscimo, substituição ou remoção). */
export interface NarrativeContextChange {
  key: string;
  field: string;
  label: string;
  kind: "add" | "replace" | "remove";
  current?: string | null;
  proposed?: string | null;
  /** Marcada por padrão: só acréscimos. */
  default: boolean;
}

export interface NarrativeContextPlan {
  base_version?: string | null;
  changes: NarrativeContextChange[];
  kept: string[];
  partial: boolean;
  blocks_read: number;
  blocks_in_project: number;
  notes: string[];
}

export interface NarrativeDocument {
  format: string;
  project_id: string;
  agent: string;
  context?: NarrativeStoryContext | null;
  blocks: NarrativeBlockReading[];
  notes?: string | null;
  base_proposal_id?: string | null;
  package_id?: string | null;
  skipped_blocks?: { block_id: string; reason: string }[];
}

/** Cobertura de uma resposta em relação às cenas do pacote de análise. */
export interface PackageCoverage {
  in_package: number;
  read: number[];
  skipped: { position: number; reason: string }[];
  no_answer: number[];
  blocks_in_project: number;
}

export interface AnalysisPackage {
  id: string;
  code: string;
  project_id: string;
  created_at: string;
  created_by: string;
  actor_kind: "human" | "agent";
  block_ids: string[];
  positions: number[];
  frames: number;
  segments: number;
  file_name: string;
  responses: { proposal_id: string; agent: string; status: string; created_at: string }[];
  /** O que mudou no projeto desde a exportação. */
  changed_since: string[];
}

export interface NarrativeProposal {
  id: string;
  project_id: string;
  agent: string;
  via: "mcp" | "arquivo";
  status: "pending" | "accepted" | "partial" | "discarded";
  created_at: string;
  has_context: boolean;
  block_ids: string[];
  accepted_block_ids: string[];
  context_accepted: boolean;
  resolved_by?: string | null;
  resolved_actor_kind?: "human" | "agent" | null;
  resolved_at?: string | null;
  warnings: string[];
  stale_blocks: string[];
  package_id?: string | null;
  package_code?: string | null;
  /** O que mudou entre a exportação do pacote e a importação: a resposta pode ser de versão antiga. */
  version_warnings?: string[];
  package_coverage?: PackageCoverage | null;
  /** O que mudou desde o pacote, conferido agora (não só na importação). */
  version_changes_now?: string[];
  /** Cenas da resposta que mudaram depois do pacote: aceitar pede confirmação. */
  old_version_blocks?: string[];
  context_plan?: NarrativeContextPlan | null;
  context_decision?: { applied: string[]; declined: string[]; by: string; actor_kind: string; at: string } | null;
  /** Afirmações que usam frame marcado no pacote como provavelmente de outro plano (aviso, não recusa). */
  other_shot_evidence?: OtherShotEvidence[];
  /** Motivo registrado ao descartar. */
  resolution_note?: string | null;
  document: NarrativeDocument;
}

export interface OtherShotEvidence {
  block_id: string;
  position: number;
  /** Onde está a afirmação, como a página mostra (ex.: "Onde", "Luna · Aparência"). */
  field: string;
  basis: NarrativeClaim["basis"];
  text: string;
  frame_id: string;
  time: string;
  /** A marca do pacote: provável, não certa. */
  mark: string;
}

export interface NarrativeBlockEntry {
  block_id: string;
  position: number;
  current_title: string;
  start_us: number;
  end_us: number;
  reading?: NarrativeBlockReading | null;
  proposal_id?: string | null;
  agent?: string | null;
  accepted_by?: string | null;
  accepted_actor_kind?: "human" | "agent" | null;
  pending_proposals: number;
  versions: number;
  previous_proposal_id?: string | null;
  /** Na leitura aceita: afirmações que usam frame provavelmente de outro plano (pelo corte visual). */
  other_shot_evidence?: OtherShotEvidence[];
}

export interface NarrativeView {
  project_id: string;
  context?: NarrativeStoryContext | null;
  context_proposal_id?: string | null;
  /** Muda a cada decisão que altera o contexto aceito. */
  context_version?: string | null;
  context_agent?: string | null;
  context_accepted_by?: string | null;
  context_sources?: { proposal_id: string; agent: string; accepted_by: string; actor_kind: string; accepted_at: string; mode: string; applied?: number | null }[];
  blocks: NarrativeBlockEntry[];
  /** pendentes: cenas sem leitura aceita com leitura aguardando; leituras_aguardando: propostas pendentes ou parciais
   * (inclusive de cenas já lidas); blocos_aguardando: cenas com alguma leitura aguardando. */
  coverage: { blocos: number; com_leitura: number; pendentes: number; sem_leitura: number; leituras_aguardando?: number; blocos_aguardando?: number };
  proposals: NarrativeProposal[];
}

export interface ReviewerIdentity {
  name: string;
  kind: "human" | "agent";
}

// ---------------------------------------------------------------- da leitura para a Biblioteca (entrega 2.2)

/** "decide": há item parecido pelo nome, mas é preciso escolher (nome parecido não prova que é o mesmo). */
export type PlanAction = "create" | "reuse" | "skip" | "decide";

export interface LibraryPlanItem {
  key: string;
  kind: EntityKind;
  name: string;
  action: PlanAction;
  entity_id?: string | null;
  entity_name?: string | null;
  entity_state?: string | null;
  remembered: boolean;
  /** Por que reaproveita: ligação lembrada, vínculo já confirmado nas cenas ou único candidato (pré-selecionado). */
  link_reason?: "remembered" | "linked_scenes" | "single_candidate" | null;
  preselected?: boolean;
  suggestions: { entity_id: string; name: string; state: string; score: number }[];
  identity?: string | null;
  identity_note?: string | null;
  notes: string;
  variants: { label: string; spec: string; action: "create" | "reuse"; variant_id?: string | null; blocks: number[]; evidence: string[] }[];
  links: { block_id: string; position: number; variant_label?: string | null; action: "add" | "exists" | "change" }[];
  sources: Record<string, string>;
  stale: string[];
  warnings: string[];
  /** O que a ficha sugerida traz e a leitura não cita (ex.: um balde que a cena não mostra). */
  differences?: string[];
  /** Grafias da leitura agrupadas nesta linha (mesma ficha, vínculo confirmado). */
  aliases?: string[];
  occurrences?: LibraryPlanOccurrence[];
}

export interface LibraryPlanOccurrence {
  key: string;
  name: string;
  positions: number[];
  variants: LibraryPlanItem["variants"];
  sources: Record<string, string>;
  link_reason?: LibraryPlanItem["link_reason"];
}

export interface LibraryPlan {
  project_id: string;
  reading_version: string;
  items: LibraryPlanItem[];
  left_out: string[];
  rules: string[];
  last_application?: { id: string; actor: string; actor_kind: "human" | "agent"; created_at: string; created?: string[]; reused?: string[] } | null;
}

export interface LibraryApplyResult {
  application_id: string;
  created: string[];
  reused: string[];
  skipped: string[];
  variants_created: number;
  links_added: number;
  links_changed: number;
  errors: string[];
  message: string;
}

// ---------------------------------------------------------------- prompts pela leitura e revisão em conjunto (2.4)

export interface ReadingPromptItem {
  block_id: string;
  position: number;
  prompt_id?: string | null;
  prompt_created: boolean;
  proposal_id?: string | null;
  fields: string[];
  reading_proposal_id?: string | null;
  skipped?: string | null;
  warnings: string[];
}

export interface ReadingPromptsResult {
  items: ReadingPromptItem[];
  message: string;
}

export interface ReviewSetItem {
  subject_type: string;
  subject_id: string;
  revision: number;
  label: string;
  state: string;
  blocks: number[];
  /** Imagem gerada (tentativa importada): no conjunto entra em uso provisório (revisão audiovisual pendente). */
  provisional?: boolean;
}

export interface ReviewSetView {
  project_id: string;
  block_ids: string[];
  items: ReviewSetItem[];
  excluded: { label: string; reason: string }[];
  /** Há imagem que entra em uso provisório: aprovar exige uma nota. */
  needs_note?: boolean;
}

export interface ReviewSetResult {
  review_set_id: string;
  approved: string[];
  failed: string[];
  message: string;
}

export interface TitleProposal {
  block_id: string;
  position: number;
  block_revision: number;
  current: string;
  proposed: string;
  reading_proposal_id?: string | null;
  agent?: string | null;
}

export interface TitlesApplyResult {
  changed: string[];
  failed: string[];
  message: string;
}

// ---------------------------------------------------------------- esteira por cena

export type PipelineStageStatus = "ok" | "pronto" | "escolha" | "bloqueado" | "externo" | "espera";
export type PipelineActionKind =
  | "aplicar_titulo"
  | "aplicar_adaptacao"
  | "aplicar_biblioteca"
  | "decidir_referencias"
  | "atualizar_prompt"
  | "propor_prompt"
  | "aceitar_proposta"
  | "decidir_prompt"
  | "aprovar_conjunto"
  | "exportar_imagens"
  | "exportar_quadro"
  | "exportar";

export interface PipelineStage {
  key: "leitura" | "titulo" | "elenco" | "biblioteca" | "imagens" | "prompt" | "aprovacao" | "producao";
  label: string;
  status: PipelineStageStatus;
  /** Falso = espera algo de fora (ex.: gerar imagem) sem travar as etapas seguintes. */
  blocking?: boolean;
  summary: string;
  details: string[];
  warnings: string[];
  area?: string | null;
}

export interface PipelineChoice {
  kind: "biblioteca" | "campo" | "duvida" | "duracao" | "referencia" | "nota";
  key: string;
  label: string;
  question: string;
  /** Vazio = texto livre. */
  options: { value: string; label: string }[];
  suggestion?: string | null;
  context: string[];
}

export interface PipelineScene {
  block_id: string;
  position: number;
  /** Título da cena na leitura (o original, numa adaptação). */
  title: string;
  /** Título de produção: o que vai no texto de geração e no pacote (na adaptação, pelo glossário). */
  production_title?: string;
  start_us: number;
  end_us: number;
  stages: PipelineStage[];
  blocker: string | null;
  next: { kind: PipelineActionKind; stage: string; label: string; summary: string[]; needs_choice: boolean; items?: string[] } | null;
  choices: PipelineChoice[];
  production:
    | "sem_pacote"
    | "pacote_pronto"
    | "pacote_desatualizado"
    | "aguarda_quadro"
    | "video_em_revisao"
    | "video_provisorio"
    | "video_validado";
  package?: {
    export_id: string;
    code: string;
    item_code: string;
    created_at: string;
    model: string | null;
    mode: string;
    reference_mode: string;
    identity_gaps: string[];
    duration: string | null;
  } | null;
}

export interface PipelineView {
  project_id: string;
  reading_version: string;
  scenes: PipelineScene[];
  export_defaults: { model?: string | null; mode?: string | null; from_export?: string | null };
  counts: Record<string, number>;
  adaptation?: boolean;
  image_packages?: PipelineImagePackage[];
  /** Decisões sobre a imagem principal por aparência, para rever: a escolha atual e o que ela afeta. */
  appearance_decisions?: AppearanceDecision[];
  /** Tentativas de imagem importadas (mais nova primeiro), com recebido, verificação técnica e revisão. */
  image_results?: ImageResult[];
}

export interface PipelineImagePackage {
  id: string;
  code: string;
  created_at: string;
  actor: string;
  /** Pacote que substituiu este (nada é apagado). */
  superseded_by_code?: string | null;
  superseded_at?: string | null;
  items: { code: string; file_prefix: string; label: string; entity_id?: string; variant_id?: string | null; stale_reason?: string | null; replaced_by?: string | null }[];
}

export type AppearanceChoice = "apoio" | "remover" | "preparar";

export interface AppearanceDecision {
  key: string;
  entity_id: string;
  variant_id: string;
  entity_name: string;
  variant_name: string;
  decision: AppearanceChoice;
  decision_label: string;
  actor: string;
  actor_kind: string;
  at: string;
  note: string;
  /** Imagens principais avaliadas (legendas). */
  images: string[];
  /** Cenas que usam esta aparência. */
  scenes: number[];
  /** O que muda ao trocar a decisão (prompts e pacotes atuais dessas cenas). */
  affected: string[];
  options: { value: AppearanceChoice; label: string }[];
  /** Opção → o que ela faz nessas cenas. */
  effects: Record<string, string>;
  /** Decisões anteriores, mais antiga primeiro. */
  history: { decision: string; label: string; actor: string; at: string; note: string }[];
}

export interface AppearanceSupportRecord {
  decision: AppearanceChoice;
  reference_ids: string[];
  note: string;
  actor: string;
  actor_kind: string;
  at: string;
}

export interface PipelineRunBody {
  block_ids: string[];
  expected: Record<string, string>;
  choices: { block_id: string; kind: PipelineChoice["kind"]; key: string; value: string; note: string | null }[];
  export_model: string | null;
  export_mode: "reconstruction" | "adaptation" | null;
  /** Pacote único do trecho: leva também as cenas do trecho que já têm pacote atual. */
  export_together?: boolean;
  /** Cenas marcadas do trecho, inclusive as sem ação agora. */
  trecho_ids?: string[];
  /** Exigências do arquivo nos pacotes exportados neste lote (vazio = nada exigido). */
  export_requirements?: TaskRequirements | null;
}

export interface PipelineRunResult {
  run_id: string;
  steps: { kind: string; scenes: number[]; ok: boolean; message: string; details: string[] }[];
  skipped: string[];
  message: string;
}

export interface PipelineRunEntry {
  id: string;
  actor: string;
  actor_kind: "human" | "agent";
  created_at: string;
  steps: PipelineRunResult["steps"];
  skipped: string[];
}

// ---------------------------------------------------------------- adaptação (rodada 3)

export type RoleDecision = "keep" | "project" | "other_project" | "new" | "omit";

export interface AdaptationRole {
  role_key: string;
  kind: "character" | "setting" | "prop";
  original_name: string;
  scenes: number[];
  block_ids: string[];
  what_reading_says: string[];
  context?: string | null;
  appearances: { original_label: string; scenes: number[]; variant_id?: string | null; variant_name?: string | null }[];
  decision?: RoleDecision | null;
  decision_label?: string | null;
  entity_id?: string | null;
  entity_name?: string | null;
  entity_state?: string | null;
  entity_variants: { id: string; name: string; state: string }[];
  origin?: {
    source_project_id: string;
    source_project_name: string;
    source_entity_id: string;
    source_entity_name: string;
    source_entity_revision: number;
    copied_at: string;
    actor: string;
    actor_kind: string;
  } | null;
  traits: { original: string; equivalent: string }[];
  rationale: string;
  revision: number;
  actor?: string | null;
  actor_kind?: string | null;
  updated_at?: string | null;
}

export interface AdaptationView {
  project_id: string;
  derived_from?: { project_id: string; name?: string | null } | null;
  roles: AdaptationRole[];
  glossary: { original: string; replacement: string; note: string; actor: string; actor_kind: string; created_at: string }[];
  decided: number;
  undecided: number;
}

export interface RoleDecisionBody {
  role_key: string;
  decision: RoleDecision;
  entity_id?: string | null;
  source_entity_id?: string | null;
  name?: string | null;
  new?: { name: string; identity_spec: string; style_spec: string } | null;
  appearances: { original_label: string; variant_id?: string | null; new_variant?: { name: string; variant_spec: string } | null }[];
  traits: { original: string; equivalent: string }[];
  rationale: string;
}

export interface CatalogItem {
  project_id: string;
  project_name: string;
  entity_id: string;
  kind: "character" | "setting" | "prop";
  name: string;
  state: string;
  identity_spec: string;
  variants: string[];
  images: number;
  /** Imagem de capa do item (a primeira disponível e não recusada, aprovada primeiro). */
  cover_asset_id?: string | null;
}

export interface DeriveResult {
  project_id: string;
  source_project_id: string;
  blocks: number;
  segments: number;
  frames: number;
  readings: number;
  message: string;
}

// ---------------------------------------------------------------- retorno da geração externa (recibo e revisão)

export type AudioOrigin = "modelo" | "tts_externo" | "voz_gravada" | "audio_original" | "sem_audio" | "desconhecida";
export type AudioTreatment = "nativo" | "lip_sync" | "sobreposto" | "desconhecido";

/** O que foi informado sobre a execução real. null = desconhecido (aceito explicitamente). */
export interface ReceiptBody {
  attempt?: number | null;
  executor?: string | null;
  model?: string | null;
  workflow?: string | null;
  references?: "informadas" | "nenhuma" | "desconhecidas";
  references_used?: string[];
  other_references?: string;
  audio_origin?: AudioOrigin | null;
  audio_treatment?: AudioTreatment | null;
  note?: string;
}

export interface Receipt extends ReceiptBody {
  source: "formulario" | "json";
  informed_by: string;
  informed_kind: string;
  at: string;
}

/** O que o pacote pediu (sugestão; não é o que foi usado). */
export interface Requested {
  package: string;
  item: string;
  target: string;
  revision: string;
  model_suggestion?: string | null;
  references: { file: string | null; role: string }[];
  aspect_ratio?: string | null;
  duration_us?: number | null;
  has_dialogue: boolean;
  /** Exigências do arquivo gravadas no pacote (null = a tarefa não exige). */
  requirements?: TaskRequirements | null;
}

/** Exigências do arquivo na tarefa: resolução exata e duração máxima (vídeo). */
export interface TaskRequirements {
  width?: number | null;
  height?: number | null;
  max_duration_s?: number | null;
}

export interface TechnicalCheck {
  key: string;
  label: string;
  level: "obrigatoria" | "recomendada" | "informativa";
  status: "ok" | "falhou" | "nao_conferida" | "informativa";
  detail: string;
}

export interface Criterion {
  key: string;
  label: string;
  status: "ok" | "ressalva" | "nao_avaliado";
  note: string;
}

export interface ResultStages {
  received: {
    file_name: string | null;
    sha256: string;
    width?: number | null;
    height?: number | null;
    duration_us?: number | null;
    has_audio?: boolean | null;
    link: "prefixo" | "manual" | "sem_item";
    link_label: string;
    requested?: Requested | null;
    receipt?: Receipt | null;
    receipt_status: "informado" | "nao_informado";
    unknown: string[];
    name_attempt?: number | null;
  };
  technical: {
    status: "ok" | "ressalvas" | "bloqueada" | "nao_conferida";
    status_label: string;
    checks: TechnicalCheck[];
    blocking: string[];
    caveats: string[];
  };
  review: {
    /** aprovado = revisão concluída; provisorio = uso provisório com nota (critérios pendentes). */
    status: "pendente" | "aprovado" | "provisorio" | "rejeitado" | "substituido";
    status_label: string;
    by?: string | null;
    kind?: string | null;
    at?: string | null;
    note?: string | null;
    /** Agente do pedido (cabeçalho X-Alterlife-Agente), quando informado. */
    agent?: string | null;
    criteria: Criterion[];
    /** Imagem de cena: conferência de identidade de cada personagem do elenco (F2-24). */
    identity?: IdentityCheck[];
    pending: string[];
    caveats: string[];
  };
}

export type CriteriaBody = Record<string, { status: Criterion["status"]; note?: string }>;

/** Conferência de identidade de um personagem contra a referência aprovada dele (F2-24). */
export interface IdentityCheck {
  entity_id: string;
  entity_name: string;
  status: "ok" | "falha";
  note: string;
}
export type IdentityCheckBody = Pick<IdentityCheck, "entity_id" | "status" | "note">;

export interface IdentityReference {
  reference_id: string;
  asset_id: string;
  sha256: string;
  caption: string;
  appearance?: string | null;
  /** A imagem foi anexada ao pacote que gerou o quadro. */
  in_package: boolean;
  url: string;
}

/** Folha de identidade de um resultado de imagem da cena: o quadro e a referência aprovada de cada personagem. */
export interface IdentitySheet {
  result_id: string;
  project_id: string;
  block_id: string | null;
  block_position: number | null;
  frame: FrameSlot | null;
  media_kind: MediaKind;
  status: GenerationResult["status"];
  result_url: string;
  sheet_url: string;
  /** Aprovar exige a conferência (imagem de cena com personagens). */
  required: boolean;
  characters: { entity_id: string; entity_name: string; variant_name?: string | null; references: IdentityReference[]; check?: IdentityCheck | null }[];
  complete: boolean;
  passed: boolean;
  approved_now: boolean;
  problem?: string | null;
  checklist: string;
}

/** Uma tentativa de imagem gerada fora, ligada ao item/aparência do pacote. */
export interface ImageResult {
  id: string;
  project_id: string;
  export_id: string;
  export_code: string;
  item_code: string;
  label: string;
  entity_id: string;
  variant_id?: string | null;
  reference_id: string;
  reference_revision: number | null;
  asset_id: string;
  attempt: number | null;
  link: string;
  actor: string;
  created_at: string;
  stages: ResultStages;
}

// ---------------------------------------------------------------- obra autoral (roteiro autoral)

export interface AuthoredItemRef {
  entity_id: string;
  variant_id?: string | null;
}

export interface AuthoredActing {
  entity_id: string;
  visible: string;
  emotion: string;
}

export interface AuthoredLine {
  key: string | null;
  speaker_entity_id: string | null;
  speaker_label: string | null;
  text: string;
  start_us: number;
  end_us: number;
}

export interface AuthoredScene {
  key: string | null;
  title: string;
  planned_duration_us: number;
  where: string;
  what: string;
  starts: string;
  ends: string;
  acting: AuthoredActing[];
  objects: string;
  camera: string;
  cast: AuthoredItemRef[];
  setting: AuthoredItemRef | null;
  props: AuthoredItemRef[];
  derived_from: string[];
  lines: AuthoredLine[];
}

export interface AuthoredStory {
  title: string;
  logline: string;
  synopsis: string;
  cast: AuthoredItemRef[];
}

export interface AuthoredSource {
  kind: "identidade" | "aparencia";
  ref_id: string;
  revision: number;
  label: string;
  state?: string | null;
  state_label?: string | null;
  decision_id?: string | null;
}

export interface AuthoredSourceChange {
  kind: "revisao" | "estado" | "retirado" | "nao_lido";
  source_kind: "identidade" | "aparencia";
  ref_id: string;
  label: string;
  recorded_revision?: number | null;
  current_revision?: number | null;
  message: string;
}

export interface AuthoredScriptRevision {
  revision: number;
  story: AuthoredStory;
  scenes: AuthoredScene[];
  total_us: number;
  sources: AuthoredSource[];
  author: string;
  author_kind: "human" | "agent";
  note?: string | null;
  created_at: string;
  status: "proposed" | "approved" | "rejected";
  status_label: string;
  decided_by?: string | null;
  decided_kind?: "human" | "agent" | null;
  decided_at?: string | null;
  decision_note?: string | null;
  materialized_at?: string | null;
}

export interface SpeechBudget {
  scene: number;
  words: number;
  duration_us: number;
  max_words: number;
  excess_words: number;
  message: string | null;
}

export interface AuthoredScriptView {
  project_id: string;
  project_revision: number;
  speech_rate: number;
  speech_budgets: SpeechBudget[];
  origin_kind: OriginKind;
  current: AuthoredScriptRevision | null;
  approved: AuthoredScriptRevision | null;
  shown: AuthoredScriptRevision | null;
  changes: AuthoredSourceChange[];
  needs_review: boolean;
  shown_changes: AuthoredSourceChange[];
  shown_needs_review: boolean;
  current_sources: AuthoredSource[];
  revisions: AuthoredScriptRevision[];
  approval_updates?: AuthoredSourceChange[];
  shown_approval_updates?: AuthoredSourceChange[];
  approved_changes?: AuthoredSourceChange[];
  approved_needs_review?: boolean;
  approved_approval_updates?: AuthoredSourceChange[];
}

export interface AuthoredScriptProposeBody {
  expected_revision: number;
  story: AuthoredStory;
  scenes: AuthoredScene[];
  sources_read: AuthoredSource[];
  note?: string | null;
}
// ------------------------------------------------------------------ Laboratório Narrativo

export type EstadoReferencia = "so_link" | "analise_disponivel" | "ficha_revisada";

export interface ReferenciaResumo {
  id: number;
  codigo: string;
  titulo: string;
  origem_notion: string;
  url_publica: string;
  estado: EstadoReferencia;
  metricas_publicas: string;
  tem_analise: boolean;
  tem_ficha: boolean;
  estado_ficha?: string | null;
  /** Texto de `origem_sessao` da ficha (ex.: "ClaudeOMP5 E07"); null sem ficha. */
  origem_ficha?: string | null;
  tipo_gancho?: string | null;
  criado_em: string;
}

export interface OrigemFicha {
  origem: string;
  total: number;
}

export interface ReferenciaDetalhe extends ReferenciaResumo {
  caminho_dados_analise: string;
  dados_analise_json: Record<string, unknown>;
  atualizado_em: string;
}

export interface EstatisticasLaboratorio {
  total_referencias: number;
  so_link: number;
  analise_disponivel: number;
  ficha_proposta: number;
  ficha_revisada: number;
  total_mecanismos: number;
  total_exercicios: number;
  importacao_automatica_pendente: boolean;
  mensagem_status: string;
}

export interface SegmentoTranscricao {
  inicio_s?: number | null;
  fim_s?: number | null;
  texto: string;
  locutor?: string | null;
}

export interface QuadroAmostrado {
  nome: string;
  caminho_relativo: string;
  tempo_s?: number | null;
  rotulo_tempo?: string;
}

export interface EvidenciaDetalhe {
  valido: boolean;
  codigo: string;
  titulo: string;
  caminho: string;
  arquivo_transcricao?: string | null;
  tipo_transcricao?: "json" | "txt" | null;
  transcricao_texto: string;
  segmentos: SegmentoTranscricao[];
  frames_dir?: string | null;
  folhas_contato: string[];
  frames: QuadroAmostrado[];
  aviso_ambiguidade?: string | null;
  motivo?: string | null;
}

export interface FichaDramaticaView {
  id: number;
  referencia_id: number;
  codigo_referencia: string;
  titulo_ficha: string;
  genero: string;
  gancho_tempo: string;
  gancho_desc: string;
  gancho_base: string;
  conflito_desc: string;
  conflito_base: string;
  escalada_tempo: string;
  escalada_desc: string;
  escalada_base: string;
  virada_tempo: string;
  virada_desc: string;
  virada_base: string;
  desfecho_tempo: string;
  desfecho_desc: string;
  desfecho_base: string;
  desfecho_tipo: string;
  papeis_json: Array<Record<string, unknown>>;
  mecanismos_json: Array<Record<string, unknown>>;
  cenas_json: Array<Record<string, unknown>>;
  observado_resumo: string;
  dito_resumo: string;
  inferido_resumo: string;
  lacunas: string;
  estado_revisao: string;
  revisado_por: string;
  revisado_em: string;
  gancho_2s_detalhe?: string;
  tipo_gancho?: string;
  texto_na_tela?: string;
  origem_sessao?: string;
  origem_arquivo?: string;
  origem_hash?: string;
}

export interface MecanismoView {
  id: number;
  nome: string;
  categoria: string;
  definicao: string;
  como_reaproveitar: string;
  origem_exemplo: string;
}

export interface BatidaAutoral {
  numero: number;
  tempo_estimado_s: number;
  titulo: string;
  descricao: string;
  personagens: string[];
}

export interface ExercicioReutilizacaoIn {
  mecanismo_nome: string;
  titulo_exercicio: string;
  premissa_autoral: string;
  personagens_alocados: string;
  cenarios_previstos: string;
  grade_batidas: BatidaAutoral[];
}

export interface ExercicioReutilizacaoView {
  id: number;
  mecanismo_nome: string;
  titulo_exercicio: string;
  premissa_autoral: string;
  personagens_alocados: string;
  cenarios_previstos: string;
  grade_batidas: BatidaAutoral[];
  criado_em: string;
}

export interface ExportarIdeiaAutoralOut {
  titulo: string;
  logline: string;
  sinopse: string;
  mecanismo_origem: string;
  personagens_provisorios: Array<{ nome: string; papel_provisorio: string; nota: string }>;
  cenarios_provisorios: Array<{ nome: string; tipo: string }>;
  cenas_planejadas: Array<Record<string, unknown>>;
  proposta_roteiro_nativo: AuthoredScriptProposeBody;
}

export interface FichaPropostaIn {
  codigo_referencia: string;
  titulo_ficha: string;
  genero?: string;
  gancho_tempo?: string;
  gancho_desc?: string;
  gancho_base?: string;
  gancho_2s_detalhe?: string;
  tipo_gancho?: string;
  texto_na_tela?: string;
  conflito_desc?: string;
  conflito_base?: string;
  escalada_tempo?: string;
  escalada_desc?: string;
  escalada_base?: string;
  virada_tempo?: string;
  virada_desc?: string;
  virada_base?: string;
  desfecho_tempo?: string;
  desfecho_desc?: string;
  desfecho_base?: string;
  desfecho_tipo?: "aberto_cliffhanger" | "fechado_moral" | "outro";
  papeis_json?: Array<Record<string, unknown>>;
  mecanismos_json?: Array<Record<string, unknown>>;
  cenas_json?: Array<Record<string, unknown>>;
  observado_resumo?: string;
  dito_resumo?: string;
  inferido_resumo?: string;
  lacunas?: string;
  origem_sessao?: string;
  origem_arquivo?: string;
  origem_hash?: string;
}

export interface MaterialLeituraRequest {
  video_path?: string | null;
  codigo_referencia?: string | null;
  url?: string | null;
  step_s?: number;
}

export interface MaterialLeituraResponse {
  sucesso: boolean;
  pendente_download: boolean;
  motivo: string;
  video_path: string;
  duracao_s: number;
  total_quadros: number;
  total_segmentos: number;
  caminho_material: string;
  quadros_primeiros_2s: string[];
  segmentos_primeiros_2s: Array<Record<string, unknown>>;
}

// ------------------------------------------------------------------ influencer (F2-26, MVP1)

export type InfluencerStatus = "draft" | "approved" | "rejected";
export type InfluencerSourceKind = "identidade" | "aparencia" | "imagem";
export type InfluencerViewKind = "frente" | "tres_quartos" | "perfil" | "corpo_inteiro" | "outra";
export type MotionKind = "danca" | "gesto";
export type MotionRights = "own" | "licensed" | "third_party" | "research_only";
export type PostRoute = "image_to_video" | "guided_motion";

export interface InfluencerFields {
  handle: string;
  adult_age: string;
  persona: string;
  niche: string;
  language: string;
  catchphrases: string[];
  signature_dance: string;
  recurring_bit: string;
  limits: string;
  face: string;
  hair: string;
  beard: string;
  skin: string;
  body: string;
  signature_trait: string;
  voice: string;
  voice_rights: string;
  disclosure: string;
}

export interface InfluencerLook {
  variant_id: string | null;
  master_reference_id: string | null;
  views: { reference_id: string; view: InfluencerViewKind }[];
}

export interface InfluencerSource {
  kind: InfluencerSourceKind;
  ref_id: string;
  revision: number;
  label: string;
  state: string | null;
  state_label: string | null;
  decision_id: string | null;
}

export interface InfluencerChange {
  kind: "revisao" | "estado" | "retirado";
  source_kind: InfluencerSourceKind;
  ref_id: string;
  label: string;
  recorded_revision: number | null;
  current_revision: number | null;
  message: string;
}

export interface InfluencerRevision {
  revision: number;
  fields: InfluencerFields;
  look: InfluencerLook;
  sources: InfluencerSource[];
  author: string;
  author_kind: string;
  note: string | null;
  created_at: string;
  status: InfluencerStatus;
  status_label: string;
  decided_by: string | null;
  decided_kind: string | null;
  decided_at: string | null;
  decision_note: string | null;
}

export interface InfluencerVariantOption {
  id: string;
  name: string;
  revision: number;
  state: string;
  state_label: string;
  decision_id: string | null;
}

export interface InfluencerReferenceOption {
  id: string;
  variant_id: string | null;
  caption: string;
  asset: ImageAsset;
  revision: number;
  state: string;
  state_label: string;
  decision_id: string | null;
}

export interface InfluencerOptions {
  entity_revision: number;
  entity_state: string;
  entity_state_label: string;
  entity_decision_id: string | null;
  identity_spec: string;
  variants: InfluencerVariantOption[];
  references: InfluencerReferenceOption[];
}

export interface InfluencerProfileView {
  project_id: string;
  entity_id: string;
  entity_name: string;
  current: InfluencerRevision | null;
  approved: InfluencerRevision | null;
  shown: InfluencerRevision | null;
  changes: InfluencerChange[];
  needs_review: boolean;
  shown_changes: InfluencerChange[];
  shown_needs_review: boolean;
  approval_blockers: string[];
  options: InfluencerOptions;
  revisions: InfluencerRevision[];
}

export interface InfluencerSourceRead {
  kind: InfluencerSourceKind;
  ref_id: string;
  revision: number;
  state: string | null;
  decision_id: string | null;
}

export interface InfluencerProfileSaveBody {
  expected_revision: number;
  fields: InfluencerFields;
  look: InfluencerLook;
  sources_read: InfluencerSourceRead[];
  note?: string | null;
}

export interface InfluencerSummary {
  entity_id: string;
  entity_name: string;
  handle: string;
  niche: string;
  signature_trait: string;
  status: InfluencerStatus;
  status_label: string;
  revision: number;
  approved_revision: number | null;
  needs_review: boolean;
  master: ImageAsset | null;
  posts: number;
  ready_posts: number;
}

export interface InfluencerListView {
  project_id: string;
  project_name: string;
  influencers: InfluencerSummary[];
  candidates: { entity_id: string; name: string; revision: number }[];
}

export interface MotionChecks {
  full_body: boolean | null;
  single_person: boolean | null;
  no_cuts: boolean | null;
  /** T60: pessoa anônima (não é figura pública); sem true o Flow Omni não aceita o movimento. */
  anonymous_person: boolean | null;
}

export interface MotionView {
  id: string;
  project_id: string;
  title: string;
  kind: MotionKind;
  kind_label: string;
  original_name: string | null;
  original_sha256: string;
  original_bytes: number;
  duration_us: number;
  width: number | null;
  height: number | null;
  fps: string | null;
  has_audio: boolean;
  origin: string;
  performer: string;
  rights: MotionRights;
  rights_label: string;
  rights_note: string;
  keep_audio: boolean;
  trim_start_us: number;
  trim_end_us: number;
  checks: MotionChecks;
  notes: string;
  derived: {
    revision: number;
    trim_sha256: string;
    trim_bytes: number;
    trim_has_audio: boolean;
    sheet_frames: number;
    sheet_fps: number;
  } | null;
  compat: {
    trim_duration_us: number;
    duration_ok: boolean;
    aspect_label: string;
    aspect_ok: boolean;
    blockers: string[];
    warnings: string[];
    usable: boolean;
  };
  revision: number;
  created_at: string;
  updated_at: string;
}

/** Receita do vídeo de referência (conjunto Fenaky). */
export interface MotionRecipe {
  titulo: string;
  categoria: string;
  formato: string;
  pessoas_min: number | null;
  pessoas_max: number | null;
  papeis: { papel: string; acao: string }[];
  prompt_visivel: string;
}

export interface MotionReference {
  motion_id: string;
  source: "fenaky" | "pexels";
  keys: string[];
  page_url: string | null;
  author: string | null;
  /** O conjunto Fenaky tem vídeos idênticos com receitas diferentes: o vídeo entra uma vez, com todas. */
  recipes: MotionRecipe[];
}

export interface FenakyImportResult {
  folder: string;
  total: number;
  imported: number;
  linked: number;
  already: number;
  failed: string[];
  /** Receitas sem original em alta conferido: o vídeo veio da cópia leve (videos/playback). */
  playback: string[];
  /** Receitas cujo movimento trocou a cópia leve pelo original (revisão nova do mesmo movimento). */
  upgraded: string[];
}

export interface PexelsVideo {
  id: number;
  page_url: string;
  title: string;
  author: string;
  duration_s: number;
  width: number;
  height: number;
  image: string;
  preview_url: string | null;
}

export interface PexelsSearch {
  configured: boolean;
  key_path: string;
  query: string;
  page: number;
  total: number;
  videos: PexelsVideo[];
}

export interface MotionImportParams {
  title: string;
  kind: MotionKind;
  rights: MotionRights;
  origin: string;
  performer: string;
  rightsNote: string;
}

export interface MotionPatchBody {
  expected_revision: number;
  title?: string;
  kind?: MotionKind;
  origin?: string;
  performer?: string;
  rights?: MotionRights;
  rights_note?: string;
  keep_audio?: boolean;
  trim_start_us?: number;
  trim_end_us?: number;
  checks?: Partial<MotionChecks>;
  notes?: string;
  note?: string | null;
}

export interface InfluencerPostView {
  id: string;
  project_id: string;
  entity_id: string;
  entity_name: string;
  profile_revision: number;
  title: string;
  route: PostRoute;
  route_label: string;
  motion_id: string | null;
  motion_revision: number | null;
  motion_title: string | null;
  hook: string;
  caption: string;
  ai_label: string;
  full_caption: string;
  status: "draft";
  ready: boolean;
  blockers: string[];
  revision: number;
  created_at: string;
  updated_at: string;
  video_candidates?: { request_id: string; engine: string; review: string; video_url: string; sheet_url: string }[];
}

export interface InfluencerPostBody {
  expected_revision: number;
  entity_id: string;
  profile_revision: number;
  title: string;
  route: PostRoute;
  motion_id: string | null;
  motion_revision: number | null;
  hook: string;
  caption: string;
  ai_label: string;
  note?: string | null;
}

// ------------------------------------------------------------------ área Influencers (T40)

export type AssetPreset = "ficha_3_paineis";

export interface HubInfluencer {
  project_id: string;
  project_name: string;
  entity_id: string;
  entity_name: string;
  niche: string;
  signature_trait: string;
  master: ImageAsset | null;
  /** Ficha aprovada em vigor, sem fontes alteradas. */
  ready: boolean;
  profile_status: InfluencerStatus;
  revision: number;
  approved_revision: number | null;
  /** O que falta para ficar pronto. */
  missing: string[];
  videos: number;
  to_review: number;
}

export interface HubCharacter {
  project_id: string;
  project_name: string;
  entity_id: string;
  name: string;
  image: ImageAsset | null;
}

export interface InfluencerHub {
  influencers: HubInfluencer[];
  characters: HubCharacter[];
  motions: MotionView[];
  projects: { id: string; name: string; influencers: number }[];
  requests: HubSwapRequest[];
  home_project_id: string | null;
}

export interface InfluencerVideoBody {
  id: string;
  entity_id: string;
  motion_id: string;
  motion_revision: number;
  replace: string;
  engine: string;
  duration: 5 | 10;
  resolution: "480p" | "720p";
  keep_audio: boolean;
}

// ------------------------------------------------------------------ edição profissional (F2-27)

export type EditBeatKind = "zoom" | "zoom_lento" | "tremor" | "flash";
export type EditSfx = "whoosh" | "impacto" | "pop" | "brilho" | "boing" | "riser";

/** Fala do plano (segundos). `alto`: “subir legenda” (não cobre a prova). */
export interface EditSpeech {
  inicio: number;
  fim: number;
  texto: string;
  alto?: boolean;
}

export interface EditBeat {
  t: number;
  tipo: EditBeatKind;
  dur?: number | null;
  forca?: number | null;
  sfx?: EditSfx | null;
  sfx_db?: number | null;
}

export interface EditCut {
  t: number;
  tipo: "flash" | "corte";
  sfx_db?: number;
}

export interface EditNameTag {
  t: number;
  nome: string;
  papel?: string | null;
  lado?: "esquerda" | "direita" | null;
  dur?: number;
}

/** O PLANO de edição: os mesmos campos do editor_pro.py; fonte_id e musica.trilha_id no lugar de caminhos. */
export interface EditPlan {
  fonte_id?: string | null;
  tempo?: "edicao" | "master";
  corte_inicio_s?: number;
  duracao_s: number;
  falas: EditSpeech[];
  destaques: string[];
  gancho?: { texto: string; fim: number } | null;
  cta_final?: { texto: string; inicio: number } | null;
  nomes: EditNameTag[];
  cortes: EditCut[];
  batidas: EditBeat[];
  musica: { trilha_id?: string | null; ganho_db: number; silencios: [number, number][]; riser_ate: number[] };
  cor?: { contraste: number; saturacao: number; vinheta: boolean };
  barra_progresso?: boolean;
  loudness?: { alvo: number; pico: number };
}

export interface EditPlanRevision {
  revision: number;
  plan: EditPlan;
  actor: string;
  actor_kind: "human" | "agent";
  note: string | null;
  created_at: string;
}

export interface EditSourceOption {
  output_id: string;
  kind: "final_mp4" | "segment_final_mp4";
  label: string;
  file_name: string | null;
  duration_us: number | null;
  current: boolean;
  created_at: string;
}

export interface EditTrack {
  id: string;
  name: string;
  original_name: string | null;
  sha256: string;
  size_bytes: number;
  duration_us: number;
  series_original: boolean;
  origin_note: string;
  actor: string;
  created_at: string;
}

export interface EditReviewItem {
  key: number;
  title: string;
  description: string;
  ok: boolean | null;
  note: string | null;
  /** Conferência automática (itens 5 e 7); null = só no olho. */
  auto: boolean | null;
  auto_note: string | null;
}

export interface EditRender {
  id: string;
  job_id: string;
  plan_revision: number;
  plan: EditPlan;
  source_output_id: string;
  track_id: string | null;
  track_name: string | null;
  file_name: string;
  sha256: string;
  size_bytes: number;
  duration_us: number;
  measures: { I_LUFS?: number | null; LRA?: number | null; pico_dBTP?: number | null };
  on_target: boolean;
  file_ok: boolean;
  review: EditReviewItem[];
  review_note: string | null;
  status: "gerado" | "pronto_para_postar";
  status_label: string;
  ready_blockers: string[];
  reviewed_by: string | null;
  reviewed_kind: "human" | "agent" | null;
  reviewed_at: string | null;
  actor: string;
  created_at: string;
}

export interface EditingView {
  project_id: string;
  plan: EditPlanRevision | null;
  revisions: EditPlanRevision[];
  sources: EditSourceOption[];
  tracks: EditTrack[];
  renders: EditRender[];
  problems: string[];
  review_items: EditReviewItem[];
  sfx: EditSfx[];
  limits: { zoom_max: number; tremor_max: number; tremor_max_s: number };
}

export interface EditDraft {
  plan: EditPlan;
  notes: string[];
}

// Publicação manual por episódio (F2-31).
export interface PublicationDraft {
  series: string;
  episode: number;
  hook: string;
  caption: string;
  tags: string[];
  suggested_time: string;
  cover: string;
  cover_seconds: number;
}
export interface PublicationFile {
  path: string;
  kind: "edicao_pro" | "final";
  sha256: string | null;
  available: boolean;
  duration_seconds: number | null;
}
export interface PublicationReadingBody {
  reading_date: string;
  views: number;
  likes: number | null;
  comments: number | null;
  shares: number | null;
  completion_pct: number | null;
  average_seconds: number | null;
  exit_2s_pct: number | null;
  followers: number | null;
}
export interface PublicationReading extends PublicationReadingBody {
  id: number;
  actor: string;
  created_at: string;
}
export interface PublicationView {
  project_id: string;
  project_name: string;
  revision: number;
  draft: PublicationDraft;
  status: "rascunho" | "pronto_para_postar" | "postado";
  file: PublicationFile | null;
  ready_by: string | null;
  ready_at: string | null;
  posted_url: string | null;
  posted_at: string | null;
  actor: string;
  actor_kind: "human" | "agent";
  updated_at: string;
  readings: PublicationReading[];
  warnings: string[];
  /** Vaga da ficha na agenda (T36-R1); ausente se nunca foi planejada. */
  slot?: PublicationSlot | null;
}
export type PublicationSlotState = "planejado" | "agendado" | "cancelado";
export interface PublicationSlot {
  project_id: string;
  project_name: string;
  series: string;
  episode: number;
  channel: "tiktok_studio";
  planned_date: string;
  planned_time: string;
  state: PublicationSlotState;
  revision: number;
  planned_by: string;
  planned_kind: "human" | "agent";
  scheduled_by: string | null;
  scheduled_at: string | null;
  publication_status: PublicationView["status"];
  posted_at: string | null;
  updated_at: string;
}
export interface PublicationAgendaDay {
  day: string;
  slots: PublicationSlot[];
  posts: { project_id: string; project_name: string; series: string; episode: number; posted_at: string; posted_url: string | null }[];
  covered: boolean;
}
export interface PublicationAgenda {
  today: string;
  days: PublicationAgendaDay[];
  streak_days: number;
  streak_last_day: string | null;
  covered_until: string | null;
  missing_days: number;
  ready_without_slot: number;
  warnings: string[];
}
export interface PublicationSuggestion {
  draft: PublicationDraft;
  file: PublicationFile | null;
  notes: string[];
}
export interface PublicationQueue {
  series: { series: string; next_project_id: string | null; episodes: PublicationView[] }[];
  goal: {
    start_date: string;
    end_date: string;
    followers: number | null;
    followers_date: string | null;
    followers_target: number;
    views_30_days: number;
    views_target: number;
    incomplete: boolean;
    notes: string[];
  };
}

// ------------------------------------------------------------------ continuar deste vídeo (F2-34)

export type JoinMode = "cut" | "dissolve";

export interface JoinView {
  mode: JoinMode;
  frames: number | null;
  /** “corte seco” ou “fusão de N quadros”. */
  label: string;
  actor?: string | null;
  at?: string | null;
}

/** Como este clipe entra depois do anterior, quando continua dele. */
export interface ClipJoin {
  continuation_id: string;
  from_block_id: string;
  mode: JoinMode;
  frames: number | null;
  label: string;
  /** O vídeo de A na montagem é o de onde o quadro saiu. */
  exact: boolean;
}

export interface FrameCandidate {
  time_us: number;
  sharpness: number;
  /** 0 = o último quadro do vídeo. */
  frames_from_end: number;
}

export interface FrameSelection {
  window_us: number;
  method: string;
  candidates: FrameCandidate[];
  chosen_time_us: number;
  chosen_sharpness: number;
  chosen_frames_from_end: number;
  last_time_us: number;
}

export interface ContinuationView {
  id: string;
  project_id: string;
  block_id: string;
  block_position: number | null;
  block_title: string;
  source_block_id: string;
  source_position: number | null;
  source_title: string;
  source_result_id: string;
  source_sha256: string;
  /** O vídeo aprovado de A ainda é o de origem. */
  source_current: boolean;
  frame_result_id: string;
  frame_sha256: string;
  frame_time_us: number;
  frame_url: string;
  selection: FrameSelection;
  created_scene: boolean;
  /** O quadro ainda é o quadro inicial aprovado da cena. */
  active: boolean;
  inactive_reason?: string | null;
  join: JoinView;
  actor: string;
  actor_kind: string;
  created_at: string;
}

export interface ContinuationChain {
  links: { block_id: string; position: number; code: string; title: string }[];
  /** “continua de C01 → C02 → C03”. */
  label: string;
}

export interface SceneContinuation {
  continues_from: ContinuationView | null;
  continued_by: ContinuationView[];
  chain: ContinuationChain | null;
}

export interface JunctionMeasure {
  /** Diferença média de pixels (0–1) entre o último quadro usado de A e o primeiro de B. */
  jump: number | null;
  level: "suave" | "visivel" | "grande" | "nao_medido";
  a_time_us?: number | null;
  b_time_us?: number | null;
  reason?: string | null;
}

export interface ContinuationJunction {
  continuation_id: string;
  before_block_id: string;
  after_block_id: string;
  before_position: number;
  after_position: number;
  adjacent: boolean;
  exact: boolean;
  join: JoinView;
  measure: JunctionMeasure;
  warning?: string | null;
  cut_hint?: string | null;
}

export interface ContinuationsView {
  project_id: string;
  continuations: ContinuationView[];
  chains: ContinuationChain[];
  junctions: ContinuationJunction[];
}

export interface ContinuationCreateBody {
  expected_revision: number;
  /** Cena que continua; vazio = cria a cena seguinte no roteiro autoral. */
  target_block_id?: string | null;
  /** A cena indicada já tem quadro inicial aprovado: trocar por este. */
  replace?: boolean;
  note?: string | null;
}

export interface ContinuationCreated {
  continuation: ContinuationView;
  chain: ContinuationChain | null;
  message: string;
  warnings: string[];
}
