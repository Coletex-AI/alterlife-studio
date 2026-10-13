import { useCallback, useEffect, useRef, useState } from "react";
import type { GeminiSheet } from "../api/candidates";
import { api } from "../api/client";

/** Fichas criadas pela conversa que o agente acompanha e anuncia (T70, Coletex 12/10: "não tem comunicação, eu não
 *  sei se ficou pronto, se tem algo mais"). Guardadas no navegador para o aviso chegar mesmo com a janela fechada. */
const KEY = "dramatika.agente.fichas";
const POLL_MS = 6000;

export interface SheetNews {
  sheetId: string;
  text: string;
  tone: "info" | "success" | "error";
  /** Ação sugerida no aviso (a imagem parada pode ser conferida de novo; o resultado pronto, aberto). */
  candidateId?: string | null;
}

/** O que mudou entre duas leituras da mesma ficha, em frases para a pessoa (texto e voz). */
export function describeChange(before: GeminiSheet | null, after: GeminiSheet): SheetNews[] {
  const news: SheetNews[] = [];
  const name = after.name;
  const was = new Map(before?.requests.map(r => [r.id, r.state]) ?? []);
  for (const r of after.requests) {
    const old = was.get(r.id);
    if (r.state === old) continue;
    if (r.state === "done" && after.state !== "done") news.push({ sheetId: after.id, tone: "info", text: `${r.label} de ${name} ficou pronta.` });
    if (r.state === "sending" && old !== "sending" && before) news.push({ sheetId: after.id, tone: "info", text: `Gerando ${r.label.toLowerCase()} de ${name}.` });
    if (r.state === "review") news.push({ sheetId: after.id, tone: "error",
      text: `Parei ${r.label.toLowerCase()} de ${name} para você conferir: ${(r.last_error ?? "").replace(/^folha: /, "")}. Veja a imagem na conversa e escolha continuar.` });
    if (r.state === "refused") news.push({ sheetId: after.id, tone: "error", text: `O Gemini recusou ${r.label.toLowerCase()} de ${name}. Dá para revisar o texto em Personagens novos.` });
  }
  if (after.state !== before?.state) {
    if (after.state === "done") news.push({ sheetId: after.id, tone: "success", candidateId: after.candidate_id,
      text: `Pronto: as ${after.requests.length} imagens de ${name} chegaram. Confira e aprove em Para aprovar.` });
    else if (after.state === "failed" && !after.requests.some(r => r.state === "review" || r.state === "refused"))
      news.push({ sheetId: after.id, tone: "error", text: `A ficha de ${name} parou: ${after.message ?? "falha sem motivo informado"}.` });
    else if (after.state === "cancelled") news.push({ sheetId: after.id, tone: "info", text: `A ficha de ${name} foi cancelada.` });
  }
  return news;
}

function stored(): string[] {
  try { return JSON.parse(localStorage.getItem(KEY) ?? "[]") as string[]; } catch { return []; }
}
function store(ids: string[]) { localStorage.setItem(KEY, JSON.stringify([...new Set(ids)].slice(-10))); }

export function watchSheet(id: string) { store([...stored(), id]); window.dispatchEvent(new Event("dramatika-fichas")); }

/** Acompanha as fichas guardadas; chama ``onNews`` a cada mudança e para de acompanhar quando a ficha termina. */
export function useSheetWatch(onNews: (news: SheetNews[]) => void) {
  const last = useRef(new Map<string, GeminiSheet>());
  const handler = useRef(onNews);
  handler.current = onNews;
  const [ids, setIds] = useState<string[]>(stored);
  useEffect(() => {
    const refresh = () => setIds(stored());
    window.addEventListener("dramatika-fichas", refresh);
    return () => window.removeEventListener("dramatika-fichas", refresh);
  }, []);
  const poll = useCallback(async () => {
    for (const id of stored()) {
      try {
        const sheet = await api.geminiSheet(id);
        const before = last.current.get(id) ?? null;
        last.current.set(id, sheet);
        // Primeira leitura depois de abrir o Estúdio: só anuncia o fim, não repete o caminho inteiro.
        const news = describeChange(before, sheet).filter(n => before || n.tone !== "info");
        if (news.length) handler.current(news);
        // Terminou ou parou: avisa uma vez e para de acompanhar ("Conferir de novo e continuar" volta a acompanhar).
        if (sheet.state !== "queued") store(stored().filter(x => x !== id));
      } catch { /* sem rede agora: tenta na próxima */ }
    }
  }, []);
  useEffect(() => {
    if (!ids.length) return;
    void poll();
    const timer = window.setInterval(() => void poll(), POLL_MS);
    return () => window.clearInterval(timer);
  }, [ids, poll]);
}
