// Conexão compartilhada pela página global Flow e pela fila do projeto.
import { Link2, Unlink } from "lucide-react";
import { useState } from "react";
import { api, errorMessage } from "../api/client";
import type { BridgeLink, BridgeStatus, LinkRole, PairingCode } from "../api/types";
import { LINK_ROLE_LABELS } from "../api/types";
import { formatDateTime } from "../lib/time";
import { mainFlowLink } from "../lib/useFlowStatus";
import { useToast } from "./feedback";
import { Button, Callout, cx } from "./ui";

export function FlowConnection({ bridge, onChanged }: { bridge: BridgeStatus | null; onChanged: () => void }) {
  const notify = useToast();
  const [busy, setBusy] = useState(false);
  const [code, setCode] = useState<PairingCode | null>(null);
  const [error, setError] = useState<string | null>(null);
  const links = bridge?.links ?? [];
  // A principal primeiro (a mesma do topo), depois as outras online; as desconectadas ficam recolhidas (E2E 12/10).
  const main = mainFlowLink(links);
  const online = links.filter((l) => l.online).sort((a, b) => Number(b.id === main?.id) - Number(a.id === main?.id));
  const offline = links.filter((l) => !l.online);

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
        <>
        {online.length === 0 && <p className="small muted">Nenhuma extensão conectada agora. Abra o Flow no navegador com a extensão.</p>}
        <ul className="flow-connection__links">
          {[...online, ...offline].map((link) => link.online ? (
            <li key={link.id} data-testid="flow-connection-link">
              {link.id === main?.id && <><span className="badge badge--approved">principal</span>{" "}</>}
              <span className={cx("badge", link.online ? "badge--approved" : "badge--draft")}>{link.online ? "conectada" : "desconectada"}</span>{" "}
              {link.label}
              {link.browser ? ` · ${link.browser}` : ""}
              {link.extension_version ? ` v${link.extension_version}` : ""} ·{" "}
              {link.conta_flow && `conta ${link.conta_flow.indice}${link.conta_flow.email_mascarado ? ` (${link.conta_flow.email_mascarado})` : ""} · `}
              {link.conta_gemini != null && `Gemini conta ${link.conta_gemini} · `}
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
              <LinkRoleRow link={link} busy={busy} act={act} />
            </li>
          ) : null)}
        </ul>
        {offline.length > 0 && (
          <details className="flow-connection__old" data-testid="flow-connection-old">
            <summary>Conexões desconectadas ({offline.length})</summary>
            <ul className="flow-connection__links">
              {offline.map((link) => (
                <li key={link.id} data-testid="flow-connection-link">
                  <span className="badge badge--draft">desconectada</span> {link.label}
                  {link.browser ? ` · ${link.browser}` : ""}
                  {link.extension_version ? ` v${link.extension_version}` : ""} ·{" "}
                  <span className="muted">{link.last_seen_at ? `último sinal ${formatDateTime(link.last_seen_at)}` : "ainda sem sinal"}</span>{" "}
                  <Button size="sm" variant="ghost" icon={Unlink} disabled={busy} onClick={() => void act(() => api.bridgeRevoke(link.id), "Vínculo removido.")}>
                    Desvincular
                  </Button>
                </li>
              ))}
            </ul>
          </details>
        )}
        </>
      )}
      {(bridge?.requests ?? []).map((pedido) => (
        <Callout key={pedido.id} tone="warning" title="A extensão do Flow pede autorização" role="alert" testId="flow-connection-request">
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

/** Papel do navegador (Edge e Chrome ao mesmo tempo): cada vínculo só recebe trabalho da fila marcada aqui. */
function LinkRoleRow({ link, busy, act }: { link: BridgeLink; busy: boolean; act: (work: () => Promise<unknown>, done: string) => Promise<void> }) {
  const role = link.role ?? "both";
  const [name, setName] = useState(link.label);
  const named = name.trim();
  return (
    <div className="flow-connection__role" data-testid="flow-connection-role">
      <label>
        Papel{" "}
        <select
          value={role}
          disabled={busy}
          aria-label={`Papel de ${link.label}`}
          onChange={(event) => {
            const next = event.target.value as LinkRole;
            void act(() => api.bridgeSetRole(link.id, next), `${link.label}: ${LINK_ROLE_LABELS[next]}.`);
          }}
        >
          {(Object.keys(LINK_ROLE_LABELS) as LinkRole[]).map((id) => (
            <option key={id} value={id}>
              {LINK_ROLE_LABELS[id]}
            </option>
          ))}
        </select>
      </label>{" "}
      <label>
        Nome{" "}
        <input value={name} maxLength={80} disabled={busy} aria-label={`Nome de ${link.label}`} onChange={(event) => setName(event.target.value)} />
      </label>{" "}
      <Button size="sm" variant="ghost" disabled={busy || !named || named === link.label} onClick={() => void act(() => api.bridgeSetRole(link.id, role, named), "Nome salvo.")}>
        Salvar nome
      </Button>
      <span className="small muted" data-testid="flow-connection-activity">
        {" "}
        · {link.activity ?? "parado"}
      </span>
    </div>
  );
}
