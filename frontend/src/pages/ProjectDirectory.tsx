import { api, errorMessage } from "../api/client";
import { Button, Callout } from "../components/ui";
import { useResource } from "../lib/useResource";
import { NavLink, paths } from "../navigation";
import { TestArchive } from "./library/TestArchive";

/** Entrada global: escolher o projeto sem enviar nem criar filas. */
export function ProjectDirectory({ destination }: { destination: "library" | "flow" }) {
  const flow = destination === "flow";
  const projects = useResource(async () => {
    const all = await api.listProjects();
    if (!flow) return all;
    const queues = await Promise.all(all.map(project => api.assetQueueCurrent(project.id)));
    return all.filter((_project, index) => queues[index] !== null);
  }, `project-directory:${destination}`);
  return <div className="page page--narrow">
    <header className="page-header"><div>
      <h1>{flow ? "Fila do Flow" : "Biblioteca"}</h1>
      <p className="page-header__lead">{flow ? "Escolha um projeto com fila para acompanhar o andamento e conferir os resultados. Nada é enviado ao abrir." : "Escolha um projeto para ver seus personagens, cenários, objetos e imagens."}</p>
    </div></header>
    {!flow && <TestArchive />}
    {projects.error ? <Callout tone="error" role="alert"><p>{errorMessage(projects.error)}</p><Button onClick={() => void projects.reload()}>Tentar de novo</Button></Callout>
      : !projects.data ? <p role="status">Carregando projetos…</p>
      : projects.data.length === 0 ? <Callout title={flow ? "Nenhum projeto com fila do Flow." : "Ainda não há projetos."}>
        <NavLink to={paths.series} className="btn btn--secondary">Ver séries e projetos</NavLink>
      </Callout>
      : <ul className="project-grid">{projects.data.map(project => <li className="project-card" key={project.id}>
        <div className="project-card__body"><h2 className="project-card__title">{project.name}</h2>
          <NavLink to={flow ? paths.queue(project.id) : paths.library(project.id)} className="btn btn--primary">{flow ? "Abrir fila do Flow" : "Abrir Biblioteca"}</NavLink>
        </div>
      </li>)}</ul>}
  </div>;
}
