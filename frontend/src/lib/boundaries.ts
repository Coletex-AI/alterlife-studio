// Limites dos blocos: o que cada limite separa, as falas e frames perto dele e o efeito de movê-lo.
// "Limite do bloco", "tempo da fala" e "frame de referência" são coisas diferentes: aqui só se calcula a
// relação entre elas pelos tempos registrados (nada é validado por áudio).
import type { AnalysisBoundaryView, BlockView, FrameInfo, ReviewState, SegmentView } from "../api/types";
import { formatRange, formatSeconds } from "./time";

/** Situação de uma fala em relação a um limite, pelos tempos registrados. */
export type SpeechRelation =
  | { kind: "before"; gapUs: number }
  | { kind: "ends-at" }
  | { kind: "crosses"; beforeUs: number; afterUs: number }
  | { kind: "starts-at" }
  | { kind: "after"; gapUs: number };

export function speechRelation(segment: Pick<SegmentView, "start_us" | "end_us">, limitUs: number): SpeechRelation {
  if (segment.end_us < limitUs) return { kind: "before", gapUs: limitUs - segment.end_us };
  if (segment.end_us === limitUs) return { kind: "ends-at" };
  if (segment.start_us < limitUs) return { kind: "crosses", beforeUs: limitUs - segment.start_us, afterUs: segment.end_us - limitUs };
  if (segment.start_us === limitUs) return { kind: "starts-at" };
  return { kind: "after", gapUs: segment.start_us - limitUs };
}

const s = (us: number) => `${formatSeconds(us)} s`;

/** Frase para a interface. "Pelos tempos registrados": não afirma que a fala de fato cruza. */
export function describeRelation(relation: SpeechRelation, limitUs: number): string {
  switch (relation.kind) {
    case "before":
      return `Termina ${s(relation.gapUs)} antes do limite de ${s(limitUs)}.`;
    case "ends-at":
      return `Termina exatamente no limite de ${s(limitUs)}.`;
    case "crosses":
      return `Pelos tempos registrados, esta fala passa do limite de ${s(limitUs)} em ${s(relation.afterUs)} (começa ${s(relation.beforeUs)} antes dele).`;
    case "starts-at":
      return `Começa exatamente no limite de ${s(limitUs)}.`;
    case "after":
      return `Começa ${s(relation.gapUs)} depois do limite de ${s(limitUs)}.`;
  }
}

/** Limites internos que a fala atravessa (pelos tempos registrados), com o bloco de cada lado. */
export function crossings(segment: Pick<SegmentView, "start_us" | "end_us">, blocks: BlockView[]) {
  const result: { limitUs: number; left: BlockView; right: BlockView; afterUs: number }[] = [];
  for (let i = 0; i < blocks.length - 1; i++) {
    const left = blocks[i]!;
    const right = blocks[i + 1]!;
    const limit = left.source_end_us;
    const relation = speechRelation(segment, limit);
    if (relation.kind === "crosses") result.push({ limitUs: limit, left, right, afterUs: relation.afterUs });
  }
  return result;
}

/** Falas que tocam a janela em volta do limite (para ouvir e revisar no mesmo contexto). */
export function speechNear(segments: SegmentView[], limitUs: number, windowUs = 3_000_000): SegmentView[] {
  return segments.filter((seg) => seg.end_us >= limitUs - windowUs && seg.start_us <= limitUs + windowUs);
}

/** Frames observados mais perto do limite: até `perSide` antes e depois. */
export function framesNear(frames: FrameInfo[], limitUs: number, perSide = 2): { before: FrameInfo[]; after: FrameInfo[] } {
  const sorted = [...frames].sort((a, b) => a.time_us - b.time_us);
  return {
    before: sorted.filter((f) => f.time_us < limitUs).slice(-perSide),
    after: sorted.filter((f) => f.time_us >= limitUs).slice(0, perSide),
  };
}

export interface BoundaryDraft {
  startUs: number;
  endUs: number;
}

