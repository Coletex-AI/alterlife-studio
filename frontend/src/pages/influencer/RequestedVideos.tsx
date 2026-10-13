// Vídeos pedidos (UX-S3, Coletex 12/10): a mesma lista em Influencers e na ficha. Etiquetas com contagem separam
// assistir (Para conferir) de gastar (Precisa confirmar envio); cada linha tem um botão e o detalhe abre num painel amplo.
import { X } from "lucide-react";
import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { api, errorMessage, urls } from "../../api/client";
import type { HubSwapRequest } from "../../api/swaps";
import { ArchiveButton } from "../../components/ArchiveButton";
import { useReveal } from "../../components/ShowDestination";
import { Button, Callout, IconButton, cx } from "../../components/ui";
import { NavLink, paths, useNavigation } from "../../navigation";
import { announcePendingCounts } from "../../lib/pendingCount";
import { ResultReview, SpendConfirm } from "./PersonSwaps";

export function useVideoUpdates(requests: HubSwapRequest[] | undefined, reload: () => Promise<void>) {
  const pending = requests?.some(r => r.state === "sent");
  useEffect(() => {
    if (!pending) return;
    const timer = window.setInterval(() => void reload(), 3000);
    return () => window.clearInterval(timer);
  }, [pending, reload]);
}

export function situation(r: HubSwapRequest) {
  if (r.state === "sent") {
    if (r.flow_stage === "downloading") return "Baixando e preparando o vídeo";
    return r.flow_stage === "queued" ? "Na fila" : r.flow_stage === "sending" ? "Enviando" : "Gerando";
  }
  if (r.state === "ready") return r.review === "approved" ? "Conferido e aprovado" : r.review === "redo" ? "Refação pedida" : "Pronto para conferir";
  return r.state === "failed" ? "Não foi possível terminar o vídeo" : r.state === "draft" ? "Rascunho do pedido" : "Aguardando confirmação";
}

function problem(r: HubSwapRequest) {
  if (/polic|policy|refus|recus/i.test(r.error ?? "")) return "O Flow recusou este pedido. Faça um novo vídeo com outra referência; este pedido não será reenviado.";
  if (/antes do envio/i.test(r.error ?? "")) return "O envio ao Flow não terminou. Nenhum crédito foi gasto neste trecho.";
  if (/depois do envio/i.test(r.error ?? "")) return "O Flow não terminou o vídeo depois do envio. Confira o Flow antes de fazer um novo pedido.";
  if (/corte|continuidade|costura/i.test(r.error ?? "")) return "Não foi possível preparar os trechos do vídeo baixado.";
  if (/resolução|duração.*MP4|MP4.*conferem/i.test(r.error ?? "")) return "O vídeo recebido não tem o tamanho ou a duração esperados.";
  return r.error || "O vídeo não terminou. Você pode preparar um novo pedido.";
}

export type VideoGroup = "conferir" | "confirmar" | "andamento" | "problema" | "aprovados" | "movimentos";

/** `anchor`: id estável da etiqueta (as três primeiras eram as âncoras das seções antigas). */
const GROUPS: { id: Exclude<VideoGroup, "movimentos">; label: string; anchor: string; empty: string; match: (r: HubSwapRequest) => boolean }[] = [
  { id: "conferir", label: "Esperando você", anchor: "videos-pedidos", empty: "Nenhum vídeo pronto esperando você.",
    match: r => r.state === "ready" && r.review === "candidate" },
  { id: "confirmar", label: "Envio a confirmar", anchor: "videos-confirmar-envio", empty: "Nenhum pedido esperando a confirmação do envio.",
    match: r => r.state === "awaiting_confirmation" || r.state === "draft" },
  { id: "andamento", label: "Em andamento", anchor: "videos-em-andamento", empty: "Nenhum vídeo sendo feito agora.",
    match: r => r.state === "sent" },
  { id: "problema", label: "Com problema", anchor: "videos-com-problema", empty: "Nenhum vídeo com problema.",
    match: r => r.state === "failed" || (r.state === "ready" && r.review === "redo") },
  { id: "aprovados", label: "Aprovados", anchor: "videos-aprovados", empty: "Nenhum vídeo aprovado ainda.",
    match: r => r.state === "ready" && r.review === "approved" },
]; // prettier-ignore

const when = (iso: string) => new Date(iso).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });

