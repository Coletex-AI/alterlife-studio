// Etapas do episódio autoral e revisão do vídeo; ferramentas secundárias ficam recolhidas.
// Os contadores vêm do resumo leve da adaptação.
import { BookOpenText, ChevronRight, Clapperboard, Factory, FileText, Library, ListChecks, LoaderCircle, RotateCcw, Rows3, ScanSearch, Send, Sparkles, SquarePlay, type LucideIcon } from "lucide-react";
import type { AdaptationOverview } from "../api/types";
import { NavLink, paths, type ProjectArea } from "../navigation";
import { cx } from "./ui";

interface Props {
  projectId: string;
  area: ProjectArea;
  authored: boolean;
  /** Cena escolhida: passa entre Estúdio e Prompts. */
  blockId?: string | null;
  overview?: AdaptationOverview | null;
  /** Análise em andamento ou pontos de atenção da última análise. */
  analysis?: { running?: boolean; attention?: number } | null;
}

interface Item {
  area: ProjectArea;
  label: string;
  hint: string;
  Icon: LucideIcon;
  to: string;
  pending?: number;
  empty?: boolean;
  stale?: number;
  proposals?: number;
  running?: boolean;
  attention?: number;
}

export function ProjectNav({ projectId, area, authored, blockId, overview, analysis }: Props) {
  const items: Item[] = [
    { area: "estudio", label: "Estúdio", hint: "revisar o vídeo, os blocos e as falas", Icon: Clapperboard, to: paths.project(projectId, blockId) },
    { area: "esteira", label: "Progresso por cena", hint: "cada cena da leitura ao pacote: o que trava e o próximo passo", Icon: ListChecks, to: paths.pipeline(projectId) },
    { area: "roteiro", label: "Roteiro", hint: "visão geral do roteiro: todas as cenas, a situação de cada uma e o que falta", Icon: Rows3, to: paths.script(projectId) },
    { area: "cena", label: "Cenas", hint: "uma cena por vez: roteiro de produção, elenco, referências, falas e o próximo passo", Icon: SquarePlay, to: paths.scene(projectId, blockId) },
    { area: "historia", label: "História", hint: "a leitura do vídeo: contexto e o que acontece em cada bloco", Icon: BookOpenText, to: paths.story(projectId) },
    {
      area: "biblioteca",
      label: authored ? "Biblioteca (elenco e cenários)" : "Biblioteca",
      hint: "personagens, cenários e objetos",
      Icon: Library,
      to: paths.library(projectId),
      pending: overview?.library.pending,
      empty: overview?.library.items === 0,
    },
    {
      area: "prompts",
      label: "Prompts",
      hint: "o texto de cada cena",
      Icon: FileText,
      to: paths.prompts(projectId, blockId),
      pending: overview ? overview.prompts.blocks - (overview.prompts.counts.approved ?? 0) : undefined,
      stale: overview ? overview.prompts.counts.stale + overview.library.stale : 0,
      proposals: overview?.prompts.pending_proposals ?? 0,
    },
    {
      area: "analise",
      label: "Análise",
      hint: "análise automática do vídeo, pontos de atenção e comparação",
      Icon: ScanSearch,
      to: paths.analysis(projectId),
      running: analysis?.running,
      attention: analysis?.attention,
    },
    {
      area: "producao",
      label: authored ? "Montagem" : "Produção",
      hint: "pacote para gerar no Flow, resultados para revisar e montagem",
      Icon: Factory,
      to: paths.production(projectId),
    },
    {
      area: "fila",
      label: "Fila do Flow",
      hint: "gerar as imagens dos pacotes no Flow pela extensão: conexão, andamento e resultados",
      Icon: Send,
      to: paths.queue(projectId),
    },
    {
      area: "publicacao",
      label: "Publicação",
      hint: "fila de episódios, legenda, arquivo e números manuais (nenhum envio)",
      Icon: Send,
      to: paths.projectPublication(projectId),
    },
  ];
  const primaryAreas: ProjectArea[] = authored
    ? ["roteiro", "biblioteca", "cena", "producao", "publicacao"]
    : ["estudio", "historia", "analise"];
  const primary = primaryAreas.map((key) => items.find((item) => item.area === key)!);
  const technical = authored
    ? ["esteira", "prompts", "analise", "fila", "historia"].map((key) => items.find((item) => item.area === key)!)
    : items.filter((item) => !primaryAreas.includes(item.area));
  const renderLink = (item: Item) => (
    <ProjectNavLink key={item.area} item={item} current={item.area === area} />
  );
  return (
    <nav className="project-nav" aria-label="Páginas do projeto">
      <div className="project-nav__primary">{primary.map(renderLink)}</div>
      <details key={`${projectId}:${area}`} className="project-nav__technical" open={technical.some((item) => item.area === area)}>
        <summary>Mais ferramentas</summary>
        <div className="project-nav__tools">{technical.map(renderLink)}</div>
      </details>
    </nav>
  );
}

