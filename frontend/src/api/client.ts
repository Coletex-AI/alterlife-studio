import type { AgentAttempt, AgentConfiguration, AgentPool, AgentRoute } from "./agents";
// Cliente da API local. Erros do servidor chegam como { detail: { code, message, ... } }.
import type { SwapConfig, SwapIntent, SwapOverview, SwapQuote, SwapRequest } from "./swaps";
import type { BodyCompatibility } from "./body";
import type { PendingDecisions } from "./caixa";
import type { AutonomyView, AgentDailySummary, Delegation, DelegationGrant } from "./autonomy";
import type { EpisodeTiming, TimingAverage } from "./timing";
import type { AgentRequest, VideoReview } from "./agentRequests";
import type { Candidate, CandidateSubmission, GeminiSheet, GeminiSheetCreate } from "./candidates";
import type { RestartStarted, ServicesView } from "./servicos";
import type { CharacterVoice, ElevenAccountVoice, Voice, VoiceEngines, VoiceImportResult, VoiceMetaInput, VoiceTake } from "./vozes";
import type {
  EstatisticasLaboratorio,
  EvidenciaDetalhe,
  ExercicioReutilizacaoIn,
  ExercicioReutilizacaoView,
  ExportarIdeiaAutoralOut,
  FichaDramaticaView,
  FichaPropostaIn,
  MaterialLeituraRequest,
  MaterialLeituraResponse,
  MecanismoView,
  OrigemFicha,
  ReferenciaDetalhe,
  ReferenciaResumo,
  InfluencerHub,
  InfluencerVideoBody,
  AssetPreset,
  PublicationDraft,
  PublicationView,
  PublicationQueue,
  PublicationSuggestion,
  PublicationReadingBody,
  PublicationAgenda,
  PublicationSlot,
  AdaptationOverview,
  AuthoredScriptProposeBody,
  AuthoredScriptView,
  AdaptationRole,
  AdaptationView,
  AppearanceChoice,
  AppearanceSupportRecord,
  CatalogItem,
  DeriveResult,
  RoleDecisionBody,
  PipelineRunBody,
  PipelineRunEntry,
  PipelineRunResult,
  PipelineView,
  AssemblyOutput,
  LibraryApplyResult,
  LibraryPlan,
  NarrativeProposal,
  AnalysisPackage,
  TitleProposal,
  TitlesApplyResult,
  ReadingPromptsResult,
  ReviewSetResult,
  ReviewSetView,
  PlanAction,
  NarrativeView,
  ReviewerIdentity,
  AssetExportView,
  FlowTurnOverview,
  FlowDashboard,
  AssetImportResult,
  AssetPromptsView,
  CriteriaBody,
  ImageResult,
  ReceiptBody,
  TaskRequirements,
  FlowCapability,
  FlowExportMode,
  AudioPolicy,
  BridgeStatus,
  LinkRole,
  PairingCode,
  PlaywrightStatus,
  PreflightItem,
  QueueItemAction,
  PreviewOptions,
  PreviewAudioMode,
  BlockDecisionBody,
  ContinuationCreateBody,
  ContinuationCreated,
  ContinuationsView,
  ContinuationView,
  JoinMode,
  SceneContinuation,
  ClipEditBody,
  ClipEditCheck,
  ClipEditProposal,
  LipSyncMeasurement,
  SoundMeasureStatus,
  QueueRun,
  QueueTransport,
  PackageCheck,
  SegmentFinalCheck,
  SegmentFinalRequest,
  TimelineView,
  AnalysisParams,
  AnalysisReport,
  AnalysisRunSummary,
  AnalysisRunView,
  JobView,
  LocalToolsReport,
  VideoImportView,
  BlockAdaptation,
  BlockCast,
  BlockPatch,
  CastLink,
  CastVersionRef,
  EntityKind,
  EntityPatch,
  EntityView,
  LibraryView,
  PilotSuggestionsView,
  PromptField,
  PromptFieldsPatch,
  PromptRevisionEntry,
  PromptsBoard,
  PromptView,
  ProposalImportResult,
  ProposalStatus,
  ProposalView,
  ReferencePatch,
  ReferenceView,
  SuggestionsApplied,
  UploadResult,
  VariantPatch,
  VariantView,
  BlockView,
  CompatCopyResult,
  CompatFormat,
  DirectionNote,
  FlowExport,
  FlowInspection,
  FlowSettings,
  AssetItemActionKind,
  AssetRunView,
  FlowMedia,
  FlowOccurrencesView,
  StorySynopsisView,
  SynopsisExcerpt,
  DramaticProfileView,
  ProfileProposeBody,
  EditDraft,
  EditingView,
  EditPlan,
  EditRender,
  EditTrack,
  InfluencerListView,
  InfluencerPostBody,
  InfluencerPostView,
  InfluencerProfileSaveBody,
  InfluencerProfileView,
  MotionKind,
  MotionImportParams,
  MotionPatchBody,
  MotionView,
  MotionReference,
  FenakyImportResult,
  PexelsSearch,
  VideoMode,
  FrameSlot,
  QueueSource,
  GenerationResult,
  IdentityCheckBody,
  IdentitySheet,
  MediaKind,
  VoiceNoteCreated,
  DecisionResult,
  Decision,
  Diagnostics,
  HistoryEntry,
  ImportResult,
  PackageView,
  ProjectSummary,
  RevisionEntry,
  SegmentPatch,
  SoundAnnotation,
  SoundKind,
  SoundPatch,
  SoundSuggestionsResult,
  SegmentView,
  SubjectType,
  Workspace,
} from "./types";

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: Record<string, unknown>;

  constructor(status: number, code: string, message: string, details: Record<string, unknown> = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }

  get isConflict(): boolean {
    return this.status === 409;
  }
}

const NETWORK_MESSAGE =
  "Não foi possível falar com o servidor local. Confira se a janela do AlterLife Studio continua aberta.";

/** Corpo enviado como está (imagem ou arquivo de proposta), com o nome original no cabeçalho. */
interface RawBody {
  raw: Blob;
  contentType: string;
  fileName?: string;
  /** Cabeçalhos extras (já codificados), ex.: o modelo usado numa geração. */
  headers?: Record<string, string>;
}

async function request<T>(method: string, path: string, body?: unknown, rawBody?: RawBody, format?: "blob"): Promise<T> {
  let response: Response;
  const headers: Record<string, string> = { Accept: "application/json" };
  let payload: BodyInit | undefined;
  if (rawBody) {
    headers["Content-Type"] = rawBody.contentType;
    if (rawBody.fileName) headers["X-Nome-Arquivo"] = encodeURIComponent(rawBody.fileName);
    Object.assign(headers, rawBody.headers ?? {});
    payload = rawBody.raw;
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }
  try {
    response = await fetch(path, { method, headers, body: payload });
  } catch {
    throw new ApiError(0, "network_error", NETWORK_MESSAGE);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  if (response.ok && format === "blob") return (await response.blob()) as T;
  let data: unknown = null;
  const text = await response.text();
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = null;
    }
  }
  if (!response.ok) {
    const detail = (data as { detail?: Record<string, unknown> } | null)?.detail;
    const code = typeof detail?.code === "string" ? detail.code : `http_${response.status}`;
    const message =
      typeof detail?.message === "string" ? detail.message : `O servidor respondeu ${response.status}.`;
    throw new ApiError(response.status, code, message, detail ?? {});
  }
  return data as T;
}

const enc = encodeURIComponent;
export interface EpisodeView {
  revision: number;
  stage: string;
  completed: string[];
  status: string;
  waiting: { code: string; message: string; gate?: "quadros" | "videos" | "postar"; junctions?: { key: string; message: string }[]; blockers?: string[] } | null;
  config: { ceiling: number; flow_project: string; model: string; allow_copy: boolean; required_lines: string[] } | null;
  credits: { spent: number; read: number | null };
  steps: { key: string; status: "feito" | "agora" | "espera" }[];
  scenes: Record<string, { warnings?: string[]; frame?: string[]; video?: string[]; identity?: { result_id: string; url: string }[]; review?: { sheet: string; interval_s: number } }>;
  redos: { scene: string; kind: string; reason: string; culprit: string; prompt_patch: string }[];
}
export interface NewEpisodeResult {
  project_id: string;
  episode: EpisodeView;
  script_revision: number;
}

export interface PersonaImportResult {
  project_id: string;
  entity_id: string;
  object_ids: string[];
  package_sha256: string;
  created: boolean;
  message: string;
}



export interface ConversationPlace {
  page: string;
  area: string;
  route: string;
  url: string;
  project_id?: string;
  block_id?: string;
  entity_id?: string;
  reference_id?: string;
  visible?: string;
}

export interface VoiceTurn {
  /** Id da fala gravada (liga a ficha preparada à confirmação e ao acompanhamento). */
  id?: number;
  said: string;
  answer: string;
  agent: "gemini" | "claude" | "codex";
  model?: string;
  request_id: string | null;
  area: string;
  links?: { label: string; url: string }[];
  prepared?: { type: "troca"; id: string } | {
    type: "ficha_gemini";
    fields: GeminiSheetCreate;
    requests: { view: string; label: string; prompt: string; problems: string[] }[];
    /** Preenchido quando a pessoa confirma (botão ou "pode criar"). */
    sheet_id?: string | null;
  } | { type: "ficha_gemini_criada"; sheet_id: string; name: string; turn_id: number } | null;
}

/** T67: tipos que a pessoa arquiva pela tela (o mesmo vocabulário do servidor). */
export type ArchiveKind = "projeto" | "influencer" | "movimento" | "pedido_video" | "post" | "publicacao" | "ficha_gemini" | "voz";

export interface ArchivedItem {
  kind: ArchiveKind;
  kind_label: string;
  item_id: string;
  project_id: string | null;
  label: string;
  state: "archived" | "restored";
  archived_by: string;
  archived_at: string;
}

