// X01: “Gerar ficha pelo Gemini” — descrição + referência viram 8 pedidos (frente primeiro; as outras vistas levam a
// frente anexada). A extensão faz um por vez no gemini.google.com da pessoa; o lote pronto vira candidato gemini-web.
import { Ban, ImagePlus, Sparkles } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { api, errorMessage } from "../../api/client";
import type { CandidateKind, GeminiSheet } from "../../api/candidates";
import { useToast } from "../../components/feedback";
import { Button, cx } from "../../components/ui";
import { useResource } from "../../lib/useResource";

const MAX_REFERENCE_BYTES = 20 * 1024 * 1024;
const STATE_LABEL: Record<GeminiSheet["requests"][number]["state"], string> = {
  queued: "na fila", sending: "gerando", done: "pronta", failed: "falhou", cancelled: "cancelada",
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

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!reference) return;
    if (reference.size > MAX_REFERENCE_BYTES) return notify("A referência passa de 20 MB.", "error");
    setBusy(true);
    try {
      const sheet = await api.createGeminiSheet({
        name: name.trim(), kind, style: style.trim(), description: description.trim(),
        reference_base64: await readBase64(reference), reference_note: reference.name,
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
        Oito vistas (frente, 3/4, perfil, costas, close e três expressões), uma por vez, pela extensão no seu Gemini web
        (sem crédito). A frente usa a sua referência; as outras usam a frente. Deixe a escuta da extensão ligada.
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
        Imagem de referência (PNG, JPEG ou WebP)
        <input type="file" required accept="image/png,image/jpeg,image/webp" onChange={(e) => setReference(e.target.files?.[0] ?? null)} />
      </label>
      <div className="cand-panel__actions">
        <Button size="sm" variant="ghost" onClick={onCancel}>Cancelar</Button>
        <Button size="sm" variant="primary" type="submit" icon={ImagePlus} disabled={busy || !reference}>Pôr as 8 vistas na fila</Button>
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
              </li>
            ))}
          </ol>
          {sheet.message && <p className="cand-muted">{sheet.message}</p>}
        </article>
      ))}
    </section>
  );
}
