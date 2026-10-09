import { CheckCheck, Inbox } from "lucide-react";
import { useState } from "react";
import { api, errorMessage } from "../../api/client";
import type { PendingDecider, PendingItem } from "../../api/caixa";
import { Button, Callout, EmptyState, Section, cx } from "../../components/ui";
import { formatDateTime } from "../../lib/time";
import { useResource } from "../../lib/useResource";
import { NavLink, paths } from "../../navigation";

const DECIDERS: { id: PendingDecider | "todos"; label: string }[] = [
  { id: "todos", label: "Todos" },
  { id: "pessoa", label: "Pessoa" },
  { id: "revisor", label: "Revisor" },
  { id: "pessoa_ou_agente", label: "Pessoa ou agente" },
];

/** A tela que já existe para a decisão; a caixa não decide nada. */
function target(item: PendingItem): string {
  const id = item.project_id ?? "";
  switch (item.open) {
    case "esteira": return paths.pipeline(id);
    case "publicacao": return paths.projectPublication(id);
    case "influencer": return paths.influencer(id);
    case "fila": return paths.queue(id);
    case "laboratorio": return paths.laboratory({ subview: "acervo" });
  }
}

export function InboxPage() {
  const resource = useResource(api.pendingDecisions, "pending-decisions");
  const [filter, setFilter] = useState<PendingDecider | "todos">("todos");
  const data = resource.data;
  const items = data?.items.filter((item) => filter === "todos" || item.decider === filter) ?? [];

  return <div className="page inbox-page">
    <header className="page-header">
      <div>
        <h1>Para aprovar</h1>
        <p className="page-header__lead">O que está parado esperando uma decisão, em todos os projetos. Só leitura: “Abrir” leva à tela onde a decisão já é tomada.</p>
      </div>
      <Button disabled={resource.loading} onClick={() => void resource.reload()}>Atualizar</Button>
    </header>
    {resource.error ? <Callout tone="error" title="Não foi possível ler a caixa." role="alert"><p>{errorMessage(resource.error)}</p></Callout> : null}
    {!data ? (resource.error ? null : <p role="status">Carregando…</p>) : <>
      <div className="inbox-filters" role="group" aria-label="Quem decide">
        {DECIDERS.map(({ id, label }) => {
          const count = id === "todos" ? data.total : data.by_decider[id] ?? 0;
          return <button key={id} type="button" className={cx("inbox-filter", filter === id && "is-active")} aria-pressed={filter === id} onClick={() => setFilter(id)}>
            {label} <strong>{count}</strong>
          </button>;
        })}
      </div>
      <Section icon={Inbox} title={`Esperando decisão (${items.length})`} hint="Pessoa = Coletex (decisão humana). Revisor = Claude ou Coletex. Pessoa ou agente: só o envio do simulado grátis.">
        {items.length === 0 ? (
          <EmptyState icon={CheckCheck} title="Nada esperando decisão">{filter === "todos" ? "Nenhuma parada, ficha, vaga, troca, fila ou ficha do Laboratório pendente." : "Nada pendente para quem decide neste filtro."}</EmptyState>
        ) : (
          <table className="inbox-table">
            <thead><tr><th scope="col">O que é</th><th scope="col">Projeto e episódio</th><th scope="col">Desde</th><th scope="col">Quem pediu</th><th scope="col">Quem decide</th><th scope="col"><span className="sr-only">Abrir</span></th></tr></thead>
            <tbody>{items.map((item) => <tr key={item.key} data-testid="inbox-item">
              <td><strong>{item.title}</strong>{item.detail && <p className="inbox-detail">{item.detail}</p>}</td>
              <td>{item.project_name ?? "—"}{item.episode && <small className="inbox-episode">{item.episode}</small>}</td>
              <td className="inbox-nowrap">{item.since ? formatDateTime(item.since) : "—"}</td>
              <td>{item.requested_by ?? "—"}</td>
              <td><span className={cx("inbox-decider", `inbox-decider--${item.decider}`)}>{item.decider_label}</span></td>
              <td><NavLink to={target(item)} className="btn btn--sm" title={item.open_label}>Abrir<span className="sr-only"> {item.open_label}</span></NavLink></td>
            </tr>)}</tbody>
          </table>
        )}
      </Section>
      {data.notes.length > 0 && <ul className="inbox-notes">{data.notes.map((note) => <li key={note}>{note}</li>)}</ul>}
    </>}
  </div>;
}
