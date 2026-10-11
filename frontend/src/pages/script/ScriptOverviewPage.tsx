// Visão Geral do Roteiro (protótipo Antigravity rev. 4): todas as cenas do projeto numa tabela, com filtros e contagem,
// para abrir a Área de Trabalho de uma cena. Nada aqui é cadastro novo: a situação vem da Esteira (L7), o título e o
// elenco da adaptação com o original como apoio (L1/L2), e as ocorrências do Flow pela consulta só de leitura (L4) —
// a última tentativa separada do histórico. O filtro e a rolagem ficam ao voltar da cena.
// No início, “Do que trata a história” (sinopse da adaptação, aprovada por Coletex em 04/10/2026, com o original e as
// fontes sob demanda); dois modos de ver as cenas: a tabela e o roteiro em sequência (leitura compacta).
import { ClipboardList } from "lucide-react";
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { api, errorMessage } from "../../api/client";
import type { BlockPromptEntry, NarrativeBlockEntry, StorySynopsisView } from "../../api/types";
import { ProjectCrumbs, ProjectNav } from "../../components/ProjectNav";
import { Callout, Section, cx } from "../../components/ui";
import { formatSeconds } from "../../lib/time";
import { gate } from "../../lib/afterFirst";
import { useResource } from "../../lib/useResource";
import { NavLink, paths, useNavigation } from "../../navigation";
import { PRODUCTION, pad } from "../pipeline/shared";
import { FILTERS, OPERATION_ORDER, PRODUCTION_TONE, castOf, durationUs, flowOf, matches, occurrenceTone, sequencesOf, settingOf, type FilterKey, type SceneSequence } from "./sceneInfo";
import { AuthoredScript } from "./AuthoredScript";
import { ScriptReading } from "./ScriptReading";
import { StoryOpening } from "./StoryOpening";

const stateKey = (projectId: string) => `alterlife:roteiro:${projectId}`;

type ViewMode = "tabela" | "leitura";

function savedState(projectId: string): { filter: FilterKey; scroll: number; view: ViewMode } {
  try {
    const raw = JSON.parse(sessionStorage.getItem(stateKey(projectId)) ?? "null") as { filter?: string; scroll?: number; view?: string } | null;
    const filter = FILTERS.find((f) => f.key === raw?.filter)?.key ?? "todas";
    return { filter, scroll: typeof raw?.scroll === "number" ? raw.scroll : 0, view: raw?.view === "leitura" ? "leitura" : "tabela" };
  } catch {
    return { filter: "todas", scroll: 0, view: "tabela" };
  }
}

