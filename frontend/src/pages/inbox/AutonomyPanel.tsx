import { useState } from "react";
import { api, errorMessage } from "../../api/client";
import type { AgentOutcome, DelegableType } from "../../api/autonomy";
import { Button, Callout, Section } from "../../components/ui";
import { showDestination } from "../../components/ShowDestination";
import { formatDateTime } from "../../lib/time";
import { useResource } from "../../lib/useResource";
import { paths } from "../../navigation";

const OUTCOMES: Record<AgentOutcome, string> = { approved: "Aprovado", rejected: "Recusado pelo agente", refused: "Tentativa bloqueada", left_for_human: "Deixado para Coletex" };

export function AutonomyPanel({ onChange }: { onChange: () => Promise<void> }) {
  const permissions = useResource(api.autonomy, "autonomy");
  const summary = useResource(api.agentDailySummary, "agent-daily-summary");
  const projects = useResource(api.listProjects, "autonomy-projects");
  const reviewer = useResource(api.reviewer, "autonomy-reviewer");
  const [project, setProject] = useState("");
  const [scope, setScope] = useState<"project" | "episode">("project");
  const [agent, setAgent] = useState("");
  const [types, setTypes] = useState<DelegableType[]>([]);
  const [expires, setExpires] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const human = reviewer.data?.kind === "human";
  const approved = summary.data?.items.filter(item => item.outcome === "approved") ?? [];

  async function mutate(work: () => Promise<unknown>) {
    setBusy(true); setError("");
    try { await work(); await Promise.all([permissions.reload(), summary.reload(), onChange()]); }
    catch (failure) { setError(errorMessage(failure)); }
    finally { setBusy(false); }
  }

  return <>
    <Section title="Autonomia do agente" labelledBy="agent-delegation" hint="Você escolhe agente, escopo, decisões e prazo. Revogar bloqueia novas decisões imediatamente; não desfaz as anteriores.">
      {error && <Callout tone="error" role="alert">{error} — <a href="#agent-delegation" onClick={e => { e.preventDefault(); showDestination(paths.inbox, { selector: "#agent-delegation" }); }}>Conferir os limites de delegação</a>.</Callout>}
      {permissions.error ? <Callout tone="error">{errorMessage(permissions.error)} — <a href="#agent-delegation" onClick={e => { e.preventDefault(); void permissions.reload(); }}>Atualizar os limites aqui</a>.</Callout> : null}
      <p>Não delegável: créditos, teto, envio ao Flow, publicação no TikTok, MP4 final, identidade de personagem, arquivamento e exclusão.</p>
      <p className="muted">Ficha textual = ficha dramática da Biblioteca. Cadastro, aparência e imagem continuam com Coletex. Publicação = preencher rascunho, nunca marcar pronto ou postar.</p>
      {human && permissions.data && <form onSubmit={event => {
        event.preventDefault();
        void mutate(() => api.grantDelegation({ project_id: project, scope_kind: scope, agent, decision_types: types, expires_at: new Date(expires).toISOString() }));
      }}>
        <div className="form-grid">
          <label className="field">Projeto<select aria-label="Projeto" required value={project} onChange={e => setProject(e.target.value)}><option value="">Escolha o projeto</option>{projects.data?.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
          <label className="field">Escopo<select aria-label="Escopo" value={scope} onChange={e => setScope(e.target.value as typeof scope)}><option value="project">Este projeto</option><option value="episode">Só o episódio atual deste projeto</option></select></label>
          <label className="field">Agente<input required maxLength={60} placeholder="Ex.: ClaudeOMP" value={agent} onChange={e => setAgent(e.target.value)} /></label>
          <label className="field">Válida até<input required type="datetime-local" value={expires} onChange={e => setExpires(e.target.value)} /></label>
        </div>
        <fieldset><legend>Decisões que pode aprovar sozinho</legend>{Object.entries(permissions.data.types).map(([key, label]) => <label key={key} style={{ display: "block", margin: "8px 0" }}><input type="checkbox" checked={types.includes(key as DelegableType)} onChange={e => setTypes(current => e.target.checked ? [...current, key as DelegableType] : current.filter(t => t !== key))} /> {label}</label>)}</fieldset>
        <Button type="submit" disabled={busy || types.length === 0}>Delegar dentro destes limites</Button>
      </form>}
      {!human && <p className="muted">Só a pessoa pode delegar, revogar e desfazer.</p>}
      <ul>{permissions.data?.delegations.map(d => <li key={d.id} style={{ margin: "12px 0" }}>
        <strong>{d.agent} · {d.project_name}</strong> · {d.scope_kind === "episode" ? "episódio atual" : "projeto"} · {d.active ? "ativa" : d.revoked_at ? "revogada" : "expirada"}<br />
        {d.decision_types.map(t => permissions.data!.types[t]).join("; ")}<br />
        Por {d.delegated_by}, {formatDateTime(d.delegated_at)} · até {formatDateTime(d.expires_at)}
        {d.revoked_at && <> · revogada por {d.revoked_by}, {formatDateTime(d.revoked_at)}</>}
        {human && d.active && <Button size="sm" variant="ghost" disabled={busy} onClick={() => void mutate(() => api.revokeDelegation(d.id))}>Revogar</Button>}
      </li>)}</ul>
    </Section>
    <Section title={`Aprovado pelo agente hoje (${approved.length})`} hint="Dia de Brasília. Desfazer restaura o estado anterior; mudança posterior impede sobrescrita.">
      {summary.error ? <Callout tone="error">{errorMessage(summary.error)} — <a href="#agent-summary" onClick={e => { e.preventDefault(); void summary.reload(); }}>Atualizar o resumo do agente</a>.</Callout> : null}
      {!approved.length && <p>Nenhuma aprovação autônoma hoje.</p>}
      <ul>{approved.map(item => <li key={item.id} style={{ margin: "12px 0" }}>
        <strong>{item.decision_label} · {item.subject_label}</strong> · {item.project_name} · {item.agent} · {formatDateTime(item.created_at)}<br />
        {item.summary} <small>Delegação: {item.delegation_id}</small><br />
        {item.undone_at ? <span>Desfeito por {item.undone_by}, {formatDateTime(item.undone_at)}</span>
          : item.decision_type === "montagem_corte" ? <span className="muted">Corte e volume se desfazem na Montagem (voltar ao padrão).</span>
          : <Button size="sm" disabled={busy || !human} onClick={() => void mutate(() => api.undoAgentDecision(item.id))}>Desfazer</Button>}
      </li>)}</ul>
    </Section>
    <Section title="Resumo diário do agente" labelledBy="agent-summary" hint={summary.data ? `${summary.data.day} · Brasília` : undefined}>
      {summary.data && <p>{summary.data.counts.approved} aprovados · {summary.data.counts.rejected} recusados · {summary.data.counts.refused} tentativas bloqueadas · {summary.data.counts.left_for_human} deixados para Coletex.</p>}
      <ul>{summary.data?.items.map(item => <li key={item.id} style={{ margin: "8px 0" }}><strong>{OUTCOMES[item.outcome]}</strong>: {item.decision_label} · {item.subject_label} · {item.project_name} · {item.agent} — {item.summary}
        {human && item.outcome === "rejected" && !item.undone_at && <Button size="sm" disabled={busy} onClick={() => void mutate(() => api.undoAgentDecision(item.id))}>Desfazer recusa</Button>}
      </li>)}</ul>
      <Button size="sm" disabled={busy} onClick={() => void mutate(async () => undefined)}>Atualizar autonomia e resumo</Button>
    </Section>
  </>;
}