export const api = {
  agentRoutes: () => request<AgentConfiguration>("GET", "/api/agents/routes"),
  saveAgentRoute: (task: string, chain: string[]) => request<AgentRoute>("PUT", `/api/agents/routes/${enc(task)}`, { chain }),
  agentHistory: () => request<AgentAttempt[]>("GET", "/api/agents/history"),
  agentPool: () => request<AgentPool>("GET", "/api/agents/pool"),
  voices: () => request<Voice[]>("GET", "/api/voices"),
  voiceEngines: () => request<VoiceEngines>("GET", "/api/voices/engines"),
  startVoiceEngine: () => request<VoiceEngines["local"]>("POST", "/api/voices/engines/local/start", {}),
  stopVoiceEngine: () => request<VoiceEngines["local"]>("POST", "/api/voices/engines/local/stop", {}),
  setElevenLabsCap: (cap: number) => request("PUT", "/api/voices/settings", { elevenlabs_monthly_cap: cap }),
  uploadVoiceReference: (file: File, meta: VoiceMetaInput) =>
    request<Voice>("POST", `/api/voices/reference?${new URLSearchParams({ ...meta })}`, undefined, { raw: file, contentType: "audio/wav", fileName: file.name }),
  importEltonVoices: () => request<VoiceImportResult>("POST", "/api/voices/import/elton", {}),
  importEdgeVoices: () => request<VoiceImportResult>("POST", "/api/voices/import/edge", {}),
  elevenAccountVoices: () => request<ElevenAccountVoice[]>("GET", "/api/voices/elevenlabs/account-voices"),
  importElevenVoices: (voiceIds: string[]) => request<VoiceImportResult>("POST", "/api/voices/import/elevenlabs", { voice_ids: voiceIds }),
  updateVoice: (id: string, patch: Partial<Omit<Voice, "tags">> & { tags?: string[] }) => request<Voice>("PATCH", `/api/voices/${enc(id)}`, patch),
  voiceTakes: (id: string) => request<VoiceTake[]>("GET", `/api/voices/${enc(id)}/takes`),
  generateVoiceTake: (id: string, text: string, params: Record<string, number>) =>
    request<VoiceTake>("POST", `/api/voices/${enc(id)}/takes`, { text, params }),
  characterVoices: (projectId: string) => request<CharacterVoice[]>("GET", `/api/projects/${enc(projectId)}/character-voices`),
  setCharacterVoice: (entityId: string, voiceId: string | null) =>
    request<CharacterVoice>("PUT", `/api/library/entities/${enc(entityId)}/voice`, { voice_id: voiceId }),
  decideVoiceProposal: (id: string, decision: "approved" | "rejected") =>
    request<CharacterVoice>("POST", `/api/voices/proposals/${enc(id)}/decision`, { decision }),
  speakLine: (projectId: string, speaker: string, text: string, lineRef: string) =>
    request<VoiceTake>("POST", `/api/projects/${enc(projectId)}/voice-lines/speak`, { speaker, text, line_ref: lineRef }),
  testArchive: (projectId?: string) => request<{
    candidates: { entity_id: string; project_id: string; project_name: string; name: string; revision: number; reason: string }[];
    archived: { id: string; name: string; project_id: string; project_name: string; decided_at: string }[];
  }>("GET", `/api/library/test-archive${projectId ? `?project_id=${enc(projectId)}` : ""}`),
  proposeTestArchive: (items: { entity_id: string; revision: number }[]) => request("POST", "/api/library/test-archive", { items }),
  decideTestArchive: (id: string, expected_revision: number, decision: "approved" | "rejected") =>
    request("POST", `/api/library/test-archive/${enc(id)}/decision`, { expected_revision, decision }),
  restoreTestArchive: (id: string) => request("POST", `/api/library/test-archive/${enc(id)}/restore`, {}),
  /** T67: o que a pessoa arquivou (sai das listas e de Para aprovar; nada é apagado). */
  archived: () => request<ArchivedItem[]>("GET", "/api/arquivados"),
  archiveItem: (kind: ArchiveKind, itemId: string) => request<ArchivedItem>("POST", "/api/arquivados", { kind, item_id: itemId }),
  restoreItem: (kind: ArchiveKind, itemId: string) => request<ArchivedItem>("POST", "/api/arquivados/restaurar", { kind, item_id: itemId }),
  voiceHistory: (place: ConversationPlace) => request<VoiceTurn[]>("GET", `/api/voice-conversation?${new URLSearchParams({
    page: place.page, area: place.area, route: place.route, ...(place.project_id ? { project_id: place.project_id } : {}),
  })}`),
  voiceConverse: async (audio: Blob, place: ConversationPlace) => {
    const { promise, resolve, reject } = Promise.withResolvers<string>();
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).slice(String(reader.result).indexOf(",") + 1));
    reader.onerror = () => reject(new Error("Não consegui ler a gravação."));
    reader.readAsDataURL(audio);
    const audio_base64 = await promise;
    return request<VoiceTurn>("POST", "/api/voice-conversation", { place, audio_base64 });
  },
  voiceText: (text: string, place: ConversationPlace) => request<VoiceTurn>("POST", "/api/voice-conversation/text", { text, place }),
  voiceConfirmSheet: (turnId: number, place: ConversationPlace, name?: string) =>
    request<GeminiSheet>("POST", `/api/voice-conversation/ficha/${turnId}/confirmar`, { place, ...(name ? { name } : {}) }),
  // Personagens novos (G01): candidatos do Colab/Gemini; aprovar, recusar e pedir variação só pela pessoa.
  candidates: () => request<{ candidates: Candidate[] }>("GET", "/api/candidatos"),
  getCandidate: (id: string) => request<Candidate>("GET", `/api/candidatos/${enc(id)}`),
  submitCandidates: (file: File) =>
    request<{ results: CandidateSubmission[] }>("POST", "/api/candidatos", undefined, { raw: file, contentType: "application/json" }),
  approveCandidate: (id: string, project_id: string) => request<Candidate>("POST", `/api/candidatos/${enc(id)}/aprovar`, { project_id }),
  rejectCandidate: (id: string, reason: string) => request<Candidate>("POST", `/api/candidatos/${enc(id)}/recusar`, { reason }),
  withdrawCandidate: (id: string, reason: string) => request<Candidate>("POST", `/api/candidatos/${enc(id)}/retirar`, { reason }),
  requestCandidateVariation: (id: string, comment: string) =>
    request<Candidate>("POST", `/api/candidatos/${enc(id)}/variacao`, { comment }),
  // X01: fila do Gemini web (a extensão gera uma imagem por vez no gemini.google.com).
  geminiSheets: () => request<{ sheets: GeminiSheet[]; pause_seconds: number }>("GET", "/api/gemini-web/fichas"),
  createGeminiSheet: (body: GeminiSheetCreate) => request<GeminiSheet>("POST", "/api/gemini-web/fichas", body),
  geminiSheet: (id: string) => request<GeminiSheet>("GET", `/api/gemini-web/fichas/${enc(id)}`),
  geminiRecheck: (requestId: string) => request<GeminiSheet>("POST", `/api/gemini-web/pedidos/${enc(requestId)}/conferir-de-novo`),
  previewGeminiSheet: (body: { kind: GeminiSheetCreate["kind"]; style: string; description: string; has_reference: boolean }) =>
    request<{ requests: { view: string; label: string; prompt: string; problems: string[] }[] }>("POST", "/api/gemini-web/fichas/preview", body),
  reviseGeminiPrompt: (id: string, prompt: string, recover_identity: boolean) =>
    request<GeminiSheet>("PUT", `/api/gemini-web/pedidos/${enc(id)}/prompt`, { prompt, recover_identity }),
  cancelGeminiSheet: (id: string) => request<GeminiSheet>("POST", `/api/gemini-web/fichas/${enc(id)}/cancelar`),
  geminiVariation: (candidate_id: string, comment: string) =>
    request<GeminiSheet>("POST", "/api/gemini-web/variacoes", { candidate_id, comment }),
  geminiRedoView: (candidate_id: string, view: string) =>
    request<GeminiSheet>("POST", "/api/gemini-web/refazer-vista", { candidate_id, view }),
  personaPackage: (entityId: string, objectIds: string[] = []) => {
    const query = new URLSearchParams(objectIds.map((id) => ["object_id", id]));
    return request<Blob>("GET", `/api/library/entities/${enc(entityId)}/persona?${query.toString()}`, undefined, undefined, "blob");
  },
  importPersonaPackage: (projectId: string, file: File) =>
    request<PersonaImportResult>("POST", `/api/projects/${enc(projectId)}/library/persona-imports`, undefined, {
      raw: file, contentType: "application/zip",
    }),
  episodeTiming: (id: string) => request<EpisodeTiming>("GET", `/api/projects/${enc(id)}/episode/timing`),
  episodeTimingAverage: () => request<TimingAverage>("GET", "/api/episodes/timing/average"),
  newEpisode: (body: { series: string; episode: number; source_project_id: string; script: AuthoredScriptProposeBody }) =>
    request<NewEpisodeResult>("POST", "/api/episodes/new", body),
  personSwaps: (projectId: string) => request<SwapOverview>("GET", `/api/projects/${enc(projectId)}/influencer-swaps`),
  configurePersonSwaps: (projectId: string, body: SwapConfig) => request<SwapOverview>("PUT", `/api/projects/${enc(projectId)}/influencer-swaps/config`, body),
  proposePersonSwap: (projectId: string, body: SwapIntent) => request<SwapRequest>("POST", `/api/projects/${enc(projectId)}/influencer-swaps`, body),
  /** Preço calculado pelo backend antes de propor (só lê). */
  personSwapQuote: (projectId: string, q: { motion_id: string; engine: string; duration: 5 | 10; resolution: "480p" | "720p"; entity_id?: string }) =>
    request<SwapQuote>("GET", `/api/projects/${enc(projectId)}/influencer-swaps/quote?${new URLSearchParams({ ...q, duration: String(q.duration) })}`),
  motionBody: (motionId: string, entityId: string) =>
    request<BodyCompatibility>("GET", `/api/influencer-motions/${enc(motionId)}/body?entity_id=${enc(entityId)}`),
  /** requestCeiling: se o teto do projeto não cobre, autoriza o valor como teto só deste pedido (o clique do Novo vídeo). */
  sendPersonSwap: (id: string, amount: string, requestCeiling = false) =>
    request<SwapRequest>("POST", `/api/influencer-swaps/${enc(id)}/send`, { amount, request_ceiling: requestCeiling }),
  /** Pedido do Flow que falhou antes do envio: volta à fila com o mesmo pacote (o mesmo valor confirmado de novo). */
  retryPersonSwap: (id: string, amount: string) => request<SwapRequest>("POST", `/api/influencer-swaps/${enc(id)}/retry`, { amount }),
  reviewPersonSwap: (id: string, decision: "approved" | "redo", note: string) => request<SwapRequest>("POST", `/api/influencer-swaps/${enc(id)}/review`, { decision, note }),
  getEpisode: (id: string) => request<EpisodeView>("GET", `/api/projects/${enc(id)}/episode`),
  configureEpisode: (id: string, body: { expected_revision: number; ceiling: number; flow_project: string; model: string; allow_copy: boolean; required_lines: string[] }) =>
    request<EpisodeView>("PUT", `/api/projects/${enc(id)}/episode/config`, body),
  decideEpisode: (id: string, expected_revision: number, gate: string, note: string, acknowledged_junctions: string[] = []) =>
    request<EpisodeView>("POST", `/api/projects/${enc(id)}/episode/decision`, { expected_revision, gate, note, acknowledged_junctions }),
  diagnostics: () => request<Diagnostics>("GET", "/api/diagnostics"),
  services: () => request<ServicesView>("GET", "/api/servicos"),
  restartServices: () => request<RestartStarted>("POST", "/api/servicos/religar"),
  publicationQueue: () => request<PublicationQueue>("GET", "/api/publicacao"),
  publication: (id: string) => request<PublicationView>("GET", `/api/projects/${enc(id)}/publicacao`),
  publicationDraft: (id: string) => request<PublicationSuggestion>("GET", `/api/projects/${enc(id)}/publicacao/draft`),
  savePublication: (id: string, revision: number, draft: PublicationDraft) =>
    request<PublicationView>("PUT", `/api/projects/${enc(id)}/publicacao`, { expected_revision: revision, draft }),
  readyPublication: (id: string, revision: number) =>
    request<PublicationView>("POST", `/api/projects/${enc(id)}/publicacao/pronto`, { expected_revision: revision }),
  postedPublication: (id: string, revision: number, url: string, postedAt: string, complete = false) =>
    request<PublicationView>(complete ? "PATCH" : "POST", `/api/projects/${enc(id)}/publicacao/postado`, { expected_revision: revision, url, posted_at: postedAt }),
  addPublicationReading: (id: string, body: PublicationReadingBody) =>
    request<PublicationView>("POST", `/api/projects/${enc(id)}/publicacao/leituras`, body),
  openPublicationFolder: (id: string) =>
    request<{ folder: string }>("POST", `/api/projects/${enc(id)}/publicacao/pasta`),
  // Para aprovar (T38, T42): lista; a decisão usa as rotas de cada item (decide, decideInfluencerProfile).
  pendingDecisions: () => request<PendingDecisions>("GET", "/api/para-aprovar"),
  autonomy: () => request<AutonomyView>("GET", "/api/autonomia"),
  grantDelegation: (body: DelegationGrant) => request<Delegation>("POST", "/api/autonomia", body),
  revokeDelegation: (id: string) => request<Delegation>("POST", `/api/autonomia/${enc(id)}/revogar`, {}),
  agentDailySummary: () => request<AgentDailySummary>("GET", "/api/autonomia/resumo"),
  undoAgentDecision: (id: string) => request("POST", `/api/autonomia/decisoes/${enc(id)}/desfazer`, {}),
  // Agenda da semana (T36-R1): vagas por dia; “agendado” = a pessoa agendou no TikTok Studio. Nada é enviado.
  publicationAgenda: () => request<PublicationAgenda>("GET", "/api/publicacao/agenda"),
  fillPublicationAgenda: () => request<PublicationAgenda>("POST", "/api/publicacao/agenda/preencher", {}),
  planPublicationSlot: (id: string, revision: number, plannedDate: string, plannedTime: string) =>
    request<PublicationSlot>("PUT", `/api/projects/${enc(id)}/publicacao/vaga`, { expected_revision: revision, planned_date: plannedDate, planned_time: plannedTime }),
  schedulePublicationSlot: (id: string, revision: number) =>
    request<PublicationSlot>("POST", `/api/projects/${enc(id)}/publicacao/vaga/agendado`, { expected_revision: revision }),
  cancelPublicationSlot: (id: string, revision: number) =>
    request<PublicationSlot>("POST", `/api/projects/${enc(id)}/publicacao/vaga/cancelar`, { expected_revision: revision }),

  listProjects: () => request<ProjectSummary[]>("GET", "/api/projects"),
  createProject: (data: { name: string; language: string; aspect_ratio: string }) =>
    request<ProjectSummary>("POST", "/api/projects", data),
  getProject: (projectId: string) => request<Workspace>("GET", `/api/projects/${encodeURIComponent(projectId)}`),
  updateProject: (projectId: string, expectedRevision: number, patch: { name?: string; speech_rate?: number }) =>
    request<ProjectSummary>("PATCH", `/api/projects/${encodeURIComponent(projectId)}`, {
      expected_revision: expectedRevision,
      patch,
    }),
  projectHistory: (projectId: string) =>
    request<HistoryEntry[]>("GET", `/api/projects/${encodeURIComponent(projectId)}/history`),

  listPackages: () => request<PackageView[]>("GET", "/api/packages"),
  importPilot: (data: {
    package_id: string;
    mode: "copy" | "link";
    name?: string;
    allow_duplicate?: boolean;
    target_project_id?: string;
  }) => request<ImportResult>("POST", "/api/imports/pilot", data),

  updateBlock: (blockId: string, expectedRevision: number, patch: BlockPatch) =>
    request<BlockView>("PATCH", `/api/blocks/${encodeURIComponent(blockId)}`, {
      expected_revision: expectedRevision,
      patch,
    }),
  splitBlock: (blockId: string, expectedRevision: number, atUs: number) =>
    request<{ first: BlockView; second: BlockView }>("POST", `/api/blocks/${encodeURIComponent(blockId)}/split`, {
      expected_revision: expectedRevision,
      at_us: atUs,
    }),
  mergeWithNext: (blockId: string, expectedRevision: number, nextBlockId: string, nextExpectedRevision: number) =>
    request<BlockView>("POST", `/api/blocks/${encodeURIComponent(blockId)}/merge-next`, {
      expected_revision: expectedRevision,
      next_block_id: nextBlockId,
      next_expected_revision: nextExpectedRevision,
    }),
  blockRevisions: (blockId: string) =>
    request<RevisionEntry[]>("GET", `/api/blocks/${encodeURIComponent(blockId)}/revisions`),

  updateSegment: (segmentId: string, expectedRevision: number, patch: SegmentPatch) =>
    request<SegmentView>("PATCH", `/api/segments/${encodeURIComponent(segmentId)}`, {
      expected_revision: expectedRevision,
      patch,
    }),
  createSegment: (
    projectId: string,
    data: { expected_transcript_revision: number; start_us: number; end_us: number; text: string; speaker_label?: string },
  ) => request<SegmentView>("POST", `/api/projects/${encodeURIComponent(projectId)}/segments`, data),
  deleteSegment: (segmentId: string, expectedRevision: number) =>
    request<void>(
      "DELETE",
      `/api/segments/${encodeURIComponent(segmentId)}?expected_revision=${encodeURIComponent(String(expectedRevision))}`,
    ),
  segmentRevisions: (segmentId: string) =>
    request<RevisionEntry[]>("GET", `/api/segments/${encodeURIComponent(segmentId)}/revisions`),

  decide: (data: {
    subject_type: SubjectType;
    subject_id: string;
    subject_revision: number;
    decision: Decision;
    note?: string;
  }) => request<DecisionResult>("POST", "/api/approvals", data),

  createCompatCopy: (mediaId: string, format: CompatFormat, reason: Record<string, unknown>) =>
    request<CompatCopyResult>("POST", `/api/media/${encodeURIComponent(mediaId)}/compat-copy`, { format, reason }),

  // ---------------------------------------------------------------- biblioteca
  adaptationOverview: (projectId: string) =>
    request<AdaptationOverview>("GET", `/api/projects/${enc(projectId)}/adaptation/overview`),
  adaptation: (projectId: string) => request<BlockAdaptation[]>("GET", `/api/projects/${enc(projectId)}/adaptation`),
  getLibrary: (projectId: string) => request<LibraryView>("GET", `/api/projects/${enc(projectId)}/library`),
  createEntity: (
    projectId: string,
    data: { kind: EntityKind; name: string; identity_spec?: string; style_spec?: string; notes?: string },
  ) => request<EntityView>("POST", `/api/projects/${enc(projectId)}/library/entities`, data),
  updateEntity: (entityId: string, expectedRevision: number, patch: EntityPatch) =>
    request<EntityView>("PATCH", `/api/library/entities/${enc(entityId)}`, { expected_revision: expectedRevision, patch }),
  deleteEntity: (entityId: string, expectedRevision: number) =>
    request<void>("DELETE", `/api/library/entities/${enc(entityId)}?expected_revision=${expectedRevision}`),
  entityRevisions: (entityId: string) => request<RevisionEntry[]>("GET", `/api/library/entities/${enc(entityId)}/revisions`),

  addVariant: (entityId: string, data: { name: string; variant_spec?: string; notes?: string }) =>
    request<VariantView>("POST", `/api/library/entities/${enc(entityId)}/variants`, data),
  updateVariant: (variantId: string, expectedRevision: number, patch: VariantPatch) =>
    request<VariantView>("PATCH", `/api/library/variants/${enc(variantId)}`, { expected_revision: expectedRevision, patch }),
  deleteVariant: (variantId: string, expectedRevision: number) =>
    request<void>("DELETE", `/api/library/variants/${enc(variantId)}?expected_revision=${expectedRevision}`),
  variantRevisions: (variantId: string) => request<RevisionEntry[]>("GET", `/api/library/variants/${enc(variantId)}/revisions`),

  uploadImage: (projectId: string, file: Blob, fileName?: string) =>
    request<UploadResult>("POST", `/api/projects/${enc(projectId)}/library/uploads`, undefined, {
      raw: file,
      contentType: file.type || "application/octet-stream",
      fileName,
    }),
  attachReference: (entityId: string, data: { asset_id: string; variant_id?: string | null; caption?: string }) =>
    request<ReferenceView>("POST", `/api/library/entities/${enc(entityId)}/references`, data),
  updateReference: (referenceId: string, expectedRevision: number, patch: ReferencePatch) =>
    request<ReferenceView>("PATCH", `/api/library/references/${enc(referenceId)}`, { expected_revision: expectedRevision, patch }),
  detachReference: (referenceId: string, expectedRevision: number) =>
    request<void>("DELETE", `/api/library/references/${enc(referenceId)}?expected_revision=${expectedRevision}`),
  referenceRevisions: (referenceId: string) =>
    request<RevisionEntry[]>("GET", `/api/library/references/${enc(referenceId)}/revisions`),

  setBlockCast: (blockId: string, links: CastLink[]) => request<BlockCast>("PUT", `/api/blocks/${enc(blockId)}/cast`, { links }),
  setEntityBlocks: (entityId: string, blocks: { block_id: string; variant_id?: string | null }[]) =>
    request<EntityView>("PUT", `/api/library/entities/${enc(entityId)}/blocks`, { blocks }),

  pilotSuggestions: (projectId: string) =>
    request<PilotSuggestionsView>("GET", `/api/projects/${enc(projectId)}/library/suggestions`),
  applySuggestions: (projectId: string, keys: string[], linkBlocks: boolean) =>
    request<SuggestionsApplied>("POST", `/api/projects/${enc(projectId)}/library/suggestions`, { keys, link_blocks: linkBlocks }),

  // ---------------------------------------------------------------- prompts
  promptsBoard: (projectId: string) => request<PromptsBoard>("GET", `/api/projects/${enc(projectId)}/prompts`),
  createPrompt: (blockId: string, data: { expected_block_revision: number; entity_versions: CastVersionRef[]; fields?: PromptFieldsPatch }) =>
    request<PromptView>("POST", `/api/blocks/${enc(blockId)}/prompt`, data),
  getPrompt: (promptId: string) => request<PromptView>("GET", `/api/prompts/${enc(promptId)}`),
  updatePrompt: (promptId: string, expectedRevision: number, patch: PromptFieldsPatch) =>
    request<PromptView>("PATCH", `/api/prompts/${enc(promptId)}`, { expected_revision: expectedRevision, patch }),
  refreshPrompt: (
    promptId: string,
    data: { expected_revision: number; expected_block_revision: number; entity_versions: CastVersionRef[]; mode: "keep_fields" | "regenerate" },
  ) => request<PromptView>("POST", `/api/prompts/${enc(promptId)}/refresh`, data),
  setFlowReferences: (promptId: string, expectedRevision: number, referenceIds: string[] | null) =>
    request<PromptView>("PUT", `/api/prompts/${enc(promptId)}/flow-references`, {
      expected_revision: expectedRevision,
      reference_ids: referenceIds,
    }),
  setVideoReferences: (promptId: string, expectedRevision: number, referenceIds: string[]) =>
    request<PromptView>("PUT", `/api/prompts/${enc(promptId)}/video-references`, {
      expected_revision: expectedRevision,
      reference_ids: referenceIds,
    }),
  applyDefaultVideoReferences: (promptId: string, expectedRevision: number, model: string) =>
    request<PromptView>("POST", `/api/prompts/${enc(promptId)}/video-references/default`, {
      expected_revision: expectedRevision,
      model,
    }),
  listFlowMedia: (projectId: string, sha256?: string) =>
    request<FlowMedia[]>("GET", `/api/projects/${enc(projectId)}/flow-media${sha256 ? `?sha256=${enc(sha256)}` : ""}`),
  authoredScript: (projectId: string) => request<AuthoredScriptView>("GET", `/api/projects/${enc(projectId)}/authored-script`),
  proposeAuthoredScript: (projectId: string, body: AuthoredScriptProposeBody) =>
    request<AuthoredScriptView>("POST", `/api/projects/${enc(projectId)}/authored-script`, body),
  decideAuthoredScript: (projectId: string, body: { expected_revision: number; decision: "approved" | "rejected"; note?: string | null }) =>
    request<AuthoredScriptView>("POST", `/api/projects/${enc(projectId)}/authored-script/decision`, body),
  storySynopsis: (projectId: string) => request<StorySynopsisView>("GET", `/api/projects/${enc(projectId)}/story-synopsis`),
  proposeStorySynopsis: (projectId: string, body: { expected_revision: number; logline: string; synopsis: string; source_map: SynopsisExcerpt[]; note?: string | null }) =>
    request<StorySynopsisView>("POST", `/api/projects/${enc(projectId)}/story-synopsis`, body),
  decideStorySynopsis: (projectId: string, body: { expected_revision: number; decision: "approved" | "rejected"; note?: string | null }) =>
    request<StorySynopsisView>("POST", `/api/projects/${enc(projectId)}/story-synopsis/decision`, body),
  dramaticProfile: (entityId: string) => request<DramaticProfileView>("GET", `/api/library/entities/${enc(entityId)}/dramatic-profile`),
  proposeDramaticProfile: (entityId: string, body: ProfileProposeBody) =>
    request<DramaticProfileView>("POST", `/api/library/entities/${enc(entityId)}/dramatic-profile`, body),
  decideDramaticProfile: (entityId: string, body: { expected_revision: number; decision: "approved" | "rejected"; note?: string | null }) =>
    request<DramaticProfileView>("POST", `/api/library/entities/${enc(entityId)}/dramatic-profile/decision`, body),
  // Influencer (F2-26, MVP1): ficha, banco de movimentos e rascunho de post. Nada é enviado nem posto em fila.
  influencers: (projectId: string) => request<InfluencerListView>("GET", `/api/projects/${enc(projectId)}/influencers`),
  agentRequests: (targetId: string) => request<AgentRequest[]>("GET", `/api/agent-requests?target_id=${enc(targetId)}`),
  createAgentRequest: (body: { target_id: string; type?: AgentRequest["type"]; instruction?: string; reference_id?: string; source_project_id?: string; source?: "scene" | "assembly" }) =>
    request<AgentRequest>("POST", "/api/agent-requests", body),
  cancelAgentRequest: (requestId: string) => request<AgentRequest>("POST", `/api/agent-requests/${enc(requestId)}/cancel`),
  videoReviews: (targetId: string, source: "scene" | "assembly") =>
    request<VideoReview[]>("GET", `/api/video-reviews/${enc(targetId)}?source=${source}`),
  /** P12: imagem já carregada vira item em rascunho com pedido ao agente para preencher os campos. */
  createEntityFromImage: (projectId: string, body: { asset_id: string; kind: EntityKind; instruction?: string }) =>
    request<{ entity: EntityView; request: AgentRequest }>("POST", `/api/projects/${enc(projectId)}/library/from-image`, body),
  influencerProfile: (entityId: string) => request<InfluencerProfileView>("GET", `/api/library/entities/${enc(entityId)}/influencer`),
  saveInfluencerProfile: (entityId: string, body: InfluencerProfileSaveBody) =>
    request<InfluencerProfileView>("POST", `/api/library/entities/${enc(entityId)}/influencer`, body),
  decideInfluencerProfile: (entityId: string, body: { expected_revision: number; decision: "approved" | "rejected"; note?: string | null }) =>
    request<InfluencerProfileView>("POST", `/api/library/entities/${enc(entityId)}/influencer/decision`, body),
  influencerMotions: (projectId: string) => request<MotionView[]>("GET", `/api/projects/${enc(projectId)}/influencer-motions`),
  importInfluencerMotion: (projectId: string, file: File, params: MotionImportParams) => {
    const query = new URLSearchParams({
      titulo: params.title,
      tipo: params.kind,
      direitos: params.rights,
      origem: params.origin,
      quem: params.performer,
      licenca: params.rightsNote,
      arquivo: file.name,
    });
    return request<MotionView>("POST", `/api/projects/${enc(projectId)}/influencer-motions?${query.toString()}`, undefined, {
      raw: file,
      contentType: "application/octet-stream",
    });
  },
  /** Link público: o vTower baixa (com os cookies dele) e o vídeo entra como referência de terceiro. */
  importInfluencerMotionLink: (projectId: string, body: { url: string; title: string; kind: MotionKind }) =>
    request<MotionView>("POST", `/api/projects/${enc(projectId)}/influencer-motions/link`, body),
  /** Corte 9:16 na pessoa (heurístico ou centro horizontal indicado); original preservado. */
  cropInfluencerMotionVertical: (motionId: string, centerX?: number) => request<MotionView>("POST", `/api/influencer-motions/${enc(motionId)}/vertical${centerX === undefined ? "" : `?center_x=${centerX}`}`),
  /** Origem e receita dos vídeos do banco que vieram do conjunto Fenaky ou do Pexels. */
  influencerMotionReferences: (projectId: string) =>
    request<MotionReference[]>("GET", `/api/projects/${enc(projectId)}/influencer-motions/references`),
  /** Importa o conjunto Fenaky (vídeos + receitas); rodar de novo não duplica. */
  importFenakyMotions: (projectId: string) => request<FenakyImportResult>("POST", `/api/projects/${enc(projectId)}/influencer-motions/fenaky`),
  /** Busca no Pexels; sem chave, devolve `configured: false` e onde pôr a chave. */
  searchPexelsMotions: (query: string, page = 1) =>
    request<PexelsSearch>("GET", `/api/influencer-motions/pexels?${new URLSearchParams({ q: query, page: String(page) }).toString()}`),
  importPexelsMotion: (projectId: string, body: { video_id: number; kind: MotionKind }) =>
    request<MotionView>("POST", `/api/projects/${enc(projectId)}/influencer-motions/pexels`, body),
  updateInfluencerMotion: (motionId: string, body: MotionPatchBody) =>
    request<MotionView>("PATCH", `/api/influencer-motions/${enc(motionId)}`, body),
  influencerPosts: (projectId: string) => request<InfluencerPostView[]>("GET", `/api/projects/${enc(projectId)}/influencer-posts`),
  saveInfluencerPost: (projectId: string, postId: string | null, body: InfluencerPostBody) =>
    postId
      ? request<InfluencerPostView>("PUT", `/api/projects/${enc(projectId)}/influencer-posts/${enc(postId)}`, body)
      : request<InfluencerPostView>("POST", `/api/projects/${enc(projectId)}/influencer-posts`, body),
  // Área Influencers (T40): leitura de todos os projetos e o “Novo vídeo” (rascunho criado sozinho + pedido proposto).
  influencerHub: () => request<InfluencerHub>("GET", "/api/influencers"),
  createInfluencerVideo: (projectId: string, body: InfluencerVideoBody) =>
    request<SwapRequest>("POST", `/api/projects/${enc(projectId)}/influencer-videos`, body),
  personSwap: (id: string) => request<SwapRequest>("GET", `/api/influencer-swaps/${enc(id)}`),
  // Edição profissional (F2-27): plano por revisões, trilhas locais, MP4 editado e revisão de 7 itens. Nada é publicado.
  editing: (projectId: string) => request<EditingView>("GET", `/api/projects/${enc(projectId)}/editing`),
  editingDraft: (projectId: string, sourceId?: string) =>
    request<EditDraft>("GET", `/api/projects/${enc(projectId)}/editing/draft${sourceId ? `?fonte=${enc(sourceId)}` : ""}`),
  saveEditPlan: (projectId: string, expectedRevision: number, plan: EditPlan, note?: string | null) =>
    request<EditingView>("PUT", `/api/projects/${enc(projectId)}/editing/plan`, { expected_revision: expectedRevision, plan, note: note ?? null }),
  importEditTrack: (projectId: string, file: File, params: { name: string; origin: string; series: boolean }) => {
    const query = new URLSearchParams({ nome: params.name, origem: params.origin, serie: String(params.series), arquivo: file.name });
    return request<EditTrack>("POST", `/api/projects/${enc(projectId)}/editing/tracks?${query.toString()}`, undefined, {
      raw: file,
      contentType: "application/octet-stream",
    });
  },
  startEditRender: (projectId: string, expectedRevision: number) =>
    request<{ job_id: string; reused: boolean }>("POST", `/api/projects/${enc(projectId)}/editing/renders`, { expected_revision: expectedRevision }),
  reviewEditRender: (renderId: string, body: { items: { key: number; ok: boolean | null; note?: string | null }[]; ready: boolean; note?: string | null }) =>
    request<EditRender>("POST", `/api/edit-renders/${enc(renderId)}/review`, body),
  flowOccurrences: (projectId: string) => request<FlowOccurrencesView>("GET", `/api/projects/${enc(projectId)}/flow-occurrences`),
  setFlowMediaPreferred: (mediaId: string, note?: string) =>
    request<FlowMedia>("POST", `/api/flow-media/${enc(mediaId)}/preferida`, { note: note ?? null }),
  setEssentials: (promptId: string, expectedRevision: number, entityIds: string[]) =>
    request<PromptView>("PUT", `/api/prompts/${enc(promptId)}/essentials`, {
      expected_revision: expectedRevision,
      entity_ids: entityIds,
    }),
  flowCapabilities: () => request<FlowCapability[]>("GET", "/api/flow/capabilities"),
  promptRevisions: (promptId: string) => request<PromptRevisionEntry[]>("GET", `/api/prompts/${enc(promptId)}/revisions`),

  importProposal: (projectId: string, file: Blob, fileName?: string) =>
    request<ProposalImportResult>("POST", `/api/projects/${enc(projectId)}/prompt-proposals`, undefined, {
      raw: file,
      contentType: "application/json",
      fileName,
    }),
  listProposals: (projectId: string, status?: ProposalStatus) =>
    request<ProposalView[]>(
      "GET",
      `/api/projects/${enc(projectId)}/prompt-proposals${status ? `?status=${status}` : ""}`,
    ),
  acceptProposal: (proposalId: string, expectedPromptRevision: number, fields: PromptField[]) =>
    request<PromptView>("POST", `/api/prompt-proposals/${enc(proposalId)}/accept`, {
      expected_prompt_revision: expectedPromptRevision,
      fields,
    }),
  discardProposal: (proposalId: string) => request<ProposalView>("POST", `/api/prompt-proposals/${enc(proposalId)}/discard`),

  // ---------------------------------------------------------------- etapa 3: tarefas, ferramentas e análise
  tools: (refresh = false) => request<LocalToolsReport>("GET", `/api/tools${refresh ? "?atualizar=true" : ""}`),
  listJobs: (options: { projectId?: string; kinds?: string[]; limit?: number } = {}) => {
    const params = new URLSearchParams();
    if (options.projectId) params.set("project_id", options.projectId);
    for (const kind of options.kinds ?? []) params.append("tipo", kind);
    if (options.limit) params.set("limite", String(options.limit));
    const query = params.toString();
    return request<JobView[]>("GET", `/api/jobs${query ? `?${query}` : ""}`);
  },
  getJob: (jobId: string) => request<JobView>("GET", `/api/jobs/${enc(jobId)}`),
  cancelJob: (jobId: string) => request<JobView>("POST", `/api/jobs/${enc(jobId)}/cancel`),
  retryJob: (jobId: string) => request<JobView>("POST", `/api/jobs/${enc(jobId)}/retry`),
  importUrl: (data: { url: string; name?: string; language?: string; allow_duplicate?: boolean; analysis?: AnalysisParams }) =>
    request<JobView>("POST", "/api/imports/url", data),
  analyzeProject: (projectId: string, analysis: AnalysisParams, force = false) =>
    request<JobView>("POST", `/api/projects/${enc(projectId)}/analyses`, { analysis, force }),
  listAnalyses: (projectId: string) => request<AnalysisRunSummary[]>("GET", `/api/projects/${enc(projectId)}/analyses`),
  getAnalysis: (runId: string) => request<AnalysisRunView>("GET", `/api/analyses/${enc(runId)}`),
  adoptFrames: (runId: string, frameIds: string[]) =>
    request<AnalysisRunView>("POST", `/api/analyses/${enc(runId)}/frames/adopt`, { frame_ids: frameIds }),
  analysisReport: (projectId: string) => request<AnalysisReport>("GET", `/api/projects/${enc(projectId)}/analysis-report`),
  // Anotações de sons: camada separada das falas.
  listSounds: (projectId: string) => request<SoundAnnotation[]>("GET", `/api/projects/${enc(projectId)}/sounds`),
  createSound: (projectId: string, data: { start_us: number; end_us: number; kind: Exclude<SoundKind, "unknown">; note?: string }) =>
    request<SoundAnnotation>("POST", `/api/projects/${enc(projectId)}/sounds`, data),
  updateSound: (soundId: string, expectedRevision: number, patch: SoundPatch) =>
    request<SoundAnnotation>("PATCH", `/api/sounds/${enc(soundId)}`, { expected_revision: expectedRevision, patch }),
  deleteSound: (soundId: string, expectedRevision: number) =>
    request<void>("DELETE", `/api/sounds/${enc(soundId)}?expected_revision=${expectedRevision}`),
  suggestSounds: (runId: string) => request<SoundSuggestionsResult>("POST", `/api/analyses/${enc(runId)}/sounds/suggest`),
  // Produção (etapa 5): pacote para gerar no Flow e resultados importados. Nada aqui gera mídia.
  listFlowExports: (projectId: string) => request<FlowExport[]>("GET", `/api/projects/${enc(projectId)}/flow/exports`),
  decideDoubt: (promptId: string, data: { doubt_key: string; decision: "resolvida" | "assumida"; note?: string | null }) =>
    request<PromptView>("POST", `/api/prompts/${enc(promptId)}/doubts`, data),
  decideDuration: (
    promptId: string,
    data: { strategy: "adaptar" | "dividir"; expected_planned_us: number; expected_scene_us: number; note?: string | null },
  ) => request<PromptView>("POST", `/api/prompts/${enc(promptId)}/duration-decision`, data),
  createFlowExport: (
    projectId: string,
    data: {
      media_kind: MediaKind;
      block_ids?: string[] | null;
      model?: string | null;
      mode?: FlowExportMode;
      duration_strategies?: Record<string, "adaptar" | "dividir">;
      requirements?: TaskRequirements | null;
      /** Pacote de QUADRO da cena (só imagem): início ou fim. */
      frame?: FrameSlot | null;
      /** Vídeo: Elementos (padrão) ou Frames — escolhido na Área da Cena para o próximo pacote. */
      video_mode?: VideoMode | null;
    },
  ) =>
    request<FlowExport>("POST", `/api/projects/${enc(projectId)}/flow/exports`, data),
  listResults: (projectId: string) => request<GenerationResult[]>("GET", `/api/projects/${enc(projectId)}/flow/results`),
  // Leitura narrativa (página História): o agente propõe; aceitar registra quem decidiu (usuário ou agente).
  narrative: (projectId: string) => request<NarrativeView>("GET", `/api/projects/${enc(projectId)}/narrative`),
  pipeline: (projectId: string) => request<PipelineView>("GET", `/api/projects/${enc(projectId)}/pipeline`),
  deriveProject: (projectId: string, name: string) =>
    request<DeriveResult>("POST", `/api/projects/${enc(projectId)}/derive`, { name }),
  adaptationRoles: (projectId: string) => request<AdaptationView>("GET", `/api/projects/${enc(projectId)}/adaptation/roles`),
  decideRole: (projectId: string, body: RoleDecisionBody) =>
    request<AdaptationRole>("POST", `/api/projects/${enc(projectId)}/adaptation/roles`, body),
  setGlossary: (projectId: string, entries: { original: string; replacement: string; note: string }[]) =>
    request<AdaptationView["glossary"]>("PUT", `/api/projects/${enc(projectId)}/adaptation/glossary`, { entries }),
  libraryCatalog: (excludeProjectId?: string) =>
    request<CatalogItem[]>("GET", `/api/library/catalog${excludeProjectId ? `?exclude=${enc(excludeProjectId)}` : ""}`),
  runPipeline: (projectId: string, body: PipelineRunBody) =>
    request<PipelineRunResult>("POST", `/api/projects/${enc(projectId)}/pipeline/run`, body),
  pipelineRuns: (projectId: string) => request<PipelineRunEntry[]>("GET", `/api/projects/${enc(projectId)}/pipeline/runs`),
  // Rever a decisão sobre a imagem principal de uma aparência (vale para todas as cenas que a usam).
  decideAppearanceReference: (projectId: string, body: { entity_id: string; variant_id: string; decision: AppearanceChoice; note?: string | null }) =>
    request<AppearanceSupportRecord>("POST", `/api/projects/${enc(projectId)}/appearance-references`, body),
  importNarrative: (projectId: string, file: File) =>
    request<{ proposal: NarrativeProposal; created: boolean }>("POST", `/api/projects/${enc(projectId)}/narrative/proposals`, undefined, {
      raw: file,
      contentType: "application/octet-stream",
      fileName: file.name,
    }),
  acceptNarrative: (
    proposalId: string,
    data: {
      block_ids?: string[] | null;
      include_context?: boolean;
      context_changes?: string[] | null;
      context_base?: string | null;
      confirm_old_version?: boolean;
    },
  ) =>
    request<NarrativeProposal>("POST", `/api/narrative-proposals/${enc(proposalId)}/accept`, data),
  discardNarrative: (proposalId: string, reason?: string) =>
    request<NarrativeProposal>("POST", `/api/narrative-proposals/${enc(proposalId)}/discard`, reason ? { reason } : undefined),
  reviewer: () => request<ReviewerIdentity>("GET", "/api/reviewer"),
  analysisPackages: (projectId: string) => request<AnalysisPackage[]>("GET", `/api/projects/${enc(projectId)}/analysis-packages`),
  createAnalysisPackage: (projectId: string, blockIds: string[]) =>
    request<AnalysisPackage>("POST", `/api/projects/${enc(projectId)}/analysis-packages`, { block_ids: blockIds }),
  narrativeTitles: (projectId: string) => request<TitleProposal[]>("GET", `/api/projects/${enc(projectId)}/narrative/titles`),
  applyNarrativeTitles: (projectId: string, items: { block_id: string; expected_revision: number; title: string }[]) =>
    request<TitlesApplyResult>("POST", `/api/projects/${enc(projectId)}/narrative/titles/apply`, { items }),
  proposePromptsFromReading: (projectId: string, blockIds?: string[]) =>
    request<ReadingPromptsResult>("POST", `/api/projects/${enc(projectId)}/narrative/prompt-proposals`, { block_ids: blockIds ?? null }),
  reviewSet: (projectId: string, blockIds: string[]) =>
    request<ReviewSetView>("GET", `/api/projects/${enc(projectId)}/review-set?blocks=${blockIds.map(enc).join(",")}`),
  approveReviewSet: (projectId: string, blockIds: string[], items: { subject_type: string; subject_id: string; revision: number }[], note?: string | null) =>
    request<ReviewSetResult>("POST", `/api/projects/${enc(projectId)}/review-set/approve`, { block_ids: blockIds, items, ...(note ? { note } : {}) }),
  libraryPlan: (projectId: string) => request<LibraryPlan>("GET", `/api/projects/${enc(projectId)}/narrative/library-plan`),
  applyLibraryPlan: (projectId: string, data: { reading_version: string; choices: { key: string; action: PlanAction; entity_id?: string | null }[] }) =>
    request<LibraryApplyResult>("POST", `/api/projects/${enc(projectId)}/narrative/library-apply`, data),
  // Imagens de referência da Biblioteca: prompt de imagem pela ficha aprovada, pacote para gerar no Flow e importação.
  assetPrompts: (projectId: string) => request<AssetPromptsView>("GET", `/api/projects/${enc(projectId)}/asset-prompts`),
  listAssetExports: (projectId: string) => request<AssetExportView[]>("GET", `/api/projects/${enc(projectId)}/asset-exports`),
  createAssetExport: (
    projectId: string,
    data: {
      art_direction: string;
      items: { entity_id: string; variant_id?: string | null; support_reference_ids?: string[] | null; preset?: AssetPreset | null }[];
      requirements?: TaskRequirements | null;
    },
  ) => request<AssetExportView>("POST", `/api/projects/${enc(projectId)}/asset-exports`, data),
  /** ``link``: sem o prefixo no nome, o item escolhido na importação (código do pacote de imagens e item). */
  importAssetResult: (projectId: string, file: File, model?: string, link?: { package: string; item: string }) =>
    request<AssetImportResult>("POST", `/api/projects/${enc(projectId)}/asset-results`, undefined, {
      raw: file,
      contentType: "application/octet-stream",
      fileName: file.name,
      headers: {
        ...(model ? { "X-Modelo-Geracao": encodeURIComponent(model) } : {}),
        ...(link ? { "X-Pacote": link.package, "X-Item": link.item } : {}),
      },
    }),
  /** ``link``: sem o prefixo no nome, o item escolhido na importação (id do pacote de vídeo e item). */
  importResult: (projectId: string, file: File, link?: { exportId: string; item: string }) =>
    request<{ result: GenerationResult; created: boolean }>("POST", `/api/projects/${enc(projectId)}/flow/results`, undefined, {
      raw: file,
      contentType: "application/octet-stream",
      fileName: file.name,
      headers: link ? { "X-Pacote-Id": link.exportId, "X-Item": link.item } : undefined,
    }),
  listAssetResults: (projectId: string) => request<ImageResult[]>("GET", `/api/projects/${enc(projectId)}/asset-results`),
  setAssetReceipt: (resultId: string, body: ReceiptBody) =>
    request<ImageResult>("PUT", `/api/asset-results/${enc(resultId)}/receipt`, body),
  reviewAssetResult: (resultId: string, body: { expected_revision: number; decision: "approved" | "provisional" | "rejected"; criteria?: CriteriaBody; note?: string | null }) =>
    request<ImageResult>("POST", `/api/asset-results/${enc(resultId)}/review`, body),
  setResultReceipt: (resultId: string, body: ReceiptBody) =>
    request<GenerationResult>("PUT", `/api/flow-results/${enc(resultId)}/receipt`, body),
  /** Recibo em JSON ao lado do arquivo: conferido; nunca aprova. */
  applyReceiptDocument: (projectId: string, file: File) =>
    request<{ media_kind: "image" | "video"; result_id: string; message: string }>("POST", `/api/projects/${enc(projectId)}/receipts`, undefined, {
      raw: file,
      contentType: "application/json",
    }),
  // Fila do Flow pela extensão vinculada: o estúdio só organiza; quem envia é a extensão, depois de "Iniciar".
  bridgeStatus: () => request<BridgeStatus>("GET", "/api/flow-ponte"),
  flowInspections: () => request<FlowInspection[]>("GET", "/api/flow-inspecoes"),
  assetQueueCurrent: (projectId: string) => request<AssetRunView | null>("GET", `/api/projects/${enc(projectId)}/fila-pacote`),
  assetQueueList: (projectId: string) => request<AssetRunView[]>("GET", `/api/projects/${enc(projectId)}/filas-pacote`),
  assetQueueGet: (runId: string) => request<AssetRunView>("GET", `/api/filas-pacote/${enc(runId)}`),
  assetQueueCreate: (projectId: string, data: { export_id: string; item_codes: string[]; max_attempts: number; expected: FlowSettings; source?: QueueSource }) =>
    request<AssetRunView>("POST", `/api/projects/${enc(projectId)}/fila-pacote`, data),
  assetQueueAction: (
    runId: string,
    data: { action: "start" | "pause" | "stop" | "leave"; expected_revision: number; confirm_spend?: boolean; flow_project?: string | null; allow_copy?: boolean },
  ) => request<AssetRunView>("POST", `/api/filas-pacote/${enc(runId)}/acao`, data),
  /** Vez global do Flow (todos os projetos): a fila ativa agora e as que aguardam. */
  flowTurn: () => request<FlowTurnOverview>("GET", "/api/flow-vez"),
  flowDashboard: () => request<FlowDashboard>("GET", "/api/flow-painel"),
  assetQueueItemAction: (
    runId: string,
    itemId: string,
    data: { action: AssetItemActionKind | "note"; expected_revision: number; note?: string; index?: number; term?: string },
  ) =>
    request<AssetRunView>("POST", `/api/filas-pacote/${enc(runId)}/itens/${enc(itemId)}/acao`, data),
  bridgePairingCode: () => request<PairingCode>("POST", "/api/flow-ponte/codigo"),
  bridgeRevoke: (linkId: string) => request<void>("DELETE", `/api/flow-ponte/vinculos/${enc(linkId)}`),
  bridgeSetRole: (linkId: string, role: LinkRole, label?: string) =>
    request<void>("PUT", `/api/flow-ponte/vinculos/${enc(linkId)}/papel`, { role, ...(label ? { label } : {}) }),
  bridgeApprove: (requestId: string) => request<unknown>("POST", `/api/flow-ponte/pedidos/${enc(requestId)}/autorizar`),
  bridgeDeny: (requestId: string) => request<void>("POST", `/api/flow-ponte/pedidos/${enc(requestId)}/recusar`),
  queuePreflight: (projectId: string, blockIds: string[]) =>
    request<PreflightItem[]>("POST", `/api/projects/${enc(projectId)}/flow-fila/conferencia`, { block_ids: blockIds }),
  createQueue: (projectId: string, blockIds: string[], maxAttempts: number) =>
    request<QueueRun>("POST", `/api/projects/${enc(projectId)}/flow-fila`, { block_ids: blockIds, max_attempts: maxAttempts }),
  currentQueue: (projectId: string) => request<QueueRun | null>("GET", `/api/projects/${enc(projectId)}/flow-fila`),
  queueAction: (
    runId: string,
    expectedRevision: number,
    action: "start" | "pause" | "stop",
    confirmSpend = false,
    target?: { transport: QueueTransport; flow_project: string },
  ) =>
    request<QueueRun>("POST", `/api/flow-filas/${enc(runId)}/acao`, {
      action,
      expected_revision: expectedRevision,
      confirm_spend: confirmSpend,
      ...(target ?? {}),
    }),
  queueItemAction: (runId: string, itemId: string, expectedRevision: number, action: QueueItemAction) =>
    request<QueueRun>("POST", `/api/flow-filas/${enc(runId)}/itens/${enc(itemId)}/acao`, {
      action,
      expected_revision: expectedRevision,
    }),
  // Playwright CDP (sem extensão): automação do Flow via Chrome DevTools Protocol.
  playwrightStatus: () => request<PlaywrightStatus>("GET", "/api/flow-playwright/status"),
  playwrightStart: () => request<PlaywrightStatus>("POST", "/api/flow-playwright/start"),
  playwrightStop: () => request<void>("POST", "/api/flow-playwright/stop"),
  getTimeline: (projectId: string) => request<TimelineView>("GET", `/api/projects/${enc(projectId)}/timeline`),
  setTimelineAudio: (projectId: string, blockId: string, policy: AudioPolicy | "default") =>
    request<TimelineView>("PUT", `/api/projects/${enc(projectId)}/timeline/blocks/${enc(blockId)}/audio`, { policy }),
  startPreview: (projectId: string, options?: PreviewOptions) =>
    request<{ job_id: string; reused: boolean }>("POST", `/api/projects/${enc(projectId)}/assembly/preview`, options),
  createCapcutPackage: (projectId: string) => request<AssemblyOutput>("POST", `/api/projects/${enc(projectId)}/assembly/capcut`),
  verifyCapcutPackage: (projectId: string, file: File) =>
    request<PackageCheck>("POST", `/api/projects/${enc(projectId)}/assembly/capcut/verify`, undefined, {
      raw: file,
      contentType: "application/zip",
    }),
  finalizeAssembly: (projectId: string, timelineSha: string, options: { acknowledged_junctions?: string[]; audio_mode?: PreviewAudioMode } = {}) =>
    request<AssemblyOutput>("POST", `/api/projects/${enc(projectId)}/assembly/final`, { expected_timeline_sha256: timelineSha, ...options }),
  decideTimelineBlock: (projectId: string, blockId: string, body: BlockDecisionBody) =>
    request<TimelineView>("POST", `/api/projects/${enc(projectId)}/timeline/blocks/${enc(blockId)}/decisions`, body),
  checkClipEdit: (projectId: string, blockId: string, proposal: ClipEditProposal) =>
    request<ClipEditCheck>("POST", `/api/projects/${enc(projectId)}/timeline/blocks/${enc(blockId)}/edit/check`, proposal),
  editTimelineClip: (projectId: string, blockId: string, body: ClipEditBody) =>
    request<TimelineView>("POST", `/api/projects/${enc(projectId)}/timeline/blocks/${enc(blockId)}/edit`, body),
  measureLipSync: (projectId: string, blockId: string, body: { mouth: number[]; anchor: number[]; expected_timeline_sha256: string }) =>
    request<LipSyncMeasurement>("POST", `/api/projects/${enc(projectId)}/timeline/blocks/${enc(blockId)}/lip-sync`, body),
  applyLipSync: (projectId: string, blockId: string, id: string, sha: string) =>
    request<TimelineView>("POST", `/api/projects/${enc(projectId)}/timeline/blocks/${enc(blockId)}/lip-sync/${enc(id)}/apply`, { expected_timeline_sha256: sha }),
  resetLipSync: (projectId: string, blockId: string, sha: string) =>
    request<TimelineView>("POST", `/api/projects/${enc(projectId)}/timeline/blocks/${enc(blockId)}/lip-sync/reset`, { expected_timeline_sha256: sha }),
  startFinalExport: (projectId: string, snapshotSha: string, audioMode?: PreviewAudioMode, cleanVeoAudio = true) =>
    request<{ job_id: string; reused: boolean }>("POST", `/api/projects/${enc(projectId)}/assembly/final-mp4`, {
      expected_snapshot_sha256: snapshotSha,
      ...(audioMode ? { audio_mode: audioMode } : {}),
      clean_veo_audio: cleanVeoAudio,
    }),
  checkSegmentFinal: (projectId: string, body: SegmentFinalRequest) =>
    request<SegmentFinalCheck>("POST", `/api/projects/${enc(projectId)}/assembly/segment-final/check`, body),
  finalizeSegment: (
    projectId: string,
    body: SegmentFinalRequest & { expected_timeline_sha256: string; acknowledged_silenced_speech: string[]; note?: string },
  ) => request<AssemblyOutput>("POST", `/api/projects/${enc(projectId)}/assembly/segment-final`, body),
  startSegmentFinalExport: (projectId: string, finalId: string, snapshotSha: string, cleanVeoAudio = true) =>
    request<{ job_id: string; reused: boolean }>("POST", `/api/projects/${enc(projectId)}/assembly/segment-final-mp4`, {
      final_id: finalId,
      expected_snapshot_sha256: snapshotSha,
      clean_veo_audio: cleanVeoAudio,
    }),
  remeasureSound: (resultId: string) =>
    request<{ status: SoundMeasureStatus; end_us: number | null; label: string }>("POST", `/api/flow-results/${enc(resultId)}/measure-sound`),
  assignResult: (resultId: string, expectedRevision: number, exportId: string, itemCode: string) =>
    request<GenerationResult>("POST", `/api/flow-results/${enc(resultId)}/assign`, {
      expected_revision: expectedRevision,
      export_id: exportId,
      item_code: itemCode,
    }),
  decideResult: (
    resultId: string,
    expectedRevision: number,
    decision: "approved" | "provisional" | "rejected",
    options: { note?: string; replace?: boolean; criteria?: CriteriaBody; identity?: IdentityCheckBody[] } = {},
  ) =>
    request<GenerationResult>("POST", `/api/flow-results/${enc(resultId)}/decision`, {
      expected_revision: expectedRevision,
      decision,
      ...options,
    }),
  /** Folha de identidade do quadro: o quadro e a referência aprovada de cada personagem (F2-24). */
  resultIdentity: (resultId: string) => request<IdentitySheet>("GET", `/api/flow-results/${enc(resultId)}/identity`),
  // Continuar deste vídeo (F2-34): o último quadro nítido vira o quadro inicial aprovado da cena seguinte.
  continueFromVideo: (resultId: string, body: ContinuationCreateBody) =>
    request<ContinuationCreated>("POST", `/api/flow-results/${enc(resultId)}/continuation`, body),
  sceneContinuation: (projectId: string, blockId: string) =>
    request<SceneContinuation>("GET", `/api/projects/${enc(projectId)}/continuations/${enc(blockId)}`),
  listContinuations: (projectId: string) => request<ContinuationsView>("GET", `/api/projects/${enc(projectId)}/continuations`),
  setContinuationJoin: (continuationId: string, body: { mode: JoinMode; frames: number | null; expected_timeline_sha256: string }) =>
    request<ContinuationView>("PUT", `/api/continuations/${enc(continuationId)}/join`, body),
  // Notas de direção: voz → rascunho editável → instrução confirmada (nada é gerado).
  listDirectionNotes: (projectId: string) => request<DirectionNote[]>("GET", `/api/projects/${enc(projectId)}/direction-notes`),
  createDirectionNote: (projectId: string, data: { text: string; block_id?: string | null }) =>
    request<DirectionNote>("POST", `/api/projects/${enc(projectId)}/direction-notes`, data),
  recordDirectionNote: (projectId: string, audio: Blob, blockId?: string | null) =>
    request<VoiceNoteCreated>(
      "POST",
      `/api/projects/${enc(projectId)}/direction-notes/voice${blockId ? `?block_id=${enc(blockId)}` : ""}`,
      undefined,
      { raw: audio, contentType: audio.type || "audio/webm" },
    ),
  updateDirectionNote: (noteId: string, expectedRevision: number, patch: { text?: string; block_id?: string; clear_block?: boolean }) =>
    request<DirectionNote>("PATCH", `/api/direction-notes/${enc(noteId)}`, { expected_revision: expectedRevision, ...patch }),
  confirmDirectionNote: (noteId: string, expectedRevision: number) =>
    request<DirectionNote>("POST", `/api/direction-notes/${enc(noteId)}/confirm`, { expected_revision: expectedRevision }),
  discardDirectionNote: (noteId: string, expectedRevision: number) =>
    request<DirectionNote>("POST", `/api/direction-notes/${enc(noteId)}/discard`, { expected_revision: expectedRevision }),
  reopenDirectionNote: (noteId: string, expectedRevision: number) =>
    request<DirectionNote>("POST", `/api/direction-notes/${enc(noteId)}/reopen`, { expected_revision: expectedRevision }),
  /** Envia um vídeo do computador com progresso (ver uploadVideo). */
  uploadVideo: (file: File, options: VideoUploadOptions, onProgress: (fraction: number) => void, signal?: AbortSignal) =>
    uploadVideo(file, options, onProgress, signal),
  // ------------------------------------------------------------------ Laboratório Narrativo
  getLaboratoryStats: () => request<EstatisticasLaboratorio>("GET", "/api/laboratorio/estatisticas"),
  listLaboratoryReferences: (params?: { estado?: string; com_ficha?: boolean; origem_ficha?: string; tipo_gancho?: string; busca?: string; limite?: number; offset?: number }) => {
    const qs = new URLSearchParams();
    if (params?.estado) qs.set("estado", params.estado);
    if (params?.com_ficha !== undefined) qs.set("com_ficha", String(params.com_ficha));
    // "" é uma origem válida: fichas gravadas sem origem registrada.
    if (params?.origem_ficha !== undefined) qs.set("origem_ficha", params.origem_ficha);
    if (params?.tipo_gancho) qs.set("tipo_gancho", params.tipo_gancho);
    if (params?.busca) qs.set("busca", params.busca);
    if (params?.limite) qs.set("limite", String(params.limite));
    if (params?.offset) qs.set("offset", String(params.offset));
    const q = qs.toString();
    return request<ReferenciaResumo[]>("GET", `/api/laboratorio/referencias${q ? `?${q}` : ""}`);
  },
  listLaboratoryFichaOrigins: () => request<OrigemFicha[]>("GET", "/api/laboratorio/fichas/origens"),
  getLaboratoryReference: (idOrCode: string | number) =>
    request<ReferenciaDetalhe>("GET", `/api/laboratorio/referencias/${enc(String(idOrCode))}`),
  getLaboratoryEvidence: (idOrCode: string | number) =>
    request<EvidenciaDetalhe>("GET", `/api/laboratorio/referencias/${enc(String(idOrCode))}/evidencias`),
  getLaboratoryFicha: (idOrCode: string | number) =>
    request<FichaDramaticaView>("GET", `/api/laboratorio/referencias/${enc(String(idOrCode))}/ficha`),
  analyzeLaboratoryLink: (idOrCode: string | number) =>
    request<JobView>("POST", `/api/laboratorio/referencias/${enc(String(idOrCode))}/analisar`),
  getLaboratoryLinkAnalysis: (idOrCode: string | number) =>
    request<JobView | null>("GET", `/api/laboratorio/referencias/${enc(String(idOrCode))}/analise`),
  listLaboratoryMechanisms: () => request<MecanismoView[]>("GET", "/api/laboratorio/mecanismos"),
  getLaboratoryMechanism: (idOrName: string | number) =>
    request<MecanismoView>("GET", `/api/laboratorio/mecanismos/${enc(String(idOrName))}`),
  listLaboratoryIdeas: () => request<ExercicioReutilizacaoView[]>("GET", "/api/laboratorio/ideias"),
  getLaboratoryIdea: (id: number) => request<ExercicioReutilizacaoView>("GET", `/api/laboratorio/ideias/${id}`),
  createLaboratoryIdea: (data: ExercicioReutilizacaoIn) =>
    request<ExercicioReutilizacaoView>("POST", "/api/laboratorio/ideias", data),
  updateLaboratoryIdea: (id: number, data: ExercicioReutilizacaoIn) =>
    request<ExercicioReutilizacaoView>("PUT", `/api/laboratorio/ideias/${id}`, data),
  deleteLaboratoryIdea: (id: number) => request<{ ok: boolean }>("DELETE", `/api/laboratorio/ideias/${id}`),
  exportLaboratoryIdeaScript: (id: number) =>
    request<ExportarIdeiaAutoralOut>("GET", `/api/laboratorio/ideias/${id}/exportar-roteiro`),
  applyLaboratoryIdeaToProject: (ideaId: number, projectId: string) =>
    request<AuthoredScriptView>("POST", `/api/laboratorio/ideias/${ideaId}/aplicar-projeto?project_id=${enc(projectId)}`),
  proposeLaboratoryFicha: (data: FichaPropostaIn) =>
    request<FichaDramaticaView>("POST", "/api/laboratorio/fichas/proposta", data),
  generateLaboratoryMaterial: (data: MaterialLeituraRequest) =>
    request<MaterialLeituraResponse>("POST", "/api/laboratorio/material/gerar", data),
};

