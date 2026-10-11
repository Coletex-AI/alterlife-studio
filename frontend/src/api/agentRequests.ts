export type AgentRequestState = "aberto" | "em_andamento" | "respondido" | "cancelado";
export interface AgentRequest {
  id: string;
  type: "influencer_profile" | "influencer_appearance" | "episode_script" | "entity_from_image" | "candidate_variation";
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
}