function VideoRow({ request: r, title, projectName, open, returnTo, reload }: { request: HubSwapRequest; title: string; projectName?: string; open: () => void; returnTo: string; reload: () => Promise<void> }) {
  const newVideo = paths.influencerVideo({ projectId: r.project_id, entityId: r.intent.people[0]?.entity_id, motionId: r.intent.motion_id });
  const spent = r.segments.reduce((sum, s) => sum + (s.state === "done" ? s.cost_credits ?? 0 : 0), 0);
  // Coletex, 12/10: “precisa ter alguma descrição para saber de qual vídeo é”: título, miniatura e horário do pedido.
  return <li className="video-row" data-testid="requested-video" data-request-id={r.id}>
    <img className="video-row__thumb" src={urls.motionFile(r.intent.motion_id, "miniatura")} alt="" loading="lazy" />
    <div className="video-row__text">
      <strong data-testid="requested-video-title">{title}</strong>
      <span className="video-row__meta">
        {[r.people.map(p => p.name).join(", "), projectName, `pedido em ${when(r.created_at)}`].filter(Boolean).join(" · ")}
      </span>
      <span className="video-row__meta">{situation(r)}{spent > 0 && ` · ${spent} créditos já gastos`}</span>
    </div>
    <div className="video-row__action">
      {/* Decidir (aprovar/refazer, confirmar gasto) só em Para aprovar — o único lugar das decisões (Coletex, 12/10). */}
      {r.state === "ready" && r.review === "candidate" ? <NavLink className="btn btn--primary btn--sm" to={paths.inboxRequest(r.id, returnTo)} data-testid="decide-in-inbox">Decidir em Para aprovar</NavLink>
        : r.state === "awaiting_confirmation" ? <NavLink className="btn btn--sm" to={paths.inboxRequest(r.id, returnTo)} data-testid="decide-in-inbox">Confirmar em Para aprovar</NavLink>
        : r.state === "draft" ? <NavLink className="btn btn--secondary btn--sm" to={newVideo}>Conferir e confirmar o pedido</NavLink>
        : r.state === "sent" ? <NavLink className="btn btn--secondary btn--sm" to={paths.flow}>Ver no Flow</NavLink>
        : r.state === "failed" || r.review === "redo" ? <Button size="sm" onClick={open}>Ver o problema</Button>
        : <Button size="sm" onClick={open}>Assistir</Button>}
      {/* T67: enviado ao Flow não sai da lista até voltar (o servidor também recusa). */}
      {r.state !== "sent" && <ArchiveButton kind="pedido_video" itemId={r.id} name={`${title} · ${when(r.created_at)}`} onArchived={() => void reload()} />}
    </div>
  </li>;
}

/** Painel amplo de um pedido: assistir e decidir, confirmar o gasto ou entender o problema. */
function VideoPanel({ request: r, title, projectName, reload, close }: {
  request: HubSwapRequest; title: string; projectName?: string; reload: () => Promise<void>; close: () => void;
}) {
  const { navigate } = useNavigation();
  const titleId = useId();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const newVideo = paths.influencerVideo({ projectId: r.project_id, entityId: r.intent.people[0]?.entity_id, motionId: r.intent.motion_id });
  async function act(work: () => Promise<unknown>) {
    setBusy(true); setError("");
    try {
      await work(); await reload();
      // Uma falha de leitura do contador mantém o último total, como ao mudar de página.
      void api.pendingDecisions().then(data => announcePendingCounts(data), () => undefined);
    }
    catch (failure) { setError(errorMessage(failure)); }
    finally { setBusy(false); }
  }
  const reason = r.state === "failed" ? problem(r) : "";
  const spent = r.segments.reduce((sum, s) => sum + (s.state === "done" ? s.cost_credits ?? 0 : 0), 0);
  return <div className="video-panel__body" data-testid="video-panel" data-request-id={r.id}>
    <header className="video-panel__head">
      <div>
        <h2 id={titleId} className="video-panel__title">{title}</h2>
        <p className="video-row__meta">
          {[situation(r), r.people.map(p => p.name).join(", "), projectName, `pedido em ${when(r.created_at)}`].filter(Boolean).join(" · ")}
          {r.state === "sent" && <> · <NavLink to={paths.flow}>Ver no Flow</NavLink></>}
        </p>
      </div>
      <IconButton icon={X} label="Fechar" onClick={close} />
    </header>
    {r.state === "ready" && <ResultReview request={r} originalUrl={urls.motionFile(r.intent.motion_id, "original")} busy={busy}
      act={work => void act(work)} redo={() => void navigate(newVideo)} />}
    {r.state === "awaiting_confirmation" && <SpendConfirm request={r} busy={busy} act={work => void act(work)} />}
    {(r.state === "failed" || r.review === "redo") && <div className="video-panel__problem">
      <p>{r.review === "redo" ? "Você pediu uma refação. Prepare um novo vídeo para conferir." : reason}</p>
      {r.state === "failed" && r.error && reason !== r.error && <details><summary>Detalhes do problema</summary><p>{r.error}</p></details>}
      {r.state === "failed" && r.retryable ? <Button variant="primary" disabled={busy}
        onClick={() => void act(() => api.retryPersonSwap(r.id, String(r.estimate_credits)))}>
        {spent > 0 ? `Tentar de novo (confirma ${r.estimate_credits}; vão ao Flow só os trechos que faltam, ${Math.max(0, r.estimate_credits - spent)} créditos)` : `Tentar de novo (${r.estimate_credits} créditos)`}</Button>
        : <NavLink className="btn btn--secondary" to={newVideo}>Fazer um novo</NavLink>}
    </div>}
    {error && <Callout tone="error" role="alert">{error} — <Button onClick={() => void reload()}>Atualizar pedido</Button></Callout>}
  </div>;
}

