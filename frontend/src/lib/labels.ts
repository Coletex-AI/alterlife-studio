import {
  CircleAlert,
  CircleCheck,
  CircleDashed,
  CircleX,
  Info,
  RotateCcw,
  SquarePen,
  TriangleAlert,
  type LucideIcon,
} from "lucide-react";
import type { BoundaryKind, ReviewState } from "../api/types";

interface StateText {
  masculine: string;
  feminine: string;
  Icon: LucideIcon;
  description: string;
}

// Ícone + texto: a cor nunca é o único sinal de estado.
export const REVIEW_STATES: Record<ReviewState, StateText> = {
  needs_review: {
    masculine: "Precisa revisar",
    feminine: "Precisa revisar",
    Icon: CircleDashed,
    description: "Conteúdo automático ou importado, ainda sem revisão humana.",
  },
  draft: {
    masculine: "Rascunho",
    feminine: "Rascunho",
    Icon: SquarePen,
    description: "Editado no estúdio e ainda sem decisão humana.",
  },
  approved: {
    masculine: "Aprovado",
    feminine: "Aprovada",
    Icon: CircleCheck,
    description: "Aprovado nesta revisão exata.",
  },
  rejected: {
    masculine: "Rejeitado",
    feminine: "Rejeitada",
    Icon: CircleX,
    description: "Rejeitado nesta revisão. Edite para corrigir.",
  },
  stale: {
    masculine: "Aprovação desatualizada",
    feminine: "Aprovação desatualizada",
    Icon: RotateCcw,
    description: "Foi aprovado, mas mudou depois. Revise e aprove de novo.",
  },
};

export function stateLabel(state: ReviewState, feminine = false): string {
  const text = REVIEW_STATES[state];
  return feminine ? text.feminine : text.masculine;
}

export const BOUNDARY_LABELS: Record<BoundaryKind, string> = {
  approximate_editorial_group: "limites aproximados (agrupamento editorial)",
  human_adjusted: "limites ajustados pelo revisor",
};

export const CHANGE_KINDS: Record<string, string> = {
  imported: "importado do pacote",
  edited: "editado",
  boundary_moved: "limite ajustado pelo vizinho",
  split: "dividido",
  created_by_split: "criado por divisão",
  merged: "unido ao seguinte",
  merged_into: "unido ao anterior",
  created: "acrescentada pelo revisor",
  deleted: "excluída",
};

export const FIELD_LABELS: Record<string, string> = {
  title: "título",
  source_start_us: "início",
  source_end_us: "fim",
  observed_visual: "visual observado",
  narrative_inference: "leitura narrativa",
  uncertainty_notes: "incertezas",
  boundary_kind: "tipo de limite",
  frame_asset_ids: "frames candidatos",
  start_us: "início",
  end_us: "fim",
  text: "texto",
  speaker_label: "quem fala",
  deleted: "exclusão",
};

export function fieldList(fields: string[]): string {
  return fields.map((field) => FIELD_LABELS[field] ?? field).join(", ");
}

export const DIAGNOSTIC_LEVELS = {
  info: { label: "Informação", Icon: Info },
  warning: { label: "Atenção", Icon: TriangleAlert },
  error: { label: "Erro", Icon: CircleAlert },
} as const;

/** Ordem de exibição dos estados em legendas e barras de progresso. */
export const STATE_ORDER: ReviewState[] = ["approved", "draft", "stale", "rejected", "needs_review"];
