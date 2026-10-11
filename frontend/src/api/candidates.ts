// Personagens novos (G01): candidato do Colab ou do Gemini, como o servidor devolve (GET /api/candidatos).
export type CandidateState = "pending" | "variation" | "approved" | "rejected";
export type CandidateKind = "character" | "setting" | "prop";
export type CandidateOrigin = "colab" | "gemini";

export interface CandidateView {
  view: string;
  label: string;
  file: string;
  url: string;
  sha256: string;
  width: number;
  height: number;
  seed: number | null;
  prompt: string;
}

export interface Candidate {
  id: string;
  external_id: string;
  origin: CandidateOrigin;
  origin_label: string;
  kind: CandidateKind;
  kind_label: string;
  style: string;
  name: string;
  identity_spec: string;
  style_spec: string;
  model: string;
  lora: string | null;
  seed: number | null;
  prompt: string;
  license: string;
  reference: { descricao: string; arquivo: string | null; sha256: string | null; url: string | null };
  views: CandidateView[];
  provenance_line: string;
  state: CandidateState;
  submitted_by: string;
  submitted_kind: "agent" | "human";
  created_at: string;
  decided_by: string | null;
  decided_at: string | null;
  decision_note: string | null;
  variation_of: string | null;
  variation_request_id: string | null;
  suggested_project_id: string | null;
  project_id: string | null;
  entity_id: string | null;
}

export interface CandidateSubmission {
  created: boolean;
  candidate: Candidate;
}
