// Para aprovar (T38/T42/U08): itens da Biblioteca e fichas são decididos pelas rotas individuais existentes.
// Referências se agrupam por entity_id e tipo; candidatos são conferidos integralmente antes da decisão humana.
export type PendingSource = "biblioteca" | "influencer" | "personagens_novos" | "esteira" | "publicacao" | "agenda" | "trocar_pessoa" | "fila_flow" | "laboratorio" | "arquivo_teste" | "roteiro" | "cena" | "prompt" | "ficha_dramatica" | "voz";
export type PendingDecider = "pessoa" | "revisor" | "pessoa_ou_agente";
export type PendingOpen = "esteira" | "publicacao" | "influencer" | "fila" | "laboratorio" | "biblioteca" | "personagens"
  | "roteiro" | "prompts" | "item_biblioteca" | "vozes" | "estudio";

/** Decisão na linha: `biblioteca` = POST /api/approvals; `ficha_influencer` = POST …/influencer/decision. */
export interface PendingAction {
  kind: "biblioteca" | "ficha_influencer" | "arquivo_teste" | "roteiro_autoral" | "sinopse" | "prompt" | "ficha_dramatica" | "voz_personagem" | "cena";
  subject_type: "library_entity" | "library_variant" | "library_reference" | "prompt" | "storyboard_block" | null;
  subject_id: string;
  revision: number;
}

export interface PendingItem {
  key: string;
  source: PendingSource;
  title: string;
  detail: string | null;
  project_id: string | null;
  project_name: string | null;
  episode: string | null;
  since: string | null;
  requested_by: string | null;
  decider: PendingDecider;
  decider_label: string;
  open: PendingOpen;
  open_label: string;
  count: number | null;
  entity_id: string | null;
  /** Cena do prompt (abre os Prompts nela). */
  block_id?: string | null;
  entity_name: string | null;
  thumbnail_asset_id: string | null;
  action: PendingAction | null;
  /** Itens (key) a aprovar antes deste (ex.: a imagem antes da ficha). */
  waits_for: string[];
  /** O que falta e só se resolve na tela do item. */
  blockers: string[];
}

export interface DecidedToday {
  at: string;
  title: string;
  summary: string;
  decision: "approved" | "rejected" | "revoked" | null;
  actor: string;
  project_id: string;
  project_name: string | null;
}

export interface PendingDecisions {
  today: string;
  total: number;
  by_decider: Partial<Record<PendingDecider, number>>;
  items: PendingItem[];
  notes: string[];
  decided_today: DecidedToday[];
}
