// Trava comum das mutações da Área da Cena (P64, contrato F2-15 + complemento F215-P1/P2). Quem fornece é o ScenePage
// (uma instância por projeto, pela key do App); quem usa são os cards e os componentes compartilhados. Fora da Cena
// (Esteira, Produção) não há provedor: `guard` só chama a ação e `blocked` é falso — o `busy` local de cada componente
// continua como antes.
import { createContext, useContext } from "react";

/** Dados auxiliares de que uma mutação depende, além dos cinco principais (Esteira, projeto, prompts, leitura,
 * Biblioteca), que valem para todas. */
export type MutationDep = "results" | "exports" | "timeline" | "capabilities";

/** Recusa antes de chamar a API (trava ocupada ou dados não confirmados). A mensagem vai para o erro do próprio controle. */
export class MutationRefused extends Error {}

export interface MutationGuard {
  blocked: (deps: MutationDep[]) => boolean;
  run: <T>(kind: string, blockId: string | null, deps: MutationDep[], fn: () => Promise<T>) => Promise<T>;
}

export const MutationGuardContext = createContext<MutationGuard | null>(null);

export function useMutationGuard() {
  const ctx = useContext(MutationGuardContext);
  return {
    /** Há mutação em curso na página ou algum dado de que a ação depende não está confirmado na revisão pedida? */
    blocked: (deps: MutationDep[] = []) => (ctx ? ctx.blocked(deps) : false),
    /** Passa a mutação pela trava (adquire antes, libera e recarrega no fim). Sem provedor, só chama. */
    guard: <T,>(kind: string, deps: MutationDep[], fn: () => Promise<T>, blockId: string | null = null): Promise<T> =>
      ctx ? ctx.run(kind, blockId, deps, fn) : fn(),
  };
}