export interface VideoUploadOptions {
  name?: string;
  profile: "basico" | "preciso" | "nenhum";
  speechLanguage?: string | null;
  allowDuplicate?: boolean;
}

/** Envia um vídeo do computador (corpo bruto) com progresso; o navegador nunca envia um caminho de arquivo. */
export function uploadVideo(
  file: File,
  options: VideoUploadOptions,
  onProgress: (fraction: number) => void,
  signal?: AbortSignal,
): Promise<VideoImportView> {
  const params = new URLSearchParams({ arquivo: file.name, perfil: options.profile });
  if (options.name) params.set("nome", options.name);
  if (options.speechLanguage) params.set("idioma_fala", options.speechLanguage);
  if (options.allowDuplicate) params.set("duplicar", "true");
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `/api/imports/video?${params.toString()}`);
    xhr.setRequestHeader("Content-Type", "application/octet-stream");
    xhr.setRequestHeader("Accept", "application/json");
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(event.loaded / event.total);
    };
    xhr.onload = () => {
      let data: unknown = null;
      try {
        data = xhr.responseText ? JSON.parse(xhr.responseText) : null;
      } catch {
        data = null;
      }
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(data as VideoImportView);
        return;
      }
      const detail = (data as { detail?: Record<string, unknown> } | null)?.detail;
      const code = typeof detail?.code === "string" ? detail.code : `http_${xhr.status}`;
      const message = typeof detail?.message === "string" ? detail.message : `O servidor respondeu ${xhr.status}.`;
      reject(new ApiError(xhr.status, code, message, detail ?? {}));
    };
    xhr.onerror = () => reject(new ApiError(0, "network_error", NETWORK_MESSAGE));
    xhr.onabort = () => reject(new ApiError(0, "aborted", "Envio cancelado."));
    signal?.addEventListener("abort", () => xhr.abort());
    xhr.send(file);
  });
}

