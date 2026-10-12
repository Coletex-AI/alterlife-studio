// Personagens novos (G01): candidatos do Colab, Gemini e Fenaky para a pessoa decidir.
// Aprovar cria o item na Biblioteca do projeto escolhido, com as vistas como imagens, tudo já aprovado (base para o
// Flow). Recusar e pedir variação são só da pessoa; o remetente pode retirar seu próprio envio pendente.
// UX-S5: abas Para decidir · Em andamento · Histórico; cartões compactos (capa + vistas pequenas), 12 por página;
// “Conferir” abre as vistas grandes e as decisões. Importação e detalhes de origem ficam recolhidos.
import { Check, ChevronDown, ChevronLeft, ChevronRight, FileJson, GitCompare, ImagePlus, RefreshCw, Search, Sparkles, TriangleAlert, Upload, Wand2, X } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState, type DragEvent, type KeyboardEvent } from "react";
import { api, errorMessage } from "../../api/client";
import type { Candidate, CandidateKind, CandidateOrigin, CandidateState } from "../../api/candidates";
import { antigravityFolder } from "../../api/candidates";
import { useToast } from "../../components/feedback";
import { Button, Callout, EmptyState, IconButton, cx } from "../../components/ui";
import { useRevealDestination } from "../../components/ShowDestination";
import { ImagePreview } from "../../components/ImageViewer";
import { normalizeSearch } from "../../lib/goTo";
import { formatDateTime } from "../../lib/time";
import { useResource } from "../../lib/useResource";
import { NavLink, paths, type CandidatesTab } from "../../navigation";
import { GeminiSheetForm, GeminiSheetQueue, GeminiStrip, interventions, useGeminiSheets } from "./GeminiSheets";

type HistoryState = Extract<CandidateState, "approved" | "rejected" | "withdrawn">;
const HISTORY: { id: HistoryState; label: string }[] = [
  { id: "approved", label: "Aprovados" },
  { id: "rejected", label: "Recusados" },
  { id: "withdrawn", label: "Retirados" },
];
const TAB_OF: Record<CandidateState, CandidatesTab> = {
  pending: "decidir", variation: "andamento", approved: "historico", rejected: "historico", withdrawn: "historico",
};
const KINDS: { id: CandidateKind | "todos"; label: string }[] = [
  { id: "todos", label: "Todos" },
  { id: "character", label: "Elenco" },
  { id: "setting", label: "Cenários" },
  { id: "prop", label: "Objetos" },
];
const ORIGINS: { id: CandidateOrigin | "todas"; label: string }[] = [
  { id: "todas", label: "Todas" },
  { id: "colab", label: "Colab" },
  { id: "gemini", label: "Gemini" },
  { id: "fenaky", label: "Fenaky" },
  { id: "gemini-web", label: "Gemini web" },
];
const MAX_COMPARE = 4;
const PAGE_SIZE = 12;

type PanelKind = "aprovar" | "recusar" | "variacao" | "retirar";

