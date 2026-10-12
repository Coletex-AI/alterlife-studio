import { useEffect, useState } from "react";
import { api, errorMessage } from "../../api/client";
import type { HubSwapRequest } from "../../api/swaps";
import { Button, Callout, Section } from "../../components/ui";
import { showDestination } from "../../components/ShowDestination";
import { formatDateTime } from "../../lib/time";
import { NavLink, paths, useNavigation } from "../../navigation";
import { ResultCard } from "./PersonSwaps";

export function useVideoUpdates(requests: HubSwapRequest[] | undefined, reload: () => Promise<void>) {
  const pending = requests?.some(r => r.state === "sent");
  useEffect(() => {
    if (!pending) return;
    const timer = window.setInterval(() => void reload(), 3000);
    return () => window.clearInterval(timer);
  }, [pending, reload]);
}

function situation(r: HubSwapRequest) {
  if (r.state === "sent") return r.flow_stage === "queued" ? "Na fila" : r.flow_stage === "sending" ? "Enviando" : "Gerando";
  if (r.state === "ready") return r.review === "approved" ? "Conferido e aprovado" : r.review === "redo" ? "Refação pedida" : "Pronto para conferir";
  return r.state === "failed" ? "Falhou" : "Aguardando confirmação";
}

/** A mesma ação no cartão, na lista global e na ficha; abrir detalhes não envia nada. */
export function RequestedVideo({ request: r, projectName, reload }: {
  request: HubSwapRequest; projectName?: string; reload: () => Promise<void>;
}) {
  const [open, setOpen] = useState(false);
  const { navigate } = useNavigation();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const person = r.intent.people[0]?.entity_id;
  const to = paths.influencer(r.project_id, person);
  async function act(work: () => Promise<unknown>) {
    setBusy(true); setError("");
    try { await work(); await reload(); }
    catch (failure) { setError(errorMessage(failure)); setOpen(true); }
    finally { setBusy(false); }
  }
  return <article className="ws-inset requested-video" data-testid="requested-video" data-request-id={r.id}>
    <p><strong>{situation(r)}</strong> · {r.people.map(p => p.name).join(", ")} · {projectName ?? "Vídeo pedido"}</p>
    <p className="ws-meta-note">{formatDateTime(r.created_at)} · pedido {r.id.slice(0, 8)}</p>
    {r.error && <p role="alert">{r.error} — <a href={to} onClick={e => {
      if (e.ctrlKey || e.metaKey || e.shiftKey || e.button !== 0) return;
      e.preventDefault();
      void navigate(to).then(() => { if (window.location.hash === to) showDestination(to, { selector: `[data-request-id="${r.id}"]` }); });
    }}>Ver pedido na ficha</a></p>}
    <div className="button-row">
      {r.state === "failed" && r.retryable && <Button variant="primary" size="sm" disabled={busy}
        onClick={() => void act(() => api.retryPersonSwap(r.id, String(r.estimate_credits)))}>Tentar de novo ({r.estimate_credits} créditos)</Button>}
      <Button size="sm" aria-expanded={open} onClick={() => setOpen(v => !v)}>{r.state === "ready" ? "Conferir resultado" : "Ver andamento"}</Button>
      {r.state === "failed" && !r.retryable && <NavLink to={paths.influencerVideo({ projectId: r.project_id, entityId: person, motionId: r.intent.motion_id })}>Preparar novo vídeo</NavLink>}
    </div>
    {error && <Callout tone="error" role="alert">{error} — <NavLink to={to}>Conferir pedido na ficha</NavLink> ou <Button size="sm" onClick={() => void reload()}>Atualizar pedido</Button></Callout>}
    {open && <ResultCard request={r} busy={busy} act={work => void act(work)} redo={() => {
      void navigate(paths.influencerVideo({ projectId: r.project_id, entityId: person, motionId: r.intent.motion_id }));
    }} />}
  </article>;
}

export function RequestedVideos({ requests, names, reload }: {
  requests: HubSwapRequest[]; names?: Map<string, string>; reload: () => Promise<void>;
}) {
  return <Section title={`Vídeos pedidos (${requests.length})`} labelledBy="videos-pedidos" hint="Pedidos de troca de pessoa. Abrir andamento ou resultado não envia nem gasta."
    actions={<Button size="sm" onClick={() => void reload()}>Atualizar pedidos</Button>}>
    {requests.length === 0 ? <p>Nenhum vídeo pedido ainda. <NavLink to={paths.influencerVideo()}>Novo vídeo</NavLink></p> :
      requests.map(r => <RequestedVideo key={r.id} request={r} projectName={names?.get(r.project_id)} reload={reload} />)}
  </Section>;
}
