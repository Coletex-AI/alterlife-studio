// O que a Visão Geral do Roteiro e a Área de Trabalho da Cena mostram de cada cena, sem cadastro novo: título e elenco
// da adaptação (L1/L2: o original como apoio, com a origem dita), cenário e duração do roteiro de produção, a situação
// real da Esteira (L7) e as ocorrências do Flow (L4: última tentativa por operação separada do histórico).
import type { BlockPromptEntry, FlowOccurrence, FlowOccurrencesView, NarrativeBlockEntry, PipelineScene } from "../../api/types";
import { parseAction } from "../scene/scriptText";

export type Tone = "ok" | "warn" | "danger" | "purple" | "gray";

/** Selo da situação na Esteira (o rótulo vem de PRODUCTION; aqui só o tom). */
export const PRODUCTION_TONE: Record<PipelineScene["production"], Tone> = {
  sem_pacote: "gray",
  pacote_pronto: "warn",
  pacote_desatualizado: "warn",
  aguarda_quadro: "purple",
  video_em_revisao: "warn",
  video_provisorio: "warn",
  video_validado: "ok",
};

export interface Sourced {
  text: string;
  /** producao = roteiro de produção (adaptação); leitura = leitura do original (L2: dito na tela). */
  source: "producao" | "leitura";
}

/** Cenário principal. Pela ordem (revisão C1 do Codex, 04/10/2026): o cenário da Biblioteca ligado à cena, o “Onde”
 * do roteiro de produção (o local que será gerado) e só então a leitura do original, identificada como tal — o local
 * do original nunca passa na frente do adaptado. */
export function settingOf(entry: BlockPromptEntry | undefined, reading: NarrativeBlockEntry | undefined): Sourced | null {
  const named = (entry?.cast ?? []).filter((c) => c.kind === "setting").map((c) => c.name);
  if (named.length) return { text: named.join(", "), source: "producao" };
  const where = parseAction(entry?.prompt?.fields.action)?.where;
  if (where) return { text: where, source: "producao" };
  const original = reading?.reading?.setting_name ?? reading?.reading?.setting?.text;
  return original ? { text: original, source: "leitura" } : null;
}

export function castOf(entry: BlockPromptEntry | undefined, reading: NarrativeBlockEntry | undefined): Sourced | null {
  const names = (entry?.cast ?? []).filter((c) => c.kind === "character").map((c) => c.name);
  if (names.length) return { text: names.join(", "), source: "producao" };
  const original = (reading?.reading?.characters ?? []).map((c) => c.name);
  return original.length ? { text: original.join(", "), source: "leitura" } : null;
}

/** Duração planejada do roteiro de produção; sem roteiro, a duração do bloco. */
export function durationUs(scene: PipelineScene, entry: BlockPromptEntry | undefined): number {
  return entry?.prompt?.fields.planned_duration_us || scene.end_us - scene.start_us;
}

export interface SceneFlow {
  /** Última tentativa de cada operação (quadro A, quadro B, vídeo, imagem antiga). */
  last: FlowOccurrence[];
  /** Ocorrências registradas, das mais novas para as mais antigas (falha antiga não vira bloqueio atual). */
  history: FlowOccurrence[];
}

export function flowOf(view: FlowOccurrencesView | null | undefined, blockId: string): SceneFlow {
  return {
    last: (view?.last ?? []).filter((o) => o.block_id === blockId),
    history: (view?.history ?? []).filter((o) => o.block_id === blockId),
  };
}

export const OPERATION_ORDER: FlowOccurrence["operation"][] = ["quadro_a", "quadro_b", "video", "imagem"];

/** Tom de uma tentativa: ocorrência (falha/incerto/não aceito…) ou concluída/andando. */
export function occurrenceTone(o: FlowOccurrence): Tone {
  if (o.occurrence === "falhou" || o.occurrence === "erro") return "danger";
  if (o.occurrence) return "warn";
  return o.state === "done" ? "ok" : "gray";
}

export type FilterKey = "todas" | "video_validado" | "pendencia" | "pacote_pronto" | "aguarda_quadro" | "ultima_problema" | "historico_flow";

export const FILTERS: { key: FilterKey; label: string; hint: string }[] = [
  { key: "todas", label: "Todas", hint: "todas as cenas do projeto" },
  { key: "video_validado", label: "Vídeo validado", hint: "vídeo gerado e validado (revisão audiovisual concluída)" },
  { key: "pendencia", label: "Com pendência / a fazer", hint: "a Esteira tem um próximo passo ou um impedimento nesta cena" },
  { key: "pacote_pronto", label: "Pacote pronto", hint: "pacote pronto para gerar no Flow" },
  { key: "aguarda_quadro", label: "Aguarda quadro A", hint: "o pacote de vídeo espera o quadro inicial aprovado" },
  { key: "ultima_problema", label: "Última tentativa com problema", hint: "a ÚLTIMA tentativa de alguma operação no Flow falhou, ficou incerta ou não foi aceita" },
  { key: "historico_flow", label: "Com ocorrência no Flow (histórico)", hint: "houve falha, incerteza ou recusa em alguma tentativa, mesmo que depois tenha dado certo" },
];

export function matches(key: FilterKey, scene: PipelineScene, flow: SceneFlow): boolean {
  switch (key) {
    case "todas":
      return true;
    case "video_validado":
      return scene.production === "video_validado";
    case "pendencia":
      return !!scene.next || !!scene.blocker;
    case "pacote_pronto":
      return scene.production === "pacote_pronto";
    case "aguarda_quadro":
      return scene.production === "aguarda_quadro";
    case "ultima_problema":
      return flow.last.some((o) => o.occurrence);
    case "historico_flow":
      return flow.history.length > 0;
  }
}

export interface SceneSequence {
  /** Âncora estável na leitura em sequência. */
  key: string;
  setting: string;
  /** O cenário veio da leitura do original (sem cenário ligado nem “Onde:” no roteiro). */
  fromReading: boolean;
  first: number;
  last: number;
  blockIds: string[];
}

/** Sequências para NAVEGAR: cenas seguidas com o mesmo cenário (agrupamento automático, dito assim na tela; não é a
 * estrutura dramática da história). */
export function sequencesOf(
  scenes: PipelineScene[],
  entries: Map<string, BlockPromptEntry>,
  readings: Map<string, NarrativeBlockEntry>,
): SceneSequence[] {
  const out: SceneSequence[] = [];
  for (const scene of scenes) {
    const setting = settingOf(entries.get(scene.block_id), readings.get(scene.block_id));
    const name = setting?.text ?? "Cenário não informado";
    const last = out[out.length - 1];
    if (last && last.setting === name) {
      last.last = scene.position;
      last.blockIds.push(scene.block_id);
    } else {
      out.push({ key: `seq-${scene.position}`, setting: name, fromReading: setting?.source === "leitura", first: scene.position, last: scene.position, blockIds: [scene.block_id] });
    }
  }
  return out;
}
