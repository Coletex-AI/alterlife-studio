// Página Produção do projeto: pacote para gerar no Flow, revisão dos resultados que voltam e (etapa 6) montagem.
// Nada aqui gera mídia nem fala com o Flow: o usuário gera com a extensão dele e traz os arquivos de volta.
import { api, errorMessage } from "../../api/client";
import { ProjectCrumbs, ProjectNav } from "../../components/ProjectNav";
import { Callout } from "../../components/ui";
import { useResource } from "../../lib/useResource";
import { AssemblySection } from "./AssemblySection";
import { FlowExportSection, FlowResultsSection } from "./FlowSection";

export function ProductionPage({ projectId }: { projectId: string }) {
  const workspace = useResource(() => api.getProject(projectId), `${projectId}:producao`);
  const exports = useResource(() => api.listFlowExports(projectId), `${projectId}:flow-exports`);
  const results = useResource(() => api.listResults(projectId), `${projectId}:flow-results`);
  const timeline = useResource(() => api.getTimeline(projectId), `${projectId}:timeline`);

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
      <ProjectCrumbs projectId={projectId} name={ws.project.name} page="Produção" />
      <header className="page-header">
        <div>
          <h1>Produção</h1>
          <p className="page-header__lead">
            Monte o pacote com os prompts aprovados, gere no Flow com a sua extensão e traga os arquivos de volta para revisar.
            O estúdio não gera nada, não abre o Flow e não gasta créditos.
          </p>
        </div>
      </header>
      <ProjectNav projectId={projectId} area="producao" />
      <FlowExportSection projectId={projectId} exports={exports} onCreated={() => void exports.reload()} />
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
    </div>
  );
}
