// Navegação entre as páginas de um projeto: Estúdio (revisar o vídeo), Biblioteca e Prompts.
// Os contadores vêm do resumo leve da adaptação; o nome do projeto continua visível em todas.
import { ChevronRight, Clapperboard, FileText, Library, RotateCcw, Sparkles, type LucideIcon } from "lucide-react";
import type { AdaptationOverview } from "../api/types";
import { NavLink, paths, type ProjectArea } from "../navigation";
import { cx } from "./ui";

interface Props {
  projectId: string;
  area: ProjectArea;
  /** Cena escolhida: passa entre Estúdio e Prompts. */
  blockId?: string | null;
  overview?: AdaptationOverview | null;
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
}

export function ProjectNav({ projectId, area, blockId, overview }: Props) {
  const items: Item[] = [
    { area: "estudio", label: "Estúdio", hint: "revisar o vídeo, os blocos e as falas", Icon: Clapperboard, to: paths.project(projectId, blockId) },
    {
      area: "biblioteca",
      label: "Biblioteca",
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
  ];
  return (
    <nav className="project-nav" aria-label="Páginas do projeto">
      {items.map((item) => (
        <NavLink
          key={item.area}
          to={item.to}
          className={cx("project-nav__link", item.area === area && "is-current")}
          current={item.area === area}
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
      ))}
    </nav>
  );
}

/** Caminho "Projetos › projeto › página" das páginas Biblioteca e Prompts. */
export function ProjectCrumbs({ projectId, name, page, pageTo, current }: { projectId: string; name: string; page: string; pageTo?: string; current?: string }) {
  return (
    <nav className="crumbs" aria-label="Você está em">
      <NavLink to={paths.projects}>Projetos</NavLink>
      <ChevronRight aria-hidden="true" size={14} strokeWidth={2} />
      <NavLink to={paths.project(projectId)}>{name}</NavLink>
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
