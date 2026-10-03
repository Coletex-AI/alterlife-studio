// Estado da conexão com o Flow para o indicador do topo e a tela da cena: a extensão vinculada (online, projeto do
// Flow aberto) e a fila de pacote mais recente do projeto. Lê de tempos em tempos; erros só deixam o último estado.
import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client";
import type { AssetRunView, BridgeStatus } from "../api/types";

const POLL_MS = 5000;

export interface FlowStatus {
  bridge: BridgeStatus | null;
  run: AssetRunView | null;
  /** A extensão vinculada que está online (a primeira), se houver. */
  online: BridgeStatus["links"][number] | null;
  reload: () => Promise<void>;
}

export function useFlowStatus(projectId?: string | null, pollMs = POLL_MS): FlowStatus {
  const [bridge, setBridge] = useState<BridgeStatus | null>(null);
  const [run, setRun] = useState<AssetRunView | null>(null);
  const reload = useCallback(async () => {
    const [status, current] = await Promise.all([
      api.bridgeStatus().catch(() => null),
      projectId ? api.assetQueueCurrent(projectId).catch(() => null) : Promise.resolve(null),
    ]);
    if (status) setBridge(status);
    setRun(current);
  }, [projectId]);
  useEffect(() => {
    void reload();
    const timer = window.setInterval(() => void reload(), pollMs);
    return () => window.clearInterval(timer);
  }, [reload, pollMs]);
  const online = (bridge?.links ?? []).find((l) => l.online) ?? null;
  return { bridge, run, online, reload };
}

/** A fila está aberta (pronta, em andamento ou pausada)? */
export const queueOpen = (run: AssetRunView | null) => !!run && ["ready", "running", "paused"].includes(run.status);

/** O item da fila que está andando agora (tentativa a caminho), para mostrar no topo. */
export function queueActiveItem(run: AssetRunView | null) {
  return run?.items.find((i) => i.attempts.some((a) => !["done", "failed", "uncertain", "error", "abandoned", "not_accepted"].includes(a.state))) ?? null;
}
