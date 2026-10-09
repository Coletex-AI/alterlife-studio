// “Para aprovar” (T38): o que espera decisão, num lugar só. Somente leitura; a decisão é na tela de cada item.
export type PendingSource = "esteira" | "publicacao" | "agenda" | "trocar_pessoa" | "fila_flow" | "laboratorio";
export type PendingDecider = "pessoa" | "revisor" | "pessoa_ou_agente";
export type PendingOpen = "esteira" | "publicacao" | "influencer" | "fila" | "laboratorio";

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
}

export interface PendingDecisions {
  today: string;
  total: number;
  by_decider: Partial<Record<PendingDecider, number>>;
  items: PendingItem[];
  notes: string[];
}
