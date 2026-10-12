// Página da Biblioteca do projeto: começa nos itens que já existem (busca, filtro por tipo e as pendências de cada
// um); cadastrar e importar ficam em “Adicionar”. Abre o percurso guiado de um item. Usa a mesma API da etapa 2.
import { ArrowLeft, ArrowRight, Box, FileUp, ImageOff, Inbox, MapPin, Plus, RefreshCw, RotateCcw, Search, Sparkles, Upload, User, X } from "lucide-react";
import { useEffect, useState } from "react";
import { api, errorMessage, urls } from "../../api/client";
import type { PendingItem } from "../../api/caixa";
import type { AdaptationOverview, EntityKind, EntityView, LibraryView, PilotSuggestionsView, SuggestionView, Workspace } from "../../api/types";
import { useToast } from "../../components/feedback";
import { ProjectCrumbs, ProjectNav } from "../../components/ProjectNav";
import { approvedBy, StatusBadge } from "../../components/ReviewStatus";
import { Button, Callout, cx } from "../../components/ui";
import { ImagePreview } from "../../components/ImageViewer";
import { useDirtySet } from "../../lib/dirty";
import { ENTITY_KIND_ORDER, ENTITY_KINDS } from "../../lib/labels";
import { normalizeSearch } from "../../lib/goTo";
import { useResource } from "../../lib/useResource";
import { isAuthoredProject } from "../../lib/nextStep";
import { NavLink, paths, useLeaveGuard, useNavigation, type EntityKindParam, type LibraryStep } from "../../navigation";
import { showDestination } from "../../components/ShowDestination";
import { AssetPackSection } from "./AssetPackSection";
import { EntityFlow } from "./EntityFlow";
import { ImageFillChoice, ImageFillStatus } from "./ImageFill";
import { PersonaExport, PersonaImport } from "./PersonaPackage";
import { coverOf, nextStep, pad } from "./model";
import { KIND_ICONS, PilotExample } from "./parts";
import { TestArchive } from "./TestArchive";
import { CharacterVoice } from "./CharacterVoice";
import type { CharacterVoice as CharacterVoiceView, Voice } from "../../api/vozes";

interface Props {
  projectId: string;
  entityId?: string;
  newKind?: EntityKindParam;
  step?: LibraryStep;
  referenceId?: string;
  /** Veio de uma cena em Prompts: mostra o caminho de volta. */
  backBlockId?: string;
}

