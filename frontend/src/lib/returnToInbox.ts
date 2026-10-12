// “← Voltar para Para aprovar” (UX-S1): lembra, só nesta aba, de onde a pessoa saiu e como a lista estava.
// Rotas não mudam: o destino continua com o mesmo endereço #/…, usado também pelos agentes.
import type { InboxView } from "../pages/inbox/grouping";

const KEY = "dramatika:voltar-para-aprovar";

interface Origin { path: string; view: InboxView }

function pathOf(hash: string): string {
  return hash.split("?")[0] ?? hash;
}

function read(): Origin | null {
  try {
    const raw = window.sessionStorage.getItem(KEY);
    return raw ? JSON.parse(raw) as Origin : null;
  } catch {
    return null;
  }
}

/** A pessoa saiu de Para aprovar para `to` (ficha, item, tela da decisão) com a lista neste estado. */
export function leaveInbox(to: string, view: InboxView): void {
  try { window.sessionStorage.setItem(KEY, JSON.stringify({ path: pathOf(to), view })); } catch { /* sem sessão: sem voltar */ }
}

/** Mostra o voltar enquanto a pessoa continua no destino (inclui passos e itens abaixo dele, ex.: Biblioteca → item). */
export function cameFromInbox(hash: string): boolean {
  const origin = read();
  return !!origin && pathOf(hash).startsWith(origin.path);
}

export function forgetInbox(): void {
  try { window.sessionStorage.removeItem(KEY); } catch { /* nada a limpar */ }
}

/** Estado guardado ao sair (busca, filtros, página, grupos abertos); só leitura: quem abre a lista chama forgetInbox. */
export function returnView(): InboxView | null {
  return read()?.view ?? null;
}
