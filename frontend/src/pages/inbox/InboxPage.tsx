import { CheckCheck, History, Inbox } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api, errorMessage } from "../../api/client";
import type { DecidedToday, PendingDecider, PendingItem } from "../../api/caixa";
import { useConfirm, useToast } from "../../components/feedback";
import { Button, Callout, EmptyState, Section, cx } from "../../components/ui";
import { announcePendingTotal } from "../../lib/pendingCount";
import { useResource } from "../../lib/useResource";
import { NavLink, paths } from "../../navigation";
import { AutonomyPanel } from "./AutonomyPanel";
import { VideoReviewPanel } from "../production/VideoReviewPanel";
import { groupPending, PendingGroup } from "./PendingGroup";

const DECIDERS: { id: PendingDecider | "todos"; label: string }[] = [
  { id: "todos", label: "Todos" },
  { id: "pessoa", label: "Pessoa" },
  { id: "revisor", label: "Revisor" },
  { id: "pessoa_ou_agente", label: "Pessoa ou agente" },
];

const VERDICTS: Record<NonNullable<DecidedToday["decision"]> | "outra", string> = {
  approved: "Aprovado",
  rejected: "Recusado",
  revoked: "Aprovação retirada",
  outra: "Decidido",
};

/** A tela que já existe para a decisão (itens sem ação na linha, ou para completar o que falta). */
function target(item: PendingItem): string {
  const id = item.project_id ?? "";
  switch (item.open) {
    case "esteira": return paths.pipeline(id);
    case "publicacao": return paths.projectPublication(id);
    case "influencer": return paths.influencer(id, item.entity_id);
    case "fila": return paths.queue(id);
    case "laboratorio": return paths.laboratory({ subview: "acervo" });
    case "biblioteca": return paths.library(id);
    case "personagens": return paths.candidates;
  }
}

function hourMinute(iso: string): string {
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? iso : date.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
}


