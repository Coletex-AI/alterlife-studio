export type VoiceEngine = "chatterbox-local" | "elevenlabs" | "edge";

export interface Voice {
  id: string; name: string; engine: VoiceEngine; engine_label: string; gender: string; apparent_age: string;
  tone: string; language: string; tags: string[]; origin: string; license: string; engine_ref: string;
  reference_sha256: string | null; has_sample: boolean; takes: number; characters: number;
  created_by: string; created_at: string;
}

export interface VoiceTake {
  id: string; voice_id: string; voice_name: string; engine: VoiceEngine; text: string; characters: number;
  params: Record<string, string | number | null>; mime: string; sha256: string; bytes: number;
  duration_s: number | null; elapsed_ms: number; project_id: string | null; entity_id: string | null;
  line_ref: string | null; created_by: string; created_at: string;
}

export interface VoiceControl { key: string; label: string; min: number; max: number; step: number; default: number }

export interface VoiceEngines {
  local: { installed: boolean; running: boolean; port: number; device: string | null; gpu: string | null; loaded: boolean; edge: boolean };
  elevenlabs: {
    configured: boolean; key_source: string | null; monthly_cap: number; used_this_month: number;
    account: { character_count: number | null; character_limit: number | null; next_reset_unix: number | null; tier: string | null } | null;
    account_error: string | null;
  };
  controls: Record<VoiceEngine, VoiceControl[]>;
  elton_dir: string;
}

export interface ElevenAccountVoice {
  voice_id: string; name: string; category: string; gender: string; age: string; accent: string;
  description: string; preview_url: string | null; imported: boolean;
}

export interface ImportResult { imported: { id: string; name: string }[]; skipped: { name?: string; voice_id?: string; reason: string }[] }

export interface VoiceSummary { id: string; name: string; engine: VoiceEngine; engine_label: string }
export interface VoiceImportResult { imported: { id: string; name: string }[]; skipped: { name?: string; voice_id?: string; reason: string }[] }
export interface CharacterVoice {
  entity_id: string; name: string; voice: VoiceSummary | null; decided_by: string | null;
  proposal: { id: string; voice: VoiceSummary; reason: string; proposed_by: string } | null;
}

export interface VoiceMetaInput {
  name: string; gender: string; apparent_age: string; tone: string; language: string; tags: string; origin: string; license: string;
}