export function LibraryPage({ projectId, entityId, newKind, step, referenceId, backBlockId }: Props) {
  const workspace = useResource(() => api.getProject(projectId), projectId);
  const library = useResource(() => api.getLibrary(projectId), `${projectId}:biblioteca`);
  const suggestions = useResource(() => api.pilotSuggestions(projectId), `${projectId}:sugestoes`);
  const overview = useResource<AdaptationOverview>(() => api.adaptationOverview(projectId), `${projectId}:resumo`);
  const { dirty, mark } = useDirtySet(() => undefined);
  useLeaveGuard(dirty);
  useEffect(() => {
    if (step !== "imagens" || !referenceId || !library.data || !workspace.data) return;
    const frame = requestAnimationFrame(() => {
      const image = document.getElementById(`library-image-${referenceId}`);
      image?.focus({ preventScroll: true });
      image?.scrollIntoView({ block: "center" });
    });
    return () => cancelAnimationFrame(frame);
  }, [step, referenceId, library.data, workspace.data]);

  const reload = async () => {
    await Promise.all([library.reload(), suggestions.reload(), overview.reload()]);
  };

  if ((workspace.loading && !workspace.data) || (library.loading && !library.data)) {
    return (
      <div className="page" role="status" aria-busy="true">
        <p className="page-loading">Carregando biblioteca…</p>
      </div>
    );
  }
  if (!workspace.data || !library.data) {
    return (
      <div className="page page--narrow">
        <Callout tone="error" title="Não foi possível abrir a biblioteca." role="alert">
          <p>{errorMessage(workspace.error ?? library.error)}</p>
          <Button size="sm" icon={RefreshCw} onClick={() => void Promise.all([workspace.reload(), library.reload()])}>
            Tentar de novo
          </Button>
        </Callout>
      </div>
    );
  }

  const ws = workspace.data;
  const flowOpen = entityId !== undefined || newKind !== undefined;
  const entity = entityId ? (library.data.entities.find((e) => e.id === entityId) ?? null) : null;

  return (
    <div className="page page--library">
      <header className="project-head">
        <ProjectCrumbs
          projectId={projectId}
          authored={isAuthoredProject(ws.project)}
          name={ws.project.name}
          page="Biblioteca"
          pageTo={paths.library(projectId)}
          current={flowOpen ? (entity?.name ?? (newKind ? newTitle(newKind) : "Item")) : undefined}
        />
        <ProjectNav projectId={projectId} area="biblioteca" authored={isAuthoredProject(ws.project)} overview={overview.data} />
      </header>

      {backBlockId && (
        <p className="back-to-scene" data-testid="back-to-scene">
          <NavLink to={paths.prompts(projectId, backBlockId)} className="btn btn--secondary btn--sm">
            <ArrowLeft aria-hidden="true" size={14} strokeWidth={2} />
            <span>
              Voltar à cena
              {(() => {
                const position = ws.blocks.find((b) => b.id === backBlockId)?.position;
                return position ? ` ${String(position).padStart(2, "0")}` : "";
              })()}{" "}
              em Prompts
            </span>
          </NavLink>
          <span className="muted small">Depois de conferir ou aprovar aqui, volte para ver o que ainda falta na cena.</span>
        </p>
      )}

      {flowOpen ? (
        entityId && !entity ? (
          <Callout tone="warning" title="Este item não está na biblioteca." role="alert">
            <p>Ele pode ter sido removido. O histórico do projeto guarda as revisões.</p>
            <NavLink to={paths.library(projectId)} className="btn btn--secondary btn--sm">
              <span>Voltar à Biblioteca</span>
            </NavLink>
          </Callout>
        ) : (
          <>
            {entity && <ImageFillStatus key={entity.id} entityId={entity.id} onProposed={reload} />}
            <EntityFlow
              key={entity?.id ?? `novo-${newKind}`}
              workspace={ws}
              entity={entity}
              newKind={newKind ?? "character"}
              step={entity ? (step ?? "quem") : "quem"}
              example={suggestions.data?.example ?? null}
              mark={mark}
              onChanged={reload}
            />
          </>
        )
      ) : (
        <LibraryHome workspace={ws} library={library.data} suggestions={suggestions.data} onChanged={reload} />
      )}
    </div>
  );
}

function newTitle(kind: EntityKindParam): string {
  return kind === "setting" ? "Novo cenário" : kind === "prop" ? "Novo objeto" : "Novo personagem";
}

// ------------------------------------------------------------------ início da biblioteca

type Filter = "all" | EntityKind;
const FILTER_LABELS: Record<Filter, string> = { all: "Todos", character: "Elenco", setting: "Cenários", prop: "Objetos" };