function ProjectNavLink({ item, current }: { item: Item; current: boolean }) {
  return (
        <NavLink
          to={item.to}
          className={cx("project-nav__link", current && "is-current")}
          current={current}
          title={`${item.label}: ${item.hint}`}
        >
          <item.Icon aria-hidden="true" size={16} strokeWidth={2} />
          <span className="project-nav__label">{item.label}</span>{" "}
          {(item.stale ?? 0) > 0 && (
            <span className="project-nav__badge project-nav__badge--stale" title="Aprovações desatualizadas na biblioteca ou nos prompts">
              <RotateCcw aria-hidden="true" size={12} strokeWidth={2.25} />
              <span className="mono">{item.stale}</span> <span className="sr-only">desatualizado(s)</span>
            </span>
          )}{" "}
          {(item.proposals ?? 0) > 0 && (
            <span className="project-nav__badge project-nav__badge--proposal" title="Propostas do agente aguardando comparação">
              <Sparkles aria-hidden="true" size={12} strokeWidth={2.25} />
              <span className="mono">{item.proposals}</span> <span className="sr-only">proposta{item.proposals === 1 ? "" : "s"}</span>
            </span>
          )}{" "}
          {item.running && (
            <span className="project-nav__badge project-nav__badge--running" title="Análise em andamento">
              <LoaderCircle aria-hidden="true" size={12} strokeWidth={2.25} className="spin" /> em andamento
            </span>
          )}{" "}
          {!item.running && (item.attention ?? 0) > 0 && (
            <span className="project-nav__badge" title="Pontos de atenção da última análise">
              <span className="mono">{item.attention}</span> {item.attention === 1 ? "ponto" : "pontos"}
            </span>
          )}{" "}
          {item.empty ? (
            <span className="project-nav__badge">vazia</span>
          ) : (
            (item.pending ?? 0) > 0 && (
              <span className="project-nav__badge" title={`${item.pending} pendente(s)`}>
                <span className="mono">{item.pending}</span> {item.pending === 1 ? "pendente" : "pendentes"}
              </span>
            )
          )}
        </NavLink>
  );
}

/** Caminho de volta ao projeto: autoral entra no Roteiro; vídeo entra no Estúdio. */
export function ProjectCrumbs({ projectId, authored, name, page, pageTo, current }: { projectId: string; authored: boolean; name: string; page: string; pageTo?: string; current?: string }) {
  return (
    <nav className="crumbs" aria-label="Você está em">
      <NavLink to={paths.series}>Séries</NavLink>
      <ChevronRight aria-hidden="true" size={14} strokeWidth={2} />
      <NavLink to={authored ? paths.script(projectId) : paths.project(projectId)}>{name}</NavLink>
      <ChevronRight aria-hidden="true" size={14} strokeWidth={2} />
      {current ? (
        <>
          <NavLink to={pageTo ?? "#"}>{page}</NavLink>
          <ChevronRight aria-hidden="true" size={14} strokeWidth={2} />
          <span aria-current="page">{current}</span>
        </>
      ) : (
        <span aria-current="page">{page}</span>
      )}
    </nav>
  );
}