/** O que muda ao salvar novos limites (sem salvar nada). Valida a continuidade com os vizinhos. */
export function boundaryEffects(
  blocks: BlockView[],
  block: BlockView,
  draft: BoundaryDraft,
  promptStates: Map<string, ReviewState | null | undefined> = new Map(),
): { errors: string[]; effects: string[]; stale: string[]; changed: boolean } {
  const index = blocks.findIndex((b) => b.id === block.id);
  const previous = index > 0 ? blocks[index - 1] : undefined;
  const next = blocks[index + 1];
  const pad = (n: number) => String(n).padStart(2, "0");
  const errors: string[] = [];
  const effects: string[] = [];
  const stale = new Set<string>();
  const startChanged = draft.startUs !== block.source_start_us;
  const endChanged = draft.endUs !== block.source_end_us;

  if (draft.startUs >= draft.endUs) errors.push("O início precisa ser antes do fim.");
  if (startChanged && !previous) errors.push("O primeiro bloco começa sempre no começo do vídeo.");
  if (endChanged && !next) errors.push("O último bloco termina sempre no fim do vídeo.");
  if (previous && draft.startUs <= previous.source_start_us) {
    errors.push(`O início precisa ficar depois do começo do bloco ${pad(previous.position)} (${s(previous.source_start_us)}).`);
  }
  if (next && draft.endUs >= next.source_end_us) {
    errors.push(`O fim precisa ficar antes do fim do bloco ${pad(next.position)} (${s(next.source_end_us)}).`);
  }

  const touch = (b: BlockView) => {
    if (b.review.state === "approved") stale.add(`A aprovação do bloco ${pad(b.position)} ficará desatualizada.`);
    if (promptStates.get(b.id) === "approved") stale.add(`O prompt aprovado da cena ${pad(b.position)} ficará desatualizado.`);
  };
  if (startChanged && previous) {
    const delta = draft.startUs - block.source_start_us;
    effects.push(
      `O fim do bloco ${pad(previous.position)} passa de ${s(block.source_start_us)} para ${s(draft.startUs)} (ele ${delta > 0 ? "ganha" : "perde"} ${s(Math.abs(delta))}).`,
    );
    touch(previous);
  }
  if (endChanged && next) {
    const delta = draft.endUs - block.source_end_us;
    effects.push(
      `O início do bloco ${pad(next.position)} passa de ${s(block.source_end_us)} para ${s(draft.endUs)} (ele ${delta > 0 ? "perde" : "ganha"} ${s(Math.abs(delta))}).`,
    );
    touch(next);
  }
  if (startChanged || endChanged) {
    effects.unshift(`Este bloco passa a ${formatRange(draft.startUs, draft.endUs)} (${s(draft.endUs - draft.startUs)}).`);
    touch(block);
  }
  return { errors, effects, stale: [...stale], changed: startChanged || endChanged };
}

/** Corte de imagem detectado pela análise para um limite que foi deslocado dele (para não cortar uma fala). */
export interface CutEvidence {
  cutUs: number;
  transition: "cut" | "gradual" | string;
  shiftUs: number;
  to: string;
}

/**
 * Evidência da análise para o limite em `limitUs`: só quando a análise registrou o corte de imagem num instante e
 * levou o limite para outro (``moved_out_of_speech``). Nada é movido: é para a pessoa ver e decidir.
 */
export function cutEvidenceAt(boundaries: AnalysisBoundaryView[], limitUs: number, toleranceUs = 1_000): CutEvidence | null {
  const boundary = boundaries.find((b) => Math.abs(b.time_us - limitUs) <= toleranceUs);
  if (!boundary) return null;
  const visual = boundary.evidence.find((e) => e.kind === "visual_change");
  const moved = boundary.evidence.find((e) => e.kind === "moved_out_of_speech");
  if (!visual || !moved || Number(visual.time_us) === boundary.time_us) return null;
  return { cutUs: Number(visual.time_us), transition: String(visual.transition ?? "cut"), shiftUs: Number(moved.shift_us), to: String(moved.to ?? "") };
}

/** Frames observados entre o limite e o corte (são do plano do outro lado do limite). */
export function framesBetween(frames: FrameInfo[], aUs: number, bUs: number): FrameInfo[] {
  const lo = Math.min(aUs, bUs);
  const hi = Math.max(aUs, bUs);
  return [...frames].filter((f) => f.time_us >= lo && f.time_us < hi).sort((x, y) => x.time_us - y.time_us);
}