export function CandidatesPage({ tab: initialTab, candidateId }: { tab?: CandidatesTab; candidateId?: string } = {}) {
  const resource = useResource(api.candidates, "candidates");
  const projects = useResource(api.listProjects, "projects");
  const reviewer = useResource(api.reviewer, "candidate-reviewer");
  const notify = useToast();
  const [tab, setTab] = useState<CandidatesTab>(initialTab ?? "decidir");
  const [historyState, setHistoryState] = useState<HistoryState>("approved");
  const [page, setPage] = useState(0);
  const [kind, setKind] = useState<CandidateKind | "todos">("todos");
  const [origin, setOrigin] = useState<CandidateOrigin | "todas">("todas");
  const [style, setStyle] = useState("todos");
  const [query, setQuery] = useState("");
  const [moreFilters, setMoreFilters] = useState(false);
  const [compare, setCompare] = useState<string[]>([]);
  const [detailId, setDetailId] = useState<string | null>(null);
  const [missing, setMissing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<{ id: string; message: string } | null>(null);
  const [importOpen, setImportOpen] = useState(false);
  const [dragging, setDragging] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const folderInput = useRef<HTMLInputElement>(null);
  const [geminiForm, setGeminiForm] = useState(false);
  const [queueKey, setQueueKey] = useState(0);
  const [openSheets, setOpenSheets] = useState<ReadonlySet<string>>(new Set());
  const reloadCandidates = resource.reload;
  const onSheetFinished = useCallback(() => void reloadCandidates(), [reloadCandidates]);
  const gemini = useGeminiSheets(queueKey, onSheetFinished);

  const all = useMemo(() => resource.data?.candidates ?? [], [resource.data]);
  const styles = useMemo(() => [...new Set(all.map((c) => c.style))].sort((a, b) => a.localeCompare(b, "pt-BR")), [all]);
  const needle = normalizeSearch(query);
  const filtered = all.filter(
    (c) => (kind === "todos" || c.kind === kind) && (origin === "todas" || c.origin === origin) && (style === "todos" || c.style === style) &&
      (!needle || normalizeSearch(c.name).includes(needle)),
  );
  const count = (state: CandidateState) => all.filter((c) => c.state === state).length;
  const listed = filtered.filter((c) => c.state === (tab === "decidir" ? "pending" : tab === "andamento" ? "variation" : historyState));
  const pages = Math.max(1, Math.ceil(listed.length / PAGE_SIZE));
  const current = Math.min(page, pages - 1);
  const shown = listed.slice(current * PAGE_SIZE, (current + 1) * PAGE_SIZE);
  const compared = compare.map((id) => all.find((c) => c.id === id)).filter((c): c is Candidate => !!c);
  const detail = detailId ? all.find((c) => c.id === detailId) ?? null : null;
  const filtersActive = kind !== "todos" || origin !== "todas" || style !== "todos" || !!needle;
  const extraFilters = (origin !== "todas" ? 1 : 0) + (style !== "todos" ? 1 : 0);
  const activeSheets = gemini.shown.filter((s) => s.state === "queued").length;
  const sheetProblems = gemini.shown.some((s) => s.state === "failed" || interventions(s).length > 0);
  // Em andamento sem nenhuma variação: só a fila do Gemini, sem filtros nem bloco vazio.
  const noVariations = tab === "andamento" && !!resource.data && count("variation") === 0;

  /** Leva à aba, ao filtro do histórico e à página em que o candidato está (filtros limpos, para ele aparecer). */
  const reveal = useCallback((id: string): boolean => {
    const candidate = all.find((c) => c.id === id);
    if (!candidate) return false;
    const nextTab = TAB_OF[candidate.state];
    setTab(nextTab);
    if (nextTab === "historico") setHistoryState(candidate.state as HistoryState);
    setKind("todos");
    setOrigin("todas");
    setStyle("todos");
    setQuery("");
    setPage(Math.floor(all.filter((c) => c.state === candidate.state).findIndex((c) => c.id === id) / PAGE_SIZE));
    return true;
  }, [all]);

  const openSheet = useCallback((id: string) => {
    setTab("andamento");
    setOpenSheets((open) => new Set(open).add(id));
    window.setTimeout(() => document.getElementById(`gemini-sheet-${id}`)?.scrollIntoView({ block: "start", behavior: "smooth" }), 0);
  }, []);

  // Atalhos (ShowDestination) para um candidato ou lote fora da aba/página visível.
  useRevealDestination(({ selector }) => {
    const candidate = /^#candidate-(.+)$/.exec(selector);
    if (candidate) reveal(candidate[1]!);
    const sheet = /^#gemini-sheet-(.+)$/.exec(selector);
    if (sheet) openSheet(sheet[1]!);
  });

  // Endereço com ?candidato=: abre a aba, a página e a conferência dele assim que a lista chega.
  const linked = useRef(false);
  useEffect(() => {
    if (!candidateId || linked.current || !resource.data) return;
    linked.current = true;
    if (reveal(candidateId)) setDetailId(candidateId);
    else setMissing(true);
  }, [candidateId, resource.data, reveal]);

  function openCandidate(id: string) {
    if (reveal(id)) setDetailId(id);
  }

  function changeTab(next: CandidatesTab) {
    setTab(next);
    setPage(0);
  }

  function onTabKey(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
    const order: CandidatesTab[] = ["decidir", "andamento", "historico"];
    const next = order[(order.indexOf(tab) + (event.key === "ArrowRight" ? 1 : order.length - 1)) % order.length]!;
    changeTab(next);
    document.getElementById(`cand-tab-${next}`)?.focus();
  }

  async function send(files: FileList | File[]) {
    const list = [...files];
    if (!list.length) return;
    setBusy(true);
    let created = 0;
    let repeated = 0;
    try {
      for (const file of list) {
        const { results } = await api.submitCandidates(file);
        for (const r of results) r.created ? created++ : repeated++;
      }
      const again = repeated ? `${repeated === 1 ? "1 já estava aqui" : `${repeated} já estavam aqui`} (nada duplicado)` : "";
      notify(created ? `${created === 1 ? "1 candidato novo" : `${created} candidatos novos`}${again ? `; ${again}` : ""}.` : `Pacote já recebido antes: ${again}.`, "success");
      changeTab("decidir");
    } catch (error) {
      notify(`Pacote recusado: ${errorMessage(error)}`, "error");
    } finally {
      setBusy(false);
      await resource.reload();
    }
  }

  async function importFolder(files: FileList) {
    setBusy(true);
    try {
      await send([await antigravityFolder(files)]);
    } catch (error) {
      notify(`Pasta recusada: ${errorMessage(error)}`, "error");
    } finally {
      setBusy(false);
    }
  }

  function onDrop(event: DragEvent) {
    event.preventDefault();
    setDragging(false);
    void send(event.dataTransfer.files);
  }

  function toggleCompare(id: string) {
    setCompare((current) => (current.includes(id) ? current.filter((x) => x !== id) : current.length >= MAX_COMPARE ? current : [...current, id]));
  }

  /** Executa a decisão; true quando deu certo (o erro fica visível na página e na conferência aberta). */
  async function act(id: string, run: () => Promise<Candidate>, done: string): Promise<boolean> {
    setBusy(true);
    setActionError(null);
    try {
      const result = await run();
      notify(done.replace("{nome}", result.name), "success");
      setCompare((current) => current.filter((id) => id !== result.id));
      return true;
    } catch (error) {
      setActionError({ id, message: errorMessage(error) });
      return false;
    } finally {
      setBusy(false);
      await resource.reload();
    }
  }

  const tabs: { id: CandidatesTab; label: string; count: number; alert?: boolean }[] = [
    { id: "decidir", label: "Para decidir", count: count("pending") },
    { id: "andamento", label: "Em andamento", count: count("variation") + activeSheets, alert: sheetProblems },
    { id: "historico", label: "Histórico", count: count("approved") + count("rejected") + count("withdrawn") },
  ];

  return (
    <div className="page candidates-page">
      <header className="page-header">
        <div>
          <h1>Personagens novos</h1>
          <p className="page-header__lead">Do Colab, do Gemini e do Fenaky. Aprovar cria o item já aprovado na Biblioteca do projeto.</p>
        </div>
        <div className="cand-head-actions">
          <Button icon={ImagePlus} aria-expanded={geminiForm} onClick={() => setGeminiForm((v) => !v)}>Gerar ficha pelo Gemini</Button>
          <Button icon={Upload} aria-expanded={importOpen} aria-controls="cand-import" onClick={() => setImportOpen((v) => !v)}>Importar</Button>
          <Button icon={RefreshCw} disabled={resource.loading} onClick={() => { void resource.reload(); setQueueKey((k) => k + 1); }}>Atualizar</Button>
        </div>
      </header>
      {actionError && !detail && <Callout tone="error" role="alert">
        <p>{actionError.message} — <a href={paths.candidate(actionError.id)} onClick={e => { e.preventDefault(); openCandidate(actionError.id); }}>Conferir este candidato</a>.</p>
      </Callout>}
      {missing && <Callout tone="warning" role="status"><p>O candidato deste endereço não está mais na lista. Confira as abas abaixo.</p></Callout>}

      {geminiForm && <GeminiSheetForm onCancel={() => setGeminiForm(false)} onDone={() => { setGeminiForm(false); setQueueKey((k) => k + 1); }} />}

      <div
        id="cand-import"
        className={cx("cand-drop", dragging && "is-dragging")}
        hidden={!importOpen}
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        data-testid="cand-drop"
      >
        <FileJson aria-hidden="true" size={22} />
        <div>
          <strong>Arraste aqui o pacote de candidatos (.json)</strong>
          <p>Pacote JSON do Colab, Gemini ou Fenaky, ou “Importar pasta” para pacote.json + PNGs do Antigravity. Aprovar continua sendo só seu.</p>
        </div>
        <Button icon={Upload} disabled={busy} onClick={() => input.current?.click()}>Escolher arquivo</Button>
        <input ref={input} type="file" accept="application/json,.json" multiple hidden onChange={(e) => { if (e.target.files) void send(e.target.files); e.target.value = ""; }} />
        <Button icon={Upload} disabled={busy} onClick={() => folderInput.current?.click()}>Importar pasta</Button>
        <input ref={folderInput} type="file" {...{ webkitdirectory: "", directory: "" }} multiple hidden
          aria-label="Pasta Antigravity"
          onChange={(e) => { if (e.target.files) void importFolder(e.target.files); e.target.value = ""; }} />
      </div>

      <GeminiStrip sheets={gemini.shown} onOpen={openSheet} />

      <div className="tabs cand-page-tabs" role="tablist" aria-label="Situação dos candidatos" onKeyDown={onTabKey}>
        {tabs.map((t) => (
          <button key={t.id} id={`cand-tab-${t.id}`} type="button" role="tab" aria-selected={tab === t.id} aria-controls="cand-tabpanel"
            tabIndex={tab === t.id ? 0 : -1} className={cx("tabs__tab", tab === t.id && "is-active")} data-testid={`cand-tab-${t.id}`} onClick={() => changeTab(t.id)}>
            {t.label} <span className="tabs__count"><span className="mono">{t.count}</span></span>
            {t.alert && <span className="cand-tab-alert" title="Há recusa ou lote parado no Gemini"><TriangleAlert aria-hidden="true" size={14} /><span className="sr-only">precisa de você</span></span>}
          </button>
        ))}
      </div>

      <div id="cand-tabpanel" role="tabpanel" aria-labelledby={`cand-tab-${tab}`} className="cand-tabpanel">
        {tab === "historico" && (
          <div className="cand-tabs" role="group" aria-label="Histórico">
            {HISTORY.map((h) => (
              <button key={h.id} type="button" className={cx("cand-tab", historyState === h.id && "is-active")} aria-pressed={historyState === h.id}
                onClick={() => { setHistoryState(h.id); setPage(0); }}>{h.label} · {count(h.id)}</button>
            ))}
          </div>
        )}

        {tab === "andamento" && gemini.shown.length > 0 && (
          <GeminiSheetQueue sheets={gemini.shown} pauseSeconds={gemini.pauseSeconds} open={openSheets}
            onToggle={(id) => setOpenSheets((open) => { const next = new Set(open); if (!next.delete(id)) next.add(id); return next; })}
            onChanged={gemini.reload} onShowCandidate={openCandidate} />
        )}
        {tab === "andamento" && <h2 className="cand-section-title">Variação pedida · {count("variation")}</h2>}
        {noVariations && <p className="cand-muted">Nenhum pedido de variação aguardando o agente.</p>}

        <div className="cand-filters" hidden={noVariations}>
          <label className="cand-search">
            <Search aria-hidden="true" size={15} />
            <span className="sr-only">Buscar pelo nome</span>
            <input type="search" placeholder="Buscar nome…" value={query} onChange={(e) => { setQuery(e.target.value); setPage(0); }} />
          </label>
          <div className="cand-tabs" role="group" aria-label="Tipo">
            {KINDS.map((k) => (
              <button key={k.id} type="button" className={cx("cand-tab", kind === k.id && "is-active")} aria-pressed={kind === k.id} onClick={() => { setKind(k.id); setPage(0); }}>{k.label}</button>
            ))}
          </div>
          <Button size="sm" variant="ghost" icon={ChevronDown} aria-expanded={moreFilters} aria-controls="cand-more-filters" onClick={() => setMoreFilters((v) => !v)}>
            Mais filtros{extraFilters ? ` (${extraFilters})` : ""}
          </Button>
          {compare.length > 0 && (
            <span className="cand-compare-count">
              <GitCompare aria-hidden="true" size={16} /> Comparando {compare.length} de {MAX_COMPARE}
              <Button size="sm" variant="ghost" icon={X} onClick={() => setCompare([])}>Limpar</Button>
            </span>
          )}
          <Pager page={current} pages={pages} total={listed.length} onPage={setPage} label="Páginas (topo)" />
        </div>
        <div id="cand-more-filters" className="cand-filters cand-filters--more" hidden={!moreFilters || noVariations}>
          <div className="cand-tabs" role="group" aria-label="Origem">
            {ORIGINS.map((o) => (
              <button key={o.id} type="button" className={cx("cand-tab", origin === o.id && "is-active")} aria-pressed={origin === o.id} onClick={() => { setOrigin(o.id); setPage(0); }}>{o.label}</button>
            ))}
          </div>
          <label className="cand-style">
            Estilo
            <select value={style} onChange={(e) => { setStyle(e.target.value); setPage(0); }}>
              <option value="todos">Todos os estilos</option>
              {styles.map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
          </label>
        </div>

        {resource.error ? <Callout tone="error" title="Não foi possível ler os candidatos." role="alert"><p>{errorMessage(resource.error)} — <a href={paths.candidates} onClick={e => { e.preventDefault(); void resource.reload(); }}>Atualizar Personagens novos aqui</a>.</p></Callout> : null}

        {compared.length >= 2 && <Comparison candidates={compared} onRemove={toggleCompare} />}

        {!resource.data ? (
          resource.error ? null : <p role="status">Carregando…</p>
        ) : noVariations ? null : shown.length === 0 ? (
          <EmptyState icon={Sparkles} title={filtersActive ? "Nenhum candidato com estes filtros" : tab === "decidir" ? "Nenhum candidato para decidir" : tab === "andamento" ? "Nenhuma variação em andamento" : "Nada nesta parte do histórico"}>
            {filtersActive ? "Limpe a busca ou os filtros." : tab === "decidir" ? "Quando chegar um pacote do Colab, Gemini ou Fenaky, os candidatos aparecem aqui e em Para aprovar." : tab === "andamento" ? "Pedidos de variação aparecem aqui até o agente responder." : "Escolha outra parte do histórico acima."}
          </EmptyState>
        ) : (
          <>
            <div className="cand-grid">
              {shown.map((c) => (
                <CandidateTile
                  key={c.id}
                  candidate={c}
                  comparing={compare.includes(c.id)}
                  compareFull={compare.length >= MAX_COMPARE}
                  onCompare={() => toggleCompare(c.id)}
                  onOpen={() => setDetailId(c.id)}
                />
              ))}
            </div>
            <Pager page={current} pages={pages} total={listed.length} onPage={(next) => { setPage(next); document.getElementById("cand-tab-" + tab)?.scrollIntoView({ block: "start" }); }} label="Páginas (fim)" />
          </>
        )}
      </div>

      {detail && (
        <CandidateDetail
          key={detail.id}
          candidate={detail}
          busy={busy}
          error={actionError?.id === detail.id ? actionError.message : null}
          projects={projects.data ?? []}
          onClose={() => setDetailId(null)}
          canWithdraw={detail.state === "pending" && detail.submitted_by === reviewer.data?.name && detail.submitted_kind === reviewer.data?.kind}
          onApprove={(projectId) => act(detail.id, () => api.approveCandidate(detail.id, projectId), "{nome} aprovado: já está na Biblioteca, pronto para o Flow.")}
          onReject={(reason) => act(detail.id, () => api.rejectCandidate(detail.id, reason), "{nome} recusado.")}
          onVariation={(comment) => act(detail.id, () => api.requestCandidateVariation(detail.id, comment), "Pedido de variação de {nome} enviado ao agente.")}
          onWithdraw={(reason) => act(detail.id, () => api.withdrawCandidate(detail.id, reason), "{nome} retirado pelo remetente. Preservado no histórico; não é recusa.")}
          onGeminiVariation={(comment) => act(detail.id, async () => {
            await api.geminiVariation(detail.id, comment);
            setQueueKey((k) => k + 1);
            return detail;
          }, "Ajuste de {nome} na conversa do Gemini: o resultado será um candidato novo ligado ao original.")}
          onRedoView={(view) => act(detail.id, async () => {
            await api.geminiRedoView(detail.id, view);
            setQueueKey((k) => k + 1);
            return detail;
          }, "Refação de uma vista de {nome} na fila. A frente e as outras vistas serão preservadas em uma nova ficha para decidir.")}
        />
      )}
    </div>
  );
}

function Pager({ page, pages, total, onPage, label }: { page: number; pages: number; total: number; onPage: (page: number) => void; label: string }) {
  if (total <= PAGE_SIZE) return null;
  return (
    <nav className="cand-pager" aria-label={label} data-testid="cand-pager">
      <Button size="sm" variant="ghost" icon={ChevronLeft} disabled={page === 0} onClick={() => onPage(page - 1)}>Anterior</Button>
      <span>Página {page + 1} de {pages} · {page * PAGE_SIZE + 1}–{Math.min(total, (page + 1) * PAGE_SIZE)} de {total}</span>
      <Button size="sm" variant="ghost" trailingIcon={ChevronRight} disabled={page >= pages - 1} onClick={() => onPage(page + 1)}>Próxima</Button>
    </nav>
  );
}

/** Cartão da lista: capa (frente, se houver) e as outras vistas pequenas; decidir é na conferência. */
function CandidateTile({ candidate: c, comparing, compareFull, onCompare, onOpen }: {
  candidate: Candidate;
  comparing: boolean;
  compareFull: boolean;
  onCompare: () => void;
  onOpen: () => void;
}) {
  const cover = c.views.find((v) => v.view === "frente") ?? c.views[0];
  const others = c.views.filter((v) => v !== cover);
  const open = c.state === "pending" || c.state === "variation";
  return (
    <article id={`candidate-${c.id}`} className={cx("cand-card", comparing && "is-comparing")} data-testid="cand-card" aria-label={c.name}>
      {/* A imagem também abre a conferência (atalho do mouse); pelo teclado, o botão Conferir. */}
      <button type="button" className="cand-card__media" tabIndex={-1} aria-hidden="true" onClick={onOpen}>
        {cover ? <img className="cand-card__cover" src={cover.url} alt="" loading="lazy" width={cover.width} height={cover.height} /> : <span className="cand-card__cover cand-card__cover--empty">sem imagem</span>}
        {others.length > 0 && (
          <span className="cand-card__thumbs">
            {others.slice(0, 4).map((v) => <img key={v.view} src={v.url} alt="" loading="lazy" title={v.label} />)}
            {others.length > 4 && <span className="cand-card__more">+{others.length - 4}</span>}
          </span>
        )}
      </button>
      <div className="cand-card__body">
        <h2 title={c.name}>{c.name}</h2>
        <p className="cand-card__meta">
          <span className={cx("cand-pill", `cand-pill--${c.origin}`)}>{c.origin_label}</span>
          <span className="cand-pill">{c.kind_label}</span>
        </p>
        <Seal state={c.state} />
      </div>
      <footer className="cand-card__foot">
        {open && (
          <label className="cand-check">
            <input type="checkbox" checked={comparing} disabled={!comparing && compareFull} onChange={onCompare} /> Comparar
          </label>
        )}
        <Button size="sm" variant="primary" aria-label={`Conferir ${c.name}`} onClick={onOpen}>Conferir</Button>
      </footer>
    </article>
  );
}

function Seal({ state }: { state: CandidateState }) {
  if (state === "approved") return <span className="cand-seal cand-seal--approved"><Check aria-hidden="true" size={14} /> Aprovado</span>;
  if (state === "rejected") return <span className="cand-seal cand-seal--rejected">Recusado</span>;
  if (state === "variation") return <span className="cand-seal cand-seal--variation">Variação pedida</span>;
  if (state === "withdrawn") return <span className="cand-seal">Retirado pelo remetente · não é recusa</span>;
  return null;
}

/** Conferência: vistas grandes, licença e as decisões de sempre; proveniência em “Detalhes de origem”. */
function CandidateDetail({
  candidate: c, busy, error, projects, onClose, canWithdraw, onApprove, onReject, onVariation, onWithdraw, onGeminiVariation, onRedoView,
}: {
  candidate: Candidate;
  busy: boolean;
  error: string | null;
  projects: { id: string; name: string }[];
  onClose: () => void;
  canWithdraw: boolean;
  onApprove: (projectId: string) => Promise<boolean>;
  onReject: (reason: string) => Promise<boolean>;
  onVariation: (comment: string) => Promise<boolean>;
  onWithdraw: (reason: string) => Promise<boolean>;
  onGeminiVariation: (comment: string) => Promise<boolean>;
  onRedoView: (view: string) => Promise<boolean>;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const opener = useRef<HTMLElement | null>(document.activeElement as HTMLElement | null);
  const [panel, setPanel] = useState<PanelKind | null>(null);
  const [projectId, setProjectId] = useState(c.suggested_project_id ?? "");
  const [text, setText] = useState("");
  const open = c.state === "pending" || c.state === "variation";
  const chosen = projectId || projects[0]?.id || "";
  const images = c.views.map(v => ({ src: v.url, alt: `${c.name}: ${v.label}`, caption: `${c.name} · ${v.label} · ${c.origin_label}` }));
  const titleId = `cand-detail-${c.id}`;

  useEffect(() => {
    const element = dialog.current;
    if (element && !element.open) element.showModal();
  }, []);

  function close() {
    if (dialog.current?.open) dialog.current.close();
    onClose();
    opener.current?.focus({ preventScroll: true });
  }

  /** Decisões que tiram o candidato da situação atual fecham a conferência; erro a mantém aberta. */
  async function decide(run: Promise<boolean>) {
    if (await run) close();
  }

  function toggle(kind: PanelKind) {
    setText("");
    setPanel(panel === kind ? null : kind);
  }

  return (
    <dialog
      ref={dialog}
      className="cand-detail"
      aria-labelledby={titleId}
      data-testid="cand-detail"
      onCancel={(event) => { event.preventDefault(); close(); }}
      onClick={(event) => { if (event.target === dialog.current) close(); }}
      onKeyDown={(event) => {
        // Foco contido: o Tab dá a volta dentro da conferência.
        if (event.key !== "Tab" || !dialog.current) return;
        const items = Array.from(dialog.current.querySelectorAll<HTMLElement>("button:not([disabled]), [href], input:not([disabled]), select, textarea, summary"));
        if (!items.length) return;
        const first = items[0]!;
        const last = items[items.length - 1]!;
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
        else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
      }}
    >
      <header className="cand-detail__head">
        <div>
          <h2 id={titleId}>{c.name}</h2>
          <p className="cand-card__meta">
            <span className={cx("cand-pill", `cand-pill--${c.origin}`)}>{c.origin_label}</span>
            <span className="cand-pill">{c.kind_label}</span>
            <span className="cand-pill cand-pill--style">{c.style}</span>
            <Seal state={c.state} />
          </p>
        </div>
        <IconButton icon={X} label="Fechar a conferência" onClick={close} />
      </header>

      <div className="cand-detail__body">
        <div className="cand-detail__views">
          {c.views.map((v) => (
            <figure key={v.view} className="cand-view">
              <ImagePreview src={v.url} alt={`${c.name}: ${v.label}`} images={images} width={v.width} height={v.height} />
              <figcaption>{v.label}{v.seed !== null ? <small> · seed {v.seed}</small> : null}</figcaption>
              {c.origin === "gemini-web" && c.kind === "character" && (open || c.state === "approved") && v.view !== "frente" && v.view !== "folha" &&
                <Button className="cand-redo" size="sm" variant="ghost" icon={RefreshCw} disabled={busy} aria-label={`Refazer só esta vista: ${v.label} de ${c.name}`} onClick={() => void onRedoView(v.view)}>Refazer só esta vista</Button>}
            </figure>
          ))}
        </div>

        <aside className="cand-detail__side" aria-label="Decisão">
          {error && <Callout tone="error" role="alert"><p>{error}</p></Callout>}
          <dl className="cand-facts">
            <div className="cand-facts__wide"><dt>Licença</dt><dd>{c.license}</dd></div>
            <div><dt>Vistas</dt><dd>{c.views.length}</dd></div>
            <div><dt>Chegou em</dt><dd>{formatDateTime(c.created_at)}</dd></div>
          </dl>
          {c.state === "withdrawn" && <p className="cand-muted">Retirado por {c.decided_by} em {c.decided_at && formatDateTime(c.decided_at)}. Pacote e imagens preservados.</p>}
          {c.decision_note && <p className="cand-note">{c.state === "variation" ? "Pedido: " : "Motivo: "}{c.decision_note}</p>}
          {c.state === "approved" && c.project_id && c.entity_id && (
            <NavLink to={paths.libraryItem(c.project_id, c.entity_id)} className="btn btn--sm">Abrir na Biblioteca</NavLink>
          )}

          {open && (
            <div className="cand-actions">
              <Button variant="approve" icon={Check} aria-expanded={panel === "aprovar"} onClick={() => toggle("aprovar")}>Aprovar</Button>
              <Button variant="danger" icon={X} aria-expanded={panel === "recusar"} onClick={() => toggle("recusar")}>Recusar</Button>
              <Button variant="ghost" icon={Wand2} aria-expanded={panel === "variacao"} onClick={() => toggle("variacao")}>Pedir variação</Button>
              {canWithdraw && <Button size="sm" variant="ghost" aria-expanded={panel === "retirar"} onClick={() => toggle("retirar")}>Retirar o que enviei</Button>}
            </div>
          )}

          {panel === "retirar" && canWithdraw && (
            <form className="cand-panel" onSubmit={e => { e.preventDefault(); if (text.trim()) void decide(onWithdraw(text.trim())); }}>
              <label>Motivo da retirada<textarea required maxLength={500} rows={2} value={text} onChange={e => setText(e.target.value)} /></label>
              <p>Fica no histórico. Não é recusa e não apaga o candidato.</p>
              <div className="cand-panel__actions">
                <Button size="sm" variant="ghost" onClick={() => setPanel(null)}>Cancelar</Button>
                <Button size="sm" type="submit" disabled={busy || !text.trim()}>Confirmar retirada</Button>
              </div>
            </form>
          )}
          {panel === "aprovar" && (
            <form className="cand-panel" onSubmit={(e) => { e.preventDefault(); if (chosen) void decide(onApprove(chosen)); }}>
              <label>
                Biblioteca de qual projeto?
                <select value={chosen} onChange={(e) => setProjectId(e.target.value)} required>
                  {projects.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
                </select>
              </label>
              <p className="cand-muted">Vira {c.kind_label.toLowerCase()} aprovado com {c.views.length} imagens aprovadas. Proveniência e licença ficam nas notas do item.</p>
              <div className="cand-panel__actions">
                <Button size="sm" variant="ghost" onClick={() => setPanel(null)}>Cancelar</Button>
                <Button size="sm" variant="approve" type="submit" disabled={busy || !chosen}>Confirmar aprovação</Button>
              </div>
            </form>
          )}
          {panel === "recusar" && (
            <form className="cand-panel" onSubmit={(e) => { e.preventDefault(); void decide(onReject(text.trim())); }}>
              <label>
                Motivo (opcional)
                <textarea rows={2} maxLength={500} value={text} onChange={(e) => setText(e.target.value)} />
              </label>
              <div className="cand-panel__actions">
                <Button size="sm" variant="ghost" onClick={() => setPanel(null)}>Cancelar</Button>
                <Button size="sm" variant="danger" type="submit" disabled={busy}>Confirmar recusa</Button>
              </div>
            </form>
          )}
          {panel === "variacao" && (
            <form className="cand-panel" onSubmit={(e) => {
              e.preventDefault();
              if (!text.trim()) return;
              // Variação pelo agente muda a situação (fecha); a edição na conversa do Gemini deixa o candidato aqui.
              if (c.origin === "gemini-web") void onGeminiVariation(text.trim()).then((ok) => ok && setPanel(null));
              else void decide(onVariation(text.trim()));
            }}>
              <label>
                O que mudar?
                <textarea rows={3} maxLength={1000} required value={text} onChange={(e) => setText(e.target.value)} placeholder="Ex.: mesmo dino, olhos maiores e traço mais grosso" />
              </label>
              <div className="cand-panel__actions">
                <Button size="sm" variant="ghost" onClick={() => setPanel(null)}>Cancelar</Button>
                {c.origin !== "gemini-web" && <Button size="sm" variant="secondary" disabled={busy || !text.trim()} onClick={() => { if (text.trim()) void onGeminiVariation(text.trim()).then((ok) => ok && setPanel(null)); }}>Gerar pelo Gemini web</Button>}
                <Button size="sm" variant="primary" type="submit" disabled={busy || !text.trim()}>{c.origin === "gemini-web" ? "Editar na conversa do Gemini" : "Enviar ao agente"}</Button>
              </div>
            </form>
          )}

          <details className="cand-prompt" data-testid="cand-origin">
            <summary>Detalhes de origem</summary>
            <dl className="cand-facts">
              <div><dt>Modelo</dt><dd>{c.model}{c.lora ? ` + LoRA ${c.lora}` : ""}</dd></div>
              <div><dt>Seed</dt><dd>{c.seed ?? "não informada"}</dd></div>
              <div className="cand-facts__wide"><dt>Estilo</dt><dd>{c.style}</dd></div>
              <div className="cand-facts__ref cand-facts__wide">
                <dt>Referência</dt>
                <dd>
                  {c.reference.url ? <ImagePreview src={c.reference.url} alt="Imagem de referência usada" caption={`${c.name} · referência · ${c.origin_label}`} width={40} height={40} /> : null}
                  <span>{c.reference.descricao || c.reference.arquivo || "enviada"}{c.reference.sha256 ? <small> · {c.reference.sha256.slice(0, 12)}</small> : null}</span>
                </dd>
              </div>
            </dl>
            <p><strong>Prompt:</strong> {c.prompt}</p>
            <p><strong>Identidade:</strong> {c.identity_spec}</p>
            {c.views.map((v) => <p key={v.view}><strong>{v.label}:</strong> {v.prompt}</p>)}
            <p className="cand-muted">Enviado por {c.submitted_by} ({c.submitted_kind === "agent" ? "agente" : "pessoa"}) em {formatDateTime(c.created_at)} · {c.external_id}</p>
          </details>
        </aside>
      </div>
    </dialog>
  );
}

/** Uma linha por candidato e uma coluna por vista: a mesma vista fica alinhada entre os candidatos. */
function Comparison({ candidates, onRemove }: { candidates: Candidate[]; onRemove: (id: string) => void }) {
  const columns: { view: string; label: string }[] = [];
  for (const c of candidates) for (const v of c.views) if (!columns.some((r) => r.view === v.view)) columns.push({ view: v.view, label: v.label });
  return (
    <section className="cand-compare" aria-label="Comparação lado a lado">
      <div className="cand-compare__grid" style={{ gridTemplateColumns: `12rem repeat(${columns.length}, minmax(0, 11rem))` }}>
        <span />
        {columns.map((col) => <span key={col.view} className="cand-compare__label">{col.label}</span>)}
        {candidates.map((c) => (
          <div key={c.id} className="cand-compare__row" style={{ display: "contents" }}>
            <div className="cand-compare__head">
              <strong>{c.name}</strong>
              <small>{c.origin_label} · {c.style}</small>
              <small>{c.model}</small>
              <Button size="sm" variant="ghost" icon={X} onClick={() => onRemove(c.id)}>Tirar</Button>
            </div>
            {columns.map((col) => {
              const v = c.views.find((x) => x.view === col.view);
              return v ? <ImagePreview key={col.view} src={v.url} alt={`${c.name}: ${col.label}`} images={c.views.map(view => ({ src: view.url, alt: `${c.name}: ${view.label}`, caption: `${c.name} · ${view.label} · ${c.origin_label}` }))} /> : <span key={col.view} className="cand-compare__missing">sem esta vista</span>;
            })}
          </div>
        ))}
      </div>
    </section>
  );
}
