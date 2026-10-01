import { useCallback, useEffect, useState } from "react";
import { Projects } from "./pages/Projects";
import { Workbench } from "./pages/Workbench";

type Route = { page: "projects" } | { page: "project"; projectId: string };

function parseHash(hash: string): Route {
  const match = /^#\/projeto\/([0-9a-fA-F-]{36})$/.exec(hash);
  return match?.[1] ? { page: "project", projectId: match[1] } : { page: "projects" };
}

/** Roteamento por hash: #/ (projetos) e #/projeto/<id> (revisão). */
export function App() {
  const [route, setRoute] = useState<Route>(() => parseHash(window.location.hash));

  useEffect(() => {
    const onHash = () => setRoute(parseHash(window.location.hash));
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  useEffect(() => {
    document.title = route.page === "project" ? "Revisão · AlterLife Studio" : "Projetos · AlterLife Studio";
  }, [route]);

  const openProject = useCallback((projectId: string) => {
    window.location.hash = `#/projeto/${projectId}`;
  }, []);
  const goHome = useCallback(() => {
    window.location.hash = "#/";
  }, []);

  return (
    <div className="app">
      <a className="skip-link" href="#conteudo">
        Pular para o conteúdo
      </a>
      <header className="app-bar">
        <a className="brand" href="#/">
          <span className="brand__mark" aria-hidden="true">
            ▶
          </span>
          AlterLife Studio
        </a>
        <span className="app-bar__stage">Etapa 1 · revisão do piloto · sem geração de mídia</span>
      </header>
      <div id="conteudo" className="app-content">
        {route.page === "project" ? (
          <Workbench key={route.projectId} projectId={route.projectId} onBack={goHome} onOpenProject={openProject} />
        ) : (
          <Projects onOpen={openProject} />
        )}
      </div>
    </div>
  );
}
