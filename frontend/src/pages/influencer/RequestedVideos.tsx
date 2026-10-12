import { useEffect, useState } from "react";
import { api, errorMessage, urls } from "../../api/client";
import type { HubSwapRequest } from "../../api/swaps";
import { Button, Callout, Section } from "../../components/ui";
import { NavLink, paths, useNavigation } from "../../navigation";
import { announcePendingTotal } from "../../lib/pendingCount";
import { ResultCard } from "./PersonSwaps";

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
  return r.state === "failed" ? "Não foi possível terminar o vídeo" : "Aguardando confirmação";
}

function problem(r: HubSwapRequest) {
  if (/polic|policy|refus|recus/i.test(r.error ?? "")) return "O Flow recusou este pedido. Faça um novo vídeo com outra referência; este pedido não será reenviado.";
  if (/antes do envio/i.test(r.error ?? "")) return "O envio ao Flow não terminou. Nenhum crédito foi gasto neste trecho.";
  if (/depois do envio/i.test(r.error ?? "")) return "O Flow não terminou o vídeo depois do envio. Confira o Flow antes de fazer um novo pedido.";
  if (/corte|continuidade|costura/i.test(r.error ?? "")) return "Não foi possível preparar os trechos do vídeo baixado.";
  if (/resolução|duração.*MP4|MP4.*conferem/i.test(r.error ?? "")) return "O vídeo recebido não tem o tamanho ou a duração esperados.";
  return r.error || "O vídeo não terminou. Você pode preparar um novo pedido.";
}

export function RequestedVideo({ request: r, projectName, motionTitle, reload }: {
  request: HubSwapRequest; projectName?: string; motionTitle?: string; reload: () => Promise<void>;
}) {
  const { navigate } = useNavigation();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const person = r.intent.people[0]?.entity_id;
  const newVideo = paths.influencerVideo({ projectId: r.project_id, entityId: person, motionId: r.intent.motion_id });
  async function act(work: () => Promise<unknown>) {
    setBusy(true); setError("");
    try {
      await work(); await reload();
      // Uma falha de leitura do contador mantém o último total, como ao mudar de página.
      void api.pendingDecisions().then(data => announcePendingTotal(data.total), () => undefined);
    }
    catch (failure) { setError(errorMessage(failure)); }
    finally { setBusy(false); }
  }
  const review = r.state === "ready" && r.review === "candidate";
  const reason = r.state === "failed" ? problem(r) : "";
  // Coletex, 12/10: “precisa ter alguma descrição para saber de qual vídeo é”: título, miniatura e horário do pedido.
  const spent = r.segments.reduce((sum, s) => sum + (s.state === "done" ? s.cost_credits ?? 0 : 0), 0);
  const quando = new Date(r.created_at).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
  return <article className="ws-inset requested-video" data-testid="requested-video" data-request-id={r.id}>
    <div className="requested-video__head" style={{ display: "flex", gap: "0.75rem", alignItems: "center" }}>
      <img src={urls.motionFile(r.intent.motion_id, "miniatura")} alt="" width={48} style={{ borderRadius: 6, objectFit: "cover", aspectRatio: "9 / 16" }} loading="lazy" />
      <div><strong data-testid="requested-video-title">{motionTitle ?? "Vídeo de movimento"}</strong>
        <div className="muted">pedido em {quando} · {r.segments.length} trecho(s){spent > 0 && ` · ${spent} créditos já gastos`}</div></div>
    </div>
    <p><strong>{situation(r)}</strong> · {r.people.map(p => p.name).join(", ")} {projectName && `· ${projectName}`}
      {r.state === "sent" && <> · <NavLink to={paths.flow}>Ver no Flow</NavLink></>}</p>
    {(review || r.state === "awaiting_confirmation") ? <ResultCard request={r} originalUrl={urls.motionFile(r.intent.motion_id, "original")} busy={busy}
      act={work => void act(work)} redo={() => void navigate(newVideo)} /> : <>
      {(r.state === "failed" || r.review === "redo") && <>
        <p>{r.review === "redo" ? "Você pediu uma refação. Prepare um novo vídeo para conferir." : reason}</p>
        {r.state === "failed" && r.error && reason !== r.error && <details><summary>Detalhes do problema</summary><p>{r.error}</p></details>}
        {r.state === "failed" && r.retryable ? <Button variant="primary" disabled={busy}
          onClick={() => void act(() => api.retryPersonSwap(r.id, String(r.estimate_credits)))}>
          {spent > 0 ? `Tentar de novo (confirma ${r.estimate_credits}; vão ao Flow só os trechos que faltam, ${Math.max(0, r.estimate_credits - spent)} créditos)` : `Tentar de novo (${r.estimate_credits} créditos)`}</Button>
          : <NavLink className="btn btn--secondary" to={newVideo}>Fazer um novo</NavLink>}
      </>}
      {r.state === "draft" && <NavLink to={newVideo}>Conferir e confirmar o pedido</NavLink>}
    </>}
    {error && <Callout tone="error" role="alert">{error} — <Button onClick={() => void reload()}>Atualizar pedido</Button></Callout>}
  </article>;
}

export function RequestedVideos({ requests, names, motions, reload }: {
  requests: HubSwapRequest[]; names?: Map<string, string>; motions?: { id: string; title: string }[]; reload: () => Promise<void>;
}) {
  const titles = new Map((motions ?? []).map(m => [m.id, m.title]));
  const groups = [
    { title: "Para conferir agora", id: "videos-pedidos", rows: requests.filter(r => (r.state === "ready" && r.review === "candidate") || r.state === "awaiting_confirmation" || r.state === "draft") },
    { title: "Em andamento", id: "videos-em-andamento", rows: requests.filter(r => r.state === "sent") },
    { title: "Com problema", id: "videos-com-problema", rows: requests.filter(r => r.state === "failed" || (r.state === "ready" && r.review === "redo")) },
  ];
  return <>{groups.filter(g => g.rows.length).map(g => <Section key={g.id} title={`${g.title} (${g.rows.length})`} labelledBy={g.id}
    actions={<Button size="sm" onClick={() => void reload()}>Atualizar pedidos</Button>}>
    {g.rows.map(r => <RequestedVideo key={r.id} request={r} projectName={names?.get(r.project_id)} motionTitle={titles.get(r.intent.motion_id)} reload={reload} />)}
  </Section>)}</>;
}
