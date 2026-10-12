// Personagens novos (G01): candidatos do Colab, Gemini e Fenaky para a pessoa decidir.
// Aprovar cria o item na Biblioteca do projeto escolhido, com as vistas como imagens, tudo já aprovado (base para o
// Flow). Recusar e pedir variação são só da pessoa; o remetente pode retirar seu próprio envio pendente.
import { Check, FileJson, GitCompare, ImagePlus, RefreshCw, Sparkles, Upload, Wand2, X } from "lucide-react";
import { useCallback, useMemo, useRef, useState, type DragEvent } from "react";
import { api, errorMessage } from "../../api/client";
import type { Candidate, CandidateKind, CandidateOrigin, CandidateState } from "../../api/candidates";
import { antigravityFolder } from "../../api/candidates";
import { useToast } from "../../components/feedback";
import { Button, Callout, EmptyState, cx } from "../../components/ui";
import { showDestination } from "../../components/ShowDestination";
import { ImagePreview } from "../../components/ImageViewer";
import { formatDateTime } from "../../lib/time";
import { useResource } from "../../lib/useResource";
import { NavLink, paths } from "../../navigation";
import { GeminiSheetForm, GeminiSheetQueue } from "./GeminiSheets";

const STATES: { id: CandidateState; label: string }[] = [
  { id: "pending", label: "Para decidir" },
  { id: "variation", label: "Variação pedida" },
  { id: "approved", label: "Aprovados" },
  { id: "rejected", label: "Recusados" },
  { id: "withdrawn", label: "Retirados (histórico)" },
];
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

type PanelKind = "aprovar" | "recusar" | "variacao" | "retirar";
type Panel = { id: string; kind: PanelKind } | null;

