// Biblioteca geral (#/biblioteca): achar o projeto pela busca (nome do projeto ou de um item) e pelos grupos
// série · avulsos · testes, numa lista compacta com capa. Abrir leva à Biblioteca do projeto; nada é criado aqui.
import { Library, Search } from "lucide-react";
import { useState } from "react";
import { api, errorMessage, urls } from "../../api/client";
import type { CatalogItem, ProjectSummary } from "../../api/types";
import { Button, Callout, cx } from "../../components/ui";
import { normalizeSearch } from "../../lib/goTo";
import { groupProjects } from "../../lib/projectSeries";
import { useResource } from "../../lib/useResource";
import { NavLink, paths } from "../../navigation";
import { TestArchive } from "./TestArchive";

type GroupKind = "series" | "avulsos" | "testes";
type Filter = "todos" | GroupKind;

const FILTERS: { id: Filter; label: string }[] = [
  { id: "todos", label: "Todos" },
  { id: "series", label: "Séries" },
  { id: "avulsos", label: "Avulsos" },
  { id: "testes", label: "Testes" },
];

const KIND_WORDS: Record<CatalogItem["kind"], [string, string]> = {
  character: ["no elenco", "no elenco"],
  setting: ["cenário", "cenários"],
  prop: ["objeto", "objetos"],
};

interface Group {
  key: string;
  kind: GroupKind;
  title: string;
  projects: ProjectSummary[];
}

export function LibraryDirectory() {
  const projects = useResource(() => api.listProjects(), "library-directory:projects");
  const publication = useResource(() => api.publicationQueue(), "library-directory:publication");
  const catalog = useResource(() => api.libraryCatalog(), "library-directory:catalog");
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<Filter>("todos");
  const list = projects.data ?? [];
  const itemsByProject = new Map<string, CatalogItem[]>();
  for (const item of catalog.data ?? []) itemsByProject.set(item.project_id, [...(itemsByProject.get(item.project_id) ?? []), item]);

  const grouped = groupProjects(list, publication.data);
  const inSeries = new Set(grouped.series.flatMap((group) => group.projects.map((project) => project.id)));
  const inTrials = new Set(grouped.trials.map((project) => project.id));
  // Avulsos = todo projeto que não é episódio de série nem teste: a Biblioteca nunca esconde um projeto.
  const singles = list.filter((project) => !inSeries.has(project.id) && !inTrials.has(project.id));
  const groups: Group[] = [
    ...grouped.series.map((group): Group => ({ key: `serie:${group.name}`, kind: "series", title: group.name, projects: group.projects })),
    { key: "avulsos", kind: "avulsos", title: "Avulsos", projects: singles },
    { key: "testes", kind: "testes", title: "Ensaios e testes", projects: grouped.trials },
  ];

  // Busca pelo nome do projeto ou de um item; achado só pelo item, a linha diz qual (“Tem: Jonny”).
  const q = normalizeSearch(query);
  const hits = new Map<string, string[]>();
  for (const project of list) {
    if (!q || normalizeSearch(project.name).includes(q)) hits.set(project.id, []);
    else {
      const names = (itemsByProject.get(project.id) ?? []).filter((item) => normalizeSearch(item.name).includes(q)).map((item) => item.name);
      if (names.length > 0) hits.set(project.id, names);
    }
  }
  const searched = groups.map((group) => ({ ...group, projects: group.projects.filter((project) => hits.has(project.id)) }));
  const count = (kind: Filter) => searched.filter((g) => kind === "todos" || g.kind === kind).reduce((n, g) => n + g.projects.length, 0);
  const shown = searched.filter((group) => (filter === "todos" || group.kind === filter) && group.projects.length > 0);

  return (
    <div className="page library-dir">
      <header className="page-header">
        <div>
          <h1>Biblioteca</h1>
          <p className="page-header__lead">Personagens, cenários, objetos e imagens de cada projeto. Busque pelo projeto ou pelo nome de um item.</p>
        </div>
        <details className="library-more">
          <summary className="btn btn--ghost btn--sm">Mais ações</summary>
          <div className="library-more__panel">
            <TestArchive />
          </div>
        </details>
      </header>

      <div className="library-toolbar" role="search">
        <label className="library-search">
          <Search aria-hidden="true" size={16} strokeWidth={2} />
          <span className="sr-only">Buscar projeto ou item</span>
          <input type="search" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Buscar projeto ou item (ex.: Jonny)" autoComplete="off" />
        </label>
        <div className="filter-group" role="group" aria-label="Mostrar">
          {FILTERS.map(({ id, label }) => (
            <button key={id} type="button" className={cx("filter-group__btn", filter === id && "is-active")} aria-pressed={filter === id} onClick={() => setFilter(id)}>
              {label} <span className="mono">{count(id)}</span>
            </button>
          ))}
        </div>
      </div>

      {projects.error && !projects.data ? (
        <Callout tone="error" title="Não foi possível listar os projetos." role="alert">
          <p>{errorMessage(projects.error)}</p>
          <Button size="sm" onClick={() => void projects.reload()}>Tentar de novo</Button>
        </Callout>
      ) : !projects.data ? (
        <p role="status">Carregando projetos…</p>
      ) : list.length === 0 ? (
        <Callout title="Ainda não há projetos.">
          <NavLink to={paths.series} className="btn btn--secondary">Ver séries e projetos</NavLink>
        </Callout>
      ) : (
        <>
          {!!catalog.error && (
            <Callout tone="warning" title="Não foi possível contar os itens de cada Biblioteca.">
              <p>{errorMessage(catalog.error)} Os projetos continuam abrindo normalmente.</p>
              <Button size="sm" onClick={() => void catalog.reload()}>Tentar de novo</Button>
            </Callout>
          )}
          {shown.length === 0 ? (
            <div className="library-dir__empty" role="status">
              <p>{q ? `Nenhum projeto ou item com “${query.trim()}”${filter === "todos" ? "" : " neste filtro"}.` : "Nenhum projeto neste filtro."}</p>
              {q && <Button size="sm" onClick={() => setQuery("")}>Limpar busca</Button>}
            </div>
          ) : (
            shown.map((group) => {
              const rows = (
                <ul className="library-dir__list">
                  {group.projects.map((project) => (
                    <ProjectRow key={project.id} project={project} items={itemsByProject.get(project.id)} counted={!!catalog.data} hits={hits.get(project.id) ?? []} />
                  ))}
                </ul>
              );
              const title = (
                <>
                  {group.title} <span className="project-group__count">{group.projects.length}</span>
                </>
              );
              // Testes ficam recolhidos na lista completa; com busca ou no filtro “Testes”, aparecem abertos.
              return group.kind === "testes" && filter === "todos" && !q ? (
                <details key={group.key} className="library-dir__group library-dir__group--trials" data-testid="library-group">
                  <summary>{title}</summary>
                  {rows}
                </details>
              ) : (
                <section key={group.key} className="library-dir__group" aria-label={group.title} data-testid="library-group">
                  <h2>{title}</h2>
                  {rows}
                </section>
              );
            })
          )}
        </>
      )}
    </div>
  );
}