/** `entityId`: só as pendências de um item da Biblioteca (link “2 imagens esperando você” do cartão do item). */
export function InboxPage({ entityId }: { entityId?: string } = {}) {
  const resource = useResource(api.pendingDecisions, "pending-decisions");
  const notify = useToast();
  const confirm = useConfirm();
  const [filter, setFilter] = useState<PendingDecider | "todos">("todos");
  const [busy, setBusy] = useState<string | null>(null);
  const deciding = useRef(false);
  const [failures, setFailures] = useState<Record<string, string>>({});
  const data = resource.data;
  const scoped = entityId ? (data?.items.filter((item) => item.entity_id === entityId) ?? []) : (data?.items ?? []);
  const items = scoped.filter((item) => filter === "todos" || item.decider === filter);
  const titles = new Map(data?.items.map((item) => [item.key, item.title]));
  const itemProject = scoped.find((item) => item.project_id)?.project_id;

  // O contador do topo mostra o total que esta página acabou de ler (inclusive depois de aprovar na linha).
  useEffect(() => {
    if (data) announcePendingTotal(data.total);
  }, [data]);

  async function record(item: PendingItem, decision: "approved" | "rejected") {
    const action = item.action;
    if (!action || item.decider !== "pessoa") throw new Error("Só a pessoa decide estes itens.");
    if (action.kind === "arquivo_teste") {
      await api.decideTestArchive(action.subject_id, action.revision, decision);
    } else if (action.kind === "biblioteca" && action.subject_type) {
      await api.decide({ subject_type: action.subject_type, subject_id: action.subject_id, subject_revision: action.revision, decision });
    } else {
      await api.decideInfluencerProfile(action.subject_id, { expected_revision: action.revision, decision });
    }
  }

  async function approveBatch(snapshot: PendingItem[]) {
    if (deciding.current || snapshot.length === 0) return;
    deciding.current = true;
    setBusy(snapshot[0]!.key);
    let approved = 0;
    const errors: Record<string, string> = {};
    try {
      // O snapshot não é relido entre chamadas: item novo/revisão nova nunca entra no lote que a pessoa conferiu.
      for (const item of snapshot) {
        try { await record(item, "approved"); approved++; }
        catch (failure) { errors[item.key] = `Não foi possível aprovar ${item.title}: ${errorMessage(failure)}`; }
      }
      setFailures(current => {
        const next = { ...current };
        for (const item of snapshot) delete next[item.key];
        return { ...next, ...errors };
      });
      notify(`${approved} ${approved === 1 ? "item aprovado" : "itens aprovados"}. ${Object.keys(errors).length} falhas; decisões individuais preservadas.`, Object.keys(errors).length ? "error" : undefined);
      await resource.reload();
    } finally { deciding.current = false; setBusy(null); }
  }

  async function decide(item: PendingItem, decision: "approved" | "rejected") {
    const action = item.action;
    if (!action || deciding.current) return;
    deciding.current = true;
    const where = item.project_name ? ` (${item.project_name})` : "";
    if (action.kind === "arquivo_teste" || decision === "rejected") {
      const archive = action.kind === "arquivo_teste";
      const ok = await confirm({
        title: `${decision === "approved" ? "Confirmar" : "Recusar"} ${item.title}?`,
        body: archive
          ? `Revisão ${action.revision}. ${item.detail ?? ""} Restaurar estará disponível na Biblioteca.`
          : action.kind === "ficha_influencer"
            ? `A revisão ${action.revision} da ficha fica recusada. Para usar o influencer, corrija e grave uma revisão nova na ficha.`
            : "A ficha que usa este item deixa de poder ser aprovada até ele ser trocado ou refeito.",
        confirmLabel: archive && decision === "approved" ? "Confirmar arquivamento" : "Recusar",
        tone: decision === "rejected" ? "danger" : undefined,
      });
      if (!ok) { deciding.current = false; return; }
    }
    setBusy(item.key);
    try {
      await record(item, decision);
      setFailures(current => { const next = { ...current }; delete next[item.key]; return next; });
      notify(`${decision === "approved" ? "Aprovado" : "Recusado"}: ${item.title}${where}.`);
    } catch (failure) {
      notify(`Não foi possível ${decision === "approved" ? "aprovar" : "recusar"} ${item.title}: ${errorMessage(failure)}`, "error");
      setFailures(current => ({ ...current, [item.key]: `Não foi possível ${decision === "approved" ? "aprovar" : "recusar"} ${item.title}: ${errorMessage(failure)}` }));
    }
    await resource.reload();
    deciding.current = false;
    setBusy(null);
  }

  return <div className="page inbox-page" onKeyDown={event => {
    const element = event.target as HTMLElement;
    if (event.altKey || event.ctrlKey || event.metaKey || event.repeat || element.closest("input, select, textarea, [contenteditable], dialog, [role=dialog]")) return;
    const key = event.key.toLowerCase();
    if (key !== "a" && key !== "r") return;
    const card = element.closest("[data-testid=inbox-item]");
    const button = card?.querySelector<HTMLButtonElement>(`button[aria-label^="${key === "a" ? "Aprovar" : "Recusar"} "]`);
    if (button && !button.disabled) { event.preventDefault(); button.click(); }
  }}>
    <header className="page-header">
      <div>
        <h1>Para aprovar</h1>
        <p className="page-header__lead">O que está parado esperando uma decisão, em todos os projetos. Fichas, cadastros e imagens se aprovam aqui mesmo; o resto abre a tela da decisão.</p>
      </div>
      <Button disabled={resource.loading || busy !== null} onClick={() => void resource.reload()}>Atualizar</Button>
    </header>
    {resource.error ? <Callout tone="error" title="Não foi possível ler a caixa." role="alert"><p>{errorMessage(resource.error)}</p></Callout> : null}
    <EvaluationPicker />
    <AutonomyPanel onChange={resource.reload} />
    {!data ? (resource.error ? null : <p role="status">Carregando…</p>) : <>
      {entityId && (
        <Callout title={`Só as pendências de um item da Biblioteca (${scoped.length})`} role="status">
          <p data-testid="inbox-item-filter">
            <NavLink to={paths.inbox} className="btn btn--secondary btn--sm">Mostrar tudo o que espera decisão</NavLink>{" "}
            {itemProject && <NavLink to={paths.libraryItem(itemProject, entityId, "imagens")} className="btn btn--ghost btn--sm">Voltar para o item na Biblioteca</NavLink>}
          </p>
        </Callout>
      )}
      <div className="inbox-filters" role="group" aria-label="Quem decide">
        {DECIDERS.map(({ id, label }) => {
          const count = entityId
            ? scoped.filter((item) => id === "todos" || item.decider === id).length
            : id === "todos" ? data.total : data.by_decider[id] ?? 0;
          return <button key={id} type="button" className={cx("inbox-filter", filter === id && "is-active")} aria-pressed={filter === id} onClick={() => setFilter(id)}>
            {label} <strong>{count}</strong>
          </button>;
        })}
      </div>
      <Section icon={Inbox} title={`Esperando decisão (${items.length})`} hint="Pessoa = Coletex (decisão humana). Na lista, foque um item com Tab: A aprova, R recusa com confirmação. Agente não aprova.">
        {items.length === 0 ? (
          <EmptyState icon={CheckCheck} title="Nada esperando decisão">{entityId ? "Nada deste item da Biblioteca espera decisão agora." : filter === "todos" ? "Nenhuma ficha, imagem, parada, vaga, troca, fila ou ficha do Laboratório pendente." : "Nada pendente para quem decide neste filtro."}</EmptyState>
        ) : (
          <div className="inbox-groups">{groupPending(items).map(group => <PendingGroup key={group[0]!.key} items={group} titles={titles} busy={busy !== null} failures={failures} decide={decide} approve={approveBatch} target={target} reload={resource.reload} />)}</div>
        )}
      </Section>
      <Section icon={History} title={`Aprovado hoje (${data.decided_today.length})`} hint="Tudo o que foi aprovado, recusado ou retirado hoje, aqui ou em outra tela, do mais novo para o mais antigo.">
        {data.decided_today.length === 0 ? (
          <p className="inbox-today-empty">Nada decidido hoje.</p>
        ) : (
          <ol className="inbox-today">{data.decided_today.map((entry, index) => (
            <li key={`${entry.at}:${index}`} data-testid="decided-today" title={entry.summary}>
              <time dateTime={entry.at} className="inbox-nowrap">{hourMinute(entry.at)}</time>
              <span className={cx("inbox-verdict", `inbox-verdict--${entry.decision ?? "outra"}`)}>{VERDICTS[entry.decision ?? "outra"]}</span>
              <strong>{entry.title}</strong>
              <span className="inbox-today-meta">{entry.project_name ?? "—"} · por {entry.actor}</span>
            </li>
          ))}</ol>
        )}
      </Section>
      {data.notes.length > 0 && <ul className="inbox-notes">{data.notes.map((note) => <li key={note}>{note}</li>)}</ul>}
    </>}
  </div>;
}

