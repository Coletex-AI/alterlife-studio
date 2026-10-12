import { useState } from "react";
import type { PendingItem } from "../../api/caixa";
import { api, errorMessage, urls } from "../../api/client";
import { Callout } from "../../components/ui";
import { useResource } from "../../lib/useResource";
import { NavLink, paths } from "../../navigation";
import { ResultReview, SpendConfirm } from "../influencer/PersonSwaps";

/** Vídeo de troca dentro de Para aprovar (Coletex, 12/10: "tem coisa para aprovar em todo lado"). Conferir o vídeo
 *  (resultado × original, Aprovar/Refazer) e confirmar o gasto acontecem aqui, no único lugar das decisões. */
export function SwapDecision({ item, reload }: { item: PendingItem; reload: () => Promise<void> }) {
  const [, id, step] = item.key.split(":");
  const resource = useResource(() => api.personSwap(id!), `inbox-swap:${id}`);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function act(work: () => Promise<unknown>) {
    setBusy(true); setError("");
    try { await work(); await Promise.all([resource.reload(), reload()]); }
    catch (failure) { setError(errorMessage(failure)); }
    finally { setBusy(false); }
  }
  const r = resource.data;
  if (resource.error) return <Callout tone="error" role="alert">{errorMessage(resource.error)}</Callout>;
  if (!r) return <p className="ws-meta-note" role="status">Carregando o vídeo…</p>;
  const person = r.intent.people[0]?.entity_id;
  return <div className="inbox-swap" data-testid="inbox-swap">
    {step === "confirmar"
      ? <SpendConfirm request={r} busy={busy} act={work => void act(work)} />
      : <ResultReview request={r} busy={busy} act={work => void act(work)} originalUrl={urls.motionFile(r.intent.motion_id, "original")}
          redo={() => window.location.assign(paths.influencerVideo({ projectId: item.project_id ?? undefined, entityId: person, motionId: r.intent.motion_id }))} />}
    {error && <Callout tone="error" role="alert">{error}</Callout>}
    <NavLink to={paths.influencers} className="btn btn--sm btn--ghost">Ver em Influencers</NavLink>
  </div>;
}
