// Rotas por hash e navegação que respeita alterações não salvas.
import { createContext, useCallback, useContext, useMemo, useRef, type MouseEvent, type ReactNode } from "react";
import { useConfirm } from "./components/feedback";

const UUID = "[0-9a-fA-F-]{36}";

export type Route =
  | { page: "projects" }
  | { page: "new"; targetProjectId?: string; packageId?: string }
  | { page: "environment" }
  | { page: "project"; projectId: string };

export function parseHash(hash: string): Route {
  const project = new RegExp(`^#/projeto/(${UUID})$`).exec(hash);
  if (project?.[1]) return { page: "project", projectId: project[1] };
  if (hash === "#/ambiente") return { page: "environment" };
  const novo = /^#\/novo(?:\?(.*))?$/.exec(hash);
  if (novo) {
    const params = new URLSearchParams(novo[1] ?? "");
    const target = params.get("destino");
    return {
      page: "new",
      targetProjectId: target && new RegExp(`^${UUID}$`).test(target) ? target : undefined,
      packageId: params.get("pacote") ?? undefined,
    };
  }
  return { page: "projects" };
}

export const paths = {
  projects: "#/",
  environment: "#/ambiente",
  project: (id: string) => `#/projeto/${id}`,
  newProject: (options: { targetProjectId?: string; packageId?: string } = {}) => {
    const params = new URLSearchParams();
    if (options.targetProjectId) params.set("destino", options.targetProjectId);
    if (options.packageId) params.set("pacote", options.packageId);
    const query = params.toString();
    return query ? `#/novo?${query}` : "#/novo";
  },
};

// ------------------------------------------------------------------ navegação com proteção

type Guard = () => boolean;

interface Navigation {
  navigate: (hash: string) => Promise<void>;
  /** A tela atual registra se tem alterações não salvas. */
  setGuard: (guard: Guard | null) => void;
}

const NavigationContext = createContext<Navigation | null>(null);

export function useNavigation(): Navigation {
  const context = useContext(NavigationContext);
  if (!context) throw new Error("useNavigation fora do App");
  return context;
}

export function NavigationProvider({ children }: { children: ReactNode }) {
  const confirm = useConfirm();
  const guard = useRef<Guard | null>(null);
  const navigate = useCallback(
    async (hash: string) => {
      if (window.location.hash === hash) return;
      if (guard.current?.()) {
        const leave = await confirm({
          title: "Sair sem salvar?",
          body: "Há alterações não salvas nesta tela. Se sair agora, elas serão descartadas.",
          confirmLabel: "Descartar e sair",
          cancelLabel: "Continuar editando",
          tone: "danger",
        });
        if (!leave) return;
        guard.current = null;
      }
      window.location.hash = hash;
    },
    [confirm],
  );
  const value = useMemo<Navigation>(() => ({ navigate, setGuard: (next) => (guard.current = next) }), [navigate]);
  return <NavigationContext.Provider value={value}>{children}</NavigationContext.Provider>;
}

/** Link interno que respeita a proteção de alterações não salvas. */
export function NavLink({ to, children, className, current }: { to: string; children: ReactNode; className?: string; current?: boolean }) {
  const { navigate } = useNavigation();
  return (
    <a
      href={to}
      className={className}
      aria-current={current ? "page" : undefined}
      onClick={(event: MouseEvent<HTMLAnchorElement>) => {
        if (event.ctrlKey || event.metaKey || event.shiftKey || event.button !== 0) return;
        event.preventDefault();
        void navigate(to);
      }}
    >
      {children}
    </a>
  );
}
