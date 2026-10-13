import { Archive, AudioLines, ChevronDown, FlaskConical, FolderOpen, Inbox, Library, Link2, Megaphone, Monitor, Moon, Plus, Settings, Sparkles, Sun, UserRound, type LucideIcon } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { ConfirmProvider, ToastProvider } from "./components/feedback";
import { FlowStatusIndicator } from "./components/FlowStatus";
import { GoTo } from "./components/GoTo";
import { NewVersionBanner } from "./components/NewVersionBanner";
import { VoiceConversation } from "./components/VoiceConversation";
import { FlowAuthorizationBanner } from "./components/FlowAuthorizationBanner";
import { useFlowStatus } from "./lib/useFlowStatus";
import { FlowPage } from "./pages/FlowPage";
import { ShowDestination, showDestination } from "./components/ShowDestination";
import { BackToInbox } from "./components/BackToInbox";
import { cx } from "./components/ui";
import { usePendingCounts } from "./lib/pendingCount";
import { useTheme, type ThemeChoice } from "./lib/theme";
import { AnalysisPage } from "./pages/analysis/AnalysisPage";
import { PipelinePage } from "./pages/pipeline/PipelinePage";
import { ScenePage } from "./pages/scene/ScenePage";
import { ScriptOverviewPage } from "./pages/script/ScriptOverviewPage";
import { StoryPage } from "./pages/story/StoryPage";
import { Environment } from "./pages/Environment";
import { AgentsPage } from "./pages/AgentsPage";
import { LaboratoryPage } from "./pages/laboratory/LaboratoryPage";
import { LibraryPage } from "./pages/library/LibraryPage";
import { NewProject } from "./pages/NewProject";
import { Projects } from "./pages/Projects";
import { InfluencerPage } from "./pages/influencer/InfluencerPage";
import { ProductionPage } from "./pages/production/ProductionPage";
import { PromptsPage } from "./pages/prompts/PromptsPage";
import { QueuePage } from "./pages/queue/QueuePage";
import { Workbench } from "./pages/Workbench";
import { PublicationPage } from "./pages/publication/PublicationPage";
import { InboxPage } from "./pages/inbox/InboxPage";
import { CandidatesPage } from "./pages/candidates/CandidatesPage";
import { InfluencersHome } from "./pages/influencer/InfluencersHome";
import { CreateInfluencer } from "./pages/influencer/CreateInfluencer";
import { NewInfluencerVideo } from "./pages/influencer/NewInfluencerVideo";
import { LibraryDirectory } from "./pages/library/LibraryDirectory";
import { VoicesPage } from "./pages/voices/VoicesPage";
import { ArchivedPage } from "./pages/ArchivedPage";
import { NewEpisode } from "./pages/newProject/NewEpisode";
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

function TopMenu({ label, primary = false, active = false, children }: { label: string; primary?: boolean; active?: boolean; children: ReactNode }) {
  const menu = useRef<HTMLDetailsElement>(null);
  useEffect(() => {
    const close = () => { if (menu.current) menu.current.open = false; };
    const outside = (event: PointerEvent) => {
      if (event.target instanceof Node && !menu.current?.contains(event.target)) close();
    };
    const escape = (event: KeyboardEvent) => {
      if (event.key === "Escape" && menu.current?.open) {
        close();
        menu.current.querySelector("summary")?.focus();
      }
    };
    document.addEventListener("pointerdown", outside);
    document.addEventListener("keydown", escape);
    window.addEventListener("hashchange", close);
    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("keydown", escape);
      window.removeEventListener("hashchange", close);
    };
  }, []);
  return (
    <details className="create-menu" ref={menu}>
      <summary className={primary ? "btn btn--primary btn--sm" : cx("topnav__link", active && "is-active")} role="button" aria-label={label}>
        {primary && <Plus aria-hidden="true" size={14} />} {label} <ChevronDown aria-hidden="true" size={14} />
      </summary>
      <nav className="create-menu__list" aria-label={primary ? label : "Mais destinos"} onClick={event => {
        if ((event.target as Element).closest("a") && menu.current) menu.current.open = false;
      }}>
        {children}
      </nav>
    </details>
  );
}