function ProjectRow({ project, items = [], counted, hits }: { project: ProjectSummary; items?: CatalogItem[]; counted: boolean; hits: string[] }) {
  const cover = items.find((i) => i.kind === "character" && i.cover_asset_id)?.cover_asset_id ?? items.find((i) => i.cover_asset_id)?.cover_asset_id ?? project.cover_frame_id;
  const kinds = (Object.keys(KIND_WORDS) as CatalogItem["kind"][])
    .map((kind) => [kind, items.filter((i) => i.kind === kind).length] as const)
    .filter(([, n]) => n > 0)
    .map(([kind, n]) => `${n} ${KIND_WORDS[kind][n === 1 ? 0 : 1]}`);
  return (
    <li className="library-dir__row" data-testid="library-project">
      <span className="library-dir__cover" aria-hidden="true">
        {cover ? <img src={urls.asset(cover)} alt="" width={48} height={64} loading="lazy" /> : <Library size={20} strokeWidth={1.5} />}
      </span>
      <div className="library-dir__body">
        <h3 className="library-dir__name">
          <NavLink to={paths.library(project.id)}>{project.name}</NavLink>
        </h3>
        {counted && (
          <p className="library-dir__meta">
            {items.length === 0 ? "Biblioteca vazia" : `${items.length} ${items.length === 1 ? "item" : "itens"} · ${kinds.join(" · ")}`}
          </p>
        )}
        {hits.length > 0 && (
          <p className="library-dir__hits" data-testid="library-project-hits">
            Tem: {hits.slice(0, 4).join(", ")}
            {hits.length > 4 ? ` e mais ${hits.length - 4}` : ""}
          </p>
        )}
      </div>
      <NavLink to={paths.library(project.id)} className="btn btn--secondary btn--sm">
        Abrir Biblioteca
      </NavLink>
    </li>
  );
}
