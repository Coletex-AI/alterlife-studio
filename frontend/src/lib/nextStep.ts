import type { ProjectSummary } from "../api/types";

export interface NextStep {
  text: string;
  done: boolean;
}

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

export function isAuthoredProject(project: ProjectSummary): boolean {
  return project.origin_kind ? project.origin_kind !== "video" : !project.has_media;
}

/** O que falta fazer no projeto, na ordem do fluxo de revisão. */
export function nextStep(project: ProjectSummary): NextStep {
  if (isAuthoredProject(project)) {
    return { text: project.block_count === 0 ? "Escrever o roteiro" : "Continuar o roteiro e as cenas", done: false };
  }
  if (!project.has_media && project.block_count === 0) {
    return { text: "Importar um pacote neste projeto", done: false };
  }
  if (project.block_count === 0) {
    return { text: "Analisar o vídeo (ou acompanhar a análise em andamento)", done: false };
  }
  const blocks = project.block_count - project.blocks_approved;
  if (blocks > 0) return { text: `Revisar ${plural(blocks, "bloco pendente", "blocos pendentes")}`, done: false };
  const segments = project.segment_count - project.segments_approved;
  if (segments > 0) return { text: `Revisar ${plural(segments, "fala pendente", "falas pendentes")}`, done: false };
  if (project.block_count > 0 && project.storyboard_state !== "approved") {
    return { text: "Aprovar o storyboard inteiro", done: false };
  }
  if (project.segment_count > 0 && project.transcript_state !== "approved") {
    return { text: "Aprovar a transcrição inteira", done: false };
  }
  return { text: "Tudo aprovado — exporte o pacote de revisão", done: true };
}
