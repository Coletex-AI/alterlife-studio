// Conexão com o Flow (página da fila): a extensão vinculada (online, versão, último sinal, projeto do Flow aberto),
// pedidos de vínculo para autorizar e o vínculo por código. As mesmas ações da Produção, num lugar só da fila.
import { Link2, Unlink } from "lucide-react";
import { useState } from "react";
import { api, errorMessage } from "../api/client";
import type { BridgeStatus, PairingCode } from "../api/types";
import { formatDateTime } from "../lib/time";
import { useToast } from "./feedback";
import { Button, Callout, cx } from "./ui";

export function FlowConnection({ bridge, onChanged }: { bridge: BridgeStatus | null; onChanged: () => void }) {
  const notify = useToast();
  const [busy, setBusy] = useState(false);
  const [code, setCode] = useState<PairingCode | null>(null);
  const [error, setError] = useState<string | null>(null);
  const links = bridge?.links ?? [];

  async function act(work: () => Promise<unknown>, done: string) {
    setBusy(true);
    setError(null);
    try {
      await work();
      notify(done, "success");
      onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card flow-connection" data-testid="flow-connection" aria-labelledby="flow-connection-title">
      <h2 id="flow-connection-title">Conexão com o Flow</h2>
      {links.length === 0 ? (
        <p className="small muted">
          Nenhuma extensão vinculada. No Edge, abra o painel da AlterLife Flow e clique em <strong>Conectar ao Estúdio</strong>; o pedido aparece
          aqui para você autorizar.
        </p>
      ) : (
        <ul className="flow-connection__links">
          {links.map((link) => (
            <li key={link.id} data-testid="flow-connection-link">
              <span className={cx("badge", link.online ? "badge--approved" : "badge--draft")}>{link.online ? "conectada" : "desconectada"}</span>{" "}
              {link.label}
              {link.extension_version ? ` v${link.extension_version}` : ""} ·{" "}
              {link.conta_flow && `conta ${link.conta_flow.indice}${link.conta_flow.email_mascarado ? ` (${link.conta_flow.email_mascarado})` : ""} · `}
              {link.flow_project ? (
                <>
                  projeto do Flow <span className="mono">{link.flow_project}</span>
                </>
              ) : link.online ? (
                "nenhum projeto do Flow aberto"
              ) : (
                "—"
              )}{" "}
              · <span className="muted">{link.last_seen_at ? `último sinal ${formatDateTime(link.last_seen_at)}` : "ainda sem sinal"}</span>{" "}
              <Button size="sm" variant="ghost" icon={Unlink} disabled={busy} onClick={() => void act(() => api.bridgeRevoke(link.id), "Vínculo removido.")}>
                Desvincular
              </Button>
            </li>
          ))}
        </ul>
      )}
      {(bridge?.requests ?? []).map((pedido) => (
        <Callout key={pedido.id} tone="warning" title="Uma extensão pediu vínculo com o estúdio" testId="flow-connection-request">
          <p>
            Só autorize se foi você que clicou em <strong>Conectar ao Estúdio</strong> no painel da AlterLife Flow e se o painel mostra o código{" "}
            <strong className="mono queue-code">{pedido.check_code}</strong>.
          </p>
          <p className="small">
            {pedido.label} · ID da extensão <span className="mono">{pedido.extension_id}</span> · pedido vale até {formatDateTime(pedido.expires_at)}.
          </p>
          <div className="button-row">
            <Button size="sm" icon={Link2} disabled={busy} onClick={() => void act(() => api.bridgeApprove(pedido.id), "Extensão autorizada.")}>
              Autorizar esta extensão
            </Button>
            <Button size="sm" variant="ghost" disabled={busy} onClick={() => void act(() => api.bridgeDeny(pedido.id), "Pedido recusado.")}>
              Recusar
            </Button>
          </div>
        </Callout>
      ))}
      <div className="button-row">
        <Button size="sm" variant="ghost" icon={Link2} disabled={busy} onClick={() => void act(async () => setCode(await api.bridgePairingCode()), "Código gerado.")}>
          Vincular por código
        </Button>
      </div>
      {code && (
        <p className="small">
          Código <strong className="mono queue-code">{code.code}</strong>: digite no painel da extensão (configurações manuais). Vale uma vez, até{" "}
          {formatDateTime(code.expires_at)}.
        </p>
      )}
      <p className="small muted">
        Durante cada envio o Edge mostra a faixa “AlterLife Flow começou a depurar este navegador”: é a extensão apertando Enter na caixa do
        Flow. Não clique em Cancelar.
      </p>
      {error && <p className="field-error">{error}</p>}
    </section>
  );
}
