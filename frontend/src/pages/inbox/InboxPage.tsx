import { CheckCheck, History, Inbox, Search, Wrench } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api, errorMessage } from "../../api/client";
import type { DecidedToday, PendingDecider, PendingItem } from "../../api/caixa";
import { useConfirm, useToast } from "../../components/feedback";
import { Button, Callout, EmptyState, Section, cx } from "../../components/ui";
import { announcePendingCounts } from "../../lib/pendingCount";
import { forgetInbox, leaveInbox, returnView } from "../../lib/returnToInbox";
import { useResource } from "../../lib/useResource";
import { NavLink, paths, type DecisionSource } from "../../navigation";
import { ReviewSetPanel } from "../prompts/ReviewSetPanel";
import { AutonomyPanel } from "./AutonomyPanel";
import { VideoReviewPanel } from "../production/VideoReviewPanel";
import { EMPTY_VIEW, filterItems, groupPending, GROUPS_PER_PAGE, KINDS, kindOf, NO_PROJECT, type InboxView, type PendingKind } from "./grouping";
import { PendingGroup } from "./PendingGroup";

const DECIDERS: { id: PendingDecider; label: string }[] = [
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

/** O que recusar significa em cada decisão nova (12/10: decidir só em Para aprovar). */
const REJECT_BODY: Partial<Record<NonNullable<PendingItem["action"]>["kind"], (revision: number) => string>> = {
  roteiro_autoral: r => `A revisão ${r} do roteiro fica recusada; nada é criado. Para seguir, proponha uma revisão nova no Roteiro.`,
  sinopse: r => `A revisão ${r} da sinopse fica recusada. A aprovada anterior, se houver, continua valendo.`,
  prompt: r => `A revisão ${r} do prompt fica recusada e não vai para o pacote do Flow. Corrija nos Prompts e aprove de novo.`,
  ficha_dramatica: r => `A revisão ${r} da ficha dramática fica recusada. A aprovada anterior, se houver, continua valendo.`,
  voz_personagem: () => "A voz proposta não é ligada ao personagem; a voz atual continua.",
  cena: r => `A revisão ${r} da cena fica rejeitada; o prompt dela continua esperando. Ajuste a cena no Estúdio.`,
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
    // A chave do item é "personagens_novos:<id do candidato>": abre a conferência dele, não o topo da página.
    case "personagens": return item.source === "personagens_novos" ? paths.candidate(item.key.slice(item.source.length + 1)) : paths.candidates;
    case "roteiro": return paths.script(id);
    case "prompts": return paths.prompts(id, item.block_id);
    case "item_biblioteca": return item.entity_id ? paths.libraryItem(id, item.entity_id) : paths.library(id);
    case "vozes": return paths.voices;
    case "estudio": return paths.project(id, item.block_id);
  }
}

function hourMinute(iso: string): string {
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? iso : date.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
}

