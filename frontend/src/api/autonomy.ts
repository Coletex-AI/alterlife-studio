export type DelegableType = "ficha_textual" | "prompt_cena" | "montagem" | "publicacao_preenchimento";
export interface Delegation {
  id: string; project_id: string; project_name?: string; scope_kind: "project" | "episode";
  agent: string; decision_types: DelegableType[]; delegated_by: string; delegated_at: string;
  expires_at: string; revoked_by: string | null; revoked_at: string | null; active: boolean;
}
export interface AutonomyView { types: Record<DelegableType, string>; never: string[]; delegations: Delegation[] }
export interface DelegationGrant {
  project_id: string; scope_kind: "project" | "episode"; agent: string; decision_types: DelegableType[]; expires_at: string;
}
export type AgentOutcome = "approved" | "rejected" | "refused" | "left_for_human";
export interface AgentDecisionEntry {
  id: string; project_id: string; project_name: string; delegation_id: string | null;
  decision_type: string; decision_label: string; subject_id: string; subject_label: string; agent: string; outcome: AgentOutcome;
  approved_by_kind: "agent" | null; summary: string; created_at: string; undone_by: string | null; undone_at: string | null;
}
export interface AgentDailySummary { day: string; timezone: string; items: AgentDecisionEntry[]; counts: Record<AgentOutcome, number> }
