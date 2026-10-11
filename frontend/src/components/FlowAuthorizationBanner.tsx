import { useState } from "react";
import { api, errorMessage } from "../api/client";
import type { BridgeStatus } from "../api/types";
import { Button } from "./ui";
import { useToast } from "./feedback";

export function FlowAuthorizationBanner({ bridge, onChanged }: { bridge: BridgeStatus | null; onChanged: () => void }) {
  const notify = useToast();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const requests = bridge?.requests ?? [];

  async function approve(id: string) {
    setBusy(true);
    setError(null);
    try {
      await api.bridgeApprove(id);
      notify("Extensão autorizada.", "success");
      onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  if (!requests.length) return null;
  return (
    <aside className="flow-authorization" aria-label="Autorização do Flow" role="alert">
      {requests.map((request) => (
        <div key={request.id} className="flow-authorization__request">
          <strong>A extensão do Flow pede autorização (código <span className="mono">{request.check_code}</span>)</strong>
          <span aria-hidden="true">→</span>
          <Button size="sm" disabled={busy} onClick={() => void approve(request.id)} aria-label={`Autorizar código ${request.check_code}`}>
            Autorizar
          </Button>
        </div>
      ))}
      <p className="small">Só autorize se você pediu a conexão e o código confere com o painel da extensão.</p>
      {error && <p className="field-error">{error}</p>}
    </aside>
  );
}
