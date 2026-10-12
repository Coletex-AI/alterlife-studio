import { Pause, Play, Repeat2, SkipBack } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api, errorMessage } from "../../api/client";
import type { InfluencerPostView, InfluencerSummary, MotionView } from "../../api/types";
import { usd, type SwapConfig, type SwapEngine, type SwapIntent, type SwapPerson, type SwapRequest, type SwapSeam } from "../../api/swaps";
import { Button, Callout, EmptyState, Section } from "../../components/ui";
import { ImagePreview } from "../../components/ImageViewer";
import { DIRECTOR_LABELS } from "../../lib/labels";
import { NavLink, paths } from "../../navigation";
import { useResource } from "../../lib/useResource";
import { formatSeconds } from "../../lib/time";

export const SEM_ROSTO = "continuidade sem rosto de frente; confira a emenda";

export interface SeamView { time_us: number; sem_rosto: boolean; note: string }
/** O que a tela diz de uma emenda (µs desde o início do corte). Antes do envio vale a medida do vídeo-fonte (T60):
 *  rosto de frente no quadro da emenda ou nos 2 s antes; depois, o quadro de continuidade de fato anexado ao trecho
 *  seguinte decide o aviso. Pedido anterior à T60 não tem a medida da emenda. */
export function seamView(time_us: number, seam: SwapSeam | null, continuity?: { sem_rosto?: boolean } | null): SeamView {
  const sem_rosto = continuity ? !!continuity.sem_rosto : !!seam?.sem_rosto;
  const note = sem_rosto ? SEM_ROSTO : continuity || seam?.face_at_seam ? "rosto de frente nítido"
    : seam ? "rosto de frente nítido até 2 s antes" : "não medida (pedido anterior)";
  return { time_us, sem_rosto, note };
}
export function seamsOf(r: SwapRequest): SeamView[] {
  return r.segments.slice(1).map((s, i) => seamView(r.seams_us[i] ?? s.start_us - r.segments[0]!.start_us, s.seam, s.continuity));
}

/** Motores pagos: confirmação humana. Simulado: envio grátis por pessoa ou agente. */
function sender(r: SwapRequest): string {
  if (r.engine !== "simulado") return `confirmação humana: ${r.confirmed_by ?? "pendente"}`;
  if (!r.confirmed_by) return "simulado, sem custo: ainda não enviado";
  const who = r.sent_kind === "agent" ? "pelo agente" : r.sent_kind === "human" ? "pela pessoa" : "por";
  return `enviado ${who} ${r.confirmed_by} (simulado, sem custo)`;
}

const ENGINE_LABELS: Record<SwapEngine, string> = { simulado: "SIMULADO", flow_omni: "Flow · Omni 1.1 Flash", genjutsu: "Genjutsu" };

function RequestData({ request: r }: { request: SwapRequest }) {
  const flow = r.engine === "flow_omni";
  return <details><summary>Dados do pedido</summary>
    <p>{ENGINE_LABELS[r.engine]} · {r.state_label} · {flow ? `${r.estimate_credits} créditos estimados` : usd(r.estimate_cents)}</p>
    <p>Post: {r.post_id} · Proposto por {r.author} · {sender(r)}{r.request_ceiling !== null && ` · teto só deste pedido: ${flow ? `${r.request_ceiling} créditos` : usd(r.request_ceiling)} (fora do teto do projeto)`}</p>
    <p>{r.segments.length} trecho(s) · emendas: {r.seams_us.length ? r.seams_us.map(t => `${formatSeconds(t, 1)} s`).join(", ") : "nenhuma"}.</p>
  </details>;
}

function Seams({ request: r, jump }: { request: SwapRequest; jump?: (fromUs: number) => void }) {
  const seams = seamsOf(r);
  if (!seams.length) return null;
  return <div className="swap-seams" data-testid="swap-seams">
    <p><strong>Emendas</strong> entre os trechos do Flow: confira cada uma; novos resultados usam crossfade de 6 quadros (0,24 s).</p>
    <ul>{seams.map((s, i) => <li key={i} data-testid="swap-seam">
      {formatSeconds(s.time_us, 1)} s · {s.sem_rosto ? <span className="ws-badge ws-badge--warn" role="note">{s.note}</span> : s.note}
      {jump && <>{" "}<Button size="sm" icon={SkipBack} data-testid="swap-seam-jump"
        onClick={() => jump(Math.max(0, s.time_us - 1_000_000))}>Ver de 1 s antes</Button></>}
    </li>)}</ul>
  </div>;
}

