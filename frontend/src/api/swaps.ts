export type SwapEngine = "simulado" | "genjutsu";
export interface SwapPerson { entity_id: string; profile_revision: number; replace: string }
export interface SwapIntent {
  id: string; post_id: string; motion_id: string; motion_revision: number; people: SwapPerson[];
  engine: SwapEngine; format: "source"; duration: 5 | 10; resolution: "480p" | "720p"; keep_audio: boolean;
}
export interface SwapRequest {
  id: string; post_id: string; engine: SwapEngine; estimate_cents: number; reserved_cents: number;
  state: "draft" | "awaiting_confirmation" | "sent" | "ready" | "failed"; state_label: string;
  error: string | null; review: "candidate" | "approved" | "redo"; author: string;
  confirmed_by: string | null; reviewed_by: string | null; intent: SwapIntent;
  /** Quem enviou (null: não enviado, ou registro antigo sem o tipo). Enviar o simulado não é confirmação de gasto. */
  sent_kind: "human" | "agent" | null;
  people: { name: string; revision: number; replace: string; images: { asset_id: string; url: string; sha256: string }[] }[];
  video_url: string | null; sheet_url: string | null;
}
export interface SwapConfig { ceiling_cents: number; rate_480: string; rate_720: string; price_confirmed: boolean }
export interface SwapOverview {
  config: SwapConfig; reserved_cents: number;
  engines: { id: SwapEngine; enabled: boolean; paid: boolean }[];
  requests: SwapRequest[];
}
export const usd = (cents: number) => `USD ${(cents / 100).toFixed(2)}`;
