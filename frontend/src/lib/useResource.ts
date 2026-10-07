import { useCallback, useEffect, useRef, useState } from "react";

export interface Resource<T> {
  data: T | null;
  error: unknown;
  loading: boolean;
  reload: () => Promise<void>;
  /** O valor exposto veio do pedido da chave atual, sem erro nela. O hook sempre preenche; opcional só para objetos
   * montados à mão (testes, recursos derivados). */
  confirmed?: boolean;
  /** Há valor, mas de uma revisão anterior da mesma identidade (a nova ainda não chegou ou falhou). */
  stale?: boolean;
}

interface Resolved<T> {
  key: string | null;
  identity: string | undefined;
  value: T | null;
  errorKey: string | null;
  error: unknown;
}

/** Carrega um recurso da API; respostas atrasadas de pedidos antigos são ignoradas.
 *
 * Com `identity` (P64, contrato F2-15): a chave pode mudar de revisão (ex.: `${projeto}:…:${versão}`) sem mudar de
 * identidade (o projeto). Na mesma identidade o valor anterior continua visível, marcado `stale` desde o primeiro render
 * da revisão nova (calculado no render, não num efeito); em identidade diferente, valor e erro anteriores somem. Cada
 * valor e erro é gravado junto com a chave do pedido que o produziu; resposta de chave antiga não confirma a atual.
 * Sem `identity`, o comportamento é o de antes (a troca de chave zera o valor). */
export function useResource<T>(load: () => Promise<T>, key: string, identity?: string): Resource<T> & { confirmed: boolean; stale: boolean } {
  const [state, setState] = useState<Resolved<T>>({ key: null, identity: undefined, value: null, errorKey: null, error: null });
  const [loading, setLoading] = useState(true);
  const sequence = useRef(0);
  const loader = useRef(load);
  loader.current = load;
  const current = useRef({ key, identity });
  current.current = { key, identity };

  const reload = useCallback(async () => {
    const ticket = ++sequence.current;
    const asked = current.current;
    setLoading(true);
    try {
      const value = await loader.current();
      if (ticket === sequence.current) setState({ key: asked.key, identity: asked.identity, value, errorKey: null, error: null });
    } catch (failure) {
      if (ticket === sequence.current) setState((s) => ({ ...s, errorKey: asked.key, error: failure }));
    } finally {
      if (ticket === sequence.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    // Sem identidade, exatamente como antes: a troca de chave zera o valor no efeito (depois do commit) e recarrega.
    if (current.current.identity === undefined) setState((s) => ({ ...s, value: null }));
    void reload();
  }, [key, reload]);

  if (identity === undefined) {
    // Comportamento de antes: o valor fica até o efeito zerá-lo; o erro fica até um sucesso.
    return { data: state.value, error: state.error, loading, reload, confirmed: state.key === key && state.errorKey !== key, stale: false };
  }
  const sameIdentity = state.identity === identity && state.key !== null;
  const data = sameIdentity ? state.value : null;
  const error = state.errorKey === key ? state.error : null;
  const confirmed = state.key === key && state.errorKey !== key;
  return { data, error, loading, reload, confirmed, stale: data !== null && !confirmed };
}
