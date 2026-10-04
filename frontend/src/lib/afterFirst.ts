// Ordem de carga para páginas que dependem da Esteira (GET /pipeline, a consulta mais pesada): os pedidos disputam a
// mesma CPU no servidor, e em paralelo a Esteira leva quase o dobro (medido em 04/10/2026 na cópia da novela: 6,2 s
// sozinha, 10–13 s junto dos outros). Quem chama abre a porta quando a Esteira termina (com ou sem erro); os pedidos
// secundários esperam a porta. Nada muda no que é carregado, só a ordem.
export interface Gate {
  /** Resolve quando a porta abre. */
  wait: Promise<void>;
  open: () => void;
}

export function gate(): Gate {
  let open: () => void = () => undefined;
  const wait = new Promise<void>((resolve) => {
    open = resolve;
  });
  return { wait, open };
}
