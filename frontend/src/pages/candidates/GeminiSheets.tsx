// X02: uma conversa por personagem. Referência externa só na frente; vistas seguintes por continuação.
// UX-S5: a fila aparece resumida por personagem ("Jonny · 3 de 3 prontas"); prompts, contas e tentativas abrem ao
// clicar. Recusa do Gemini, vista parada para conferir e lote que parou ficam sempre visíveis, mesmo recolhidos.
import { Ban, ChevronDown, ChevronRight, Eye, ImagePlus, Sparkles, TriangleAlert } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { api, errorMessage } from "../../api/client";
import type { CandidateKind, GeminiSheet } from "../../api/candidates";
import { ArchiveButton } from "../../components/ArchiveButton";
import { useToast } from "../../components/feedback";
import { Button, cx } from "../../components/ui";
import { useResource } from "../../lib/useResource";

const MAX_REFERENCE_BYTES = 20 * 1024 * 1024;
const STATE_LABEL: Record<GeminiSheet["requests"][number]["state"], string> = {
  queued: "na fila", sending: "gerando", done: "pronta", failed: "falhou", cancelled: "cancelada", refused: "recusado: revisar o texto",
  review: "parado: conferir",
};
const SHEET_LABEL: Record<GeminiSheet["state"], string> = {
  queued: "Na fila", done: "Pronta", failed: "Parou", cancelled: "Cancelada",
};
type SheetRequest = GeminiSheet["requests"][number];

/** O que pede a pessoa: texto recusado pelo Gemini ou vista parada para conferir (lote cancelado não pede mais nada). */
export function interventions(sheet: GeminiSheet): SheetRequest[] {
  return sheet.state === "cancelled" ? [] : sheet.requests.filter((r) => r.state === "refused" || r.state === "review");
}

/** Lotes na fila e os terminados nas últimas 24 h; relê a cada 10 s enquanto houver fila. Lida uma vez pela página. */
export function useGeminiSheets(refreshKey: number, onFinished: () => void) {
  const resource = useResource(api.geminiSheets, "gemini-sheets");
  const sheets = resource.data?.sheets ?? [];
  const queued = sheets.filter((s) => s.state === "queued");
  const doneCount = sheets.filter((s) => s.state === "done").length;
  const { reload } = resource;

  useEffect(() => { void reload(); }, [refreshKey, reload]);
  useEffect(() => {
    if (!queued.length) return;
    const timer = window.setInterval(() => void reload(), 10_000);
    return () => window.clearInterval(timer);
  }, [queued.length, reload]);
  // Um lote que ficou pronto entrou como candidato: a lista de candidatos precisa reler.
  const [seenDone, setSeenDone] = useState<number | null>(null);
  useEffect(() => {
    if (seenDone !== null && doneCount > seenDone) onFinished();
    if (resource.data) setSeenDone(doneCount);
  }, [doneCount, resource.data, seenDone, onFinished]);

  return {
    shown: sheets.filter((s) => s.state === "queued" || (s.finished_at && Date.now() - Date.parse(s.finished_at) < 86_400_000)),
    pauseSeconds: resource.data?.pause_seconds ?? 40,
    error: resource.error,
    reload,
  };
}

/** Faixa acima das abas: o que está gerando e o que precisa da pessoa, em qualquer aba. */
export function GeminiStrip({ sheets, onOpen }: { sheets: GeminiSheet[]; onOpen: (id: string) => void }) {
  const relevant = sheets.filter((s) => s.state === "queued" || s.state === "failed" || interventions(s).length > 0);
  if (!relevant.length) return null;
  return (
    <section className="gem-strip" aria-label="Gemini web agora" data-testid="gemini-strip">
      <span className="gem-strip__title"><Sparkles aria-hidden="true" size={15} /> Gemini web</span>
      {relevant.map((sheet) => {
        const needs = interventions(sheet);
        const problem = needs.length > 0 || sheet.state === "failed";
        return (
          <span key={sheet.id} className={cx("gem-strip__item", problem && "is-problem")} role={problem ? "alert" : undefined}>
            {problem && <TriangleAlert aria-hidden="true" size={14} />}
            <strong>{sheet.name}</strong> · {sheet.requests.filter((r) => r.state === "done").length} de {sheet.requests.length} prontas
            {needs.length > 0 ? ` · ${needs.map((r) => `${r.label}: ${STATE_LABEL[r.state]}`).join(" · ")}` : sheet.state === "failed" ? " · parou" : ""}
            <Button size="sm" variant="ghost" aria-label={`${problem ? "Revisar" : "Acompanhar"} ${sheet.name}`} onClick={() => onOpen(sheet.id)}>{problem ? "Revisar" : "Acompanhar"}</Button>
          </span>
        );
      })}
    </section>
  );
}

function readBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error(`Não foi possível ler ${file.name}.`));
    reader.onload = () => resolve(String(reader.result).slice(String(reader.result).indexOf(",") + 1));
    reader.readAsDataURL(file);
  });
}

export function GeminiSheetForm({ onDone, onCancel }: { onDone: () => void; onCancel: () => void }) {
  const notify = useToast();
  const [name, setName] = useState("");
  const [kind, setKind] = useState<CandidateKind>("character");
  const [style, setStyle] = useState("");
  const [description, setDescription] = useState("");
  const [reference, setReference] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [preview, setPreview] = useState<{ key: string; requests: { view: string; label: string; prompt: string; problems: string[] }[] } | null>(null);
  const [previewError, setPreviewError] = useState("");
  const previewKey = JSON.stringify([kind, style.trim(), description.trim(), !!reference]);
  useEffect(() => {
    let alive = true;
    setPreviewError("");
    if (!style.trim() || !description.trim()) { setPreview(null); return; }
    const timer = window.setTimeout(() => {
      void api.previewGeminiSheet({ kind, style: style.trim(), description: description.trim(), has_reference: !!reference })
        .then((data) => { if (alive) setPreview({ key: previewKey, requests: data.requests }); })
        .catch((error) => { if (alive) setPreviewError(errorMessage(error)); });
    }, 250);
    return () => { alive = false; window.clearTimeout(timer); };
  }, [kind, style, description, reference, previewKey]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (preview?.key !== previewKey) return;
    if (reference && reference.size > MAX_REFERENCE_BYTES) return notify("A referência passa de 20 MB.", "error");
    setBusy(true);
    try {
      const sheet = await api.createGeminiSheet({
        name: name.trim(), kind, style: style.trim(), description: description.trim(),
        reference_base64: reference ? await readBase64(reference) : null, reference_note: reference?.name ?? "",
      });
      notify(`${sheet.name}: ${sheet.requests.length} vistas na fila do Gemini. A extensão faz uma por vez.`, "success");
      onDone();
    } catch (error) {
      notify(`Ficha recusada: ${errorMessage(error)}`, "error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="cand-panel gem-form" onSubmit={submit} aria-label="Gerar ficha pelo Gemini">
      <p className="cand-muted">
        A frente (9:16) e, na mesma conversa, uma folha 16:9 com frente, 3/4, perfil e costas, que o Estúdio recorta
        sozinho; depois o close e três expressões. Uma imagem por vez, pela extensão no seu Gemini web. A referência de
        estilo é opcional. Deixe a escuta da extensão ligada.
      </p>
      <div className="gem-form__row">
        <label>Nome<input required maxLength={120} value={name} onChange={(e) => setName(e.target.value)} placeholder="Lontrinha Pastel" /></label>
        <label>
          Tipo
          <select value={kind} onChange={(e) => setKind(e.target.value as CandidateKind)}>
            <option value="character">Personagem</option>
            <option value="setting">Cenário</option>
            <option value="prop">Objeto</option>
          </select>
        </label>
        <label>Estilo<input required maxLength={120} value={style} onChange={(e) => setStyle(e.target.value)} placeholder="3D fofo de animação infantil, cores pastel" /></label>
      </div>
      <label>
        Descrição
        <textarea required rows={3} maxLength={2000} value={description} onChange={(e) => setDescription(e.target.value)}
          placeholder="Filhote de lontra antropomórfico, olhos grandes castanhos, casaco de capuz amarelo-manteiga…" />
      </label>
      <label>
        Referência externa de estilo (opcional: PNG, JPEG ou WebP)
        <input type="file" accept="image/png,image/jpeg,image/webp" onChange={(e) => setReference(e.target.files?.[0] ?? null)} />
      </label>
      {preview?.key === previewKey && <section aria-label="Prompts finais">
        <h3>Texto que será enviado ao Gemini</h3>
        {preview.requests.map((r) => <details key={r.view} open={r.view === "frente"}>
          <summary>{r.label}</summary><p>{r.prompt}</p>
          {r.problems.length > 0 && <p role="alert">Não pode sair assim: {r.problems.join("; ")}.</p>}
        </details>)}
      </section>}
      {previewError && <p role="alert">{previewError}</p>}
      <div className="cand-panel__actions">
        <Button size="sm" variant="ghost" onClick={onCancel}>Cancelar</Button>
        <Button size="sm" variant="primary" type="submit" icon={ImagePlus} disabled={busy || preview?.key !== previewKey || preview.requests.some((r) => r.problems.length > 0)}>Pôr a ficha na fila</Button>
      </div>
    </form>
  );
}

/** Um resumo por personagem; o detalhe (conversa, vistas, contas, tentativas e prompts) abre ao clicar. */
export function GeminiSheetQueue({ sheets, pauseSeconds, open, onToggle, onChanged, onShowCandidate }: {
  sheets: GeminiSheet[];
  pauseSeconds: number;
  open: ReadonlySet<string>;
  onToggle: (id: string) => void;
  onChanged: () => Promise<unknown>;
  onShowCandidate: (id: string) => void;
}) {
  const notify = useToast();

  async function cancel(sheet: GeminiSheet) {
    try {
      await api.cancelGeminiSheet(sheet.id);
      notify(`${sheet.name}: o que faltava saiu da fila.`, "success");
    } catch (error) {
      notify(errorMessage(error), "error");
    } finally {
      await onChanged();
    }
  }

  return (
    <section className="gem-queue" aria-label="Fila do Gemini web">
      <h2><Sparkles aria-hidden="true" size={16} /> Fila do Gemini web <small>uma imagem por vez · pausa de {pauseSeconds} s entre pedidos · últimas 24 h</small></h2>
      {sheets.map((sheet) => {
        const expanded = open.has(sheet.id);
        const needs = interventions(sheet);
        return (
          <article key={sheet.id} id={`gemini-sheet-${sheet.id}`} className={cx("gem-sheet", expanded && "is-open")} aria-label={sheet.name}>
            <header>
              <button type="button" className="gem-sheet__toggle" aria-expanded={expanded} aria-controls={expanded ? `gemini-sheet-${sheet.id}-detalhe` : undefined} onClick={() => onToggle(sheet.id)}>
                {expanded ? <ChevronDown aria-hidden="true" size={16} /> : <ChevronRight aria-hidden="true" size={16} />}
                <strong>{sheet.name}</strong>
                <span className="gem-sheet__progress">· {sheet.requests.filter((r) => r.state === "done").length} de {sheet.requests.length} prontas</span>
              </button>
              {sheet.variation_of && <span className="cand-pill">variação</span>}
              <span className={cx("cand-pill", `gem-state--${sheet.state}`)}>{SHEET_LABEL[sheet.state]}</span>
              <span className="gem-sheet__actions">
                {sheet.state === "done" && sheet.candidate_id && <Button size="sm" variant="ghost" icon={Eye} onClick={() => onShowCandidate(sheet.candidate_id!)}>Ver candidato</Button>}
                {sheet.state === "queued" && <Button size="sm" variant="ghost" icon={Ban} onClick={() => void cancel(sheet)}>Cancelar o que falta</Button>}
                {sheet.state !== "queued" && <ArchiveButton kind="ficha_gemini" itemId={sheet.id} name={sheet.name} onArchived={() => void onChanged()} />}
              </span>
            </header>
            {needs.map((r) => (
              <p key={r.id} className="gem-sheet__alert">
                <TriangleAlert aria-hidden="true" size={14} />
                <span><strong>{r.label}: {STATE_LABEL[r.state]}.</strong> {r.refusal_text ?? r.last_error ?? ""}</span>
                {!expanded && <Button size="sm" variant="ghost" onClick={() => onToggle(sheet.id)}>Revisar o texto</Button>}
              </p>
            ))}
            {sheet.state === "failed" && sheet.message && <p className="gem-sheet__alert"><TriangleAlert aria-hidden="true" size={14} /><span>{sheet.message}</span></p>}
            {expanded && <div id={`gemini-sheet-${sheet.id}-detalhe`} className="gem-sheet__detail">
              {sheet.conversation_url && <a href={sheet.conversation_url} target="_blank" rel="noreferrer">Conversa deste personagem · {sheet.conversation_images} imagens</a>}
              <ol className="gem-views">
                {sheet.requests.map((r) => (
                  <li key={r.id} className={cx("gem-view", `gem-view--${r.state}`)} title={r.last_error ?? undefined}>
                    <span>{r.label}</span>
                    <small>
                      {STATE_LABEL[r.state]}
                      {r.state === "done" && r.account !== null ? ` · conta ${r.account}` : ""}
                      {r.state === "done" && r.duration_ms ? ` · ${Math.round(r.duration_ms / 1000)} s` : ""}
                      {r.attempts > 1 ? ` · ${r.attempts} tentativas` : ""}
                    </small>
                    {r.state === "review" && <div className="gem-review">
                      <p>{r.last_error}</p>
                      {r.image_url && <a href={r.image_url} target="_blank" rel="noreferrer"><img src={r.image_url} alt={`Imagem recebida: ${r.label}`} /></a>}
                      <p className="cand-muted">A fila está parada; nenhuma nova tentativa será enviada automaticamente. Revise o texto abaixo para pedir outra vez, ou cancele.</p>
                    </div>}
                    <RequestPrompt request={r} onSaved={onChanged} />
                  </li>
                ))}
              </ol>
              {sheet.state !== "failed" && sheet.message && <p className="cand-muted">{sheet.message}</p>}
            </div>}
          </article>
        );
      })}
    </section>
  );
}

function RequestPrompt({ request: r, onSaved }: { request: GeminiSheet["requests"][number]; onSaved: () => Promise<unknown> }) {
  const notify = useToast();
  const [prompt, setPrompt] = useState(r.prompt);
  const [recover, setRecover] = useState(false);
  const [busy, setBusy] = useState(false);
  useEffect(() => setPrompt(r.prompt), [r.prompt]);
  const editable = r.state === "queued" || r.state === "refused" || r.state === "review";
  async function save(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    try {
      await api.reviseGeminiPrompt(r.id, prompt.trim(), recover);
      await onSaved();
      notify("Texto revisado na fila do Gemini.", "success");
    } catch (error) {
      notify(errorMessage(error), "error");
    } finally {
      setBusy(false);
    }
  }
  return <details open={r.state === "refused" || r.state === "review"}>
    <summary>Prompt final · {r.label}</summary>
    {r.refusal_text && <p role="alert">Resposta do Gemini: {r.refusal_text}</p>}
    {editable ? <form onSubmit={save}>
      <label>Prompt de {r.label}<textarea aria-label={`Prompt de ${r.label}`} rows={5} maxLength={6000} value={prompt} onChange={(e) => setPrompt(e.target.value)} required /></label>
      <label><input type="checkbox" checked={recover} onChange={(e) => setRecover(e.target.checked)} />Reanexar a frente para recuperar a identidade</label>
      <Button size="sm" type="submit" disabled={busy || !prompt.trim() || (r.state === "refused" && prompt.trim() === r.prompt.trim())}>
        {r.state === "refused" ? "Reenviar texto revisado" : r.state === "review" ? "Pedir de novo com este texto" : "Salvar texto"}
      </Button>
    </form> : <p>{r.prompt}</p>}
    {r.identity_scores && Object.keys(r.identity_scores).length > 0 && <p className="cand-muted">
      Identidade com a frente (SIFT): {Object.entries(r.identity_scores).map(([view, score]) => `${view}: ${score === null ? "sem evidência suficiente" : score.toFixed(4)}`).join(" · ")}. Cor também conferida; não substitui a revisão humana.
    </p>}
    {r.prompt_history.length > 0 && <details><summary>Textos anteriores</summary>
      {r.prompt_history.map((h, i) => <div key={i}><p>{h.prompt}</p>{h.motivo && <p>{h.motivo}</p>}{h.refusal_text && <p>{h.refusal_text}</p>}</div>)}
    </details>}
  </details>;
}
