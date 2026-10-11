import { api, errorMessage } from "../../api/client";
import type { EpisodeTiming, TimingPartKey, TimingSpan } from "../../api/timing";
import { Button, Callout, Section } from "../../components/ui";
import { formatDateTime, formatObservedHours as hours } from "../../lib/time";
import { useResource } from "../../lib/useResource";

export const PART_LABELS: Record<TimingPartKey, string> = {
  agente: "Agente", provedor: "Espera do Flow", recuperacao: "Recuperação/refação",
  humano: "Até decisão humana", testes: "Testes",
};
const at = (value: string | null) => value ? formatDateTime(value) : "não medido";

function Bar({ span, label }: { span: TimingSpan; label: string }) {
  const total = span.elapsed_seconds;
  return <div className="timing-bar" role="img" aria-label={`${label}: ${span.parts.map(p => `${PART_LABELS[p.key]} ${hours(p.seconds)}`).join("; ")}; não medido ${hours(span.unmeasured_seconds)}`}>
    {total !== null && total > 0 ? <>
      {span.parts.map(p => p.seconds !== null && p.seconds > 0 && <span key={p.key} className={`timing-part timing-part--${p.key}`} style={{ width: `${100 * p.seconds / total}%` }} title={`${PART_LABELS[p.key]}: ${hours(p.seconds)}`} />)}
      {!!span.unmeasured_seconds && <span className="timing-part timing-part--unknown" style={{ width: `${100 * span.unmeasured_seconds / total}%` }} title={`Não medido: ${hours(span.unmeasured_seconds)}`} />}
    </> : <span className="timing-part timing-part--unknown timing-part--empty">Sem intervalo medido</span>}
  </div>;
}

export function TimingView({ data }: { data: EpisodeTiming }) {
  const slowest = data.stages.find(s => s.key === data.slowest_stage);
  return <div data-testid="timing-view">
    <div className="timing-total">
      <strong>Total observado: {hours(data.elapsed_seconds)}</strong>
      <span>{data.completed ? "Até publicação registrada" : "Parcial: até o último registro, não até agora"} · não medido: {hours(data.unmeasured_seconds)}</span>
      {slowest ? <p role="status">Mais tempo medido: <strong>{slowest.label} · {hours(slowest.measured_seconds)}</strong>. Comparação parcial: não comprova o gargalo real nem lentidão do modelo.</p> : <p role="status">Etapa mais lenta: não medido. Sem intervalos atribuíveis para comparar.</p>}
    </div>
    <ul className="timing-legend" aria-label="Parcelas de tempo">{Object.entries(PART_LABELS).map(([key, label]) => <li key={key}><i className={`timing-part--${key}`} aria-hidden="true" />{label}</li>)}<li><i className="timing-part--unknown" aria-hidden="true" />Não medido</li></ul>
    <p className="small muted">Envio → resultados concluídos observados; entrega/importação separada. Decisão humana inclui espera/noite, não trabalho ativo. Intervalos paralelos não são somados; parcelas simultâneas sem separação segura ficam não medidas.</p>
    <ol className="timing-stages">{data.stages.map(stage => <li key={stage.key} className={stage.key === data.slowest_stage ? "timing-stage timing-stage--slowest" : "timing-stage"}>
      <div className="timing-stage__head"><strong>{stage.label}</strong><span>{hours(stage.elapsed_seconds)} observado</span></div>
      <Bar span={stage} label={stage.label} />
      <div className="timing-values">{stage.parts.map(part => <span key={part.key}>{PART_LABELS[part.key]}: <strong>{hours(part.seconds)}</strong></span>)}<span>Não medido: <strong>{hours(stage.unmeasured_seconds)}</strong></span></div>
      <details><summary>Limites e evidências · {at(stage.started_at)} → {at(stage.finished_at)}</summary>
        <p>Primeiro e último registros observados; não são início/fim comprovados do trabalho.</p>
        {stage.missing.map((note, n) => <p className="small" key={n}>{note}</p>)}
        <ul>{data.evidence.filter(e => e.stage === stage.key).map((e, n) => <li key={n}><code>{e.source}</code> · {at(e.started_at || null)} → {at(e.finished_at)} · {e.part ? PART_LABELS[e.part as TimingPartKey] : "não medido"}: {e.reason}</li>)}</ul>
      </details>
    </li>)}</ol>
    <details><summary>Método e limites da medição</summary>{data.notes.map((note, n) => <p key={n}>{note}</p>)}<p>As etapas podem se sobrepor. O total do episódio é uma união, não a soma das barras. A meta de um episódio por dia exige episódios concluídos e cadência real de publicação.</p></details>
  </div>;
}

export function TimingPanel({ projectId, version }: { projectId: string; version: number }) {
  const resource = useResource(() => api.episodeTiming(projectId), `${projectId}:timing:${version}`);
  return <Section title="Tempo por etapa" hint="Somente o que está gravado; sem estimativas." actions={<Button size="sm" disabled={resource.loading} onClick={() => void resource.reload()}>Atualizar tempos</Button>}>
    {resource.error ? <Callout tone="error" role="alert">{errorMessage(resource.error)}</Callout> : resource.data ? <TimingView data={resource.data} /> : <p role="status">Carregando tempos…</p>}
  </Section>;
}