export function CandidatesPage() {
  const resource = useResource(api.candidates, "candidates");
  const projects = useResource(api.listProjects, "projects");
  const reviewer = useResource(api.reviewer, "candidate-reviewer");
  const notify = useToast();
  const [state, setState] = useState<CandidateState>("pending");
  const [kind, setKind] = useState<CandidateKind | "todos">("todos");
  const [origin, setOrigin] = useState<CandidateOrigin | "todas">("todas");
  const [style, setStyle] = useState("todos");
  const [compare, setCompare] = useState<string[]>([]);
  const [panel, setPanel] = useState<Panel>(null);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<{ id: string; message: string } | null>(null);
  const [dragging, setDragging] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const folderInput = useRef<HTMLInputElement>(null);
  const [geminiForm, setGeminiForm] = useState(false);
  const [queueKey, setQueueKey] = useState(0);
  const reloadCandidates = resource.reload;
  const onSheetFinished = useCallback(() => void reloadCandidates(), [reloadCandidates]);

  const all = useMemo(() => resource.data?.candidates ?? [], [resource.data]);
  const styles = useMemo(() => [...new Set(all.map((c) => c.style))].sort((a, b) => a.localeCompare(b, "pt-BR")), [all]);
  const shown = all.filter(
    (c) => c.state === state && (kind === "todos" || c.kind === kind) && (origin === "todas" || c.origin === origin) && (style === "todos" || c.style === style),
  );
  const compared = compare.map((id) => all.find((c) => c.id === id)).filter((c): c is Candidate => !!c);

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
      setState("pending");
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

  async function act(id: string, run: () => Promise<Candidate>, done: string) {
    setBusy(true);
    setActionError(null);
    try {
      const result = await run();
      notify(done.replace("{nome}", result.name), "success");
      setPanel(null);
      setCompare((current) => current.filter((id) => id !== result.id));
    } catch (error) {
      setActionError({ id, message: errorMessage(error) });
    } finally {
      setBusy(false);
      await resource.reload();
    }
  }

  return (
    <div className="page candidates-page">
      <header className="page-header">
        <div>
          <h1>Personagens novos</h1>
          <p className="page-header__lead">
            Personagens, cenários e objetos criados no Colab ou no Gemini, ou reutilizados do Fenaky com proveniência. Aprove os que servem: viram item da Biblioteca, já aprovados como base para o Flow.
          </p>
        </div>
        <div className="cand-head-actions">
          <Button icon={ImagePlus} variant="primary" aria-expanded={geminiForm} onClick={() => setGeminiForm((v) => !v)}>Gerar ficha pelo Gemini</Button>
          <Button icon={RefreshCw} disabled={resource.loading} onClick={() => { void resource.reload(); setQueueKey((k) => k + 1); }}>Atualizar</Button>
        </div>
      </header>
      {actionError && <Callout tone="error" role="alert">
        <p>{actionError.message} — <a href={`#candidate-${actionError.id}`} onClick={e => {
          e.preventDefault();
          const candidate = all.find(c => c.id === actionError.id);
          if (candidate) {
            setState(candidate.state);
            setKind("todos");
            setOrigin("todas");
            setStyle("todos");
          }
          window.setTimeout(() => showDestination(paths.candidates, { selector: `#candidate-${actionError.id}` }), 0);
        }}>Conferir este candidato</a>.</p>
      </Callout>}

      {geminiForm && <GeminiSheetForm onCancel={() => setGeminiForm(false)} onDone={() => { setGeminiForm(false); setQueueKey((k) => k + 1); }} />}
      <GeminiSheetQueue refreshKey={queueKey} onFinished={onSheetFinished} />

      <div className="cand-stats" role="group" aria-label="Situação">
        {STATES.map((s) => (
          <button key={s.id} type="button" className={cx("cand-stat", `cand-stat--${s.id}`, state === s.id && "is-active")} aria-pressed={state === s.id} onClick={() => setState(s.id)}>
            <strong>{all.filter((c) => c.state === s.id).length}</strong>
            <span>{s.label}</span>
          </button>
        ))}
      </div>

      <div
        className={cx("cand-drop", dragging && "is-dragging")}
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

      <div className="cand-filters">
        <div className="cand-tabs" role="group" aria-label="Tipo">
          {KINDS.map((k) => (
            <button key={k.id} type="button" className={cx("cand-tab", kind === k.id && "is-active")} aria-pressed={kind === k.id} onClick={() => setKind(k.id)}>{k.label}</button>
          ))}
        </div>
        <div className="cand-tabs" role="group" aria-label="Origem">
          {ORIGINS.map((o) => (
            <button key={o.id} type="button" className={cx("cand-tab", origin === o.id && "is-active")} aria-pressed={origin === o.id} onClick={() => setOrigin(o.id)}>{o.label}</button>
          ))}
        </div>
        <label className="cand-style">
          Estilo
          <select value={style} onChange={(e) => setStyle(e.target.value)}>
            <option value="todos">Todos os estilos</option>
            {styles.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
        </label>
        {compare.length > 0 && (
          <span className="cand-compare-count">
            <GitCompare aria-hidden="true" size={16} /> Comparando {compare.length} de {MAX_COMPARE}
            <Button size="sm" variant="ghost" icon={X} onClick={() => setCompare([])}>Limpar</Button>
          </span>
        )}
      </div>

      {resource.error ? <Callout tone="error" title="Não foi possível ler os candidatos." role="alert"><p>{errorMessage(resource.error)} — <a href={paths.candidates} onClick={e => { e.preventDefault(); void resource.reload(); }}>Atualizar Personagens novos aqui</a>.</p></Callout> : null}

      {compared.length >= 2 && <Comparison candidates={compared} onRemove={toggleCompare} />}

      {!resource.data ? (
        resource.error ? null : <p role="status">Carregando…</p>
      ) : shown.length === 0 ? (
        <EmptyState icon={Sparkles} title={state === "pending" ? "Nenhum candidato para decidir" : "Nada nesta situação"}>
          {state === "pending" ? "Quando chegar um pacote do Colab, Gemini ou Fenaky, os candidatos aparecem aqui e em Para aprovar." : "Mude a situação ou os filtros acima."}
        </EmptyState>
      ) : (
        <div className="cand-grid">
          {shown.map((c) => (
            <CandidateCard
              key={c.id}
              candidate={c}
              comparing={compare.includes(c.id)}
              compareFull={compare.length >= MAX_COMPARE}
              onCompare={() => toggleCompare(c.id)}
              panel={panel?.id === c.id ? panel.kind : null}
              onPanel={(k) => setPanel(k ? { id: c.id, kind: k } : null)}
              busy={busy}
              projects={projects.data ?? []}
              onApprove={(projectId) => act(c.id, () => api.approveCandidate(c.id, projectId), "{nome} aprovado: já está na Biblioteca, pronto para o Flow.")}
              onReject={(reason) => act(c.id, () => api.rejectCandidate(c.id, reason), "{nome} recusado.")}
              onVariation={(comment) => act(c.id, () => api.requestCandidateVariation(c.id, comment), "Pedido de variação de {nome} enviado ao agente.")}
              canWithdraw={c.state === "pending" && c.submitted_by === reviewer.data?.name && c.submitted_kind === reviewer.data?.kind}
              onWithdraw={(reason) => act(c.id, () => api.withdrawCandidate(c.id, reason), "{nome} retirado pelo remetente. Preservado no histórico; não é recusa.")}
              onGeminiVariation={(comment) => act(c.id, async () => {
                await api.geminiVariation(c.id, comment);
                setQueueKey((k) => k + 1);
                return c;
              }, "Ajuste de {nome} na conversa do Gemini: o resultado será um candidato novo ligado ao original.")}
              onRedoView={(view) => act(c.id, async () => {
                await api.geminiRedoView(c.id, view);
                setQueueKey((k) => k + 1);
                return c;
              }, "Refação de uma vista de {nome} na fila. A frente e as outras vistas serão preservadas em uma nova ficha para decidir.")}
            />
          ))}
        </div>
      )}
    </div>
  );
}

function CandidateCard({
  candidate: c, comparing, compareFull, onCompare, panel, onPanel, busy, projects, onApprove, onReject, onVariation, canWithdraw, onWithdraw, onGeminiVariation, onRedoView,
}: {
  candidate: Candidate;
  comparing: boolean;
  compareFull: boolean;
  onCompare: () => void;
  panel: PanelKind | null;
  onPanel: (kind: PanelKind | null) => void;
  busy: boolean;
  projects: { id: string; name: string }[];
  onApprove: (projectId: string) => void;
  onReject: (reason: string) => void;
  onVariation: (comment: string) => void;
  canWithdraw: boolean;
  onWithdraw: (reason: string) => void;
  onGeminiVariation: (comment: string) => void;
  onRedoView: (view: string) => void;
}) {
  const [projectId, setProjectId] = useState(c.suggested_project_id ?? "");
  const [text, setText] = useState("");
  const open = c.state === "pending" || c.state === "variation";
  const chosen = projectId || projects[0]?.id || "";
  const images = c.views.map(v => ({ src: v.url, alt: `${c.name}: ${v.label}`, caption: `${c.name} · ${v.label} · ${c.origin_label}` }));
  return (
    <article id={`candidate-${c.id}`} className={cx("cand-card", comparing && "is-comparing")} data-testid="cand-card" aria-label={c.name}>
      <header className="cand-card__head">
        <div>
          <h2>{c.name}</h2>
          <p className="cand-card__meta">
            <span className={cx("cand-pill", `cand-pill--${c.origin}`)}>{c.origin_label}</span>
            <span className="cand-pill">{c.kind_label}</span>
            <span className="cand-pill cand-pill--style">{c.style}</span>
          </p>
        </div>
        {c.state === "approved" && <span className="cand-seal cand-seal--approved"><Check aria-hidden="true" size={14} /> Aprovado</span>}
        {c.state === "rejected" && <span className="cand-seal cand-seal--rejected">Recusado</span>}
        {c.state === "variation" && <span className="cand-seal cand-seal--variation">Variação pedida</span>}
        {c.state === "withdrawn" && <span className="cand-seal">Retirado pelo remetente · não é recusa</span>}
      </header>

      <div className="cand-views" style={{ gridTemplateColumns: `repeat(${Math.min(c.views.length, 4)}, minmax(0, 1fr))` }}>
        {c.views.map((v) => (
          <figure key={v.view} className="cand-view">
            <ImagePreview src={v.url} alt={`${c.name}: ${v.label}`} images={images} width={v.width} height={v.height} />
            <figcaption>{v.label}{v.seed !== null ? <small> · seed {v.seed}</small> : null}</figcaption>
            {c.origin === "gemini-web" && c.kind === "character" && (open || c.state === "approved") && v.view !== "frente" && v.view !== "folha" &&
              <Button className="cand-redo" size="sm" variant="ghost" icon={RefreshCw} disabled={busy} aria-label={`Refazer só esta vista: ${v.label} de ${c.name}`} onClick={() => onRedoView(v.view)}>Refazer só esta vista</Button>}
          </figure>
        ))}
      </div>

      <dl className="cand-facts">
        <div><dt>Modelo</dt><dd>{c.model}{c.lora ? ` + LoRA ${c.lora}` : ""}</dd></div>
        <div><dt>Licença</dt><dd>{c.license}</dd></div>
        <div><dt>Seed</dt><dd>{c.seed ?? "não informada"}</dd></div>
        <div className="cand-facts__ref">
          <dt>Referência</dt>
          <dd>
            {c.reference.url ? <ImagePreview src={c.reference.url} alt="Imagem de referência usada" caption={`${c.name} · referência · ${c.origin_label}`} width={40} height={40} /> : null}
            <span>{c.reference.descricao || c.reference.arquivo || "enviada"}{c.reference.sha256 ? <small> · {c.reference.sha256.slice(0, 12)}</small> : null}</span>
          </dd>
        </div>
      </dl>
      <details className="cand-prompt">
        <summary>Prompt e identidade</summary>
        <p><strong>Prompt:</strong> {c.prompt}</p>
        <p><strong>Identidade:</strong> {c.identity_spec}</p>
        {c.views.map((v) => <p key={v.view}><strong>{v.label}:</strong> {v.prompt}</p>)}
        <p className="cand-muted">Enviado por {c.submitted_by} ({c.submitted_kind === "agent" ? "agente" : "pessoa"}) em {formatDateTime(c.created_at)} · {c.external_id}</p>
      </details>
      {c.state === "withdrawn" && <p className="cand-muted">Retirado por {c.decided_by} em {c.decided_at && formatDateTime(c.decided_at)}. Pacote e imagens preservados.</p>}
      {c.decision_note && <p className="cand-note">{c.state === "variation" ? "Pedido: " : "Motivo: "}{c.decision_note}</p>}
      {c.state === "approved" && c.project_id && c.entity_id && (
        <NavLink to={paths.libraryItem(c.project_id, c.entity_id)} className="btn btn--sm">Abrir na Biblioteca</NavLink>
      )}

      {open && (
        <footer className="cand-actions">
          <label className="cand-check">
            <input type="checkbox" checked={comparing} disabled={!comparing && compareFull} onChange={onCompare} /> Comparar
          </label>
          {canWithdraw && <Button size="sm" variant="ghost" onClick={() => { setText(""); onPanel(panel === "retirar" ? null : "retirar"); }}>Retirar o que enviei</Button>}
          <Button size="sm" variant="ghost" icon={Wand2} onClick={() => { setText(""); onPanel(panel === "variacao" ? null : "variacao"); }}>Pedir variação</Button>
          <Button size="sm" variant="danger" icon={X} onClick={() => { setText(""); onPanel(panel === "recusar" ? null : "recusar"); }}>Recusar</Button>
          <Button size="sm" variant="approve" icon={Check} onClick={() => onPanel(panel === "aprovar" ? null : "aprovar")}>Aprovar</Button>
        </footer>
      )}

      {panel === "retirar" && canWithdraw && (
        <form className="cand-panel" onSubmit={e => { e.preventDefault(); if (text.trim()) onWithdraw(text.trim()); }}>
          <label>Motivo da retirada<textarea required maxLength={500} rows={2} value={text} onChange={e => setText(e.target.value)} /></label>
          <p>Fica no histórico. Não é recusa e não apaga o candidato.</p>
          <Button size="sm" variant="ghost" onClick={() => onPanel(null)}>Cancelar</Button>
          <Button size="sm" type="submit" disabled={busy || !text.trim()}>Confirmar retirada</Button>
        </form>
      )}

      {panel === "aprovar" && (
        <form className="cand-panel" onSubmit={(e) => { e.preventDefault(); if (chosen) onApprove(chosen); }}>
          <label>
            Biblioteca de qual projeto?
            <select value={chosen} onChange={(e) => setProjectId(e.target.value)} required>
              {projects.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
          </label>
          <p className="cand-muted">Vira {c.kind_label.toLowerCase()} aprovado com {c.views.length} imagens aprovadas. Proveniência e licença ficam nas notas do item.</p>
          <div className="cand-panel__actions">
            <Button size="sm" variant="ghost" onClick={() => onPanel(null)}>Cancelar</Button>
            <Button size="sm" variant="approve" type="submit" disabled={busy || !chosen}>Confirmar aprovação</Button>
          </div>
        </form>
      )}
      {panel === "recusar" && (
        <form className="cand-panel" onSubmit={(e) => { e.preventDefault(); onReject(text.trim()); }}>
          <label>
            Motivo (opcional)
            <textarea rows={2} maxLength={500} value={text} onChange={(e) => setText(e.target.value)} />
          </label>
          <div className="cand-panel__actions">
            <Button size="sm" variant="ghost" onClick={() => onPanel(null)}>Cancelar</Button>
            <Button size="sm" variant="danger" type="submit" disabled={busy}>Confirmar recusa</Button>
          </div>
        </form>
      )}
      {panel === "variacao" && (
        <form className="cand-panel" onSubmit={(e) => { e.preventDefault(); if (text.trim()) (c.origin === "gemini-web" ? onGeminiVariation : onVariation)(text.trim()); }}>
          <label>
            O que mudar?
            <textarea rows={2} maxLength={1000} required value={text} onChange={(e) => setText(e.target.value)} placeholder="Ex.: mesmo dino, olhos maiores e traço mais grosso" />
          </label>
          <div className="cand-panel__actions">
            <Button size="sm" variant="ghost" onClick={() => onPanel(null)}>Cancelar</Button>
            {c.origin !== "gemini-web" && <Button size="sm" variant="secondary" disabled={busy || !text.trim()} onClick={() => { if (text.trim()) onGeminiVariation(text.trim()); }}>Gerar pelo Gemini web</Button>}
            <Button size="sm" variant="primary" type="submit" disabled={busy || !text.trim()}>{c.origin === "gemini-web" ? "Editar na conversa do Gemini" : "Enviar ao agente"}</Button>
          </div>
        </form>
      )}
    </article>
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