/** Conferir um vídeo pronto: assistir resultado × original e decidir. Não envia nem gasta nada. */
export function ResultReview({ request: r, act, busy, redo, originalUrl }: {
  request: SwapRequest; busy: boolean; act: (work: () => Promise<unknown>) => void; redo: (r: SwapRequest) => void; originalUrl?: string;
}) {
  const [note, setNote] = useState("");
  // Coletex, 12/10: comparar resultado e original tocando juntos. O original começa no início do trecho trocado.
  const result = useRef<HTMLVideoElement>(null);
  const original = useRef<HTMLVideoElement>(null);
  async function together(action: "play" | "pause", fromUs = 0) {
    const a = result.current, b = original.current;
    if (!a || !b) return;
    if (action === "pause") { a.pause(); b.pause(); return; }
    a.currentTime = fromUs / 1e6;
    b.currentTime = ((r.segments[0]?.start_us ?? 0) + fromUs) / 1e6;
    await Promise.allSettled([a.play(), b.play()]);
  }
  const candidate = r.review === "candidate";
  return <article className="influencer-post-card swap-review" data-testid="swap-request">
    <div className="swap-review__bar">
      {candidate && <>
        <Button variant="primary" disabled={busy} onClick={() => act(() => api.reviewPersonSwap(r.id, "approved", note))}>Aprovar</Button>
        <Button disabled={busy} onClick={() => act(async () => { await api.reviewPersonSwap(r.id, "redo", note); redo(r); })}>Refazer</Button>
      </>}
      {originalUrl && <>
        <Button icon={Play} onClick={() => void together("play")} data-testid="swap-play-both">Tocar os dois juntos</Button>
        <Button icon={Pause} onClick={() => void together("pause")}>Pausar os dois</Button>
      </>}
      <span className="swap-review__status">Conferência: {candidate ? "candidato, não aprovado" : r.review === "approved" ? "aprovado por pessoa humana" : "refazer"}{r.reviewed_by && ` · ${r.reviewed_by}`}</span>
    </div>
    <div className="influencer-compare swap-video-compare">
      <div><h4>Resultado</h4><video ref={result} src={r.video_url!} controls playsInline preload="metadata" />
        <a href={r.video_url!} download>Baixar vídeo</a></div>
      {originalUrl && <div><h4>Original</h4><video ref={original} src={originalUrl} controls playsInline preload="metadata" muted /></div>}
    </div>
    <Seams request={r} jump={originalUrl ? fromUs => void together("play", fromUs) : undefined} />
    {candidate && <label className="field"><span>Nota da conferência humana (opcional)</span><input value={note} onChange={e => setNote(e.target.value)} maxLength={1000} /></label>}
    {candidate && <p className="ws-meta-note">Confira rosto, cabelo, corpo, roupa e traço-marca. O simulado é uma sobreposição, não uma troca de identidade.</p>}
    <RequestData request={r} />
    <details><summary>Referências e quadros para comparar</summary>
      {r.people.map((p, i) => <div key={i}><p>{p.name} · ficha rev. {p.revision}</p>
        <div className="swap-images">{p.images.map(image => <ImagePreview key={image.asset_id} src={image.url} alt={`Referência aprovada de ${p.name}`} images={p.images.map((im, n) => ({ src: im.url, alt: `Referência aprovada de ${p.name}`, caption: `${p.name} · referência ${n + 1} · ficha rev. ${p.revision}` }))} />)}</div></div>)}
      {r.sheet_url && <ImagePreview className="swap-sheet" src={r.sheet_url} alt="Folha do resultado, 1 quadro por segundo" caption={`Post ${r.post_id} · folha do resultado · ${r.engine}`} />}
    </details>
  </article>;
}

