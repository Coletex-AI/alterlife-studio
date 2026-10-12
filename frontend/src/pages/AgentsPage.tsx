import { useState } from "react";
import { api, errorMessage } from "../api/client";
import type { AgentModel, AgentRoute } from "../api/agents";
import { Button, Callout } from "../components/ui";
import { useResource } from "../lib/useResource";
import { NavLink, paths } from "../navigation";

const when = (ms: number | null) => ms === null ? "sem hora informada" : new Date(ms).toLocaleString("pt-BR");

function RouteEditor({ route, models, onSaved }: { route: AgentRoute; models: AgentModel[]; onSaved: () => void }) {
  const [chain, setChain] = useState(route.chain);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);
  const available = models.filter(model => (!route.images || model.images) && (!model.tasks || model.tasks.includes(route.task)));
  const label = (id: string) => models.find(model => model.id === id)?.label ?? id;
  const change = (next: string[]) => { setChain(next); setSaved(false); };
  const save = async () => {
    setBusy(true); setError("");
    try { await api.saveAgentRoute(route.task, chain); setSaved(true); onSaved(); }
    catch (error) { setError(errorMessage(error)); }
    finally { setBusy(false); }
  };
  return <section className="env-card" aria-label={route.label}>
    <div className="env-card__body">
      <h2>{route.label}</h2>
      <label className="field"><span>Padrão</span><select aria-label={`Padrão: ${route.label}`} disabled={busy} value={chain[0]} onChange={event => change([event.target.value, ...chain.filter(id => id !== event.target.value)])}>
        {available.filter(model => !model.reserve_only).map(model => <option key={model.id} value={model.id}>{model.label}</option>)}
      </select></label>
      <h3>Cadeia de reserva</h3>
      <ol>{chain.map((id, index) => <li key={id}>
        {label(id)} {index === 0 && <strong> · padrão</strong>}
        {index > 1 && <Button size="sm" disabled={busy} onClick={() => { const next = [...chain]; next.splice(index - 1, 2, id, chain[index - 1]!); change(next); }} aria-label={`Subir ${label(id)}`}>Subir</Button>}
        {index > 0 && <Button size="sm" disabled={busy} onClick={() => change(chain.filter(item => item !== id))} aria-label={`Remover ${label(id)}`}>Remover</Button>}
      </li>)}</ol>
      <label className="field"><span>Adicionar reserva</span><select aria-label={`Adicionar reserva: ${route.label}`} disabled={busy} value="" onChange={event => { if (event.target.value) change([...chain, event.target.value]); }}>
        <option value="">Escolha um modelo</option>{available.filter(model => !chain.includes(model.id)).map(model => <option key={model.id} value={model.id}>{model.label}</option>)}
      </select></label>
      <Button size="sm" disabled={busy || saved} onClick={() => void save()}>{busy ? "Salvando…" : "Salvar escolha"}</Button>
      {saved && <p role="status">Escolha salva para as próximas tarefas.</p>}{error && <p role="alert">{error}</p>}
    </div>
  </section>;
}

export function AgentsPage() {
  const config = useResource(() => api.agentRoutes(), "agent-routes");
  const pool = useResource(() => api.agentPool(), "agent-pool");
  const history = useResource(() => api.agentHistory(), "agent-history");
  const labels = new Map(config.data?.models.map(model => [model.id, model.label]));
  return <div className="page">
    <NavLink to={paths.environment}>Ajustes</NavLink>
    <header className="page-header"><div><h1>Agentes e cotas</h1><p className="page-header__lead">Um padrão por tarefa. Contas e login ficam no OMP, nunca no Estúdio.</p></div>
      <Button disabled={pool.loading || history.loading} onClick={() => { void pool.reload(); void history.reload(); }}>Atualizar cotas e histórico</Button>
    </header>
    <p>Se houver limite de cota, espera {config.data?.pause_seconds ?? 20} segundos e tenta a próxima reserva uma única vez. Outros erros param a tarefa. A troca não concede aprovação nem permissão de gasto.</p>
    {Boolean(config.error) && <Callout tone="error" title="Não foi possível ler as escolhas" role="alert"><p>{errorMessage(config.error)}</p></Callout>}
    {!config.data && config.loading && <p role="status">Lendo escolhas…</p>}
    {config.data && <div className="env-grid">{config.data.tasks.map(route => <RouteEditor key={route.task} route={route} models={config.data!.models} onSaved={() => void history.reload()} />)}</div>}
    <section className="env-section"><h2>Contas do pool OMP</h2><p>Percentual restante por janela; Claude e GPT shared usam o mesmo balde (não se somam). A leitura pode vir do cache do OMP; confira a data de cada conta. Atualização do Estúdio no máximo uma vez por minuto.</p>
      {Boolean(pool.error) && <p role="alert">{errorMessage(pool.error)}</p>}
      {pool.loading && !pool.data && <p role="status">Consultando OMP…</p>}
      {pool.data && <><p className="small">Consulta: {when(pool.data.generated_at)} · <code>{pool.data.source}</code></p>
        {!pool.data.accounts.length && <p>Nenhuma conta informada pelo OMP.</p>}
        <div className="env-grid">{pool.data.accounts.map((account, index) => <section className="env-card" key={`${account.provider}:${account.account}:${index}`}><div className="env-card__body">
          <h3>{account.account} · {account.provider}</h3><p className="small">Leitura da conta: {when(account.fetched_at)}</p>
          {account.status === "disabled" ? <p>Conta desabilitada no OMP. Confira o login no terminal.</p> : account.status === "unknown" ? <p>Cota não informada (não significa zero).</p> : <ul>{account.buckets.map((bucket, pos) => <li key={pos}>
            <strong>{bucket.label} · {bucket.window}</strong>: {bucket.remaining_percent === null ? "não informado" : `${bucket.remaining_percent.toFixed(1)}% restante`} · {bucket.status === "exhausted" ? "esgotada · " : ""}volta {when(bucket.resets_at)}
          </li>)}</ul>}
        </div></section>)}</div></>}
    </section>
    <section className="env-section"><h2>Histórico curto das tentativas e trocas</h2>
      {Boolean(history.error) && <p role="alert">{errorMessage(history.error)}</p>}
      {history.data?.length === 0 && <p>Nenhuma tentativa registrada.</p>}
      <ul>{history.data?.map(attempt => <li key={attempt.id}>{attempt.created_at} · {config.data?.tasks.find(task => task.task === attempt.task)?.label ?? attempt.task} · {attempt.actor} · {attempt.request_id ?? attempt.run_id} · {labels.get(attempt.model) ?? attempt.model} · {{ started: "em andamento", success: "respondeu", quota: "limite de cota", error: "erro; sem troca" }[attempt.outcome]}{attempt.next_model && ` → ${labels.get(attempt.next_model) ?? attempt.next_model}`}</li>)}</ul>
    </section>
    <section className="env-section"><h2>Adicionar conta</h2><p>Contas próprias, respeitando os termos de uso. Execute no terminal; autenticação só na página oficial aberta pelo OMP.</p>
      <ol><li>Escolha o serviço e execute: <code>omp login google-antigravity</code> (Google/Gemini/shared), <code>omp login openai-codex</code> (Codex) ou <code>omp login anthropic</code> (Claude). Conclua o login oficial da conta própria.</li>
        <li>Confira: <code>omp usage --json</code>. Depois clique em “Atualizar cotas e histórico”.</li></ol>
      <p>Nenhuma senha, token ou chave deve ser colada no Estúdio.</p>
    </section>
  </div>;
}
