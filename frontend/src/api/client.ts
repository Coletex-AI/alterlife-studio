// Cliente da API local. Erros do servidor chegam como { detail: { code, message, ... } }.
import type {
  BlockPatch,
  BlockView,
  CompatCopyResult,
  CompatFormat,
  DecisionResult,
  Decision,
  Diagnostics,
  HistoryEntry,
  ImportResult,
  PackageView,
  ProjectSummary,
  RevisionEntry,
  SegmentPatch,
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

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, {
      method,
      headers: body === undefined ? { Accept: "application/json" } : { "Content-Type": "application/json", Accept: "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "network_error", NETWORK_MESSAGE);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  let payload: unknown = null;
  const text = await response.text();
  if (text) {
    try {
      payload = JSON.parse(text);
    } catch {
      payload = null;
    }
  }
  if (!response.ok) {
    const detail = (payload as { detail?: Record<string, unknown> } | null)?.detail;
    const code = typeof detail?.code === "string" ? detail.code : `http_${response.status}`;
    const message =
      typeof detail?.message === "string" ? detail.message : `O servidor respondeu ${response.status}.`;
    throw new ApiError(response.status, code, message, detail ?? {});
  }
  return payload as T;
}

export const api = {
  diagnostics: () => request<Diagnostics>("GET", "/api/diagnostics"),

  listProjects: () => request<ProjectSummary[]>("GET", "/api/projects"),
  createProject: (data: { name: string; language: string; aspect_ratio: string }) =>
    request<ProjectSummary>("POST", "/api/projects", data),
  getProject: (projectId: string) => request<Workspace>("GET", `/api/projects/${encodeURIComponent(projectId)}`),
  updateProject: (projectId: string, expectedRevision: number, patch: { name?: string }) =>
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
};

export const urls = {
  media: (mediaId: string) => `/api/media/${encodeURIComponent(mediaId)}/content`,
  asset: (assetId: string) => `/api/assets/${encodeURIComponent(assetId)}/content`,
  export: (projectId: string, file: "storyboard.json" | "storyboard.md" | "transcript.srt" | "review-package.zip") =>
    `/api/projects/${encodeURIComponent(projectId)}/exports/${file}`,
};

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return "Erro inesperado.";
}
