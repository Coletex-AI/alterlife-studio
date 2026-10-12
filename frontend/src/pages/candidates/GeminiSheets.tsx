// X02: uma conversa por personagem. Referência externa só na frente; vistas seguintes por continuação.
import { Ban, ImagePlus, Sparkles } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { api, errorMessage } from "../../api/client";
import type { CandidateKind, GeminiSheet } from "../../api/candidates";
import { useToast } from "../../components/feedback";
import { Button, cx } from "../../components/ui";
import { useResource } from "../../lib/useResource";

const MAX_REFERENCE_BYTES = 20 * 1024 * 1024;
const STATE_LABEL: Record<GeminiSheet["requests"][number]["state"], string> = {
  queued: "na fila", sending: "gerando", done: "pronta", failed: "falhou", cancelled: "cancelada", refused: "recusado: revisar o texto",
  review: "parado: conferir",
};
const SHEET_LABEL: Record<GeminiSheet["state"], string> = {
  queued: "Na fila", done: "Pronta: veja em Para decidir", failed: "Parou", cancelled: "Cancelada",
};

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

/** Lotes do Gemini em andamento e os últimos terminados, com a situação de cada vista. Atualiza a cada 10 s na fila. */
export function GeminiSheetQueue({ refreshKey, onFinished }: { refreshKey: number; onFinished: () => void }) {
  const resource = useResource(api.geminiSheets, "gemini-sheets");
  const notify = useToast();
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

  const shown = sheets.filter((s) => s.state === "queued" || (s.finished_at && Date.now() - Date.parse(s.finished_at) < 86_400_000));
  if (!shown.length) return null;

  async function cancel(sheet: GeminiSheet) {
    try {
      await api.cancelGeminiSheet(sheet.id);
      notify(`${sheet.name}: o que faltava saiu da fila.`, "success");
    } catch (error) {
      notify(errorMessage(error), "error");
    } finally {
      await reload();
    }
  }

  return (
    <section className="gem-queue" aria-label="Fila do Gemini web">
      <h2><Sparkles aria-hidden="true" size={16} /> Fila do Gemini web <small>uma imagem por vez · pausa de {resource.data?.pause_seconds ?? 40} s entre pedidos</small></h2>
      {shown.map((sheet) => (
        <article key={sheet.id} className="gem-sheet" aria-label={sheet.name}>
          <header>
            <strong>{sheet.name}</strong>
            {sheet.variation_of && <span className="cand-pill">variação</span>}
            <span className={cx("cand-pill", `gem-state--${sheet.state}`)}>{SHEET_LABEL[sheet.state]}</span>
            {sheet.state === "queued" && <Button size="sm" variant="ghost" icon={Ban} onClick={() => void cancel(sheet)}>Cancelar o que falta</Button>}
          </header>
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
                {r.state === "review" && <div className="gem-review" role="alert">
                  <p>{r.last_error}</p>
                  {r.image_url && <a href={r.image_url} target="_blank" rel="noreferrer"><img src={r.image_url} alt={`Imagem recebida: ${r.label}`} /></a>}
                  <p className="cand-muted">A fila está parada; nenhuma nova tentativa será enviada automaticamente. Revise o texto abaixo para pedir outra vez, ou cancele.</p>
                </div>}
                <RequestPrompt request={r} onSaved={reload} />
              </li>
            ))}
          </ol>
          {sheet.message && <p className="cand-muted">{sheet.message}</p>}
        </article>
      ))}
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
