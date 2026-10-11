// Página Produção do projeto: pacote para gerar no Flow, revisão dos resultados que voltam e (etapa 6) montagem.
// O estúdio não fala com o Flow: ou o usuário gera com a extensão dele e traz os arquivos, ou a extensão vinculada
// (AlterLife Flow) envia a fila de imagens depois que ele clica em Iniciar.
import { useCallback, useMemo } from "react";
import { api, errorMessage } from "../../api/client";
import { ProjectCrumbs, ProjectNav } from "../../components/ProjectNav";
import { Button, Callout } from "../../components/ui";
import { CurrentWork } from "../../components/CurrentWork";
import { useResource } from "../../lib/useResource";
import { isAuthoredProject } from "../../lib/nextStep";
import { sceneReady } from "../../lib/pipelineFocus";
import { NavLink, paths } from "../../navigation";
import { goTo } from "../prompts/guide";
import { AssemblySection } from "./AssemblySection";
import { EditingSection } from "./EditingSection";
import { EpisodeSection } from "./EpisodeSection";
import { FlowQueueSection } from "./FlowQueueSection";
import { FlowExportSection, FlowResultsSection } from "./FlowSection";

const STAGES = [
  { id: "production-episode", label: "Etapas" },
  { id: "production-exports", label: "Pacotes" },
  { id: "production-queue", label: "Fila" },
  { id: "production-results", label: "Resultados" },
  { id: "production-assembly", label: "Montagem" },
  { id: "production-editing", label: "Edição" },
] as const;

export function ProductionPage({ projectId }: { projectId: string }) {
  const workspace = useResource(() => api.getProject(projectId), `${projectId}:producao`);
  const exports = useResource(() => api.listFlowExports(projectId), `${projectId}:flow-exports`);
  const results = useResource(() => api.listResults(projectId), `${projectId}:flow-results`);
  const timeline = useResource(() => api.getTimeline(projectId), `${projectId}:timeline`);
  const pipeline = useResource(() => api.pipeline(projectId), `${projectId}:producao-pendencias`);
  const completed = useMemo(() => pipeline.data?.scenes.filter(sceneReady) ?? [], [pipeline.data]);
  const pending = useMemo(() => pipeline.data?.scenes.filter((scene) => !sceneReady(scene)) ?? [], [pipeline.data]);
  const completedIds = useMemo(() => new Set(completed.map((scene) => scene.block_id)), [completed]);

  const reloadResults = results.reload;
  const reloadExports = exports.reload;
  const reloadPipeline = pipeline.reload;
  const onQueueResults = useCallback(() => {
    void reloadResults();
    void reloadExports();
    void reloadPipeline();
  }, [reloadResults, reloadExports, reloadPipeline]);

  if (!workspace.data) {
    return (
      <div className="page" role="status" aria-busy={workspace.loading}>
        {workspace.error ? (
          <Callout tone="error" title="Não foi possível abrir o projeto." role="alert">
            <p>{errorMessage(workspace.error)}</p>
          </Callout>
        ) : (
          <p className="page-loading">Carregando…</p>
        )}
      </div>
    );
  }
  const ws = workspace.data;
  return (
    <div className="page production-page">
      <ProjectCrumbs projectId={projectId} authored={isAuthoredProject(ws.project)} name={ws.project.name} page="Produção" />
      <header className="page-header">
        <div>
          <h1>Produção</h1>
          <p className="page-header__lead">
            Monte o pacote com os prompts aprovados, gere no Flow com a sua extensão e traga os arquivos de volta para revisar.
            O estúdio não abre o Flow nem gasta créditos sozinho: a fila de imagens só anda depois que você clica em Iniciar.
          </p>
        </div>
      </header>
      <ProjectNav projectId={projectId} area="producao" authored={isAuthoredProject(ws.project)} />
      <CurrentWork projectId={projectId} pipeline={pipeline.data} error={pipeline.error} afterScenes={
        <Button variant="primary" onClick={() => goTo(timeline.data?.final?.current ? "production-editing" : "production-assembly")}>
          {timeline.data?.final?.current ? "Conferir edição" : "Conferir montagem"}
        </Button>
      } />
      <nav className="work-anchors" aria-label="Etapas da Produção">
        {STAGES.map((stage) => <Button key={stage.id} size="sm" onClick={() => goTo(stage.id)}>{stage.label}</Button>)}
      </nav>
      {pending.length > 1 && <section aria-label="Cenas com pendências">
        <ul className="work-scenes">{pending.map((scene) => <li key={scene.block_id}>
          <span>Cena {String(scene.position).padStart(2, "0")} · {scene.production_title ?? scene.title}</span>
          <NavLink to={paths.scene(projectId, scene.block_id)}>Abrir a cena</NavLink>
        </li>)}</ul>
      </section>}
      {completed.length > 0 && <details className="card work-fold" data-testid="production-completed">
        <summary>{completed.length} cenas prontas</summary>
        <ul className="work-scenes">{completed.map((scene) => <li key={scene.block_id}>
          <span>Cena {String(scene.position).padStart(2, "0")} · {scene.production_title ?? scene.title}</span>
          <NavLink to={paths.scene(projectId, scene.block_id)}>Abrir a cena</NavLink>
        </li>)}</ul>
      </details>}
      <details className="card work-fold" id="production-episode">
        <summary>Etapas do episódio</summary>
        <EpisodeSection projectId={projectId} />
      </details>
      <details className="card work-fold" id="production-exports">
        <summary>Pacotes para gerar</summary>
        <FlowExportSection projectId={projectId} exports={exports} onCreated={() => void exports.reload()} />
      </details>
      <details className="card work-fold" id="production-queue">
        <summary>Fila de imagens</summary>
        <FlowQueueSection projectId={projectId} workspace={ws} onResults={onQueueResults} />
      </details>
      <details className="card work-fold" id="production-results">
        <summary>Resultados gerados</summary>
        <FlowResultsSection
          projectId={projectId}
          workspace={ws}
          exports={exports.data ?? []}
          results={results}
          completedSceneIds={completedIds}
          onChanged={() => {
            void results.reload();
            void timeline.reload();
            void pipeline.reload();
          }}
        />
      </details>
      <details className="card work-fold" id="production-assembly">
        <summary>Montagem</summary>
        <AssemblySection projectId={projectId} timeline={timeline} />
      </details>
      <details className="card work-fold" id="production-editing">
        <summary>Edição profissional</summary>
        <EditingSection projectId={projectId} finals={(timeline.data?.outputs ?? []).filter((o) => o.kind === "final_mp4" || o.kind === "segment_final_mp4").length} />
      </details>
    </div>
  );
}
