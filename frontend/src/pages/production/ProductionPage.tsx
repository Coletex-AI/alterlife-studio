// Página Produção do projeto: pacote para gerar no Flow, revisão dos resultados que voltam e (etapa 6) montagem.
// O estúdio não fala com o Flow: ou o usuário gera com a extensão dele e traz os arquivos, ou a extensão vinculada
// (AlterLife Flow) envia a fila de imagens depois que ele clica em Iniciar.
import { useCallback } from "react";
import { api, errorMessage } from "../../api/client";
import { ProjectCrumbs, ProjectNav } from "../../components/ProjectNav";
import { Callout } from "../../components/ui";
import { useResource } from "../../lib/useResource";
import { isAuthoredProject } from "../../lib/nextStep";
import { AssemblySection } from "./AssemblySection";
import { EditingSection } from "./EditingSection";
import { EpisodeSection } from "./EpisodeSection";
import { FlowQueueSection } from "./FlowQueueSection";
import { FlowExportSection, FlowResultsSection } from "./FlowSection";

export function ProductionPage({ projectId }: { projectId: string }) {
  const workspace = useResource(() => api.getProject(projectId), `${projectId}:producao`);
  const exports = useResource(() => api.listFlowExports(projectId), `${projectId}:flow-exports`);
  const results = useResource(() => api.listResults(projectId), `${projectId}:flow-results`);
  const timeline = useResource(() => api.getTimeline(projectId), `${projectId}:timeline`);

  const reloadResults = results.reload;
  const reloadExports = exports.reload;
  const onQueueResults = useCallback(() => {
    void reloadResults();
    void reloadExports();
  }, [reloadResults, reloadExports]);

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
      <EpisodeSection projectId={projectId} />
      <FlowExportSection projectId={projectId} exports={exports} onCreated={() => void exports.reload()} />
      <FlowQueueSection projectId={projectId} workspace={ws} onResults={onQueueResults} />
      <FlowResultsSection
        projectId={projectId}
        workspace={ws}
        exports={exports.data ?? []}
        results={results}
        onChanged={() => {
          void results.reload();
          void timeline.reload();
        }}
      />
      <AssemblySection projectId={projectId} timeline={timeline} />
      <EditingSection projectId={projectId} finals={(timeline.data?.outputs ?? []).filter((o) => o.kind === "final_mp4" || o.kind === "segment_final_mp4").length} />
    </div>
  );
}
