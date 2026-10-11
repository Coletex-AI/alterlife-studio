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
import type { BoundaryKind, EntityKind, PromptField, ReviewState } from "../api/types";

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
  // biblioteca (etapa 2)
  kind: "tipo",
  name: "nome",
  identity_spec: "identidade",
  style_spec: "estilo",
  notes: "notas",
  variant_spec: "o que muda",
  caption: "legenda",
  asset_id: "imagem",
  variant_id: "variante",
  entity_id: "item",
  sha256: "SHA-256",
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

// ------------------------------------------------------------------ etapa 2

export const ENTITY_KINDS: Record<EntityKind, { label: string; plural: string }> = {
  character: { label: "Personagem", plural: "Personagens" },
  setting: { label: "Cenário", plural: "Cenários" },
  prop: { label: "Objeto", plural: "Objetos" },
};

export const ENTITY_KIND_ORDER: EntityKind[] = ["character", "setting", "prop"];

/** Rótulos das revisões de itens, variantes e imagens da biblioteca. */
export const LIBRARY_CHANGE_KINDS: Record<string, string> = {
  created: "criado",
  edited: "editado",
  deleted: "removido",
  attached: "imagem ligada",
  replaced: "imagem trocada",
  detached: "imagem desligada",
};

/** Rótulos das revisões de prompt. */
export const PROMPT_CHANGE_KINDS: Record<string, string> = {
  generated: "rascunho gerado pelo modelo",
  edited: "editado",
  refreshed: "passou a usar as versões atuais",
  regenerated: "refeito pelo modelo com as versões atuais",
  proposal_accepted: "proposta do agente aceita",
  video_references: "imagens do vídeo escolhidas",
  video_references_default: "escolha padrão das imagens do vídeo (regra do agente)",
};

export const PROMPT_FIELDS: { id: PromptField; label: string; hint: string; required: boolean }[] = [
  { id: "identity", label: "Identidade", hint: "quem/o que aparece, com a identidade de cada item", required: true },
  { id: "style", label: "Estilo", hint: "como deve parecer na adaptação", required: true },
  { id: "composition", label: "Composição", hint: "enquadramento e formato", required: true },
  { id: "action", label: "Ação", hint: "o que acontece no bloco", required: true },
  {
    id: "still",
    label: "Quadro inicial (imagem)",
    hint: "a imagem parada que abre a cena; só entra no texto de imagem (vazio = usa a ação)",
    required: false,
  },
  { id: "camera", label: "Câmera", hint: "plano e movimento", required: true },
  {
    id: "dialogue",
    label: "Falas (pt-BR)",
    hint: "falas da adaptação em português, com quem fala (ou a dúvida); só entram no texto de vídeo; a transcrição original não muda",
    required: false,
  },
  { id: "continuity", label: "Continuidade", hint: "o que precisa ficar igual entre blocos", required: false },
  { id: "negatives", label: "Evitar", hint: "o que não deve aparecer", required: false },
  { id: "planned_duration_us", label: "Duração planejada", hint: "em segundos", required: true },
];

export const PROMPT_FIELD_LABELS: Record<string, string> = Object.fromEntries(PROMPT_FIELDS.map((f) => [f.id, f.label]));

// Glossário do diretor: as chaves técnicas continuam apenas nos contratos da API.
export const EPISODE_STAGE_LABELS: Record<string, string> = {
  roteiro: "Roteiro",
  objetos: "Objetos",
  quadros: "Imagens",
  identidade: "Identidade",
  videos: "Vídeos",
  revisao: "Revisão",
  final: "Montagem",
  edicao: "Edição",
};

export const EPISODE_STEP_STATES = {
  feito: "concluído",
  agora: "agora",
  espera: "aguardando",
} as const;

export const DIRECTOR_LABELS = {
  allow_copy: "Subir de novo as imagens sem gerar outra vez",
  motion_bank: "Vídeos de movimento",
  agent_proposal: "o agente só propõe; você decide",
} as const;
