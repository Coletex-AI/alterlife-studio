// Contador “Para aprovar (N)” do topo (T42). Relê a caixa a cada troca de página; a página “Para aprovar” anuncia o
// total que acabou de ler (inclusive depois de aprovar na linha), sem um segundo pedido.
import { useEffect, useRef, useState } from "react";
import { api } from "../api/client";

const EVENT = "dramatika:para-aprovar";

/** Anuncia o total lido agora (a página “Para aprovar” chama ao carregar e ao recarregar). */
export function announcePendingTotal(total: number): void {
  window.dispatchEvent(new CustomEvent<number>(EVENT, { detail: total }));
}

/** Total de itens esperando decisão; `null` enquanto não houve leitura (ou se a primeira falhou). Relê quando
 * `route` muda (o App passa a rota atual: um objeto novo a cada navegação). */
export function usePendingTotal(route: unknown): number | null {
  const [total, setTotal] = useState<number | null>(null);
  const ticket = useRef(0);

  useEffect(() => {
    const onAnnounce = (event: Event) => {
      ticket.current++; // a leitura anunciada é a mais nova: descarta resposta atrasada de pedido anterior
      setTotal((event as CustomEvent<number>).detail);
    };
    window.addEventListener(EVENT, onAnnounce);
    return () => window.removeEventListener(EVENT, onAnnounce);
  }, []);

  useEffect(() => {
    const mine = ++ticket.current;
    api.pendingDecisions().then(
      (data) => { if (mine === ticket.current) setTotal(data.total); },
      () => undefined, // sem leitura nova o contador mantém o último valor; a página mostra o erro
    );
  }, [route]);

  return total;
}
