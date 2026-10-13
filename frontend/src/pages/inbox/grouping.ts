// Para aprovar (UX-S1): tipo de cada decisão, grupos pela relação real e o filtro da primeira tela.
import type { PendingDecider, PendingItem } from "../../api/caixa";

export type PendingKind = "videos" | "referencias" | "fichas" | "personagens" | "roteiros" | "episodios" | "outros";

export const KINDS: { id: PendingKind; label: string }[] = [
  { id: "videos", label: "Vídeos" },
  { id: "referencias", label: "Referências" },
  { id: "fichas", label: "Fichas" },
  { id: "personagens", label: "Personagens" },
  { id: "roteiros", label: "Roteiros e prompts" },
  { id: "episodios", label: "Episódios" },
  { id: "outros", label: "Outros" },
];

const NOUNS: Record<PendingKind, [string, string]> = {
  videos: ["vídeo para conferir", "vídeos para conferir"],
  referencias: ["referência nova", "referências novas"],
  fichas: ["item da ficha", "itens da ficha"],
  personagens: ["personagem novo", "personagens novos"],
  roteiros: ["roteiro ou prompt", "roteiros e prompts"],
  episodios: ["pendência do episódio", "pendências do episódio"],
  outros: ["pendência", "pendências"],
};

/** Tipo pela origem e pela ação registradas, nunca pelo título. */
export function kindOf(item: PendingItem): PendingKind {
  if (item.source === "personagens_novos") return "personagens";
  if (item.source === "roteiro" || item.source === "cena" || item.source === "prompt") return "roteiros";
  if (item.source === "ficha_dramatica" || item.source === "voz") return "fichas";
  if (item.action?.subject_type === "library_reference") return "referencias";
  if (item.action?.kind === "ficha_influencer" || item.action?.subject_type === "library_entity"
    || item.action?.subject_type === "library_variant" || item.source === "laboratorio") return "fichas";
  // “Trocar a pessoa”: só o resultado pronto (chave …:conferir) é vídeo para assistir; confirmar gasto fica em Outros.
  if (item.source === "trocar_pessoa" && item.key.endsWith(":conferir")) return "videos";
  if (item.source === "esteira" || item.source === "publicacao" || item.source === "agenda") return "episodios";
  return "outros";
}

export interface PendingGroupData { key: string; kind: PendingKind; label: string; items: PendingItem[] }

/** Mesmo personagem/objeto (entity_id) e mesmo tipo juntos; pendências de publicação juntas por episódio. */
export function groupPending(items: PendingItem[]): PendingGroupData[] {
  const groups = new Map<string, PendingGroupData>();
  for (const item of items) {
    const kind = kindOf(item);
    const key = item.entity_id ? `entidade:${item.project_id}:${item.entity_id}:${kind}`
      : kind === "episodios" && item.project_id ? `episodio:${item.project_id}`
      : kind === "roteiros" && item.project_id ? `roteiros:${item.project_id}`
      : item.key;
    const group = groups.get(key);
    if (group) group.items.push(item); else groups.set(key, { key, kind, label: "", items: [item] });
  }
  // Mais recente primeiro (Coletex, 12/10: os cadastros de teste do piloto de 01/10 abriam a lista). Empate: ordem da API.
  const latest = (group: Omit<PendingGroupData, "label">) => group.items.reduce((max, item) => ((item.since ?? "") > max ? (item.since ?? "") : max), "");
  return [...groups.values()]
    .map((group, index) => ({ group, index, at: latest(group) }))
    .sort((a, b) => (a.at === b.at ? a.index - b.index : a.at < b.at ? 1 : -1))
    .map(({ group }) => ({ ...group, label: groupLabel(group) }));
}

function groupLabel({ kind, items }: Omit<PendingGroupData, "label">): string {
  const first = items[0]!;
  if (items.length === 1 && kind !== "referencias") return first.title;
  const name = first.entity_name ?? (kind === "episodios" ? first.episode ?? first.project_name : kind === "roteiros" ? first.project_name : null) ?? first.title;
  return `${name} — ${items.length} ${NOUNS[kind][items.length === 1 ? 0 : 1]}`;
}

export function normalize(text: string): string {
  return text.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();
}

/** Busca por nome: título, personagem, projeto e episódio; todas as palavras precisam aparecer. */
export function matchesSearch(item: PendingItem, query: string): boolean {
  const words = normalize(query).split(/\s+/).filter(Boolean);
  if (words.length === 0) return true;
  const text = normalize([item.title, item.entity_name, item.project_name, item.episode].filter(Boolean).join(" "));
  return words.every(word => text.includes(word));
}

export const NO_PROJECT = "sem-projeto";

/** Estado da primeira tela; volta igual quando a pessoa retorna de uma ficha ou item. */
export interface InboxView {
  search: string;
  project: string;
  kind: PendingKind | "todos";
  decider: PendingDecider | "todos";
  page: number;
  open: string[];
}

export const EMPTY_VIEW: InboxView = { search: "", project: "", kind: "todos", decider: "todos", page: 0, open: [] };

export const GROUPS_PER_PAGE = 10;

/** Itens que passam por busca, projeto e quem decide (as etiquetas contam sobre eles). */
export function filterItems(items: PendingItem[], view: InboxView): PendingItem[] {
  return items.filter(item =>
    (view.decider === "todos" || item.decider === view.decider)
    && (!view.project || (view.project === NO_PROJECT ? !item.project_id : item.project_id === view.project))
    && matchesSearch(item, view.search));
}
