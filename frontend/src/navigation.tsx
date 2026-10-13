// Rotas por hash e navegação que respeita alterações não salvas.
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, type MouseEvent, type ReactNode } from "react";
import { useConfirm } from "./components/feedback";

const UUID = "[0-9a-fA-F-]{36}";

/** Áreas de um projeto, cada uma com página própria: revisar o vídeo, cadastrar a biblioteca, preparar prompts. */
export type ProjectArea = "estudio" | "esteira" | "roteiro" | "cena" | "historia" | "biblioteca" | "prompts" | "analise" | "producao" | "fila" | "influencer" | "publicacao";
export type EntityKindParam = "character" | "setting" | "prop";
export const LIBRARY_STEPS = ["quem", "aparencia", "imagens", "cenas", "conferir"] as const;
export type LibraryStep = (typeof LIBRARY_STEPS)[number];
/** Abas da ficha do influencer (UX-S4): `?aba=` no endereço da ficha; sem ela, a Visão geral. */
export const INFLUENCER_TABS = ["geral", "videos", "ficha", "posts", "mais"] as const;
export type InfluencerTab = (typeof INFLUENCER_TABS)[number];
export type CandidatesTab = "decidir" | "andamento" | "historico";
/** Origem de uma decisão aberta de outra página (?origem=): o id sozinho pode coincidir com o de outra origem. */
export const DECISION_SOURCES = ["trocar_pessoa", "roteiro", "cena", "prompt", "ficha_dramatica", "voz", "personagens_novos", "biblioteca"] as const;
export type DecisionSource = (typeof DECISION_SOURCES)[number];
const CANDIDATE_TABS: CandidatesTab[] = ["decidir", "andamento", "historico"];

export type Route =
  | { page: "projects"; seriesName?: string }
  | { page: "new"; targetProjectId?: string; packageId?: string }
  | { page: "environment" }
  | { page: "agents" }
  | { page: "flow" }
  | { page: "publication"; projectId?: string }
  /** Para aprovar; com `entityId`, só as pendências daquele item da Biblioteca (ex.: as imagens do Jonny). */
  | { page: "inbox"; entityId?: string; requestId?: string; requestSource?: DecisionSource; returnTo?: string;
      /** Revisão em conjunto de uma cena (?cena=&projeto=): o painel dos Prompts, agora em Para aprovar. */
      sceneBlockId?: string; sceneProjectId?: string }
  /** Personagens novos (G01): candidatos do Colab e do Gemini para aprovar; `?aba=` e `?candidato=` abrem a aba e o item. */
  | { page: "candidates"; tab?: CandidatesTab; candidateId?: string }
  | { page: "library" | "episode" | "voices" }
  /** Arquivados (T67): tudo o que a pessoa arquivou, com Restaurar. */
  | { page: "archived" }
  /** Área Influencers (T40): a lista, o criador guiado e o “Novo vídeo” em 3 passos. */
  | { page: "influencers"; view: "home" | "create" | "video"; projectId?: string; entityId?: string; motionId?: string }
  | {
      page: "project";
      projectId: string;
      area: ProjectArea;
      /** Estúdio e Prompts: cena (bloco) escolhida. */
      blockId?: string;
      /** Estúdio: instante (µs) para levar o vídeo ao abrir (ex.: "Ir ao trecho" da Análise). */
      timeUs?: number;
      /** Análise: execução escolhida. */
      runId?: string;
      /** Biblioteca: item aberto no percurso, ou "novo" com o tipo. Influencer: ficha aberta. */
      entityId?: string;
      newKind?: EntityKindParam;
      step?: LibraryStep;
      referenceId?: string;
      panel?: "tempo";
      /** Biblioteca aberta a partir de uma cena em Prompts: o bloco para onde voltar. */
      backBlockId?: string;
      /** Roteiro autoral: cena a dividir (vinda do Estúdio da obra autoral). */
      splitKey?: string;
      /** Fila do Flow: pacote de imagens e itens já escolhidos (“Gerar no Flow”). */
      packId?: string;
      itemCodes?: string[];
      /** Ficha do influencer: aba aberta. */
      tab?: InfluencerTab;
    }
  | {
      page: "laboratory";
      refCode?: string;
      mechanismName?: string;
      ideaId?: number;
      subview?: "acervo" | "mecanismos" | "oficina";
    };

