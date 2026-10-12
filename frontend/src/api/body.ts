export interface BodyCompatibility {
  name: string;
  status: "compativel" | "mais_magro" | "sem_medida";
  ratio: number | null;
  limit: number;
  frames: number;
  valid_frames: number;
  intervals: { start_s: number; end_s: number }[];
  reason: string | null;
  motion_revision?: number;
  profile_revision?: number;
}
