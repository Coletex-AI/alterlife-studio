import { useEffect, useState } from "react";
import type { GeminiSheet, GeminiSheetRequest } from "../api/candidates";
import { api } from "../api/client";
import { NavLink, paths } from "../navigation";

const POLL_MS = 4000;

const SHEET_STATE: Record<GeminiSheet["state"], string> = {
  queued: "Em andamento",
  done: "Pronta — falta você conferir",
  failed: "Falhou",
  cancelled: "Cancelada",
};

function viewState(r: GeminiSheetRequest): string {
  switch (r.state) {
    case "queued": return "na fila";
    case "sending": return r.attempts > 1 ? `gerando (tentativa ${r.attempts})` : "gerando";
    case "done": return "pronta";
    case "failed": return r.last_error ? `falhou: ${r.last_error}` : "falhou";
    case "refused": return "recusada pelo Gemini";
    case "review": return "parada para você conferir";
    case "cancelled": return "cancelada";
  }
}

/** Acompanhamento do pedido feito na conversa (T68): quem preparou, quem executa, cada imagem e onde conferir.
 *  "Na fila" não é "pronto": só a ficha com imagens recebidas leva ao resultado. */
export function SheetProgress({ sheetId, preparedBy }: { sheetId: string; preparedBy?: string }) {
  const [sheet, setSheet] = useState<GeminiSheet | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    let alive = true;
    let timer: number | undefined;
    const load = () => api.geminiSheet(sheetId).then(data => {
      if (!alive) return;
      setSheet(data); setError("");
      if (data.state === "queued") timer = window.setTimeout(load, POLL_MS);
    }).catch(err => { if (alive) { setError(String((err as Error).message ?? err)); timer = window.setTimeout(load, POLL_MS * 3); } });
    void load();
    return () => { alive = false; window.clearTimeout(timer); };
  }, [sheetId]);
  if (!sheet) return <p role="status">{error || "Abrindo o andamento da ficha…"}</p>;
  const done = sheet.requests.filter(r => r.state === "done").length;
  const working = sheet.requests.some(r => r.state === "sending");
  return <section className="voice-progress" aria-label={`Andamento da ficha ${sheet.name}`} data-testid="voice-sheet-progress">
    <p><strong>{sheet.name}: {SHEET_STATE[sheet.state]}</strong> · {done} de {sheet.requests.length} imagens prontas</p>
    <p className="ws-meta-note">Preparou: {preparedBy ?? "agente"} · Executa: extensão do Gemini no navegador · Confere: você</p>
    {sheet.state === "queued" && !working && done === 0 && <p>Esperando a extensão pegar o pedido (navegador aberto com o painel do Estúdio).</p>}
    <ul>{sheet.requests.map(r => <li key={r.id}>{r.label}: {viewState(r)}</li>)}</ul>
    {sheet.message && sheet.state !== "done" && <p role="alert">{sheet.message}</p>}
    {sheet.state === "done" && sheet.candidate_id && <p><NavLink className="btn btn--primary btn--sm" to={paths.candidate(sheet.candidate_id)}>Conferir o resultado</NavLink></p>}
    {sheet.state === "failed" && <p><NavLink to="#/personagens-novos">Abrir em Personagens novos</NavLink></p>}
  </section>;
}
