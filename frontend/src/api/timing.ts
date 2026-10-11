export type TimingPartKey = "agente" | "provedor" | "recuperacao" | "humano" | "testes";
export interface TimingPart { key: TimingPartKey; seconds: number | null; intervals: number }
export interface TimingSpan {
  started_at: string | null; finished_at: string | null;
  elapsed_seconds: number | null; measured_seconds: number | null; unmeasured_seconds: number | null;
  parts: TimingPart[];
}
export interface StageTiming extends TimingSpan { key: string; label: string; missing: string[] }
export interface EpisodeTiming extends TimingSpan {
  project_id: string; project_name: string; completed: boolean; completion_at: string | null;
  stages: StageTiming[]; slowest_stage: string | null; slowest_basis: string;
  evidence: { stage: string; part: string | null; started_at: string; finished_at: string | null; source: string; reason: string }[];
  notes: string[];
}
export interface TimingAverage {
  count: number; window: number; mean_elapsed_seconds: number | null;
  episode_ids: string[]; missing_episode_ids: string[]; note: string;
}