/** Confirmar o envio de um pedido proposto: é aqui, e só aqui, que um motor pago gasta (valor digitado). */
export function SpendConfirm({ request: r, act, busy }: { request: SwapRequest; busy: boolean; act: (work: () => Promise<unknown>) => void }) {
  const [amount, setAmount] = useState("");
  const flow = r.engine === "flow_omni";
  const paid = r.engine !== "simulado";
  const expectedAmount = flow ? r.estimate_credits : r.estimate_cents / 100;
  return <article className="influencer-post-card swap-send" data-testid="swap-request">
    <p><strong>{ENGINE_LABELS[r.engine]}</strong> · {paid ? `estimativa: ${flow ? `${r.estimate_credits} créditos` : usd(r.estimate_cents)}` : "sem custo"}</p>
    <p>{paid ? `Enviar tem custo (${flow ? "créditos do Flow" : "USD"}). Confira o valor e digite-o para confirmar.` : "O simulado não gasta nada: ele sobrepõe a ficha ao vídeo para testar o caminho."}</p>
    <Seams request={r} />
    <div className="field-row">
      {paid && <label className="field"><span>{flow ? "Digite os créditos para confirmar gasto" : "Digite o valor em USD para confirmar gasto"}</span>
        <input value={amount} onChange={e => setAmount(e.target.value)} inputMode="decimal" autoComplete="off" />
      </label>}
      <Button variant="primary" disabled={busy || (paid && (amount.trim() === "" || Number(amount) !== expectedAmount))}
        // O valor digitado vale como teto só deste pedido quando o do projeto não cobre, igual ao Novo vídeo
        // (Coletex, 12/10: “O pedido ultrapassa o teto de créditos” com o teto do projeto em 0).
        onClick={() => act(() => api.sendPersonSwap(r.id, amount, paid))}>
        {paid ? "Confirmar gasto e enviar" : "Executar simulado grátis"}
      </Button>
    </div>
    <RequestData request={r} />
  </article>;
}

