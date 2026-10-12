export type SwapEngine = "simulado" | "genjutsu" | "flow_omni";
export interface SwapPerson { entity_id: string; profile_revision: number; replace: string }
export interface SwapIntent {
  id: string; post_id: string; motion_id: string; motion_revision: number; people: SwapPerson[];
  engine: SwapEngine; format: "source"; duration: 5 | 10 | "source"; resolution: "480p" | "720p"; keep_audio: boolean;
}
export interface SwapRequest {
  id: string; post_id: string; engine: SwapEngine; estimate_cents: number; reserved_cents: number;
  estimate_credits: number; reserved_credits: number;
  /** Teto só deste pedido (créditos do Flow ou centavos USD), gravado no envio quando o do projeto não cobria. */
  request_ceiling: number | null;
  /** Pedido do Flow enviado: na fila (nenhuma extensão pegou), enviando ao Flow, gerando. null fora de “enviado”. */
  flow_stage: "queued" | "sending" | "generating" | null;
  /** Flow: falhou antes do clique de envio (nenhum crédito gasto); “Tentar de novo” reusa o pedido. */
  retryable: boolean;
  segments: { id: string; position: number; start_us: number; duration_us: number; state: string; cost_credits: number | null; continuity: { time_us: number; sharpness: number } | null }[];
  seams_us: number[];
  state: "draft" | "awaiting_confirmation" | "sent" | "ready" | "failed"; state_label: string;
  error: string | null; review: "candidate" | "approved" | "redo"; author: string;
  confirmed_by: string | null; reviewed_by: string | null; intent: SwapIntent;
  /** Quem enviou (null: não enviado, ou registro antigo sem o tipo). Enviar o simulado não é confirmação de gasto. */
  sent_kind: "human" | "agent" | null;
  people: { name: string; revision: number; replace: string; images: { asset_id: string; url: string; sha256: string }[] }[];
  video_url: string | null; sheet_url: string | null;
}
/** Leitura global dos mesmos pedidos, ordenada pelo servidor. */
export interface HubSwapRequest extends SwapRequest {
  project_id: string;
  created_at: string;
  updated_at: string;
}
export interface SwapConfig {
  ceiling_cents: number; rate_480: string; rate_720: string; price_confirmed: boolean;
  flow_ceiling_credits: number; flow_chunk_credits: number; flow_price_confirmed: boolean;
}
export interface SwapOverview {
  config: SwapConfig; reserved_cents: number; reserved_credits: number;
  engines: { id: SwapEngine; enabled: boolean; paid: boolean }[];
  requests: SwapRequest[];
}
/** Preço calculado pelo backend antes de propor; é o número que a pessoa confirma no envio. */
export interface SwapQuote {
  engine: SwapEngine; model: string; estimate_cents: number; estimate_credits: number; duration_s: number;
  resolution: "480p" | "720p"; segments: number;
  /** false: o clique autoriza este valor como teto só deste pedido; o do projeto não muda. */
  project_covers: boolean;
}
export const usd = (cents: number) => `USD ${(cents / 100).toFixed(2)}`;
