import type { ReactNode } from "react";
import { errorMessage } from "../api/client";
import type { PipelineView } from "../api/types";
import { pendingStage, sceneReady } from "../lib/pipelineFocus";
import { NavLink, paths } from "../navigation";
import { Callout } from "./ui";

/** Resumo de leitura: não executa nem aprova; abre a cena que contém a próxima ação real. */
export function CurrentWork({ projectId, pipeline, error, afterScenes }: { projectId: string; pipeline: PipelineView | null; error: unknown; afterScenes?: ReactNode }) {
  const pending = pipeline?.scenes.filter((scene) => !sceneReady(scene)) ?? [];
  const first = pending.find((scene) => scene.next) ?? pending[0];
  return <section className="card current-work" data-testid="current-work" aria-labelledby="current-work-title">
    <h2 id="current-work-title">O que falta agora</h2>
    {error ? <Callout tone="error" role="alert"><p>{errorMessage(error)}</p></Callout> : !pipeline ? <p role="status">Carregando a próxima ação…</p> : first ? <>
      <p className="current-work__scene">Cena {String(first.position).padStart(2, "0")} · {first.production_title ?? first.title}</p>
      <p className="current-work__action" data-testid="current-work-action">{first.next?.label ?? first.blocker ?? pendingStage(first)?.summary}</p>
      <NavLink to={paths.scene(projectId, first.block_id)} className="btn btn--primary">Abrir a cena {String(first.position).padStart(2, "0")}</NavLink>
    </> : pipeline.scenes.length === 0 ? <NavLink to={paths.script(projectId)} className="btn btn--primary">Abrir o roteiro</NavLink> : <>
      <p>As {pipeline.scenes.length} cenas estão prontas.</p>
      {afterScenes}
    </>}
  </section>;
}
