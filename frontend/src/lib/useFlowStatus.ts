// Estado da conexão com o Flow para o indicador do topo e a tela da cena: a extensão vinculada (online, projeto do
// Flow aberto) e a fila de pacote mais recente do projeto. Lê de tempos em tempos; erros só deixam o último estado.
import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api/client";
import type { AssetRunView, BridgeStatus } from "../api/types";

const POLL_MS = 5000;

export interface FlowStatus {
  bridge: BridgeStatus | null;
  run: AssetRunView | null;
  /** A primeira extensão online com papel Flow ou os dois, se houver. */
  online: BridgeStatus["links"][number] | null;
  reload: () => Promise<void>;
}

export function useFlowStatus(projectId?: string | null, pollMs = POLL_MS): FlowStatus {
  const [bridge, setBridge] = useState<BridgeStatus | null>(null);
  const [current, setCurrent] = useState<{ projectId: string | null | undefined; run: AssetRunView | null }>({ projectId, run: null });
  // Só a resposta do último pedido grava (P64, contrato F2-15 C3): sem isso, a fila de um projeto anterior chegando por
  // último aparecia no indicador do topo do projeto atual.
  const sequence = useRef(0);
  const reload = useCallback(async () => {
    const ticket = ++sequence.current;
    const [status, current] = await Promise.all([
      api.bridgeStatus().catch(() => null),
      projectId ? api.assetQueueCurrent(projectId).catch(() => null) : Promise.resolve(null),
    ]);
    if (ticket !== sequence.current) return;
    if (status) setBridge(status);
    setCurrent({ projectId, run: current });
  }, [projectId]);
  useEffect(() => {
    void reload();
    const timer = window.setInterval(() => void reload(), pollMs);
    return () => { window.clearInterval(timer); sequence.current++; };
  }, [reload, pollMs]);
  const online = mainFlowLink(bridge?.links ?? []);
  return { bridge, run: current.projectId === projectId ? current.run : null, online, reload };
}

/** A conexão que fala pelo Flow, a mesma no topo e na Produção (E2E 12/10: o topo pegava a primeira online e dizia
 * "nenhum projeto aberto" enquanto outra conexão estava com o Flow aberto). Ordem: online com projeto do Flow aberto,
 * depois online, cada grupo pela mais recente. Conexão só do Gemini não conta. */
export function mainFlowLink(links: BridgeStatus["links"]): BridgeStatus["links"][number] | null {
  const seen = (l: BridgeStatus["links"][number]) => l.last_seen_at ?? "";
  const candidates = links.filter((l) => l.online && l.role !== "gemini");
  candidates.sort((a, b) => Number(!!b.flow_project) - Number(!!a.flow_project) || seen(b).localeCompare(seen(a)));
  return candidates[0] ?? null;
}

/** A fila está aberta (pronta, aguardando a vez, na vez, em andamento ou pausada)? */
export const queueOpen = (run: AssetRunView | null) => !!run && ["ready", "queued", "turn", "running", "paused"].includes(run.status);

/** O item da fila que está andando agora (tentativa a caminho), para mostrar no topo. */
export function queueActiveItem(run: AssetRunView | null) {
  return run?.items.find((i) => i.attempts.some((a) => !["done", "failed", "uncertain", "error", "abandoned", "not_accepted"].includes(a.state))) ?? null;
}
