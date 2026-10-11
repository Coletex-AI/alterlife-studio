import { useEffect, useRef, useState } from "react";
import { api, errorMessage } from "../../api/client";
import type { AgentRequest } from "../../api/agentRequests";
import { Button } from "../../components/ui";

const LABELS = {
  aberto: "aguardando",
  em_andamento: "em andamento",
  respondido: "ficha proposta, confira e aprove",
  cancelado: "cancelado",
};

export function AgentProfileRequest({ entityId, onProposed, onRequests, showButton = true, refreshKey = 0 }: {
  entityId: string; onProposed: () => void; onRequests?: (requests: AgentRequest[]) => void;
  showButton?: boolean; refreshKey?: number;
}) {
  const [requests, setRequests] = useState<AgentRequest[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const callbacks = useRef({ onProposed, onRequests });
  callbacks.current = { onProposed, onRequests };
  const observed = useRef(new Set<string>());

  useEffect(() => {
    let disposed = false;
    let running = false;
    async function poll() {
      if (running) return;
      running = true;
      try {
        const next = await api.agentRequests(entityId);
        if (disposed) return;
        setRequests(next);
        setError(null);
        callbacks.current.onRequests?.(next);
        for (const request of next) {
          if (request.state === "respondido" && !observed.current.has(request.id)) {
            observed.current.add(request.id);
            callbacks.current.onProposed();
          }
        }
      } catch (failure) {
        if (!disposed) setError(errorMessage(failure));
      } finally {
        running = false;
      }
    }
    void poll();
    const timer = window.setInterval(() => void poll(), 2000);
    return () => { disposed = true; window.clearInterval(timer); };
  }, [entityId, refreshKey]);

  async function act(work: () => Promise<AgentRequest>) {
    setBusy(true);
    setError(null);
    try {
      const result = await work();
      setRequests((old) => [result, ...old.filter((r) => r.id !== result.id)]);
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }
  const latest = requests.filter((r) => r.type === "influencer_profile").sort((a, b) => b.created_at.localeCompare(a.created_at))[0];
  const appearance = requests.filter((r) => r.type === "influencer_appearance").sort((a, b) => b.created_at.localeCompare(a.created_at))[0];
  const active = latest?.state === "aberto" || latest?.state === "em_andamento";
  return (
    <section className="ws-inset" aria-label="Pedido ao agente">
      {showButton && <Button variant="primary" disabled={busy || active}
        onClick={() => void act(() => api.createAgentRequest({ target_id: entityId }))}>Preencher automaticamente</Button>}
      {[latest, appearance].filter((r): r is AgentRequest => !!r).map((request) => (
        <div key={request.id}>
          <p role="status">Pedido ao agente · {request.type === "influencer_appearance" ? "aparência · " : ""}{LABELS[request.state]}</p>
          {(request.state === "aberto" || request.state === "em_andamento") && (
            <Button size="sm" disabled={busy} onClick={() => void act(() => api.cancelAgentRequest(request.id))}>Cancelar pedido</Button>
          )}
        </div>
      ))}
      {error && <p role="alert">{error}</p>}
    </section>
  );
}