function LibraryHome({
  workspace,
  library,
  suggestions,
  onChanged,
}: {
  workspace: Workspace;
  library: LibraryView;
  suggestions: PilotSuggestionsView | null;
  onChanged: () => Promise<void>;
}) {
  const { navigate } = useNavigation();
  const projectId = workspace.project.id;
  const [filter, setFilter] = useState<Filter>("all");
  const [query, setQuery] = useState("");
  const [adding, setAdding] = useState(false);
  const [exampleOpen, setExampleOpen] = useState(false);
  const entities = library.entities;
  const empty = entities.length === 0;
  const hasScenes = workspace.blocks.length > 0;
  const pilot = !!suggestions?.example || (suggestions?.items.length ?? 0) > 0;
  const q = normalizeSearch(query);
  const searched = q ? entities.filter((e) => [e.name, ...e.variants.map((v) => v.name)].some((name) => normalizeSearch(name).includes(q))) : entities;
  const shown = filter === "all" ? searched : searched.filter((e) => e.kind === filter);
  const approved = entities.filter((e) => nextStep(e, hasScenes).done).length;
  const voices = useResource(() => api.voices(), "vozes");
  const characterVoices = useResource(() => api.characterVoices(projectId), `${projectId}:vozes-personagens`);
  // O que já está em Para aprovar, por item: o cartão aponta para lá, filtrado pelo item.
  const pending = useResource(() => api.pendingDecisions(), `${projectId}:biblioteca-pendencias`);
  const waiting = new Map<string, PendingItem[]>();
  for (const item of pending.data?.items ?? []) {
    if (item.entity_id) waiting.set(item.entity_id, [...(waiting.get(item.entity_id) ?? []), item]);
  }
  const reloadVoices = async () => {
    await Promise.all([voices.reload(), characterVoices.reload()]);
  };
  const changed = async () => {
    await Promise.all([onChanged(), pending.reload()]);
  };

  const choices = (
    <section
      id="library-add"
      className={cx("library-start", !empty && "library-start--compact")}
      aria-labelledby="library-start-title"
      data-testid="library-add"
    >
      <div className="library-start__head">
        <h2 id="library-start-title" className="library-start__title">
          {empty ? "Por onde começar" : "Adicionar à Biblioteca"}
        </h2>
        {!empty && (
          <Button variant="ghost" size="sm" icon={X} onClick={() => setAdding(false)}>
            Fechar
          </Button>
        )}
      </div>
      <div className="library-start__choices">
        <div className="start-choice">
          <span className="start-choice__icon" aria-hidden="true">
            <User size={20} strokeWidth={1.75} />
          </span>
          <div className="start-choice__body">
            <strong>Criar meu personagem</strong>
            <span>Do zero, com as suas palavras e imagens. Uma aparência basta; outras são opcionais.</span>
            <div className="start-choice__actions">
              <Button variant="primary" icon={Plus} onClick={() => void navigate(paths.libraryNew(projectId, "character"))}>
                Criar meu personagem
              </Button>
              <Button variant="ghost" size="sm" icon={MapPin} onClick={() => void navigate(paths.libraryNew(projectId, "setting"))}>
                Novo cenário
              </Button>
              <Button variant="ghost" size="sm" icon={Box} onClick={() => void navigate(paths.libraryNew(projectId, "prop"))}>
                Novo objeto
              </Button>
            </div>
          </div>
        </div>
        <ImageFillChoice projectId={projectId} onCreated={onChanged} />
        <div className="start-choice">
          <span className="start-choice__icon" aria-hidden="true">
            <Upload size={20} strokeWidth={1.75} />
          </span>
          <div className="start-choice__body">
            <strong>Trazer um personagem pronto</strong>
            <span>O pacote .persona.zip baixado na Biblioteca ou no cartão do Influencer de outro projeto.</span>
            <PersonaImport key={projectId} projectId={projectId} onImported={changed} />
          </div>
        </div>
        {!empty && (
          <div className="start-choice">
            <span className="start-choice__icon" aria-hidden="true">
              <FileUp size={20} strokeWidth={1.75} />
            </span>
            <div className="start-choice__body">
              <strong>Importar imagens geradas no Flow</strong>
              <span>Cada arquivo entra no item certo pelo prefixo do pacote, em rascunho, para você conferir.</span>
              <div className="start-choice__actions">
                <Button
                  size="sm"
                  onClick={() => showDestination(window.location.hash, { selector: '[data-testid="asset-pack"] label[for^="asset-import-"]' })}
                >
                  Abrir os pacotes de imagens
                </Button>
              </div>
            </div>
          </div>
        )}
        {pilot && (
          <div className="start-choice">
            <span className="start-choice__icon" aria-hidden="true">
              <Sparkles size={20} strokeWidth={1.75} />
            </span>
            <div className="start-choice__body">
              <strong>Usar o exemplo do piloto</strong>
              <span>Veja como os personagens e objetos do piloto foram descritos e acrescente só o que quiser, como rascunho.</span>
              <div className="start-choice__actions">
                <Button aria-expanded={exampleOpen} aria-controls="pilot-panel" onClick={() => setExampleOpen(!exampleOpen)}>
                  {exampleOpen ? "Fechar o exemplo" : "Ver o exemplo do piloto"}
                </Button>
              </div>
            </div>
          </div>
        )}
      </div>
      {empty && (
        <ol className="library-howto" aria-label="Como funciona o cadastro">
          <li>Quem é</li>
          <li>Como aparece</li>
          <li>Imagens de referência (opcional)</li>
          <li>Onde aparece</li>
          <li>Conferir e aprovar</li>
          <li>Depois: preparar os prompts</li>
        </ol>
      )}
    </section>
  );

  return (
    <>
      <div className="page-header">
        <div>
          <h1>Biblioteca</h1>
          <p className="page-header__lead">
            Quem e o que aparece no seu vídeo: personagens, cenários e objetos, com as imagens e o que falta aprovar em cada um.
          </p>
        </div>
        <div className="library-head__side">
          {!empty && (
            <p className="library-summary mono" aria-label="Situação da biblioteca">
              {entities.length} {entities.length === 1 ? "item" : "itens"} · {approved} pronto(s) para os prompts
            </p>
          )}
          <div className="library-head__actions">
            {!empty && (
              <Button variant="primary" icon={Plus} aria-expanded={adding} aria-controls="library-add" onClick={() => setAdding(!adding)}>
                Adicionar
              </Button>
            )}
            <details className="library-more">
              <summary className="btn btn--ghost btn--sm">Mais ações</summary>
              <div className="library-more__panel">
                <TestArchive projectId={projectId} onChanged={onChanged} />
              </div>
            </details>
          </div>
        </div>
      </div>

      {(empty || adding) && choices}
      {pilot && exampleOpen && suggestions && <PilotPanel projectId={projectId} suggestions={suggestions} onApplied={onChanged} />}

      {!empty && (
        <section className="library-items" aria-labelledby="library-items-title">
          <h2 id="library-items-title" className="sr-only">Itens cadastrados</h2>
          <div className="library-toolbar" role="search">
            <label className="library-search">
              <Search aria-hidden="true" size={16} strokeWidth={2} />
              <span className="sr-only">Buscar item</span>
              <input type="search" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Buscar por nome ou aparência" autoComplete="off" />
            </label>
            <div className="filter-group" role="group" aria-label="Filtrar por tipo">
              {(["all", ...ENTITY_KIND_ORDER] as Filter[]).map((option) => (
                <button
                  key={option}
                  type="button"
                  className={cx("filter-group__btn", filter === option && "is-active")}
                  aria-pressed={filter === option}
                  onClick={() => setFilter(option)}
                >
                  {FILTER_LABELS[option]} <span className="mono">{option === "all" ? searched.length : searched.filter((e) => e.kind === option).length}</span>
                </button>
              ))}
            </div>
          </div>
          {shown.length === 0 ? (
            <p className="muted">
              {q ? `Nenhum item com “${query.trim()}”${filter === "all" ? "" : " neste filtro"}. ` : `Nenhum ${ENTITY_KINDS[filter as EntityKind].label.toLowerCase()} cadastrado ainda. `}
              {q ? (
                <button type="button" className="link-button" onClick={() => setQuery("")}>
                  Limpar busca
                </button>
              ) : (
                filter !== "all" && (
                  <button type="button" className="link-button" onClick={() => void navigate(paths.libraryNew(projectId, filter))}>
                    Cadastrar {filter === "character" ? "um personagem" : filter === "setting" ? "um cenário" : "um objeto"}
                  </button>
                )
              )}
            </p>
          ) : (
            <ul className="entity-cards">
              {shown.map((entity) => (
                <EntityCard
                  key={entity.id}
                  entity={entity}
                  projectId={projectId}
                  hasScenes={hasScenes}
                  waiting={waiting.get(entity.id) ?? []}
                  voice={characterVoices.data?.find((c) => c.entity_id === entity.id)}
                  voices={voices.data ?? []}
                  onVoiceChanged={reloadVoices}
                />
              ))}
            </ul>
          )}
        </section>
      )}

      {!empty && (
        <details className="library-flow-pack">
          <summary>
            <strong>Imagens de referência para gerar no Flow</strong>
            <span className="muted small"> · montar o pacote, gerar fora e importar o resultado</span>
          </summary>
          <AssetPackSection
            projectId={projectId}
            version={entities.map((e) => `${e.id}:${e.revision}:${e.references.map((r) => `${r.id}:${r.review.state}`).join(",")}`).join("|")}
            onImported={changed}
          />
        </details>
      )}
    </>
  );
}