export const urls = {
  lipSyncFrame: (projectId: string, blockId: string) => `/api/projects/${enc(projectId)}/timeline/blocks/${enc(blockId)}/lip-sync/frame`,
  lipSyncPreview: (projectId: string, blockId: string, id: string) => `/api/projects/${enc(projectId)}/timeline/blocks/${enc(blockId)}/lip-sync/${enc(id)}/preview`,
  media: (mediaId: string) => `/api/media/${encodeURIComponent(mediaId)}/content`,
  asset: (assetId: string) => `/api/assets/${encodeURIComponent(assetId)}/content`,
  analysisFrame: (frameId: string) => `/api/analysis-frames/${encodeURIComponent(frameId)}/content`,
  assetPackage: (exportId: string) => `/api/asset-exports/${encodeURIComponent(exportId)}/package.zip`,
  analysisPackage: (packageId: string) => `/api/analysis-packages/${encodeURIComponent(packageId)}/package.zip`,
  flowPackage: (exportId: string) => `/api/flow-exports/${encodeURIComponent(exportId)}/package.zip`,
  result: (resultId: string) => `/api/flow-results/${encodeURIComponent(resultId)}/content`,
  assemblyOutput: (outputId: string, download = false) =>
    `/api/assembly-outputs/${encodeURIComponent(outputId)}/file${download ? "?download=true" : ""}`,
  directionAudio: (noteId: string) => `/api/direction-notes/${encodeURIComponent(noteId)}/audio`,
  voiceSample: (voiceId: string) => `/api/voices/${encodeURIComponent(voiceId)}/sample`,
  voiceTake: (takeId: string) => `/api/voices/takes/${encodeURIComponent(takeId)}/audio`,
  /** Arquivo do movimento; `revision` só muda o endereço para o navegador não reaproveitar o derivado anterior. */
  motionFile: (motionId: string, which: "original" | "trecho" | "miniatura" | "folha", revision?: number) =>
    `/api/influencer-motions/${encodeURIComponent(motionId)}/files/${which}${revision ? `?r=${revision}` : ""}`,
  influencerPostPackage: (postId: string) => `/api/influencer-posts/${encodeURIComponent(postId)}/package.zip`,
  editRenderFile: (renderId: string, which: "video" | "folha" | "folha-inicio" | "legendas", download = false) =>
    `/api/edit-renders/${encodeURIComponent(renderId)}/files/${which}${download ? "?download=true" : ""}`,
  editTrackFile: (trackId: string) => `/api/edit-tracks/${encodeURIComponent(trackId)}/file`,
  export: (
    projectId: string,
    file:
      | "storyboard.json"
      | "storyboard.md"
      | "transcript.srt"
      | "transcript.srt?include_sounds=true"
      | "review-package.zip"
      | "prompt-package.zip"
      | "relatorio-comparativo.md",
  ) => `/api/projects/${encodeURIComponent(projectId)}/exports/${file}`,
  laboratoryFrame: (caminho: string, codigoRef?: string) =>
    `/api/laboratorio/evidencias/frame?caminho=${encodeURIComponent(caminho)}${codigoRef ? `&codigo_ref=${encodeURIComponent(codigoRef)}` : ""}`,
};
export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return "Erro inesperado.";
}
