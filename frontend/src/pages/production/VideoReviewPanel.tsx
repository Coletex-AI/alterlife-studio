import { useEffect, useId, useState } from "react";
import { api, errorMessage } from "../../api/client";
import type { AgentRequest, VideoReview } from "../../api/agentRequests";
import { Button, Callout } from "../../components/ui";
import { ImagePreview } from "../../components/ImageViewer";
import { formatDateTime, formatSeconds } from "../../lib/time";

// Conservador: confiança declarada pelo modelo, não probabilidade calibrada.
const HIGH_CONFIDENCE = 0.9;

export function VideoReviewPanel({ targetId, source = "scene" }: { targetId: string; source?: "scene" | "assembly" }) {
  const actionId = useId();
  const [requests, setRequests] = useState<AgentRequest[]>([]);
  const [reviews, setReviews] = useState<VideoReview[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [reload, setReload] = useState(0);
  useEffect(() => {
    let disposed = false;
    let timer: number;
    async function read() {
      try {
        const [all, opinions] = await Promise.all([api.agentRequests(targetId), api.videoReviews(targetId, source)]);
        if (disposed) return;
        setRequests(all.filter((r) => r.type === "video_review" && r.source === source));
        setReviews(opinions.filter((p) => p.request_id));
        setError(null);
      } catch (failure) {
        if (!disposed) setError(errorMessage(failure));
      }
      if (!disposed) timer = window.setTimeout(() => void read(), 3000);
    }
    void read();
    return () => { disposed = true; clearTimeout(timer); };
  }, [targetId, source, reload]);
  const active = requests.find((r) => r.target_id === targetId && r.source === source && (r.state === "aberto" || r.state === "em_andamento"));
  const latest = reviews.find((r) => r.result_id === targetId && r.source === source);
  const visible = latest?.findings?.filter((f) => f.confidence >= HIGH_CONFIDENCE) ?? [];
  async function act(cancel = false) {
    setBusy(true);
    try {
      if (cancel && active) await api.cancelAgentRequest(active.id);
      else await api.createAgentRequest({ target_id: targetId, source, type: "video_review" });
      setReload((n) => n + 1);
    } catch (failure) { setError(errorMessage(failure)); }
    finally { setBusy(false); }
  }
  return <section className="small" aria-label="Parecer do agente" data-testid="video-review-panel">
    <div className="button-row">
      <Button id={actionId} size="sm" disabled={busy || !!active} onClick={() => void act()}>Pedir avaliação do agente</Button>
      {active && <><span role="status">{active.state === "aberto" ? "Aguardando atendente" : "Agente avaliando"}</span>
        <Button size="sm" variant="ghost" disabled={busy} onClick={() => void act(true)}>Cancelar avaliação</Button></>}
    </div>
    <p className="muted">Parecer, não trava. Você decide. Nada aprovado, rejeitado, refeito ou enviado.</p>
    {error && <Callout tone="error" role="alert"><p>{error} — <a href={`#${actionId}`} onClick={e => { e.preventDefault(); setReload(n => n + 1); document.getElementById(actionId)?.focus(); }}>Atualizar o parecer aqui</a>. Depois, use “Pedir avaliação do agente” acima.</p></Callout>}
    {latest && <div>
      <p><strong>Parecer do agente</strong> · {formatDateTime(latest.created_at)} · {latest.actor}</p>
      {!latest.current && <p className="result-card__warn">Parecer de outra revisão/arquivo; não corresponde ao vídeo atual.</p>}
      {(latest.findings?.length ?? 0) === 0 ? <p>Não vi problema nos quadros avaliados.</p> :
        visible.length === 0 ? <p>Nenhum apontamento de alta confiança. Isso não significa ausência de problemas.</p> :
          <ul>{visible.map((f, i) => <li key={`${f.frame_id}:${i}`}>
            <strong>{formatSeconds(f.time_us, 2)} s · {f.category}</strong> · confiança {Math.round(f.confidence * 100)}%<br />
            {f.observation}
            {latest.current && <ImagePreview style={{ maxWidth: 160, maxHeight: 200 }}
              src={`/api/video-reviews/${encodeURIComponent(targetId)}/frame?source=${source}&time_us=${f.time_us}&revision=${latest.result_revision}&sha256=${latest.result_sha256}`}
              alt={`Quadro em ${formatSeconds(f.time_us, 2)} s: ${f.observation}`}
              images={visible.map(frame => ({ src: `/api/video-reviews/${encodeURIComponent(targetId)}/frame?source=${source}&time_us=${frame.time_us}&revision=${latest.result_revision}&sha256=${latest.result_sha256}`, alt: `Quadro em ${formatSeconds(frame.time_us, 2)} s: ${frame.observation}`, caption: `${targetId.slice(0, 8)} · ${formatSeconds(frame.time_us, 2)} s · parecer do agente` }))} />}
            <details><summary>Proveniência do quadro</summary><code style={{ overflowWrap: "anywhere" }}>{f.frame_id}</code></details>
          </li>)}</ul>}
      {(latest.findings?.length ?? 0) > visible.length && <p className="muted">Só alta confiança (≥90%); {latest.findings!.length - visible.length} apontamento(s) abaixo do corte não exibido(s).</p>}
      <p className="muted">Confiança declarada pelo modelo, não probabilidade calibrada. {latest.frames_viewed.length} quadros avaliados.</p>
      {!!latest.limitations?.length && <details open><summary>Limites da avaliação</summary><ul>{latest.limitations.map((l, i) => <li key={i}>{l}</li>)}</ul></details>}
    </div>}
  </section>;
}
