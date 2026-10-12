// Contador do topo: decisões exclusivas da pessoa em destaque, sem esconder o total.
// A página e as ações anunciam a leitura completa, sem um segundo pedido.
import { useEffect, useRef, useState } from "react";
import { api } from "../api/client";
import type { PendingDecisions } from "../api/caixa";

const EVENT = "dramatika:para-aprovar";

interface PendingCounts { person: number; total: number }
type PendingSnapshot = Pick<PendingDecisions, "total" | "by_decider">;

function counts(data: PendingSnapshot): PendingCounts {
  return { person: data.by_decider?.pessoa ?? 0, total: data.total };
}

/** Anuncia a leitura mais recente, inclusive depois de decidir em outra página. */
export function announcePendingCounts(data: PendingSnapshot): void {
  window.dispatchEvent(new CustomEvent<PendingCounts>(EVENT, { detail: counts(data) }));
}

/** `null` antes da primeira leitura. Relê ao navegar; falha mantém a última leitura completa. */
export function usePendingCounts(route: unknown): PendingCounts | null {
  const [value, setValue] = useState<PendingCounts | null>(null);
  const ticket = useRef(0);

  useEffect(() => {
    const onAnnounce = (event: Event) => {
      ticket.current++; // a leitura anunciada é a mais nova: descarta resposta atrasada de pedido anterior
      setValue((event as CustomEvent<PendingCounts>).detail);
    };
    window.addEventListener(EVENT, onAnnounce);
    return () => window.removeEventListener(EVENT, onAnnounce);
  }, []);

  useEffect(() => {
    const mine = ++ticket.current;
    api.pendingDecisions().then(
      (data) => { if (mine === ticket.current) setValue(counts(data)); },
      () => undefined, // sem leitura nova o contador mantém o último valor; a página mostra o erro
    );
  }, [route]);

  return value;
}
