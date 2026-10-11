import type { PipelineScene, PipelineStage } from "../api/types";

/** Validado não basta se uma etapa anterior voltou a ter pendência; provisório nunca é pronto. */
export function sceneReady(scene: PipelineScene): boolean {
  return scene.production === "video_validado" && !scene.next && !scene.blocker && scene.stages.every((stage) => stage.status === "ok");
}

/** O estágio da próxima ação prevalece sobre esperas não bloqueantes de etapas anteriores. */
export function pendingStage(scene: PipelineScene): PipelineStage | undefined {
  return scene.stages.find((stage) => stage.key === scene.next?.stage)
    ?? scene.stages.find((stage) => stage.status !== "ok" && stage.blocking !== false)
    ?? scene.stages.find((stage) => stage.status !== "ok");
}