/** Um clique no topo e um no projeto: parecer à vista, sem abrir ferramentas recolhidas. */
function EvaluationPicker() {
  const projects = useResource(api.listProjects, "evaluation-projects");
  const [project, setProject] = useState("");
  // A falta de montagem/áudio original não pode esconder um resultado de cena importado.
  const scenes = useResource(async () => project ? await api.listResults(project) : [], `evaluation-scenes:${project}`, project);
  const assembly = useResource(async () => project ? await api.getTimeline(project) : null, `evaluation-assembly:${project}`, project);
  const videos = [
    ...(scenes.confirmed ? scenes.data?.filter(r => r.media_kind === "video" && r.media_check !== "invalid")
      .map(r => ({ id: r.id, label: r.original_name ?? `Cena ${r.block_position ?? "sem associação"}`, source: "scene" as const })) ?? [] : []),
    ...(assembly.confirmed ? assembly.data?.outputs.filter(o => o.complete && o.sha256 && ["preview", "final_mp4", "segment_final_mp4"].includes(o.kind))
      .map(o => ({ id: o.id, label: o.label, source: "assembly" as const })) ?? [] : []),
  ];
  return <Section title="Pedir avaliação do agente" hint="Parecer de vídeos de cena e montagem; não aprova, não refaz e não gera mídia.">
    <label className="field">Projeto do vídeo
      <select value={project} onChange={e => setProject(e.target.value)}>
        <option value="">Escolha o projeto</option>
        {projects.data?.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
      </select>
    </label>
    {projects.error ? <Callout tone="error" role="alert">{errorMessage(projects.error)} — <a href={paths.inbox} onClick={e => { e.preventDefault(); void projects.reload(); }}>Atualizar projetos aqui</a>.</Callout> : null}
    {scenes.error ? <Callout tone="error" role="alert">{errorMessage(scenes.error)} — <NavLink to={paths.production(project)}>Conferir resultados no projeto</NavLink> · <Button onClick={() => void scenes.reload()}>Atualizar vídeos de cena</Button></Callout> : null}
    {assembly.error ? <Callout tone="error" role="alert">{errorMessage(assembly.error)} — <NavLink to={paths.production(project)}>Conferir montagem no projeto</NavLink> · <Button onClick={() => void assembly.reload()}>Atualizar montagem</Button></Callout> : null}
    {project && (scenes.loading || assembly.loading) && <p role="status">Carregando vídeos…</p>}
    {project && scenes.confirmed && (assembly.confirmed || !!assembly.error) && videos.length === 0 && <p>Nenhum vídeo de cena nesta lista. <NavLink to={paths.production(project)}>Importar resultado no projeto</NavLink>. Para troca de pessoa, <NavLink to={paths.influencers}>confira o resultado em Influencers</NavLink>; o avaliador atual não aceita esse tipo.</p>}
    {videos.map(v => <article className="ws-inset" key={`${v.source}:${v.id}`}>
      <h4>{v.label} · {v.source === "scene" ? "cena" : "montagem"}</h4>
      <VideoReviewPanel targetId={v.id} source={v.source} />
    </article>)}
  </Section>;
}