function CreateMenu() {
  return <TopMenu label="Criar" primary>
    <NavLink to={paths.influencerVideo()}>Novo vídeo do influencer</NavLink>
    <NavLink to={paths.newEpisode}>Novo episódio de série</NavLink>
    <NavLink to={paths.createInfluencer()}>Criar influencer</NavLink>
    <NavLink to={paths.laboratory({ subview: "oficina" })}>Ideia nova no Laboratório</NavLink>
    <NavLink to={paths.newProject()}>Novo projeto (história ou adaptação)</NavLink>
  </TopMenu>;
}

function MoreMenu({ route }: { route: Route }) {
  const { navigate } = useNavigation();
  return <TopMenu label="Mais" active={["candidates", "voices", "flow", "laboratory", "archived"].includes(route.page)}>
    <NavLink to={paths.candidates} current={route.page === "candidates"}><Sparkles aria-hidden="true" size={16} /> Personagens novos</NavLink>
    <NavLink to={paths.voices} current={route.page === "voices"}><AudioLines aria-hidden="true" size={16} /> Vozes</NavLink>
    <NavLink to={paths.flow} current={route.page === "flow"}><Link2 aria-hidden="true" size={16} /> Flow</NavLink>
    <NavLink to={paths.laboratory()} current={route.page === "laboratory"}><FlaskConical aria-hidden="true" size={16} /> Laboratório</NavLink>
    <NavLink to={paths.archived} current={route.page === "archived"}><Archive aria-hidden="true" size={16} /> Arquivados</NavLink>
    <a href={paths.inbox} onClick={event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.button !== 0) return;
      event.preventDefault();
      void navigate(paths.inbox).then(() => {
        if (window.location.hash === paths.inbox) showDestination(paths.inbox, { selector: "#agent-delegation" });
      });
    }}>Agente/Autonomia</a>
  </TopMenu>;
}

// ------------------------------------------------------------------ app

