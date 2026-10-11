import { useEffect, useState } from "react";
import { api, errorMessage } from "../api/client";
import type { BridgeStatus, FlowDashboard } from "../api/types";
import { FlowConnection } from "../components/FlowConnection";
import { Callout } from "../components/ui";
import { NavLink, paths } from "../navigation";

export function FlowPage({ bridge, onChanged }: { bridge: BridgeStatus | null; onChanged: () => void }) {
  const [dashboard, setDashboard] = useState<FlowDashboard | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let active = true;
    let timer: number;
    async function load() {
      try {
        const next = await api.flowDashboard();
        if (!active) return;
        setDashboard(next);
        setError(null);
      } catch (failure) {
        if (active) setError(errorMessage(failure));
      } finally {
        if (active) timer = window.setTimeout(() => void load(), 5000);
      }
    }
    void load();
    return () => { active = false; window.clearTimeout(timer); };
  }, []);

  const accounts = dashboard?.accounts ?? [];
  const queues = dashboard?.queues ?? [];
  return (
    <div className="page flow-page">
      <header className="page-header">
        <div>
          <h1>Flow</h1>
          <p className="page-header__lead">Conexão, autorização da extensão, contas conhecidas e filas de todos os projetos. Atualização automática a cada 5 segundos; consultar não envia nada ao Flow.</p>
        </div>
      </header>
      {!bridge && <p role="status" className="small muted">Aguardando estado da conexão…</p>}
      <FlowConnection bridge={bridge} onChanged={onChanged} />
      {error && <Callout tone="error" title="Não foi possível atualizar contas e filas." role="alert"><p>{error}</p><p>O último estado disponível foi preservado.</p></Callout>}
      <section className="card" aria-labelledby="flow-accounts-title">
        <h2 id="flow-accounts-title">Contas conhecidas</h2>
        <p className="small muted">Observadas nos vínculos e em todo o histórico das filas. O número da conta é o índice no navegador; não é um saldo de créditos.</p>
        {!dashboard ? <p className="small muted">Aguardando consulta das contas…</p> : accounts.length ? (
          <ul>{accounts.map((account) => <li key={`${account.indice}:${account.email_mascarado ?? ""}`}>Conta {account.indice} · {account.email_mascarado ?? "email não informado"}</li>)}</ul>
        ) : <p className="small muted">Nenhuma conta informada pela extensão ou pelas filas.</p>}
      </section>
      <section className="card" aria-labelledby="flow-queues-title">
        <h2 id="flow-queues-title">Filas de todos os projetos</h2>
        {!dashboard ? <p role="status">Aguardando consulta das filas…</p> : queues.length ? (
          <ul className="flow-queues">
            {queues.map((run) => (
              <li key={run.run_id}>
                <NavLink to={paths.queue(run.project_id)}>{run.project_name} · pacote {run.export_code}</NavLink>
                <strong className="badge">{run.status_label}</strong>
                {run.position && <span className="small">posição {run.position}</span>}
                {run.pause_reason && <p className="small">{run.pause_reason}</p>}
              </li>
            ))}
          </ul>
        ) : <p className="small muted">Nenhuma fila ativa, pausada, pronta ou aguardando nos projetos consultados.</p>}
      </section>
    </div>
  );
}
