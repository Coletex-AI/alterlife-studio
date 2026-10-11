export type AgentRequestState = "aberto" | "em_andamento" | "respondido" | "cancelado";
export interface AgentRequest {
  id: string;
  type: "influencer_profile" | "influencer_appearance" | "episode_script" | "entity_from_image" | "candidate_variation" | "video_review";
  target_id: string;
  instruction: string;
  state: AgentRequestState;
  requested_by: string;
  claimed_by: string | null;
  created_at: string;
  claimed_at: string | null;
  finished_at: string | null;
  result_ref: string | null;
  baseline_revision: number;
  reference_id: string | null;
  project_id?: string | null;
  source?: "scene" | "assembly" | null;
  baseline_sha256?: string | null;
}

export interface VideoReview {
  proposal_id: string;
  result_id: string;
  source: "scene" | "assembly";
  current: boolean;
  result_revision: number;
  result_sha256: string;
  actor: string;
  created_at: string;
  request_id?: string;
  findings?: { time_us: number; frame_id: string; category: string; confidence: number; observation: string }[];
  limitations?: string[];
  frames_viewed: { evidence_id: string; time_us: number; frame_sha256: string }[];
  rationale: string;
}