function Shell() {
  const [route, setRoute] = useState<Route>(() => parseHash(window.location.hash));
  const { navigate } = useNavigation();
  const pendingCounts = usePendingCounts(route);
  const projectId = route.page === "project" ? route.projectId : null;
  const flow = useFlowStatus(projectId);

  useEffect(() => {
    const onHash = () => setRoute(parseHash(window.location.hash));
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  useEffect(() => {
    const titles: Record<Route["page"], string> = {
      projects: "Séries",
      new: "Novo projeto",
      environment: "Ajustes",
      agents: "Agentes e cotas",
      flow: "Flow",
      laboratory: "Laboratório",
      publication: "Publicação",
      influencers: "Influencers",
      inbox: "Para aprovar",
      candidates: "Personagens novos",
      project: "Estúdio",
      library: "Biblioteca",
      voices: "Vozes",
      archived: "Arquivados",
      episode: "Novo episódio de série",
    };
    const areas = { estudio: "Estúdio", esteira: "Progresso por cena", roteiro: "Roteiro", cena: "Cena", historia: "História", biblioteca: "Biblioteca", prompts: "Prompts", analise: "Análise", producao: "Produção", fila: "Fila do Flow", influencer: "Influencer", publicacao: "Publicação" } as const;
    document.title = `${route.page === "project" ? areas[route.area] : titles[route.page]} · Dramatika Studio`;
    window.scrollTo(0, 0);
  }, [route]);

  const open = useCallback((projectId: string) => void navigate(paths.project(projectId)), [navigate]);
  const currentProjectId = "projectId" in route ? route.projectId : undefined;

  return (
    <div className={cx("app", route.page === "project" && "app--studio")}>
      <a className="skip-link" href="#conteudo">
        Pular para o conteúdo
      </a>
      <ShowDestination />
      <NewVersionBanner />
      <div className="studio-top-tools">
        <GoTo projectId={route.page === "project" ? route.projectId : undefined} />
        <VoiceConversation route={route} />
      </div>
      <header className="topbar">
        <NavLink to={paths.projects} className="brand">
          {/* Identidade Dramatika Studio (aprovada em 04/10/2026): o símbolo separado; nome e slogan como texto real. */}
          <span className="brand__mark" aria-hidden="true">
            <img src="/dramatika-simbolo-64.png" srcSet="/dramatika-simbolo-64.png 1x, /dramatika-simbolo-128.png 2x" alt="" width={26} height={26} />
          </span>
          <span className="brand__text">
            <span className="brand__name">Dramatika Studio</span>
            <span className="brand__slogan">Crie a história. Dirija cada detalhe.</span>
          </span>
        </NavLink>
        <nav className="topnav" aria-label="Principal">
          <NavLink to={paths.projects} className="topnav__link" current={route.page === "projects" || route.page === "episode" || route.page === "new" || (route.page === "project" && !["influencer", "biblioteca", "publicacao"].includes(route.area))}>
            <FolderOpen aria-hidden="true" size={16} strokeWidth={2} />
            Séries
          </NavLink>
          <NavLink to={paths.influencers} className="topnav__link" current={route.page === "influencers" || (route.page === "project" && route.area === "influencer")}>
            <UserRound aria-hidden="true" size={16} strokeWidth={2} />
            Influencers
          </NavLink>
          <NavLink to={paths.inbox} className="topnav__link" current={route.page === "inbox"}>
            <Inbox aria-hidden="true" size={16} strokeWidth={2} />
            Para aprovar {pendingCounts !== null && (
              <span className="topnav__count">(<strong>{pendingCounts.person} suas</strong> · {pendingCounts.total} no total)</span>
            )}
          </NavLink>
          <NavLink to={currentProjectId ? paths.library(currentProjectId) : paths.libraryProjects} className="topnav__link" current={route.page === "library" || (route.page === "project" && route.area === "biblioteca")}>
            <Library aria-hidden="true" size={16} strokeWidth={2} />
            Biblioteca
          </NavLink>
          <NavLink to={paths.publication()} className="topnav__link" current={route.page === "publication" || (route.page === "project" && route.area === "publicacao")}>
            <Megaphone aria-hidden="true" size={16} strokeWidth={2} />
            Publicação
          </NavLink>
          <MoreMenu route={route} />
        </nav>
        <div className="topbar__end">
          <FlowStatusIndicator projectId={currentProjectId} status={flow} />
          <CreateMenu />
          <NavLink to={paths.environment} className="topnav__link" current={route.page === "environment" || route.page === "agents"}>
            <Settings aria-hidden="true" size={16} strokeWidth={2} />
            Ajustes
          </NavLink>
          <ThemeToggle />
        </div>
      </header>
      <FlowAuthorizationBanner bridge={flow.bridge} onChanged={() => void flow.reload()} />
      <div id="conteudo" className="app-content" tabIndex={-1}>
        <BackToInbox route={route} />
        {route.page === "project" ? (
          route.area === "biblioteca" ? (
            <LibraryPage
              key={route.projectId}
              projectId={route.projectId}
              entityId={route.entityId}
              newKind={route.newKind}
              step={route.step}
              referenceId={route.referenceId}
              backBlockId={route.backBlockId}
            />
          ) : route.area === "esteira" ? (
            <PipelinePage key={`${route.projectId}:${route.panel ?? ""}`} projectId={route.projectId} initialPanel={route.panel} />
          ) : route.area === "roteiro" ? (
            <ScriptOverviewPage key={route.projectId} projectId={route.projectId} splitKey={route.splitKey} />
          ) : route.area === "cena" ? (
            <ScenePage key={route.projectId} projectId={route.projectId} blockId={route.blockId} />
          ) : route.area === "historia" ? (
            <StoryPage key={route.projectId} projectId={route.projectId} />
          ) : route.area === "analise" ? (
            <AnalysisPage key={route.projectId} projectId={route.projectId} runId={route.runId} />
          ) : route.area === "producao" ? (
            <ProductionPage key={route.projectId} projectId={route.projectId} />
          ) : route.area === "fila" ? (
            <QueuePage
              key={`${route.projectId}:${route.packId ?? ""}:${(route.itemCodes ?? []).join(",")}`}
              projectId={route.projectId}
              status={flow}
              packId={route.packId}
              itemCodes={route.itemCodes}
            />
          ) : route.area === "influencer" ? (
            <InfluencerPage key={route.projectId} projectId={route.projectId} entityId={route.entityId} tab={route.tab} />
          ) : route.area === "prompts" ? (
            <PromptsPage key={route.projectId} projectId={route.projectId} blockId={route.blockId} />
          ) : route.area === "publicacao" ? (
            <PublicationPage key={route.projectId} projectId={route.projectId} />
          ) : (
            <Workbench key={route.projectId} projectId={route.projectId} initialBlockId={route.blockId} initialTimeUs={route.timeUs} />
          )
        ) : route.page === "new" ? (
          <NewProject
            key={`${route.targetProjectId ?? ""}:${route.packageId ?? ""}`}
            targetProjectId={route.targetProjectId}
            initialPackageId={route.packageId}
            onOpen={open}
          />
        ) : route.page === "environment" ? (
          <Environment />
        ) : route.page === "agents" ? (
          <AgentsPage />
        ) : route.page === "flow" ? (
          <FlowPage bridge={flow.bridge} onChanged={() => void flow.reload()} />
        ) : route.page === "laboratory" ? (
          <LaboratoryPage
            key={`${route.refCode ?? ""}:${route.mechanismName ?? ""}:${route.ideaId ?? ""}:${route.subview ?? ""}`}
            refCode={route.refCode}
            mechanismName={route.mechanismName}
            ideaId={route.ideaId}
            subview={route.subview}
          />
        ) : route.page === "influencers" ? (
          route.view === "create" ? (
            <CreateInfluencer key={`${route.projectId ?? ""}:${route.entityId ?? ""}`} projectId={route.projectId} entityId={route.entityId} />
          ) : route.view === "video" ? (
            <NewInfluencerVideo
              key={`${route.projectId ?? ""}:${route.entityId ?? ""}:${route.motionId ?? ""}`}
              projectId={route.projectId}
              entityId={route.entityId}
              motionId={route.motionId}
            />
          ) : (
            <InfluencersHome />
          )
        ) : route.page === "publication" ? (
          <PublicationPage key={route.projectId ?? "queue"} projectId={route.projectId} />
        ) : route.page === "inbox" ? (
          <InboxPage key={`${route.requestSource ?? ""}:${route.requestId ?? route.entityId ?? route.sceneBlockId ?? "all"}`} entityId={route.entityId} requestId={route.requestId} requestSource={route.requestSource} returnTo={route.returnTo} sceneBlockId={route.sceneBlockId} sceneProjectId={route.sceneProjectId} />
        ) : route.page === "candidates" ? (
          <CandidatesPage key={`${route.tab ?? ""}:${route.candidateId ?? ""}`} tab={route.tab} candidateId={route.candidateId} />
        ) : route.page === "library" ? (
          <LibraryDirectory />
        ) : route.page === "voices" ? (
          <VoicesPage />
        ) : route.page === "archived" ? (
          <ArchivedPage />
        ) : route.page === "episode" ? (
          <div className="page page--narrow"><h1>Novo episódio de série</h1><NewEpisode initialOpen onCancel={() => void navigate(paths.series)} /></div>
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
