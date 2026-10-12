export interface AgentModel { id: string; label: string; family: "gemini" | "claude" | "codex"; images: boolean; reserve_only?: boolean; tasks?: string[] }
export interface AgentRoute { task: string; label: string; chain: string[]; images: boolean }
export interface AgentConfiguration { tasks: AgentRoute[]; models: AgentModel[]; pause_seconds: number }
export interface AgentAttempt { id: number; run_id: string; task: string; request_id: string | null; actor: string; model: string; outcome: "started" | "success" | "quota" | "error"; next_model: string | null; created_at: string; finished_at: string | null }
export interface AgentPool { generated_at: number | null; source: string; accounts: { provider: string; account: string; fetched_at: number | null; status: "reported" | "unknown" | "disabled"; buckets: { label: string; window: string; remaining_percent: number | null; resets_at: number | null; status: string; shared: boolean }[] }[] }