/** Lista compacta dos vídeos pedidos com etiquetas; `movements` acrescenta a etiqueta da galeria de movimentos. */
export function VideoList({ requests, names, motions, reload, movements, returnTo = paths.influencers }: {
  requests: HubSwapRequest[]; names?: Map<string, string>; motions?: { id: string; title: string }[]; reload: () => Promise<void>;
  movements?: { count: number; panel: ReactNode };
  returnTo?: string;
}) {
  const titles = new Map((motions ?? []).map(m => [m.id, m.title]));
  const groups = GROUPS.map(g => ({ ...g, rows: requests.filter(g.match) }));
  // Abre na primeira etiqueta que pede você; a escolha fica mesmo quando ela esvazia (o “nada aqui” é a confirmação).
  const [active, setActive] = useState<VideoGroup>(() => groups.find(g => g.id !== "aprovados" && g.rows.length)?.id ?? (movements ? "movimentos" : "conferir"));
  const [openId, setOpenId] = useState<string | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const revealRef = useReveal<VideoGroup>("videos", setActive);
  const opened = openId ? requests.find(r => r.id === openId) : undefined;
  useEffect(() => {
    const element = dialog.current;
    if (!element) return;
    if (opened && !element.open) element.showModal();
    if (!opened && element.open) element.close();
  }, [opened]);
  const titleOf = (r: HubSwapRequest) => titles.get(r.intent.motion_id) ?? "Vídeo de movimento";
  return <div className="video-list" ref={revealRef}>
    <div className="video-tags" role="tablist" aria-label="Vídeos por situação">
      {groups.map(g => <button key={g.id} type="button" role="tab" id={g.anchor} aria-selected={active === g.id} aria-controls={`${g.anchor}-lista`}
        className={cx("video-tag", active === g.id && "is-active", g.id === "problema" && g.rows.length > 0 && "video-tag--alert")}
        data-testid={`video-tag-${g.id}`} onClick={() => setActive(g.id)}>
        {g.label} <span className="video-tag__count">{g.rows.length}</span>
      </button>)}
      {movements && <button type="button" role="tab" id="videos-movimentos" aria-selected={active === "movimentos"} aria-controls="videos-movimentos-lista"
        className={cx("video-tag", active === "movimentos" && "is-active")} data-testid="video-tag-movimentos" onClick={() => setActive("movimentos")}>
        Movimentos para novos vídeos <span className="video-tag__count">{movements.count}</span>
      </button>}
      <Button size="sm" className="video-tags__refresh" onClick={() => void reload()}>Atualizar pedidos</Button>
    </div>
    {groups.map(g => <div key={g.id} role="tabpanel" id={`${g.anchor}-lista`} aria-labelledby={g.anchor} hidden={active !== g.id} data-reveal={`videos:${g.id}`}>
      {g.rows.length ? <ul className="video-rows">
        {g.rows.map(r => <VideoRow key={r.id} request={r} title={titleOf(r)} projectName={names?.get(r.project_id)} open={() => setOpenId(r.id)} returnTo={returnTo} reload={reload} />)}
      </ul> : <p className="video-list__empty">{g.empty}</p>}
    </div>)}
    {movements && <div role="tabpanel" id="videos-movimentos-lista" aria-labelledby="videos-movimentos" hidden={active !== "movimentos"} data-reveal="videos:movimentos">
      {movements.panel}
    </div>}
    <dialog ref={dialog} className="dialog video-panel" aria-label={opened ? titleOf(opened) : "Vídeo"} onClose={() => setOpenId(null)}>
      {opened && <VideoPanel key={opened.id} request={opened} title={titleOf(opened)} projectName={names?.get(opened.project_id)} reload={reload} close={() => setOpenId(null)} />}
    </dialog>
  </div>;
}
