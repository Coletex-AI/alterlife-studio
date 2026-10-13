import { useCallback, useEffect, useState } from "react";
import type { GeminiSheet, GeminiSheetRequest } from "../api/candidates";
import { api, errorMessage } from "../api/client";
import { watchSheet } from "../lib/sheetWatch";
import { NavLink, paths } from "../navigation";

const POLL_MS = 4000;

const SHEET_STATE: Record<GeminiSheet["state"], string> = {
  queued: "Em andamento",
  done: "Pronta — falta você conferir",
  failed: "Parada",
  cancelled: "Cancelada",
};

function viewState(r: GeminiSheetRequest): string {
  switch (r.state) {
    case "queued": return "na fila";
    case "sending": return r.attempts > 1 ? `gerando (tentativa ${r.attempts})` : "gerando";
    case "done": return "pronta";
    case "failed": return r.last_error ? `falhou: ${r.last_error}` : "falhou";
    case "refused": return "recusada pelo Gemini";
    case "review": return `parada para você conferir: ${(r.last_error ?? "").replace(/^folha: /, "")}`;
    case "cancelled": return "esperando (parou junto)";
  }
}

/** Acompanhamento do pedido feito na conversa (T68/T70): quem preparou e executa, cada imagem com a miniatura, o que
 *  parou e o que fazer. "Na fila" não é "pronto": só a ficha com imagens recebidas leva ao resultado. */
export function SheetProgress({ sheetId, preparedBy }: { sheetId: string; preparedBy?: string }) {
  const [sheet, setSheet] = useState<GeminiSheet | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let alive = true;
    let timer: number | undefined;
    const load = () => api.geminiSheet(sheetId).then(data => {
      if (!alive) return;
      setSheet(data); setError("");
      if (data.state === "queued") timer = window.setTimeout(load, POLL_MS);
    }).catch(err => { if (alive) { setError(errorMessage(err)); timer = window.setTimeout(load, POLL_MS * 3); } });
    void load();
    return () => { alive = false; window.clearTimeout(timer); };
  }, [sheetId, tick]);
  const recheck = useCallback(async (requestId: string) => {
    setBusy(true); setError("");
    try { await api.geminiRecheck(requestId); watchSheet(sheetId); setTick(n => n + 1); }
    catch (err) { setError(errorMessage(err)); }
    finally { setBusy(false); }
  }, [sheetId]);
  if (!sheet) return <p role="status">{error || "Abrindo o andamento da ficha…"}</p>;
  const done = sheet.requests.filter(r => r.state === "done").length;
  const working = sheet.requests.some(r => r.state === "sending");
  return <section className="voice-progress" aria-label={`Andamento da ficha ${sheet.name}`} data-testid="voice-sheet-progress">
    <p><strong>{sheet.name}: {SHEET_STATE[sheet.state]}</strong> · {done} de {sheet.requests.length} imagens prontas</p>
    <p className="ws-meta-note">Preparou: {preparedBy?.split("/").pop() ?? "agente"} · Executa: extensão do Gemini no navegador · Confere: você</p>
    {sheet.state === "queued" && !working && done === 0 && <p>Esperando a extensão pegar o pedido (navegador aberto com o painel do Estúdio).</p>}
    <ul className="voice-progress__list">{sheet.requests.map(r => <li key={r.id} className={`is-${r.state}`}>
      {r.image_url && <a href={r.image_url} target="_blank" rel="noreferrer"><img src={r.image_url} alt={r.label} loading="lazy" /></a>}
      <span>{r.label}: {viewState(r)}</span>
      {r.state === "review" && r.image_url && <span className="voice-progress__actions">
        <button type="button" className="btn btn--primary btn--sm" disabled={busy} onClick={() => void recheck(r.id)}>Conferir de novo e continuar</button>
        <small>Usa a imagem que já veio, sem gerar outra.</small>
      </span>}
    </li>)}</ul>
    {error && <p role="alert">{error}</p>}
    {sheet.state === "done" && sheet.candidate_id && <p><NavLink className="btn btn--primary btn--sm" to={paths.candidate(sheet.candidate_id)}>Conferir o resultado</NavLink></p>}
    {sheet.state === "failed" && <p><NavLink to="#/personagens-novos">Abrir em Personagens novos</NavLink></p>}
  </section>;
}