const KINDS: EntityKindParam[] = ["character", "setting", "prop"];

function uuid(value: string | null | undefined): string | undefined {
  return value && new RegExp(`^${UUID}$`).test(value) ? value : undefined;
}

export function parseHash(hash: string): Route {
  const seriesRoute = /^#\/(?:series)?(?:\?(.*))?$/.exec(hash);
  if (seriesRoute) {
    const name = new URLSearchParams(seriesRoute[1] ?? "").get("serie")?.trim();
    return name ? { page: "projects", seriesName: name } : { page: "projects" };
  }
  if (hash === "#/biblioteca") return { page: "library" };
  if (hash === "#/vozes") return { page: "voices" };
  if (hash === "#/arquivados") return { page: "archived" };
  if (hash === "#/flow") return { page: "flow" };
  if (hash === "#/series/novo-episodio") return { page: "episode" };
  const studio = new RegExp(`^#/projeto/(${UUID})(?:\\?(.*))?$`).exec(hash);
  if (studio?.[1]) {
    const params = new URLSearchParams(studio[2] ?? "");
    const t = Number(params.get("t"));
    return {
      page: "project",
      projectId: studio[1],
      area: "estudio",
      blockId: uuid(params.get("bloco")),
      timeUs: params.has("t") && Number.isFinite(t) && t >= 0 ? Math.round(t) : undefined,
    };
  }
  const analysis = new RegExp(`^#/projeto/(${UUID})/analise(?:\\?(.*))?$`).exec(hash);
  if (analysis?.[1]) {
    const params = new URLSearchParams(analysis[2] ?? "");
    return { page: "project", projectId: analysis[1], area: "analise", runId: uuid(params.get("execucao")) };
  }
  const pipeline = new RegExp(`^#/projeto/(${UUID})/esteira(?:\\?(.*))?$`).exec(hash);
  if (pipeline?.[1]) return { page: "project", projectId: pipeline[1], area: "esteira", panel: new URLSearchParams(pipeline[2] ?? "").get("painel") === "tempo" ? "tempo" : undefined };
  const script = new RegExp(`^#/projeto/(${UUID})/roteiro(?:\\?(.*))?$`).exec(hash);
  if (script?.[1]) {
    const split = new URLSearchParams(script[2] ?? "").get("dividir");
    return { page: "project", projectId: script[1], area: "roteiro", splitKey: split && /^c\d{2,4}$/.test(split) ? split : undefined };
  }
  const story = new RegExp(`^#/projeto/(${UUID})/historia$`).exec(hash);
  if (story?.[1]) return { page: "project", projectId: story[1], area: "historia" };
  const queue = new RegExp(`^#/projeto/(${UUID})/fila(?:\\?(.*))?$`).exec(hash);
  if (queue?.[1]) {
    const params = new URLSearchParams(queue[2] ?? "");
    const raw = params.get("itens");
    const codes = (raw ?? "").split(",").filter((c) => /^[RB]\d{2,3}$/.test(c));
    // “-” = nenhum item marcado (todos já têm resultado aprovado); ausente = sem escolha.
    const itemCodes = raw === "-" ? [] : codes.length ? codes : undefined;
    return { page: "project", projectId: queue[1], area: "fila", packId: uuid(params.get("pacote")), itemCodes };
  }
  const production = new RegExp(`^#/projeto/(${UUID})/producao$`).exec(hash);
  if (production?.[1]) return { page: "project", projectId: production[1], area: "producao" };
  const publication = new RegExp(`^#/projeto/(${UUID})/publicacao$`).exec(hash);
  if (publication?.[1]) return { page: "project", projectId: publication[1], area: "publicacao" };
  const library = new RegExp(`^#/projeto/(${UUID})/biblioteca(?:/(${UUID}|novo))?(?:\\?(.*))?$`).exec(hash);
  if (library?.[1]) {
    const params = new URLSearchParams(library[3] ?? "");
    const step = params.get("passo");
    const kind = params.get("tipo");
    return {
      page: "project",
      projectId: library[1],
      area: "biblioteca",
      entityId: library[2] && library[2] !== "novo" ? library[2] : undefined,
      newKind: library[2] === "novo" ? (KINDS.find((k) => k === kind) ?? "character") : undefined,
      step: (LIBRARY_STEPS as readonly string[]).includes(step ?? "") ? (step as LibraryStep) : undefined,
      backBlockId: /^[\w-]{1,64}$/.test(params.get("voltar") ?? "") ? (params.get("voltar") as string) : undefined,
      referenceId: uuid(params.get("imagem")),
    };
  }
  const scene = new RegExp(`^#/projeto/(${UUID})/cena(?:/(${UUID}))?$`).exec(hash);
  if (scene?.[1]) return { page: "project", projectId: scene[1], area: "cena", blockId: scene[2] };
  const prompts = new RegExp(`^#/projeto/(${UUID})/prompts(?:/(${UUID}))?$`).exec(hash);
  if (prompts?.[1]) return { page: "project", projectId: prompts[1], area: "prompts", blockId: prompts[2] };
  const influencer = new RegExp(`^#/projeto/(${UUID})/influencer(?:/(${UUID}))?(?:\\?(.*))?$`).exec(hash);
  if (influencer?.[1]) {
    const tab = new URLSearchParams(influencer[3] ?? "").get("aba");
    return { page: "project", projectId: influencer[1], area: "influencer", entityId: influencer[2],
      tab: influencer[2] && (INFLUENCER_TABS as readonly string[]).includes(tab ?? "") ? (tab as InfluencerTab) : undefined };
  }
  if (hash === "#/ambiente") return { page: "environment" };
  if (hash === "#/ambiente/agentes") return { page: "agents" };
  const lab = new RegExp(`^#/laboratorio(?:\\?(.*))?$`).exec(hash);
  if (lab) {
    const params = new URLSearchParams(lab[1] ?? "");
    const sub = params.get("aba");
    const subview = sub === "acervo" || sub === "mecanismos" || sub === "oficina" ? sub : undefined;
    const ideaRaw = Number(params.get("ideia"));
    const ideaId = Number.isFinite(ideaRaw) && ideaRaw > 0 ? ideaRaw : undefined;
    return {
      page: "laboratory",
      refCode: params.get("ref") ?? undefined,
      mechanismName: params.get("mecanismo") ?? undefined,
      ideaId,
      subview,
    };
  }
  const influencers = /^#\/influencers(?:\/(criar|novo-video))?(?:\?(.*))?$/.exec(hash);
  if (influencers) {
    const params = new URLSearchParams(influencers[2] ?? "");
    return {
      page: "influencers",
      view: influencers[1] === "criar" ? "create" : influencers[1] === "novo-video" ? "video" : "home",
      projectId: uuid(params.get("projeto")),
      entityId: uuid(params.get(influencers[1] === "criar" ? "personagem" : "influencer")),
      motionId: uuid(params.get("movimento")),
    };
  }
  const inbox = /^#\/para-aprovar(?:\?(.*))?$/.exec(hash);
  if (inbox) {
    const params = new URLSearchParams(inbox[1] ?? "");
    // A presença de um pedido inválido mantém o escopo vazio; nunca abre outras decisões.
    const requestId = uuid(params.get("pedido")) ?? "";
    if (params.has("pedido")) {
      const origin = params.get("voltar") ?? "";
      // Volta só para telas do próprio estúdio de onde se decide: Influencers, páginas de projeto, candidatos, vozes.
      const allowed = origin === "#/influencers" || origin === "#/vozes" || /^#\/personagens-novos(?:\?[\w=&%-]*)?$/.test(origin)
        || new RegExp(`^#/projeto/${UUID}(?:/[\\w/-]*)?(?:\\?[\\w=&%-]*)?$`).test(origin);
      const source = params.get("origem");
      const requestSource = DECISION_SOURCES.find(s => s === source);
      return { page: "inbox", requestId, ...(requestSource ? { requestSource } : {}), ...(allowed ? { returnTo: origin } : {}) };
    }
    const sceneBlockId = uuid(params.get("cena"));
    const sceneProjectId = uuid(params.get("projeto"));
    if (sceneBlockId && sceneProjectId) {
      const origin = params.get("voltar") ?? "";
      const back = new RegExp(`^#/projeto/${sceneProjectId}(?:/[\\w/-]*)?$`).test(origin);
      return { page: "inbox", sceneBlockId, sceneProjectId, ...(back ? { returnTo: origin } : {}) };
    }
    const entityId = uuid(params.get("item"));
    return entityId ? { page: "inbox", entityId } : { page: "inbox" };
  }
  const candidates = /^#\/personagens-novos(?:\?(.*))?$/.exec(hash);
  if (candidates) {
    const params = new URLSearchParams(candidates[1] ?? "");
    const tab = params.get("aba");
    return {
      page: "candidates",
      tab: CANDIDATE_TABS.find((known) => known === tab),
      candidateId: uuid(params.get("candidato")),
    };
  }
  const publicationQueue = /^#\/publicacao(?:\?(.*))?$/.exec(hash);
  if (publicationQueue) return { page: "publication", projectId: uuid(new URLSearchParams(publicationQueue[1] ?? "").get("projeto")) };
  const novo = /^#\/novo(?:\?(.*))?$/.exec(hash);
  if (novo) {
    const params = new URLSearchParams(novo[1] ?? "");
    const target = params.get("destino");
    return {
      page: "new",
      targetProjectId: uuid(target),
      packageId: params.get("pacote") ?? undefined,
    };
  }
  return { page: "projects" };
}

