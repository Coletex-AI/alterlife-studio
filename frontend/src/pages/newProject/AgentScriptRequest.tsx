import { useEffect, useState } from "react";
import { api, errorMessage } from "../../api/client";
import type { AgentRequest } from "../../api/agentRequests";
import { Button, Callout } from "../../components/ui";
import { paths, useNavigation } from "../../navigation";

const LABELS = {
  aberto: "aguardando o agente",
  em_andamento: "o agente está escrevendo",
  respondido: "roteiro proposto: conferir e aprovar",
  cancelado: "cancelado",
};

export function AgentScriptRequest({ series, sourceProjectId, disabled = false }: {
  series: string; sourceProjectId: string; disabled?: boolean;
}) {
  const { navigate } = useNavigation();
  // Mesmo recorte de espaços do backend: o pedido é procurado pelo nome da série.
  const target = series.trim().split(/\s+/).join(" ");
  const [idea, setIdea] = useState("");
  const [requests, setRequests] = useState<AgentRequest[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setRequests([]);
    if (!target) return;
    let disposed = false;
    let running = false;
    async function poll() {
      if (running) return;
      running = true;
      try {
        const next = await api.agentRequests(target);
        if (!disposed) { setRequests(next); setError(null); }
      } catch (failure) {
        if (!disposed) setError(errorMessage(failure));
      } finally {
        running = false;
      }
    }
    void poll();
    const timer = window.setInterval(() => void poll(), 2000);
    return () => { disposed = true; window.clearInterval(timer); };
  }, [target]);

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

  const latest = requests.filter((r) => r.type === "episode_script").sort((a, b) => b.created_at.localeCompare(a.created_at))[0];
  const active = latest?.state === "aberto" || latest?.state === "em_andamento";
  const proposed = latest?.state === "respondido" && latest.result_ref ? latest.result_ref.slice(0, latest.result_ref.lastIndexOf(":")) : null;
  return (
    <section className="ws-inset" aria-label="Pedir roteiro ao agente">
      <label className="field">Ideia do episódio (opcional)<input aria-label="Ideia do episódio" value={idea} maxLength={1000} disabled={busy || disabled || active} placeholder="Ex.: a Morango tenta vender a mansão escondida do pai" onChange={(e) => setIdea(e.target.value)} /></label>
      <p>O agente lê os episódios anteriores, os personagens e a Biblioteca e escreve o roteiro. Ele fica para sua aprovação; nenhum vídeo é gerado.</p>
      <Button variant="primary" disabled={busy || disabled || active || !target || !sourceProjectId}
        onClick={() => void act(() => api.createAgentRequest({ type: "episode_script", target_id: target, source_project_id: sourceProjectId, instruction: idea.trim() }))}>
        Pedir roteiro ao agente
      </Button>
      {latest && <div>
        <p role="status">Pedido de roteiro · {LABELS[latest.state]}</p>
        {active && <Button size="sm" disabled={busy} onClick={() => void act(() => api.cancelAgentRequest(latest.id))}>Cancelar pedido</Button>}
        {proposed && <Button variant="primary" size="sm" onClick={() => void navigate(paths.script(proposed))}>Conferir e aprovar</Button>}
      </div>}
      {error && <Callout tone="error" title="O pedido não foi feito" role="alert"><p>{error}</p></Callout>}
    </section>
  );
}
