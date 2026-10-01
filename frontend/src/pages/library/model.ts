// Regras de apresentação da Biblioteca: próximo passo, o que falta revisar e os textos de cada tipo de item.
// Tudo calculado a partir dos dados que já existem (item, aparências/variantes, imagens, cenas).
import type { BlockView, EntityKind, EntityView, ReviewState, VariantView, Workspace } from "../../api/types";
import type { LibraryStep } from "../../navigation";

export const STEP_LABELS: Record<LibraryStep, string> = {
  quem: "Quem é",
  aparencia: "Como aparece",
  imagens: "Imagens de referência",
  cenas: "Onde aparece",
  conferir: "Conferir",
};

/** Textos que mudam com o tipo. Cenários e objetos não falam em transformação. */
export const KIND_TEXT: Record<
  EntityKind,
  {
    newTitle: string;
    the: string;
    identityLabel: string;
    identityExample: string;
    styleExample: string;
    otherQuestion: string;
    otherExplain: string;
    variantExample: string;
    whole: string;
  }
> = {
  character: {
    newTitle: "Novo personagem",
    the: "o personagem",
    identityLabel: "Quem é e o que não pode mudar",
    identityExample:
      "ex.: Menina de uns 8 anos, pele morena, cabelo cacheado preso com laço amarelo, sardas no nariz. É sempre a mesma menina, em qualquer cena.",
    styleExample: "ex.: desenho 2D de traço limpo e cores quentes; vestido amarelo de bolinhas e tênis vermelho.",
    otherQuestion: "Ele tem outra aparência em alguma cena?",
    otherExplain:
      "Outra roupa, outra forma ou outra fase da história. Continua sendo o mesmo personagem: o que você escreveu em “Quem é” vale para todas as aparências.",
    variantExample: "ex.: de uniforme da escola",
    whole: "O personagem todo",
  },
  setting: {
    newTitle: "Novo cenário",
    the: "o cenário",
    identityLabel: "O que é este lugar e o que não pode mudar",
    identityExample: "ex.: Cozinha pequena de apartamento, azulejos verdes, janela para a rua, mesa de madeira no centro.",
    styleExample: "ex.: luz da manhã entrando pela janela, cores suaves, um pouco bagunçada.",
    otherQuestion: "Este cenário aparece de outro jeito em alguma cena?",
    otherExplain: "Por exemplo à noite, enfeitado para uma festa ou depois de uma mudança. Continua sendo o mesmo lugar.",
    variantExample: "ex.: à noite",
    whole: "O cenário todo",
  },
  prop: {
    newTitle: "Novo objeto",
    the: "o objeto",
    identityLabel: "O que é este objeto e o que não pode mudar",
    identityExample: "ex.: Caneca azul esmaltada com a alça lascada e um adesivo de estrela.",
    styleExample: "ex.: esmalte brilhante, um pouco gasto nas bordas.",
    otherQuestion: "Este objeto aparece de outro jeito em alguma cena?",
    otherExplain: "Por exemplo cheio ou vazio, aberto ou fechado, quebrado. Continua sendo o mesmo objeto.",
    variantExample: "ex.: vazia",
    whole: "O objeto todo",
  },
};

export interface NextStep {
  step: LibraryStep;
  label: string;
  /** Pronto: nada falta revisar. */
  done: boolean;
}

export interface Missing {
  step: LibraryStep;
  text: string;
}

const pending = (state: ReviewState) => state !== "approved";