function EntityCard({ entity, projectId, hasScenes, waiting, voice, voices, onVoiceChanged }: {
  entity: EntityView;
  projectId: string;
  hasScenes: boolean;
  /** Pendências deste item em Para aprovar (hoje: as fontes de uma ficha de influencer em rascunho). */
  waiting: PendingItem[];
  voice: CharacterVoiceView | undefined;
  voices: Voice[];
  onVoiceChanged: () => Promise<void>;
}) {
  const { navigate } = useNavigation();
  const Icon = KIND_ICONS[entity.kind];
  const cover = coverOf(entity);
  const next = nextStep(entity, hasScenes);
  const open = (state: string) => state !== "approved" && state !== "rejected";
  // O que está em Para aprovar aparece só lá (com link); o resto continua como “Falta aprovar” no próprio item.
  const inBox = new Set(waiting.map((item) => item.action?.subject_id));
  const pendingVariants = entity.variants.filter((v) => open(v.review.state) && !inBox.has(v.id)).length;
  const pendingImages = entity.references.filter((r) => open(r.review.state) && !inBox.has(r.id)).length;
  const pendingText = [
    pendingVariants ? `${pendingVariants} ${pendingVariants === 1 ? "aparência" : "aparências"}` : null,
    pendingImages ? `${pendingImages} ${pendingImages === 1 ? "imagem" : "imagens"}` : null,
  ]
    .filter(Boolean)
    .join(", ");
  const boxImages = waiting.filter((item) => item.action?.subject_type === "library_reference").length;
  const boxVariants = waiting.filter((item) => item.action?.subject_type === "library_variant").length;
  const boxEntity = waiting.some((item) => item.action?.subject_type === "library_entity");
  const boxProfile = waiting.some((item) => item.action?.kind === "ficha_influencer");
  const boxOther = waiting.length - boxImages - boxVariants - (boxEntity ? 1 : 0) - (boxProfile ? 1 : 0);
  const boxParts = [
    boxImages ? `${boxImages} ${boxImages === 1 ? "imagem" : "imagens"}` : null,
    boxVariants ? `${boxVariants} ${boxVariants === 1 ? "aparência" : "aparências"}` : null,
    boxEntity ? "o cadastro" : null,
    boxProfile ? "a ficha" : null,
    boxOther > 0 ? `${boxOther} ${boxOther === 1 ? "outra decisão" : "outras decisões"}` : null,
  ].filter((part): part is string => !!part);
  const boxText = `${boxParts.length < 2 ? boxParts.join("") : `${boxParts.slice(0, -1).join(", ")} e ${boxParts.at(-1)}`} ${waiting.every((item) => item.decider === "pessoa") ? "esperando você" : "esperando decisão"}`;
  return (
    <li className={cx("entity-card", `entity-card--${entity.review.state}`)} data-testid={`entity-card-${entity.name}`}>
      <div className="entity-card__image">
        {cover ? (
          <ImagePreview src={urls.asset(cover)} alt={`Imagem principal de ${entity.name}`} images={entity.references.filter(r => r.asset.availability === "available").map(r => ({ src: urls.asset(r.asset.id), alt: r.caption || entity.name, caption: `${entity.name} · ${r.caption || "referência"} · Biblioteca` }))} />
        ) : (
          <span className="entity-card__noimage">
            <ImageOff aria-hidden="true" size={22} strokeWidth={1.75} />
            Ainda sem imagem de referência
          </span>
        )}
      </div>
      <div className="entity-card__body">
        <p className="entity-card__kind">
          <Icon aria-hidden="true" size={14} strokeWidth={2} />
          {ENTITY_KINDS[entity.kind].label}
          {entity.origin === "pilot_suggestion" && <span className="entity-card__origin">do exemplo do piloto</span>}
          {/via MCP \(rascunho; nada aprovado\)/.test(entity.notes) && (
            <span className="entity-card__origin" data-testid="proposed-by-agent">
              proposto pelo agente
            </span>
          )}
        </p>
        <h3 className="entity-card__name">
          <NavLink to={paths.libraryItem(projectId, entity.id, "conferir")}>{entity.name}</NavLink>
        </h3>
        <div className="entity-card__state">
          <StatusBadge state={entity.review.state} />
          {entity.review.state === "stale" && (
            <span className="entity-card__warn">
              <RotateCcw aria-hidden="true" size={13} strokeWidth={2.25} /> mudou depois da aprovação
            </span>
          )}
        </div>
        {approvedBy(entity.review) && (
          <p className="entity-card__by small muted" data-testid="approved-by">
            {approvedBy(entity.review)}
          </p>
        )}
        <p className="entity-card__facts">
          {entity.variants.length === 0
            ? "Uma aparência"
            : `Principal + ${entity.variants.length} ${entity.variants.length === 1 ? "outra aparência" : "outras aparências"}`}{" "}
          · {entity.references.length === 0 ? "sem imagem" : `${entity.references.length} ${entity.references.length === 1 ? "imagem" : "imagens"}`} ·{" "}
          {entity.blocks.length === 0 ? "nenhuma cena" : `cenas ${entity.blocks.map((b) => pad(b.position)).join(", ")}`}
        </p>
        {waiting.length > 0 && (
          <p className="entity-card__waiting-row" data-testid="entity-waiting">
            <NavLink to={paths.inboxItem(entity.id)} className="entity-card__waiting" title="Abrir Para aprovar só com as pendências deste item">
              <Inbox aria-hidden="true" size={14} strokeWidth={2} />
              {boxText}
            </NavLink>
          </p>
        )}
        {pendingText && (
          <p className="entity-card__pending">
            Falta aprovar: <NavLink to={paths.libraryItem(projectId, entity.id, "conferir")}>{pendingText}</NavLink>
          </p>
        )}
        <div className="entity-card__next">
          <span className="muted small">Próximo passo:</span>
          <Button
            size="sm"
            variant={next.done ? "ghost" : "primary"}
            trailingIcon={ArrowRight}
            onClick={() => void navigate(paths.libraryItem(projectId, entity.id, next.step))}
            aria-label={`${entity.name} — próximo passo: ${next.label}`}
          >
            {next.label}
          </Button>
        </div>
        {entity.kind === "character" && voice && <CharacterVoice name={entity.name} current={voice} voices={voices} onChanged={onVoiceChanged} />}
        {entity.kind === "character" && <PersonaExport projectId={projectId} entityId={entity.id} name={entity.name} />}
      </div>
    </li>
  );
}