export function PersonSwaps({ projectId, posts, motions, influencers, reloadPosts }: {
  projectId: string; posts: InfluencerPostView[]; motions: MotionView[]; influencers: InfluencerSummary[]; reloadPosts: () => Promise<void>;
}) {
  const resource = useResource(() => api.personSwaps(projectId), `${projectId}:person-swaps`);
  const [draft, setDraft] = useState<SwapIntent | null>(null);
  const [config, setConfig] = useState<SwapConfig | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (!resource.data?.requests.some(r => r.state === "sent")) return;
    const timer = setInterval(() => { void resource.reload(); void reloadPosts(); }, 3000);
    return () => clearInterval(timer);
  }, [resource.data, resource.reload, reloadPosts]);
  const view = resource.data;
  const options = influencers.filter(i => i.status === "approved" && !i.needs_review);
  const chosen = draft && motions.find(m => m.id === draft.motion_id);
  const eligible = posts.filter(p => p.route === "guided_motion" && motions.some(m => m.id === p.motion_id && m.rights !== "research_only" && m.trim_end_us - m.trim_start_us >= 4_000_000));
  const flowDraft = draft?.engine === "flow_omni";
  const chunks = chosen ? Math.ceil((chosen.trim_end_us - chosen.trim_start_us) / 10_000_000) : 0;
  const price = view && draft ? (draft.engine === "simulado" ? 0 : flowDraft ? chunks * view.config.flow_chunk_credits : Math.ceil(Number(draft.resolution === "480p" ? view.config.rate_480 : view.config.rate_720) * Number(draft.duration) * 100 - 1e-9)) : 0;
  async function act(work: () => Promise<unknown>) {
    setBusy(true); setError(null);
    try { await work(); await resource.reload(); await reloadPosts(); }
    catch (e) { setError(errorMessage(e)); }
    finally { setBusy(false); }
  }
  function selectPost(id: string) {
    const post = posts.find(p => p.id === id);
    setDraft(post && post.motion_id && post.motion_revision ? {
      id: crypto.randomUUID(), post_id: post.id, motion_id: post.motion_id, motion_revision: post.motion_revision,
      people: [{ entity_id: post.entity_id, profile_revision: post.profile_revision, replace: "" }],
      engine: "simulado", format: "source", duration: 5, resolution: "480p", keep_audio: false,
    } : null);
  }
  function updatePerson(index: number, patch: Partial<SwapPerson>) {
    if (draft) setDraft({ ...draft, people: draft.people.map((p, i) => i === index ? { ...p, ...patch } : p) });
  }
  return <Section title="Trocar a pessoa" icon={Repeat2}>
    <p>Vídeo de movimento → nosso influencer. Flow Omni edita em trechos de até 10 s, com continuidade e costura local. Motores pagos exigem confirmação humana; {DIRECTOR_LABELS.agent_proposal}. Nenhuma aprovação ou publicação automática.</p>
    {error && <Callout tone="error" title="Pedido não concluído" role="alert"><p>{error} — <NavLink to={paths.influencers}>Conferir vídeos pedidos e fichas em Influencers</NavLink>.</p></Callout>}
    {!view ? <p role="status">{resource.error ? errorMessage(resource.error) : "Carregando motores…"}</p> : <>
      <p>Custo estimado: <strong>{flowDraft ? `${price} créditos` : usd(price)}</strong> · Teto USD: {usd(view.config.ceiling_cents)} · Reservado USD: {usd(view.reserved_cents)}</p>
      <p>Flow: teto {view.config.flow_ceiling_credits} créditos · reservado {view.reserved_credits} · {view.config.flow_chunk_credits} créditos/trecho · preço {view.config.flow_price_confirmed ? "conferido pela pessoa" : "não confirmado"}</p>
      <details><summary>Configurar preço e teto por projeto (USD e créditos Flow)</summary>
        <form onSubmit={e => { e.preventDefault(); void act(() => api.configurePersonSwaps(projectId, config ?? view.config)); }}>
          <label className="field"><span>Teto (centavos USD)</span><input type="number" min="0" step="1" value={(config ?? view.config).ceiling_cents} onChange={e => setConfig({ ...(config ?? view.config), ceiling_cents: Number(e.target.value) })} /></label>
          {(["rate_480", "rate_720"] as const).map(key => <label className="field" key={key}><span>Preço USD/s · {key === "rate_480" ? "480p" : "720p"}</span><input type="number" min="0" step="0.000001" value={(config ?? view.config)[key]} onChange={e => setConfig({ ...(config ?? view.config), [key]: e.target.value })} /></label>)}
          <label><input type="checkbox" checked={(config ?? view.config).price_confirmed} onChange={e => setConfig({ ...(config ?? view.config), price_confirmed: e.target.checked })} /> Coletex conferiu o preço</label>{" "}<Button type="submit" disabled={busy}>Salvar orçamento</Button>
          <label className="field"><span>Teto Flow (créditos)</span><input type="number" min="0" step="1" value={(config ?? view.config).flow_ceiling_credits} onChange={e => setConfig({ ...(config ?? view.config), flow_ceiling_credits: Number(e.target.value) })} /></label>
          <label className="field"><span>Estimativa Flow por trecho (créditos, não confirmado)</span><input type="number" min="0" step="1" value={(config ?? view.config).flow_chunk_credits} onChange={e => setConfig({ ...(config ?? view.config), flow_chunk_credits: Number(e.target.value) })} /></label>
          <label><input type="checkbox" checked={(config ?? view.config).flow_price_confirmed} onChange={e => setConfig({ ...(config ?? view.config), flow_price_confirmed: e.target.checked })} /> Coletex conferiu a tarifa Flow</label>
        </form>
      </details>
      {!eligible.length ? <EmptyState icon={Repeat2} title="Falta um vídeo de movimento para começar"
        actions={<NavLink to={paths.influencerVideo({ projectId })} className="btn btn--primary btn--sm">Novo vídeo do influencer</NavLink>}>
        <p>Escolha o influencer e um vídeo no assistente. Ele prepara o rascunho necessário; vídeos só para pesquisa não podem ser usados.</p>
      </EmptyState> :
      <form onSubmit={e => { e.preventDefault(); if (draft) void act(async () => { await api.proposePersonSwap(projectId, draft); setDraft(null); }); }}>
        <label className="field"><span>Post e vídeo do banco de movimentos</span><select value={draft?.post_id ?? ""} onChange={e => selectPost(e.target.value)}>
          <option value="">— escolha um vídeo de movimento</option>{eligible.map(p => <option key={p.id} value={p.id}>{p.title} · {p.motion_title}</option>)}
        </select></label>
        {draft && <>
          <p>Vídeo: {chosen?.title} · {chosen?.rights_label} · {chosen ? (chosen.trim_end_us - chosen.trim_start_us)/1e6 : "?"} s</p>
          <label className="field"><span>Formato</span><select value="source" disabled><option value="source">Segue o vídeo · {chosen?.compat.aspect_label ?? "9:16 padrão"}</option></select></label>
          {draft.people.map((person, index) => <fieldset key={index}><legend>Personagem {index+1}</legend>
            <label className="field"><span>Influencer {index+1}</span><select disabled={index === 0} value={person.entity_id} onChange={e => updatePerson(index, { entity_id: e.target.value, profile_revision: options.find(i => i.entity_id === e.target.value)?.approved_revision ?? 1 })} required>
              <option value="">— escolha</option>{options.map(i => <option value={i.entity_id} key={i.entity_id}>{i.entity_name} · ficha aprovada {i.approved_revision}</option>)}
            </select></label>
            <label className="field"><span>Quem trocar · personagem {index+1}</span><input required value={person.replace} onChange={e => updatePerson(index, { replace: e.target.value })} maxLength={1000} placeholder="o homem de terno verde" /></label>
            {index > 0 && <Button onClick={() => setDraft({ ...draft, people: draft.people.filter((_, i) => i !== index) })}>Remover personagem {index+1}</Button>}
          </fieldset>)}
          <p>Imagem-mestra + vistas da revisão aprovada, máximo 8 imagens no pedido inteiro.</p>
          <Button disabled={draft.people.length >= 3} onClick={() => setDraft({ ...draft, people: [...draft.people, { entity_id: "", profile_revision: 1, replace: "" }] })}>Adicionar personagem (até 3)</Button>
          <div className="field-row">
            <label className="field"><span>Motor</span><select value={draft.engine} onChange={e => {
              const engine = e.target.value as SwapIntent["engine"];
              setDraft({ ...draft, engine, duration: engine === "flow_omni" ? "source" : 5, resolution: engine === "flow_omni" ? "720p" : "480p" });
            }}>{view.engines.map(engine => <option key={engine.id} value={engine.id} disabled={!engine.enabled}>{engine.id === "flow_omni" ? "Flow · Omni 1.1 Flash" : engine.id}{engine.enabled ? engine.paid ? " · pago" : " · grátis" : " · desativado, sem chave"}</option>)}</select></label>
            {flowDraft ? <p>Duração: todo o trecho escolhido · {chunks} parte(s), até 10 s cada · 720p · ×1</p> : <>
              <label className="field"><span>Duração</span><select value={draft.duration} onChange={e => setDraft({ ...draft, duration: Number(e.target.value) as 5 | 10 })}><option value="5">5 s</option><option value="10">10 s</option></select></label>
              <label className="field"><span>Resolução</span><select value={draft.resolution} onChange={e => setDraft({ ...draft, resolution: e.target.value as SwapIntent["resolution"] })}><option>480p</option><option>720p</option></select></label>
            </>}
          </div>
          <label><input type="checkbox" checked={draft.keep_audio} disabled={!chosen?.has_audio} onChange={e => setDraft({ ...draft, keep_audio: e.target.checked })} /> Manter áudio original</label>
          <p>{flowDraft ? "Emendas entre 7 e 10 s quando a duração permite, no quadro com rosto de frente nítido no vídeo-fonte (trecho mínimo de 4 s); o pedido proposto mostra onde caíram. A partir do 2º trecho: quadro nítido com rosto dos últimos 2 s do resultado anterior; sem rosto de frente, segue com o quadro mais nítido e marca a emenda para conferir. Costura com crossfade de 6 quadros (0,24 s), sem encurtar o vídeo." : "Se a duração pedida exceder o corte, segura o último quadro e completa o áudio com silêncio. Não inventa movimento."}</p>
          <p>Estimativa: <strong>{flowDraft ? `${price} créditos (${chunks} × ${view.config.flow_chunk_credits})` : usd(price)}</strong> · {(flowDraft ? view.config.flow_price_confirmed : view.config.price_confirmed) ? "preço conferido" : "preço não confirmado"}</p>
          <Button type="submit" disabled={busy || (!flowDraft && !!chosen && chosen.trim_end_us - chosen.trim_start_us > 10_000_000)}>Propor pedido (não envia)</Button>
        </>}
      </form>}
    </>}
  </Section>;
}