/** O que ainda falta para o item estar pronto para os prompts (na ordem do percurso). */
export function missingParts(entity: EntityView, hasScenes: boolean): Missing[] {
  const missing: Missing[] = [];
  if (!entity.identity_spec.trim()) missing.push({ step: "quem", text: "Descrever quem é (a identidade)." });
  if (!entity.style_spec.trim()) missing.push({ step: "aparencia", text: "Descrever como aparece na adaptação." });
  for (const variant of entity.variants) {
    if (!variant.variant_spec.trim()) missing.push({ step: "aparencia", text: `Dizer o que muda na aparência “${variant.name}”.` });
  }
  if (hasScenes && entity.blocks.length === 0) missing.push({ step: "cenas", text: "Escolher as cenas em que aparece." });
  if (entity.review.state === "stale") missing.push({ step: "conferir", text: "Aprovar de novo: o cadastro mudou depois da aprovação." });
  else if (pending(entity.review.state)) missing.push({ step: "conferir", text: "Aprovar o cadastro." });
  for (const variant of entity.variants) {
    if (pending(variant.review.state)) missing.push({ step: "conferir", text: `Aprovar a aparência “${variant.name}”.` });
  }
  for (const reference of entity.references) {
    if (reference.review.state !== "approved" && reference.review.state !== "rejected") {
      missing.push({ step: "conferir", text: `Aprovar a imagem ${reference.caption ? `“${reference.caption}”` : "de referência"}.` });
    }
  }
  return missing;
}

/** Próximo passo sugerido no cartão e no percurso. */
export function nextStep(entity: EntityView, hasScenes: boolean): NextStep {
  const first = missingParts(entity, hasScenes)[0];
  if (!first) return { step: "conferir", label: "Pronto para os prompts", done: true };
  const labels: Record<LibraryStep, string> = {
    quem: "Descrever quem é",
    aparencia: "Descrever como aparece",
    imagens: "Carregar imagens",
    cenas: "Escolher as cenas",
    conferir: entity.review.state === "stale" ? "Revisar e aprovar de novo" : "Revisar e aprovar",
  };
  return { step: first.step, label: labels[first.step], done: false };
}

/** Situação de cada passo no percurso (✓ quando o essencial daquele passo existe). */
export function stepDone(entity: EntityView | null, step: LibraryStep, hasScenes: boolean): boolean {
  if (!entity) return false;
  switch (step) {
    case "quem":
      return entity.name.trim() !== "" && entity.identity_spec.trim() !== "";
    case "aparencia":
      return entity.style_spec.trim() !== "" && entity.variants.every((v) => v.variant_spec.trim() !== "");
    case "imagens":
      return entity.references.length > 0;
    case "cenas":
      return !hasScenes || entity.blocks.length > 0;
    case "conferir":
      return missingParts(entity, hasScenes).length === 0;
  }
}

/** Nome legível de uma aparência ("principal" = sem variante). */
export function appearanceName(entity: EntityView, variantId: string | null | undefined): string {
  if (!variantId) return entity.variants.length > 0 ? "Aparência principal" : KIND_TEXT[entity.kind].whole;
  const variant = entity.variants.find((v) => v.id === variantId);
  return variant ? `Aparência “${variant.name}”` : "Aparência removida";
}

/** Cenas (posições) em que uma aparência é usada; null = aparência principal. */
export function scenesOf(entity: EntityView, variant: VariantView | null): number[] {
  return entity.blocks.filter((b) => (b.variant_id ?? null) === (variant?.id ?? null)).map((b) => b.position);
}

/** Miniatura de uma cena: o frame de referência escolhido, ou o primeiro frame dentro do intervalo. */
export function sceneThumb(workspace: Workspace, block: BlockView): string | null {
  const chosen = block.frame_asset_ids.find((id) => workspace.frames.some((f) => f.id === id && f.availability === "available"));
  if (chosen) return chosen;
  const inside = workspace.frames.find(
    (f) => f.availability === "available" && f.time_us >= block.source_start_us && f.time_us < block.source_end_us,
  );
  return inside?.id ?? null;
}

/** Imagem de capa do cartão: a primeira imagem da adaptação disponível (aprovada primeiro). */
export function coverOf(entity: EntityView): string | null {
  const available = entity.references.filter((r) => r.asset.availability === "available" && r.review.state !== "rejected");
  const approved = available.find((r) => r.review.state === "approved");
  return (approved ?? available[0])?.asset.id ?? null;
}

export const pad = (n: number) => String(n).padStart(2, "0");