// ------------------------------------------------------------------ exemplo do piloto

function PilotPanel({ projectId, suggestions, onApplied }: { projectId: string; suggestions: PilotSuggestionsView; onApplied: () => Promise<void> }) {
  const notify = useToast();
  const [chosen, setChosen] = useState<Set<string>>(new Set());
  const [linkBlocks, setLinkBlocks] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const items = suggestions.items.filter((s) => !s.already_added);
  const added = suggestions.items.filter((s) => s.already_added);

  function toggle(key: string) {
    setChosen((current) => {
      const next = new Set(current);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  }

  async function apply() {
    setBusy(true);
    setError(null);
    try {
      const result = await api.applySuggestions(projectId, [...chosen], linkBlocks);
      const missing = result.missing_block_labels.length ? ` Cenas sugeridas que não existem mais: ${result.missing_block_labels.join(", ")}.` : "";
      notify(`${result.created.length} item(ns) do exemplo acrescentado(s) como rascunho, ${result.links_created} ligação(ões) com cenas.${missing}`);
      setChosen(new Set());
      await onApplied();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="pilot-panel" id="pilot-panel" aria-labelledby="pilot-panel-title">
      <h2 id="pilot-panel-title">Exemplo do piloto</h2>
      {suggestions.example && (
        <>
          <h3 className="pilot-panel__subtitle">Entenda este exemplo: duas aparências do mesmo personagem</h3>
          <PilotExample example={suggestions.example} />
        </>
      )}
      <h3 className="pilot-panel__subtitle">Itens descritos a partir do piloto</h3>
      <p className="muted small">
        São rascunhos para você adaptar: nomes, aparência e cenas podem mudar. Nada é acrescentado nem aprovado sem você escolher.
      </p>
      {items.length === 0 ? (
        <p className="muted">Todos os itens do exemplo já estão na biblioteca.</p>
      ) : (
        <ul className="suggestions__list">
          {items.map((item: SuggestionView) => {
            const Icon = KIND_ICONS[item.kind];
            return (
              <li key={item.key}>
                <label className="suggestion">
                  <input type="checkbox" checked={chosen.has(item.key)} onChange={() => toggle(item.key)} />
                  <span className="suggestion__body">
                    <span className="suggestion__name">
                      <Icon aria-hidden="true" size={14} strokeWidth={2} />
                      {item.name} <span className="muted">· {ENTITY_KINDS[item.kind].label}</span>
                    </span>
                    <span className="suggestion__spec">{item.identity_spec}</span>
                    <span className="suggestion__meta">
                      {item.variants.length > 0 ? <>Aparências: {item.variants.map((v) => v.name).join(", ")} · </> : <>Uma aparência · </>}
                      Cenas: {item.block_labels.join(", ") || "—"}
                    </span>
                  </span>
                </label>
              </li>
            );
          })}
        </ul>
      )}
      {added.length > 0 && <p className="muted small">Já na biblioteca: {added.map((s) => s.name).join(", ")}.</p>}
      {error && (
        <Callout tone="error" role="alert">
          <p>{error}</p>
        </Callout>
      )}
      {items.length > 0 && (
        <div className="button-row">
          <label className="check">
            <input type="checkbox" checked={linkBlocks} onChange={(e) => setLinkBlocks(e.target.checked)} />
            Também ligar às cenas sugeridas
          </label>
          <Button variant="primary" icon={Plus} disabled={busy || chosen.size === 0} onClick={() => void apply()}>
            Acrescentar {chosen.size || ""} como rascunho
          </Button>
        </div>
      )}
    </section>
  );
}