export function ScriptOverviewPage({ projectId, splitKey }: { projectId: string; splitKey?: string }) {
  const { navigate } = useNavigation();
  // Obra autoral: aprovar o roteiro autoral cria/atualiza as cenas; a versão faz as leituras abaixo recarregarem.
  const [version, setVersion] = useState(0);
  const ws = useResource(() => api.getProject(projectId), `${projectId}:roteiro-ws:${version}`);
  // A Esteira primeiro: em paralelo, os pedidos disputam a CPU do servidor e a página demora mais (ver lib/afterFirst).
  const first = useMemo(() => gate(), [projectId]);
  const pipeline = useResource(() => api.pipeline(projectId).finally(first.open), `${projectId}:roteiro-esteira:${version}`);
  const board = useResource(() => first.wait.then(() => api.promptsBoard(projectId)), `${projectId}:roteiro-prompts:${version}`);
  const narrative = useResource(() => first.wait.then(() => api.narrative(projectId)), `${projectId}:roteiro-leitura:${version}`);
  const occurrences = useResource(() => first.wait.then(() => api.flowOccurrences(projectId)).catch(() => null), `${projectId}:roteiro-flow:${version}`);
  const synopsis = useResource(() => first.wait.then(() => api.storySynopsis(projectId)).catch(() => null), `${projectId}:roteiro-sinopse:${version}`);
  const adaptation = useResource(() => first.wait.then(() => api.adaptationRoles(projectId)).catch(() => null), `${projectId}:roteiro-adaptacao:${version}`);
  const library = useResource(() => first.wait.then(() => api.getLibrary(projectId)).catch(() => null), `${projectId}:roteiro-biblioteca:${version}`);
  const [synopsisView, setSynopsisView] = useState<StorySynopsisView | null>(null);
  const initial = useRef(savedState(projectId));
  const [filter, setFilter] = useState<FilterKey>(initial.current.filter);
  const [view, setView] = useState<ViewMode>(initial.current.view);
  const [anchor, setAnchor] = useState<string | null>(null);
  const restored = useRef(false);

  const rows = useMemo(() => {
    if (!pipeline.data) return [];
    const entries = new Map<string, BlockPromptEntry>((board.data?.entries ?? []).map((e) => [e.block_id, e]));
    const readings = new Map<string, NarrativeBlockEntry>((narrative.data?.blocks ?? []).map((b) => [b.block_id, b]));
    return pipeline.data.scenes.map((scene) => {
      const entry = entries.get(scene.block_id);
      const reading = readings.get(scene.block_id);
      return { scene, entry, setting: settingOf(entry, reading), cast: castOf(entry, reading), flow: flowOf(occurrences.data, scene.block_id) };
    });
  }, [pipeline.data, board.data, narrative.data, occurrences.data]);

  const entriesById = useMemo(() => new Map<string, BlockPromptEntry>((board.data?.entries ?? []).map((e) => [e.block_id, e])), [board.data]);
  const sequences = useMemo(() => {
    if (!pipeline.data) return [];
    const readings = new Map<string, NarrativeBlockEntry>((narrative.data?.blocks ?? []).map((b) => [b.block_id, b]));
    return sequencesOf(pipeline.data.scenes, entriesById, readings);
  }, [pipeline.data, entriesById, narrative.data]);
  const counts = useMemo(() => Object.fromEntries(FILTERS.map((f) => [f.key, rows.filter((r) => matches(f.key, r.scene, r.flow)).length])), [rows]);
  const shown = rows.filter((r) => matches(filter, r.scene, r.flow));
  const ready = !!pipeline.data && !!board.data && !!narrative.data;

  useEffect(() => {
    sessionStorage.setItem(stateKey(projectId), JSON.stringify({ filter, view, scroll: window.scrollY }));
  }, [filter, view, projectId]);
  useEffect(() => {
    const save = () => sessionStorage.setItem(stateKey(projectId), JSON.stringify({ filter, view, scroll: window.scrollY }));
    window.addEventListener("scroll", save, { passive: true });
    return () => window.removeEventListener("scroll", save);
  }, [filter, view, projectId]);
  // Sequência escolhida na abertura: abre a leitura em sequência e leva até ela.
  useEffect(() => {
    if (!anchor || view !== "leitura") return;
    document.getElementById(anchor)?.scrollIntoView?.({ behavior: "smooth", block: "start" });
    setAnchor(null);
  }, [anchor, view]);
  const goToSequence = (sequence: SceneSequence) => {
    setView("leitura");
    setAnchor(sequence.key);
  };
  useLayoutEffect(() => {
    if (!ready || restored.current) return;
    restored.current = true;
    if (initial.current.scroll > 0) window.scrollTo(0, initial.current.scroll);
  }, [ready]);

  const failure = ws.error ?? pipeline.error ?? board.error ?? narrative.error;
  const origin = ws.data?.project.origin_kind ?? "video";
  const authored = origin === "autoral" || origin === "vazio";
  const open = (blockId: string) => void navigate(paths.scene(projectId, blockId));

  return (
    <div className="page ws" data-testid="script-overview">
      <ProjectCrumbs projectId={projectId} authored={authored} name={ws.data?.project.name ?? "…"} page="Roteiro" />
      <header className="ws-header">
        <div>
          <p className="ws-header__eyebrow">
            <span>{ws.data?.project.name ?? "Projeto"}</span> &gt; Visão Geral do Roteiro
          </p>
          <h1 className="ws-header__title">Visão Geral do Roteiro{pipeline.data ? ` (${pipeline.data.scenes.length} cenas)` : ""}</h1>
        </div>
      </header>
      {ws.data && <ProjectNav projectId={projectId} area="roteiro" authored={authored} />}
      <Section title="Tempo e progresso" className="card"
        actions={<NavLink to={paths.pipeline(projectId, "tempo")} className="btn btn--secondary btn--sm">Ver Tempo por etapa</NavLink>}>
        <p>Acompanhe o que já foi feito e o tempo registrado em cada etapa.</p>
      </Section>

      {ws.data && authored && <AuthoredScript projectId={projectId} splitKey={splitKey} onMaterialized={() => setVersion((v) => v + 1)} onSpeechRateSaved={() => { void ws.reload(); void board.reload(); }} />}
      {origin === "vazio" ? null : failure ? (
        <Callout tone="error" title="Não foi possível abrir o roteiro." role="alert">
          <p>{errorMessage(failure)}</p>
        </Callout>
      ) : !ready ? (
        <p className="page-loading" role="status">
          Carregando as cenas (a situação vem da Esteira)…
        </p>
      ) : (
        <>
        <StoryOpening
          projectId={projectId}
          synopsis={synopsisView ?? synopsis.data}
          onSynopsis={setSynopsisView}
          pipeline={pipeline.data!}
          board={board.data!}
          narrative={narrative.data!}
          adaptation={adaptation.data}
          entities={library.data?.entities ?? []}
          sequences={sequences}
          onSequence={goToSequence}
        />
        <div className="ws-toolbar" style={{ margin: 0 }}>
          <div className="ws-filters" role="group" aria-label="Modo de ver as cenas">
            <button type="button" className="ws-filter" aria-pressed={view === "tabela"} onClick={() => setView("tabela")}>
              Tabela das cenas
            </button>
            <button type="button" className="ws-filter" aria-pressed={view === "leitura"} onClick={() => setView("leitura")}>
              Roteiro em sequência
            </button>
          </div>
        </div>
        {view === "leitura" ? (
          <ScriptReading projectId={projectId} scenes={pipeline.data!.scenes} entries={entriesById} sequences={sequences} />
        ) : (
        <section className="ws-card" aria-labelledby="roteiro-titulo">
          <h2 className="ws-card__title" id="roteiro-titulo">
            <span>
              <ClipboardList aria-hidden="true" size={16} /> Decupagem completa da história ({rows.length} cenas)
            </span>
            <span className="ws-badge ws-badge--purple">
              {shown.length} de {rows.length} cenas
            </span>
          </h2>
          <p className="ws-hint">
            Visão panorâmica de toda a narrativa. Título e elenco da adaptação (o original fica como apoio, identificado); a situação é a da Esteira, e o
            Flow mostra a última tentativa de cada operação — o histórico de ocorrências tem filtro próprio e não trava a cena.
          </p>
          {!occurrences.data && !occurrences.loading && (
            <p className="ws-hint" data-testid="script-flow-unavailable">
              As ocorrências do Flow não puderam ser lidas agora: os filtros do Flow ficam vazios (a situação da Esteira continua certa).
            </p>
          )}
          <div className="ws-toolbar">
            <div className="ws-filters" role="group" aria-label="Filtrar cenas">
              {FILTERS.map((f) => (
                <button key={f.key} type="button" className="ws-filter" aria-pressed={filter === f.key} title={f.hint} onClick={() => setFilter(f.key)}>
                  {f.label} ({counts[f.key] ?? 0})
                </button>
              ))}
            </div>
            <div className="ws-hint" style={{ margin: 0 }} data-testid="script-count" aria-live="polite">
              Exibindo {shown.length} de {rows.length} cenas
            </div>
          </div>
          <div className="ws-table-wrap">
            <table className="ws-table">
              <thead>
                <tr>
                  <th style={{ width: 50 }}>Cena</th>
                  <th>Título da cena no roteiro</th>
                  <th>Cenário principal</th>
                  <th>Elenco</th>
                  <th style={{ width: 70 }}>Duração</th>
                  <th>Situação na Esteira</th>
                  <th style={{ textAlign: "right", width: 120 }}>Ação</th>
                </tr>
              </thead>
              <tbody>
                {shown.map(({ scene, entry, setting, cast, flow }) => {
                  const lastIssues = OPERATION_ORDER.flatMap((op) => flow.last.filter((o) => o.operation === op && o.occurrence));
                  return (
                    <tr key={scene.block_id} data-testid="script-row" data-position={scene.position} onClick={() => open(scene.block_id)}>
                      <td>
                        <strong>{pad(scene.position)}</strong>
                      </td>
                      <td>
                        <span className="ws-table__title">{scene.production_title ?? scene.title}</span>
                        {scene.production_title && scene.production_title !== scene.title && <span className="ws-table__sub">Leitura do original: {scene.title}</span>}
                      </td>
                      <td className="ws-table__setting">
                        {setting ? setting.text : "—"}
                        {setting?.source === "leitura" && <span className="ws-table__sub">(leitura do original)</span>}
                      </td>
                      <td className="ws-table__cast">
                        {cast ? cast.text : "—"}
                        {cast?.source === "leitura" && <span className="ws-table__sub">(leitura do original)</span>}
                      </td>
                      <td className="mono">{formatSeconds(durationUs(scene, entry))} s</td>
                      <td>
                        <span className={cx("ws-badge", `ws-badge--${PRODUCTION_TONE[scene.production]}`)}>{PRODUCTION[scene.production]}</span>
                        {(scene.next || scene.blocker) && <span className="ws-table__sub">{scene.next ? `Próximo passo: ${scene.next.label}` : scene.blocker}</span>}
                        {entry?.prompt?.speech_budget?.message && <span className="ws-table__sub" data-testid="speech-budget-warning">{entry.prompt.speech_budget.message}</span>}
                        {lastIssues.map((o) => (
                          <span key={o.attempt_id} className="ws-table__sub" data-testid="script-row-flow">
                            <span className={cx("ws-badge", `ws-badge--${occurrenceTone(o)}`)}>Flow</span> última tentativa · {o.operation_label}: {o.state_label}
                          </span>
                        ))}
                        {lastIssues.length === 0 && flow.history.length > 0 && (
                          <span className="ws-table__sub" data-testid="script-row-history">
                            {flow.history.length} ocorrência(s) antiga(s) no Flow (histórico)
                          </span>
                        )}
                      </td>
                      <td style={{ textAlign: "right" }}>
                        <button
                          type="button"
                          className="ws-btn ws-btn--primary ws-btn--sm"
                          aria-label={`Abrir área da cena ${pad(scene.position)}`}
                          onClick={(event) => {
                            event.stopPropagation();
                            open(scene.block_id);
                          }}
                        >
                          Abrir área
                        </button>
                      </td>
                    </tr>
                  );
                })}
                {shown.length === 0 && (
                  <tr>
                    <td colSpan={7} className="ws-hint">
                      Nenhuma cena neste filtro.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>
        )}
        </>
      )}
    </div>
  );
}