export const paths = {
  projects: "#/",
  series: "#/series",
  seriesDetail: (name: string) => `#/series?${new URLSearchParams({ serie: name })}`,
  libraryProjects: "#/biblioteca",
  /** Biblioteca de vozes (todas as vozes, de todos os projetos). */
  voices: "#/vozes",
  /** Arquivados (T67): o que saiu das listas; Restaurar devolve. */
  archived: "#/arquivados",
  flowProjects: "#/flow",
  newEpisode: "#/series/novo-episodio",
  environment: "#/ambiente",
  agents: "#/ambiente/agentes",
  flow: "#/flow",
  /** Para aprovar: pendências agrupadas; decisões humanas individuais ou em lote conferido, pelas rotas existentes. */
  inbox: "#/para-aprovar",
  /** Para aprovar filtrado: só o que espera decisão de um item da Biblioteca. */
  inboxItem: (entityId: string) => `#/para-aprovar?item=${entityId}`,
  /** Uma decisão de troca específica; títulos e personagens podem se repetir. */
  inboxRequest: (requestId: string, returnTo = "#/influencers") => `#/para-aprovar?${new URLSearchParams({ pedido: requestId, voltar: returnTo })}`,
  /** Revisão em conjunto de uma cena, em Para aprovar (aprovação da cena, fichas, imagens e prompt numa decisão). */
  inboxScene: (projectId: string, blockId: string, returnTo: string) =>
    `#/para-aprovar?${new URLSearchParams({ cena: blockId, projeto: projectId, voltar: returnTo })}`,
  /** Uma decisão exata de outra origem (roteiro, prompt, ficha dramática, voz, candidato, Biblioteca), com volta. */
  inboxDecision: (source: DecisionSource, id: string, returnTo: string) =>
    `#/para-aprovar?${new URLSearchParams({ origem: source, pedido: id, voltar: returnTo })}`,
  /** Personagens novos: candidatos do Colab e do Gemini; aprovados viram item da Biblioteca, base para o Flow. */
  candidates: "#/personagens-novos",
  /** Um candidato: abre a aba da situação dele, a página em que está e a conferência. */
  candidate: (id: string) => `#/personagens-novos?candidato=${id}`,
  candidatesTab: (tab: CandidatesTab) => `#/personagens-novos?aba=${tab}`,
  publication: (id?: string) => `#/publicacao${id ? `?projeto=${id}` : ""}`,
  projectPublication: (id: string) => `#/projeto/${id}/publicacao`,
  /** Estúdio (revisar o vídeo); com o bloco, abre nele. */
  project: (id: string, blockId?: string | null) => `#/projeto/${id}${blockId ? `?bloco=${blockId}` : ""}`,
  /** Estúdio aberto num instante (e no bloco que o contém, se houver). */
  projectAt: (id: string, timeUs: number, blockId?: string | null) =>
    `#/projeto/${id}?${blockId ? `bloco=${blockId}&` : ""}t=${Math.max(0, Math.round(timeUs))}`,
  analysis: (id: string, runId?: string | null) => `#/projeto/${id}/analise${runId ? `?execucao=${runId}` : ""}`,
  story: (id: string) => `#/projeto/${id}/historia`,
  pipeline: (id: string, panel?: "tempo") => `#/projeto/${id}/esteira${panel ? "?painel=tempo" : ""}`,
  /** Visão Geral do Roteiro: todas as cenas numa tabela, com filtros, para abrir a Área de Trabalho de uma cena. */
  script: (id: string, splitKey?: string) => `#/projeto/${id}/roteiro${splitKey ? `?dividir=${splitKey}` : ""}`,
  /** Tela da cena: roteiro de produção, elenco e referências, falas e o próximo passo de UMA cena. */
  scene: (id: string, blockId?: string | null) => `#/projeto/${id}/cena${blockId ? `/${blockId}` : ""}`,
  library: (id: string) => `#/projeto/${id}/biblioteca`,
  production: (id: string) => `#/projeto/${id}/producao`,
  /** Fila do Flow (lugar próprio): com pacote e itens, abre com eles escolhidos para criar a fila (não envia). */
  queue: (id: string, options: { packId?: string; itemCodes?: string[] } = {}) => {
    const params = new URLSearchParams();
    if (options.packId) params.set("pacote", options.packId);
    if (options.itemCodes) params.set("itens", options.itemCodes.length ? options.itemCodes.join(",") : "-");
    const query = params.toString();
    return `#/projeto/${id}/fila${query ? `?${query}` : ""}`;
  },
  /** Item da Biblioteca; com ``backBlockId``, a página mostra o caminho de volta para essa cena em Prompts. */
  libraryItem: (id: string, entityId: string, step?: LibraryStep, backBlockId?: string) => {
    const params = new URLSearchParams();
    if (step) params.set("passo", step);
    if (backBlockId) params.set("voltar", backBlockId);
    const query = params.toString();
    return `#/projeto/${id}/biblioteca/${entityId}${query ? `?${query}` : ""}`;
  },
  libraryImage: (id: string, entityId: string, referenceId?: string | null) =>
    `#/projeto/${id}/biblioteca/${entityId}?passo=imagens${referenceId ? `&imagem=${referenceId}` : ""}`,
  libraryNew: (id: string, kind: EntityKindParam = "character") => `#/projeto/${id}/biblioteca/novo?tipo=${kind}`,
  prompts: (id: string, blockId?: string | null) => `#/projeto/${id}/prompts${blockId ? `/${blockId}` : ""}`,
  /** Módulo Influencer: lista, ficha (com o personagem), banco de movimentos e rascunhos de post. */
  influencer: (id: string, entityId?: string | null, tab?: InfluencerTab) =>
    `#/projeto/${id}/influencer${entityId ? `/${entityId}${tab ? `?aba=${tab}` : ""}` : ""}`,
  /** Área Influencers: lista de todos os projetos. */
  influencers: "#/influencers",
  /** Criar influencer (guiado); com o personagem, retoma a criação pelo mesmo endereço. */
  createInfluencer: (options: { projectId?: string; entityId?: string } = {}) => {
    const params = new URLSearchParams();
    if (options.projectId) params.set("projeto", options.projectId);
    if (options.entityId) params.set("personagem", options.entityId);
    const query = params.toString();
    return `#/influencers/criar${query ? `?${query}` : ""}`;
  },
  /** Novo vídeo do influencer em 3 passos; com influencer (e movimento), já abre com eles escolhidos. */
  influencerVideo: (options: { projectId?: string; entityId?: string; motionId?: string } = {}) => {
    const params = new URLSearchParams();
    if (options.projectId) params.set("projeto", options.projectId);
    if (options.entityId) params.set("influencer", options.entityId);
    if (options.motionId) params.set("movimento", options.motionId);
    const query = params.toString();
    return `#/influencers/novo-video${query ? `?${query}` : ""}`;
  },
  newProject: (options: { targetProjectId?: string; packageId?: string } = {}) => {
    const params = new URLSearchParams();
    if (options.targetProjectId) params.set("destino", options.targetProjectId);
    if (options.packageId) params.set("pacote", options.packageId);
    const query = params.toString();
    return query ? `#/novo?${query}` : "#/novo";
  },
  laboratory: (options?: { refCode?: string; mechanismName?: string; ideaId?: number; subview?: "acervo" | "mecanismos" | "oficina" }) => {
    const params = new URLSearchParams();
    if (options?.refCode) params.set("ref", options.refCode);
    if (options?.mechanismName) params.set("mecanismo", options.mechanismName);
    if (options?.ideaId) params.set("ideia", String(options.ideaId));
    if (options?.subview) params.set("aba", options.subview);
    const q = params.toString();
    return q ? `#/laboratorio?${q}` : "#/laboratorio";
  },
};

