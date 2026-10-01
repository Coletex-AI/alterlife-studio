import { Clapperboard, FolderOpen, Monitor, Moon, Plus, Settings, Sun, type LucideIcon } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { ConfirmProvider, ToastProvider } from "./components/feedback";
import { cx } from "./components/ui";
import { useTheme, type ThemeChoice } from "./lib/theme";
import { Environment } from "./pages/Environment";
import { NewProject } from "./pages/NewProject";
import { Projects } from "./pages/Projects";
import { Workbench } from "./pages/Workbench";
import { NavigationProvider, NavLink, parseHash, paths, useNavigation, type Route } from "./navigation";

// ------------------------------------------------------------------ tema

const THEMES: { id: ThemeChoice; label: string; Icon: LucideIcon }[] = [
  { id: "escuro", label: "Tema escuro", Icon: Moon },
  { id: "claro", label: "Tema claro", Icon: Sun },
  { id: "sistema", label: "Seguir o sistema", Icon: Monitor },
];

function ThemeToggle() {
  const [theme, setTheme] = useTheme();
  return (
    <div className="theme-toggle" role="group" aria-label="Tema da interface">
      {THEMES.map(({ id, label, Icon }) => (
        <button
          key={id}
          type="button"
          className={cx("theme-toggle__btn", theme === id && "is-active")}
          aria-pressed={theme === id}
          aria-label={label}
          title={label}
          onClick={() => setTheme(id)}
        >
          <Icon aria-hidden="true" size={15} strokeWidth={2} />
        </button>
      ))}
    </div>
  );
}

// ------------------------------------------------------------------ app

function Shell() {
  const [route, setRoute] = useState<Route>(() => parseHash(window.location.hash));
  const { navigate } = useNavigation();

  useEffect(() => {
    const onHash = () => setRoute(parseHash(window.location.hash));
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  useEffect(() => {
    const titles: Record<Route["page"], string> = {
      projects: "Projetos",
      new: "Novo projeto",
      environment: "Ambiente",
      project: "Estúdio",
    };
    document.title = `${titles[route.page]} · AlterLife Studio`;
    window.scrollTo(0, 0);
  }, [route]);

  const open = useCallback((projectId: string) => void navigate(paths.project(projectId)), [navigate]);

  return (
    <div className={cx("app", route.page === "project" && "app--studio")}>
      <a className="skip-link" href="#conteudo">
        Pular para o conteúdo
      </a>
      <header className="topbar">
        <NavLink to={paths.projects} className="brand">
          <span className="brand__mark" aria-hidden="true">
            <Clapperboard size={16} strokeWidth={2} />
          </span>
          <span className="brand__name">AlterLife Studio</span>
        </NavLink>
        <nav className="topnav" aria-label="Principal">
          <NavLink to={paths.projects} className="topnav__link" current={route.page === "projects" || route.page === "project"}>
            <FolderOpen aria-hidden="true" size={16} strokeWidth={2} />
            Projetos
          </NavLink>
          <NavLink to={paths.environment} className="topnav__link" current={route.page === "environment"}>
            <Settings aria-hidden="true" size={16} strokeWidth={2} />
            Ambiente
          </NavLink>
        </nav>
        <div className="topbar__end">
          <span className="stage-pill" title="Nesta etapa o estúdio revisa, cadastra a biblioteca e prepara prompts; não gera mídia nem usa APIs pagas.">
            Etapa 2 · biblioteca e prompts
          </span>
          <ThemeToggle />
          {route.page !== "new" && (
            <NavLink to={paths.newProject()} className="btn btn--primary btn--sm topbar__new">
              <Plus aria-hidden="true" size={14} strokeWidth={2.25} />
              <span>Novo projeto</span>
            </NavLink>
          )}
        </div>
      </header>
      <div id="conteudo" className="app-content" tabIndex={-1}>
        {route.page === "project" ? (
          <Workbench key={route.projectId} projectId={route.projectId} />
        ) : route.page === "new" ? (
          <NewProject
            key={`${route.targetProjectId ?? ""}:${route.packageId ?? ""}`}
            targetProjectId={route.targetProjectId}
            initialPackageId={route.packageId}
            onOpen={open}
          />
        ) : route.page === "environment" ? (
          <Environment />
        ) : (
          <Projects onOpen={open} />
        )}
      </div>
    </div>
  );
}

export function App() {
  return (
    <ToastProvider>
      <ConfirmProvider>
        <NavigationProvider>
          <Shell />
        </NavigationProvider>
      </ConfirmProvider>
    </ToastProvider>
  );
}