/** `entityId`: só as pendências de um item da Biblioteca (link “2 imagens esperando você” do cartão do item). */
export function InboxPage({ entityId, requestId, requestSource, returnTo, sceneBlockId, sceneProjectId }: {
  entityId?: string; requestId?: string; requestSource?: DecisionSource; returnTo?: string; sceneBlockId?: string; sceneProjectId?: string;
} = {}) {
  const resource = useResource(api.pendingDecisions, "pending-decisions");
  const notify = useToast();
  const confirm = useConfirm();
  // Voltando de uma ficha ou item aberto daqui, a lista volta como estava (busca, filtros, página, grupos abertos).
  const [view, setView] = useState<InboxView>(() => requestId !== undefined ? EMPTY_VIEW : returnView() ?? EMPTY_VIEW);
  const returning = useRef(view.open.at(-1) ?? null);
  const [busy, setBusy] = useState<string | null>(null);
  const deciding = useRef(false);
  const list = useRef<HTMLDivElement>(null);
  const [failures, setFailures] = useState<Record<string, string>>({});
  const data = resource.data;
  const scoped = requestId !== undefined
    // Uma decisão exata vinda de outra página, sempre com a origem (sem ela, troca de pessoa): o id sozinho pode
    // coincidir com o de outra origem. Roteiro e sinopse do mesmo projeto aparecem juntos.
    ? (data?.items.filter(item => item.source === (requestSource ?? "trocar_pessoa")
        && (item.key.split(":")[1] === requestId || item.action?.subject_id === requestId)) ?? [])
    : sceneBlockId ? (data?.items.filter((item) => item.block_id === sceneBlockId) ?? [])
    : entityId ? (data?.items.filter((item) => item.entity_id === entityId) ?? []) : (data?.items ?? []);
  const itemProject = scoped.find((item) => item.project_id)?.project_id;
  const titles = new Map(data?.items.map((item) => [item.key, item.title]));
  const filtered = filterItems(scoped, view);
  const counts = new Map<PendingKind, number>();
  for (const item of filtered) counts.set(kindOf(item), (counts.get(kindOf(item)) ?? 0) + 1);
  const shown = view.kind === "todos" ? filtered : filtered.filter(item => kindOf(item) === view.kind);
  const groups = groupPending(shown);
  const pages = Math.max(1, Math.ceil(groups.length / GROUPS_PER_PAGE));
  const page = Math.min(view.page, pages - 1);
  const visible = groups.slice(page * GROUPS_PER_PAGE, (page + 1) * GROUPS_PER_PAGE);
  const projects = new Map<string, string>();
  for (const item of data?.items ?? []) if (item.project_id) projects.set(item.project_id, item.project_name ?? item.project_id);
  const withoutProject = data?.items.some(item => !item.project_id) ?? false;
  const filtering = view.search.trim() !== "" || view.project !== "" || view.kind !== "todos" || view.decider !== "todos";
  const only = groups.length === 1 ? groups[0]!.key : null;
  const change = (patch: Partial<InboxView>) => setView(current => ({ ...current, page: 0, ...patch }));

  useEffect(() => forgetInbox(), []);

  // O contador acompanha os dois números desta leitura, inclusive depois de aprovar na linha.
  useEffect(() => {
    if (data) announcePendingCounts(data);
  }, [data]);

  // Um só grupo no resultado (ex.: a busca achou o Jonny): já abre, com as imagens grandes.
  useEffect(() => {
    if (only) setView(current => current.open.includes(only) ? current : { ...current, open: [...current.open, only] });
  }, [only]);
  // Vindo do cartão de um item da Biblioteca (?item=): os grupos daquele item já abrem.
  const itemGroups = entityId ? groups.map(group => group.key).join("|") : "";
  useEffect(() => {
    if (!itemGroups) return;
    const keys = itemGroups.split("|");
    setView(current => keys.every(key => current.open.includes(key)) ? current : { ...current, open: [...new Set([...current.open, ...keys])] });
  }, [itemGroups]);

  // Ao voltar, leva a pessoa ao grupo em que ela estava.
  useEffect(() => {
    const key = returning.current;
    if (!data || !key) return;
    returning.current = null;
    [...document.querySelectorAll<HTMLElement>("[data-group]")].find(element => element.dataset.group === key)?.scrollIntoView?.({ block: "start" });
  }, [data]);

  function toggle(key: string) {
    setView(current => ({ ...current, open: current.open.includes(key) ? current.open.filter(k => k !== key) : [...current.open, key] }));
  }

  function goToPage(next: number) {
    setView(current => ({ ...current, page: next }));
    list.current?.scrollIntoView?.({ block: "start" });
  }

  async function record(item: PendingItem, decision: "approved" | "rejected") {
    const action = item.action;
    // Revisor = Claude ou Coletex: a rota confere quem é a instância; a tela não decide por ninguém.
    if (!action || (item.decider !== "pessoa" && item.decider !== "revisor")) throw new Error("Esta decisão não é feita aqui.");
    const body = { expected_revision: action.revision, decision };
    if (action.kind === "arquivo_teste") {
      await api.decideTestArchive(action.subject_id, action.revision, decision);
    } else if ((action.kind === "biblioteca" || action.kind === "prompt" || action.kind === "cena") && action.subject_type) {
      await api.decide({ subject_type: action.subject_type, subject_id: action.subject_id, subject_revision: action.revision, decision });
    } else if (action.kind === "roteiro_autoral") {
      await api.decideAuthoredScript(action.subject_id, body);
    } else if (action.kind === "sinopse") {
      await api.decideStorySynopsis(action.subject_id, body);
    } else if (action.kind === "ficha_dramatica") {
      await api.decideDramaticProfile(action.subject_id, body);
    } else if (action.kind === "voz_personagem") {
      await api.decideVoiceProposal(action.subject_id, decision);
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
    // Aprovar o roteiro autoral cria as cenas e as falas: pede confirmação como o arquivamento.
    if (action.kind === "arquivo_teste" || action.kind === "roteiro_autoral" || decision === "rejected") {
      const archive = action.kind === "arquivo_teste";
      const ok = await confirm({
        title: `${decision === "approved" ? "Confirmar" : "Recusar"} ${item.title}?`,
        body: archive
          ? `Revisão ${action.revision}. ${item.detail ?? ""} Restaurar estará disponível na Biblioteca.`
          : REJECT_BODY[action.kind] && decision === "rejected" ? REJECT_BODY[action.kind]!(action.revision)
          : action.kind === "roteiro_autoral" ? `${item.detail ?? ""} Nada vai ao Flow e nada gasta crédito.`
          : action.kind === "ficha_influencer"
            ? `A revisão ${action.revision} da ficha fica recusada. Para usar o influencer, corrija e grave uma revisão nova na ficha.`
            : "A ficha que usa este item deixa de poder ser aprovada até ele ser trocado ou refeito.",
        confirmLabel: archive && decision === "approved" ? "Confirmar arquivamento"
          : decision === "approved" ? `Aprovar a revisão ${action.revision}` : "Recusar",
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
  }} onClickCapture={event => {
    // Saindo para uma ficha, item ou tela da decisão: o destino mostra “Voltar para Para aprovar”.
    const href = (event.target as HTMLElement).closest("a")?.getAttribute("href");
    if (href?.startsWith("#/") && href !== paths.inbox) leaveInbox(href, { ...view, page });
  }}>
    <header className="page-header">
      <div>
        <h1>Para aprovar</h1>
        <p className="page-header__lead">{data ? `${data.total} ${data.total === 1 ? "decisão esperando" : "decisões esperando"}, em todos os projetos. Abra um grupo para ver as imagens grandes.` : "O que está parado esperando uma decisão, em todos os projetos."}</p>
      </div>
      <Button disabled={resource.loading || busy !== null} onClick={() => void resource.reload()}>Atualizar</Button>
    </header>
    {resource.error ? <Callout tone="error" title="Não foi possível ler a caixa." role="alert"><p>{errorMessage(resource.error)}</p></Callout> : null}
    {!data ? (resource.error ? null : <p role="status">Carregando…</p>) : <>
      {requestId !== undefined && <Callout title={`Só as decisões deste pedido (${scoped.length})`} role="status">
        <NavLink to={paths.inbox} className="btn btn--secondary btn--sm">Mostrar tudo o que espera decisão</NavLink>{" "}
        <NavLink to={returnTo ?? paths.influencers} className="btn btn--ghost btn--sm">Voltar à origem</NavLink>
      </Callout>}
      {sceneBlockId && sceneProjectId && (
        <section className="inbox-scene" aria-label="Revisão em conjunto desta cena" data-testid="inbox-scene">
          <p>
            <NavLink to={paths.inbox} className="btn btn--secondary btn--sm">Mostrar tudo o que espera decisão</NavLink>{" "}
            <NavLink to={returnTo ?? paths.prompts(sceneProjectId, sceneBlockId)} className="btn btn--ghost btn--sm">Voltar à origem</NavLink>
          </p>
          {/* O mesmo painel que estava nos Prompts: cena, fichas, aparências, imagens e prompt numa decisão, com a nota
              de uso provisório quando há imagem gerada (Coletex, 12/10: decidir só em Para aprovar). */}
          <ReviewSetPanel projectId={sceneProjectId} blockId={sceneBlockId} version={String(data.total)} onChanged={() => resource.reload()} />
        </section>
      )}
      {entityId && (
        <Callout title={`Só as pendências de um item da Biblioteca (${scoped.length})`} role="status">
          <p data-testid="inbox-item-filter">
            <NavLink to={paths.inbox} className="btn btn--secondary btn--sm">Mostrar tudo o que espera decisão</NavLink>{" "}
            {itemProject && <NavLink to={paths.libraryItem(itemProject, entityId, "imagens")} className="btn btn--ghost btn--sm">Voltar para o item na Biblioteca</NavLink>}
          </p>
        </Callout>
      )}
      <div className="inbox-toolbar" role="search" aria-label="Procurar em Para aprovar">
        <label className="inbox-search">
          <Search aria-hidden="true" size={16} strokeWidth={2} />
          <span className="sr-only">Buscar por nome</span>
          <input type="search" value={view.search} placeholder="Buscar por nome: personagem, projeto, episódio…" onChange={event => change({ search: event.target.value })} />
        </label>
        <label className="inbox-field">
          <span>Projeto</span>
          <select value={view.project} onChange={event => change({ project: event.target.value })}>
            <option value="">Todos os projetos</option>
            {[...projects].sort((a, b) => a[1].localeCompare(b[1], "pt-BR")).map(([id, name]) => <option key={id} value={id}>{name}</option>)}
            {withoutProject && <option value={NO_PROJECT}>Sem projeto</option>}
          </select>
        </label>
        <label className="inbox-field">
          <span>Quem decide</span>
          <select value={view.decider} onChange={event => change({ decider: event.target.value as InboxView["decider"] })}>
            <option value="todos">Todos ({data.total})</option>
            {DECIDERS.map(({ id, label }) => <option key={id} value={id}>{label} ({data.by_decider[id] ?? 0})</option>)}
          </select>
        </label>
        {filtering && <Button size="sm" variant="ghost" onClick={() => setView(current => ({ ...EMPTY_VIEW, open: current.open }))}>Limpar filtros</Button>}
      </div>
      <div className="inbox-kinds" role="group" aria-label="Tipo">
        <button type="button" className={cx("inbox-filter", view.kind === "todos" && "is-active")} aria-pressed={view.kind === "todos"} onClick={() => change({ kind: "todos" })}>
          Todos <strong>{filtered.length}</strong>
        </button>
        {KINDS.map(({ id, label }) => <button key={id} type="button" className={cx("inbox-filter", `inbox-filter--${id}`, view.kind === id && "is-active")} aria-pressed={view.kind === id}
          disabled={!counts.get(id) && view.kind !== id} onClick={() => change({ kind: view.kind === id ? "todos" : id })}>
          {label} <strong>{counts.get(id) ?? 0}</strong>
        </button>)}
      </div>
      <div ref={list} className="inbox-list">
        {requestId !== undefined && scoped.length === 0 ? (
          <EmptyState icon={CheckCheck} title={requestId ? "Este pedido não tem decisão pendente" : "Pedido não identificado"}>
            {requestId ? "Ele pode já ter sido decidido ou mudado de etapa. Volte à origem para conferir sua situação." : "O endereço não identifica um pedido válido. Volte à origem para escolher o pedido novamente."}
          </EmptyState>
        ) : data.total === 0 ? (
          <EmptyState icon={CheckCheck} title="Nada esperando decisão">Nenhuma ficha, imagem, parada, vaga, troca, fila ou ficha do Laboratório pendente.</EmptyState>
        ) : groups.length === 0 ? (
          <EmptyState icon={Inbox} title="Nada com estes filtros" actions={<Button size="sm" onClick={() => setView(current => ({ ...EMPTY_VIEW, open: current.open }))}>Limpar filtros</Button>}>
            {view.search.trim() ? `Nenhuma decisão com “${view.search.trim()}” no nome, no projeto ou no episódio.` : "Troque o tipo, o projeto ou quem decide."}
          </EmptyState>
        ) : <>
          <p className="inbox-summary" role="status">
            {shown.length} {shown.length === 1 ? "decisão" : "decisões"} em {groups.length} {groups.length === 1 ? "grupo" : "grupos"}
            {pages > 1 && ` · grupos ${page * GROUPS_PER_PAGE + 1}–${page * GROUPS_PER_PAGE + visible.length}`}
            <span className="inbox-summary__hint"> · Foque um item com Tab: A aprova, R recusa com confirmação. Agente não aprova.</span>
          </p>
          <div className="inbox-groups">{visible.map(group => <PendingGroup key={group.key} group={group} open={view.open.includes(group.key)} onToggle={() => toggle(group.key)}
            titles={titles} busy={busy !== null} failures={failures} decide={decide} approve={approveBatch} target={target} reload={resource.reload} />)}</div>
          {pages > 1 && <nav className="inbox-pages" aria-label="Páginas de grupos">
            <Button size="sm" disabled={page === 0} onClick={() => goToPage(page - 1)}>Anterior</Button>
            <span>Página {page + 1} de {pages}</span>
            <Button size="sm" disabled={page >= pages - 1} onClick={() => goToPage(page + 1)}>Próxima</Button>
          </nav>}
        </>}
      </div>
      <details className="card work-fold inbox-fold" data-testid="inbox-history">
        <summary><History aria-hidden="true" size={16} strokeWidth={2} /> Histórico de hoje <span className="inbox-fold__count">{data.decided_today.length}</span></summary>
        <p className="section__hint">Tudo o que foi aprovado, recusado ou retirado hoje, aqui ou em outra tela, do mais novo para o mais antigo.</p>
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
      </details>
    </>}
    <details className="card work-fold inbox-fold" data-testid="inbox-agent-tools">
      <summary><Wrench aria-hidden="true" size={16} strokeWidth={2} /> Ferramentas do agente <span className="muted">Pedir avaliação · Autonomia do agente</span></summary>
      <EvaluationPicker />
      <AutonomyPanel onChange={resource.reload} />
    </details>
    {data && data.notes.length > 0 && <ul className="inbox-notes">{data.notes.map((note) => <li key={note}>{note}</li>)}</ul>}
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