/** Troca o endereço sem navegar (ex.: o bloco escolhido no estúdio), para recarregar e voltar no mesmo lugar. */
export function replaceHash(hash: string): void {
  if (window.location.hash !== hash) window.history.replaceState(window.history.state, "", hash);
}

// ------------------------------------------------------------------ navegação com proteção

type Guard = () => boolean;

interface Navigation {
  /** `afterSave`: a tela acabou de salvar o que estava pendente (não pergunta de novo). */
  navigate: (hash: string, options?: { afterSave?: boolean }) => Promise<void>;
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
    async (hash: string, options: { afterSave?: boolean } = {}) => {
      if (window.location.hash === hash) return;
      if (!options.afterSave && guard.current?.()) {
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

/** A página avisa quando tem alterações não salvas: diálogo ao navegar no app e aviso do navegador ao fechar. */
export function useLeaveGuard(dirty: boolean): void {
  const { setGuard } = useNavigation();
  useEffect(() => {
    setGuard(dirty ? () => true : null);
    if (!dirty) return;
    const warn = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty, setGuard]);
  useEffect(() => () => setGuard(null), [setGuard]);
}

/** Link interno que respeita a proteção de alterações não salvas. */
export function NavLink({
  to,
  children,
  className,
  current,
  title,
}: {
  to: string;
  children: ReactNode;
  className?: string;
  current?: boolean;
  title?: string;
}) {
  const { navigate } = useNavigation();
  return (
    <a
      href={to}
      className={className}
      title={title}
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
