// Novo vídeo do influencer (T40), em 3 passos: 1 Quem · 2 Vídeo de movimento (do banco, ou subir: entra no banco com
// os direitos) · 3 Motor e gerar. Depois: Conferir (Aprovar ou Refazer, com comentário). O rascunho de movimento guiado
// que o pedido exige é criado sozinho no backend; os motores vêm do backend de troca (quem chega lá aparece aqui). Motor
// pago (T43): o passo 3 mostra o valor calculado pelo backend e um único “Confirmar e enviar”; o backend confere o valor,
// recusa agente e, se o teto do projeto não cobre, autoriza o valor só para este pedido. Depois, a tela acompanha o pedido
// até “pronto para conferir”. Todo botão desligado diz o porquê ao lado.
import { ArrowLeft, Check, Clapperboard, Download, Megaphone, Play, RefreshCw, Search, Upload, UserCheck, UserRound } from "lucide-react";
import { useEffect, useState } from "react";
import { api, errorMessage, urls } from "../../api/client";
import { usd, type SwapRequest } from "../../api/swaps";
import type { HubInfluencer, MotionChecks, MotionRights, MotionView } from "../../api/types";
import { Button, Callout, EmptyState, Stepper, cx } from "../../components/ui";
import { ImagePreview } from "../../components/ImageViewer";
import { useFlowStatus } from "../../lib/useFlowStatus";
import { formatSeconds, formatSecondsInput, parseTimeToUs } from "../../lib/time";
import { useResource } from "../../lib/useResource";
import { NavLink, paths } from "../../navigation";
import { MotionImport } from "./MotionBank";
import { MotionGallery, PexelsSearchPanel } from "./MotionGallery";
import { CropVertical } from "./MotionLink";
import { LibraryImage, RIGHTS_OPTIONS } from "./shared";
import { seamsOf, seamView, type SeamView } from "./PersonSwaps";

import { BodyNote, BodyReview } from "./BodyCompatibility";
const STEPS = ["Quem", "Vídeo de movimento", "Motor e gerar"];
/** Nome de cada motor na tela; motor novo do backend aparece com o próprio id até ganhar nome aqui. */
const ENGINE_LABELS: Record<string, string> = {
  simulado: "Teste grátis (simulado)",
  genjutsu: "Genjutsu (pago, USD)",
  flow_omni: "Flow Omni (créditos do Flow)",
};
const SECOND = 1_000_000;
/** O preço de um pedido pago, sempre o calculado pelo backend (cotação antes de propor, ou o próprio pedido). */
interface Price {
  engine: string;
  model: string;
  cents: number;
  credits: number;
  seconds: number;
  resolution: string;
  /** Flow Omni: onde o pedido é cortado (µs desde o início do trecho) e o que se mediu em cada emenda. */
  seams: SeamView[];
}
const MODELS: Record<string, string> = { flow_omni: "Omni 1.1 Flash", genjutsu: "Genjutsu" };
const FLOW_TRACK = ["na fila", "enviando ao Flow", "gerando", "baixando e preparando", "pronto para conferir"];
const FLOW_STAGE = { queued: 0, sending: 1, generating: 2, downloading: 3 } as const;

const cost = (p: Price) => (p.engine === "flow_omni" ? `${p.credits} créditos` : usd(p.cents));
/** O valor que a pessoa confirma, no formato que o backend compara (créditos inteiros ou USD com 2 casas). */
const amountOf = (p: Price) => (p.engine === "flow_omni" ? String(p.credits) : (p.cents / 100).toFixed(2));
function priceLine(p: Price): string {
  const what = p.engine === "flow_omni" ? `${p.credits} créditos do Flow` : usd(p.cents);
  return `Custa ${what} (${String(Math.round(p.seconds * 100) / 100).replace(".", ",")} s · ${p.model} · ${p.resolution})`;
}
/** “Emendas em 8,6 s (rosto de frente nítido) · 17,2 s (continuidade sem rosto…)”, ou null sem emenda. */
function seamLine(seams: SeamView[]): string | null {
  if (!seams.length) return null;
  const parts = seams.map((s) => `${formatSeconds(s.time_us, 1)} s (${s.note})`);
  return `${seams.length === 1 ? "Emenda em" : "Emendas em"} ${parts.join(" · ")}.`;
}
function priceOf(r: SwapRequest): Price {
  const flow = r.engine === "flow_omni";
  const seconds = flow ? r.segments.reduce((sum, s) => sum + s.duration_us, 0) / SECOND : Number(r.intent.duration);
  return { engine: r.engine, model: MODELS[r.engine] ?? r.engine, cents: r.estimate_cents, credits: r.estimate_credits, seconds, resolution: r.intent.resolution, seams: seamsOf(r) };
}

/** Pedido do Flow confirmado: na fila → enviando ao Flow → gerando → pronto para conferir. A página Flow tem a conexão,
 *  a autorização da extensão e as filas; os trechos deste pedido ficam em Trocar a pessoa. */
function FlowTrack({ request, projectId }: { request: SwapRequest; projectId: string }) {
  const { bridge, online } = useFlowStatus(null);
  const at = request.state === "ready" ? 4 : FLOW_STAGE[request.flow_stage ?? "queued"];
  return (
    <section className="guided-step" role="status" data-testid="video-track">
      <Stepper steps={FLOW_TRACK} current={at} />
      <p className="ws-meta-note">
        {cost(priceOf(request))} confirmados por {request.confirmed_by}
        {request.request_ceiling !== null && " · teto só deste pedido; o teto do projeto não mudou"}
        {" · "}<NavLink to={paths.flow}>Abrir a fila do Flow</NavLink>
        {" · "}<NavLink to={paths.influencer(projectId)}>Conferir pedidos do projeto</NavLink>
      </p>
      {request.state === "sent" && <p className="guided-step__lead">Pode sair desta tela: o resultado fica em “Para aprovar” e na aba Influencer do projeto.</p>}
      {request.state === "sent" && bridge && !online && (
        <Callout tone="warning" title="A extensão do Flow está desconectada" testId="video-extension-off">
          <p>O pedido espera na fila e só segue quando a extensão estiver conectada.</p>
          <NavLink to={paths.flow} className="btn btn--primary btn--sm">Conectar a extensão</NavLink>
        </Callout>
      )}
    </section>
  );
} // prettier-ignore

/** O que impede este vídeo de virar um pedido (as mesmas regras do banco e da troca, que continuam decidindo). */
function motionProblems(m: MotionView): string[] {
  const out = [...m.compat.blockers];
  if (m.rights === "research_only") out.push("“Só pesquisa” nunca vira vídeo: troque os direitos ou use outro vídeo.");
  if (m.rights === "own" && !m.performer.trim()) out.push("Registre quem aparece (adulto que autorizou).");
  if (m.rights === "licensed" && !m.rights_note.trim()) out.push("Registre a licença.");
  return out;
}

/** Duração do trecho que cada motor aceita: Flow Omni divide o trecho inteiro; os outros exigem 4 a 10 s. Flow Omni
 *  também exige a conferência “pessoa anônima” (T60: o Flow recusou duas vezes um jogador real por “pessoas famosas”). */
function engineProblem(engine: string, motion: MotionView): string | null {
  const trimUs = motion.trim_end_us - motion.trim_start_us;
  if (trimUs < 4 * SECOND) return `O trecho tem ${formatSeconds(trimUs)} s: todo motor exige ao menos 4 s (ajuste no passo 2).`;
  if (engine !== "flow_omni" && trimUs > 10 * SECOND) return `Este motor aceita trecho de 4 a 10 s (o seu tem ${formatSeconds(trimUs)} s): ajuste no passo 2.`;
  if (engine === "flow_omni" && motion.checks.anonymous_person === false) return "Figura pública no vídeo: o Flow Omni recusa trocar a pessoa. Escolha outro vídeo ou outro motor.";
  if (engine === "flow_omni" && motion.checks.anonymous_person !== true) return "Confira se a pessoa do vídeo é anônima (não é figura pública): o Flow Omni recusa figura pública.";
  return null;
}

/** T60: a conferência “pessoa anônima” no próprio passo 3, para o Flow Omni aceitar o vídeo (grava no banco). */
function PublicFigureCheck({ motion, onChecked }: { motion: MotionView; onChecked: () => Promise<void> }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  async function confirm() {
    setBusy(true);
    setError(null);
    try {
      await api.updateInfluencerMotion(motion.id, { expected_revision: motion.revision, checks: { anonymous_person: true },
        note: "Conferido no Novo vídeo: pessoa anônima (não é figura pública)." }); // prettier-ignore
      await onChecked();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }
  return (
    <Callout tone="warning" title="O Flow Omni recusa figura pública" testId="video-public-figure">
      <p>Atleta de uniforme oficial, celebridade ou palco de evento real: o Flow recusa por “pessoas famosas”, mesmo com prompt neutro. Olhe o vídeo; se a pessoa for anônima, confirme.</p>
      <Button size="sm" icon={UserCheck} disabled={busy} onClick={() => void confirm()} data-testid="video-anonymous-confirm">
        Confere: pessoa anônima (não é figura pública)
      </Button>
      {error && <p className="field-error" role="alert">{error}</p>}
    </Callout>
  );
} // prettier-ignore

function Why({ children }: { children: string }) {
  return <span className="inf-why">{children}</span>;
}

const LOOKS: { key: keyof MotionChecks; label: string }[] = [
  { key: "full_body", label: "Aparece o corpo inteiro, da cabeça aos pés" },
  { key: "single_person", label: "Só uma pessoa dançando" },
  { key: "no_cuts", label: "Sem cortes no meio" },
];

/** T44: uma conferência só, na própria tela — trecho, o que se vê e direitos já preenchidos — e um clique para usar o
 *  vídeo. Grava tudo de uma vez (as mesmas regras do banco continuam decidindo) e segue para o passo 3. */
function MotionConfirm({ motion, problems, onConfirmed }: {
  motion: MotionView; problems: string[]; onConfirmed: (next: MotionView) => Promise<void>;
}) {
  const [start, setStart] = useState(formatSecondsInput(motion.trim_start_us));
  const [end, setEnd] = useState(formatSecondsInput(motion.trim_end_us));
  // Não conferido ainda vem marcado: o clique em “Confere” é a conferência da pessoa. “Pessoa anônima” não vem marcada
  // (T60): marcar sem olhar levaria o Flow a recusar e não vale para os outros motores; desmarcada fica “não conferido”.
  const [checks, setChecks] = useState<MotionChecks>({
    full_body: motion.checks.full_body ?? true, single_person: motion.checks.single_person ?? true, no_cuts: motion.checks.no_cuts ?? true,
    anonymous_person: motion.checks.anonymous_person,
  }); // prettier-ignore
  const [rights, setRights] = useState<MotionRights>(motion.rights);
  const [performer, setPerformer] = useState(motion.performer);
  const [license, setLicense] = useState(motion.rights_note);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const startUs = parseTimeToUs(start);
  const endUs = parseTimeToUs(end);
  const missing = startUs === null || endUs === null || endUs <= startUs ? "Diga o início e o fim do trecho em segundos (ex.: 1,5)."
    : !checks.full_body ? "O vídeo precisa mostrar o corpo inteiro: escolha outro vídeo ou outro trecho."
    : rights === "research_only" ? "“Só pesquisa” nunca vira vídeo: escolha outro direito ou outro vídeo."
    : rights === "own" && !performer.trim() ? "Diga quem aparece (adulto que autorizou)."
    : rights === "licensed" && !license.trim() ? "Diga qual é a licença."
    : null; // prettier-ignore

  async function confirm() {
    if (missing) return;
    setBusy(true);
    setError(null);
    try {
      const next = await api.updateInfluencerMotion(motion.id, {
        expected_revision: motion.revision, trim_start_us: startUs!, trim_end_us: endUs!, checks, rights,
        performer, rights_note: license, note: "Conferido no Novo vídeo (trecho, imagem e direitos de uma vez).",
      }); // prettier-ignore
      await onConfirmed(next);
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="inf-fix" data-testid="video-motion-problems" aria-label="Conferir o vídeo">
      <h3 className="guided-step__title">Confira “{motion.title}” uma vez</h3>
      <p className="guided-step__lead">Já deixamos tudo preenchido. Olhe o trecho e, se estiver certo, clique em “Confere”.</p>
      {motion.derived && (
        <video className="influencer-motion__video" src={urls.motionFile(motion.id, "trecho", motion.derived.revision)} controls loop muted preload="metadata"
          aria-label={`Trecho de ${motion.title}`} />
      )}
      <ol className="inf-confirm">
        <li>
          <strong>Trecho</strong>
          <div className="field-row">
            <label className="field field--narrow"><span className="field__label">Começa em (s)</span>
              <input value={start} onChange={(e) => setStart(e.target.value)} inputMode="decimal" data-testid="confirm-start" /></label>
            <label className="field field--narrow"><span className="field__label">Termina em (s)</span>
              <input value={end} onChange={(e) => setEnd(e.target.value)} inputMode="decimal" data-testid="confirm-end" /></label>
          </div>
        </li>
        <li>
          <strong>O que se vê</strong>
          {LOOKS.map((c) => (
            <label key={c.key} className="influencer-check">
              <input type="checkbox" checked={!!checks[c.key]} onChange={(e) => setChecks({ ...checks, [c.key]: e.target.checked })} /> {c.label}
            </label>
          ))}
          <label className="influencer-check">
            <input type="checkbox" checked={checks.anonymous_person === true} data-testid="confirm-anonymous"
              onChange={(e) => setChecks({ ...checks, anonymous_person: e.target.checked ? true : null })} /> Pessoa anônima (não é figura pública) · o Flow Omni recusa figura pública
          </label>
        </li>
        <li>
          <strong>Direitos</strong>
          <div className="field-row">
            <label className="field field--narrow"><span className="field__label">De quem é o vídeo</span>
              <select value={rights} onChange={(e) => setRights(e.target.value as MotionRights)}>
                {RIGHTS_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
              </select></label>
            {rights === "own" && <label className="field"><span className="field__label">Quem aparece</span>
              <input value={performer} maxLength={300} onChange={(e) => setPerformer(e.target.value)} /></label>}
            {rights === "licensed" && <label className="field"><span className="field__label">Licença</span>
              <input value={license} maxLength={1000} onChange={(e) => setLicense(e.target.value)} /></label>}
          </div>
        </li>
      </ol>
      {!motion.compat.aspect_ok && (
        <Callout tone="warning" title={`O vídeo é ${motion.compat.aspect_label}; precisa ser em pé (9:16)`}>
          <CropVertical motion={motion} onCropped={onConfirmed} />
        </Callout>
      )}
      <div className="button-row">
        <Button variant="primary" icon={Check} disabled={busy || !!missing} onClick={() => void confirm()} data-testid="video-motion-confirm">
          Confere: usar este vídeo
        </Button>
        {missing ? <Why>{missing}</Why> : problems.length > 0 && <Why>{`Antes: ${problems[0]}`}</Why>}
      </div>
      {error && <Callout tone="error" title="Não deu para usar este vídeo" role="alert"><p>{error} — <NavLink to={paths.influencers}>Escolher outro vídeo na galeria em Influencers</NavLink>.</p></Callout>}
    </section>
  );
} // prettier-ignore

function Who({ items, chosen, pick }: { items: HubInfluencer[]; chosen: HubInfluencer | null; pick: (i: HubInfluencer) => void }) {
  if (items.length === 0)
    return (
      <EmptyState icon={UserRound} title="Nenhum influencer ainda"
        actions={<NavLink to={paths.createInfluencer()} className="btn btn--primary btn--sm">Criar influencer</NavLink>}>
        <p>Crie o primeiro influencer para fazer vídeos.</p>
      </EmptyState>
    ); // prettier-ignore
  return (
    <ul className="inf-picks" data-testid="video-who">
      {items.map((i) => (
        <li key={i.entity_id} className={cx("inf-pick", chosen?.entity_id === i.entity_id && "is-chosen", !i.ready && "is-blocked")}>
          <div className="inf-pick__row">
          <span className="inf-pick__image"><LibraryImage asset={i.master} alt={`Imagem de ${i.entity_name}`} caption={`${i.entity_name} · imagem-mestra · Biblioteca`} /></span>
          <button type="button" className="inf-pick__main" disabled={!i.ready} onClick={() => pick(i)} aria-pressed={chosen?.entity_id === i.entity_id}>
            <span className="inf-pick__text">
              <strong>{i.entity_name}</strong>
              {i.ready ? <span className="ws-badge ws-badge--ok">Pronto para vídeos</span> : <span className="ws-badge ws-badge--warn">Ficha incompleta</span>}
              <span className="ws-meta-note">{i.project_name}</span>
            </span>
          </button>
          </div>
          {!i.ready && (
            <span className="inf-pick__fix">
              <Why>{`Ainda não pode fazer vídeos. Falta: ${i.missing[0] ?? "aprovar a ficha"}`}</Why>
              <NavLink to={paths.influencer(i.project_id, i.entity_id)} className="btn btn--secondary btn--sm">
                Completar a ficha de {i.entity_name}
              </NavLink>
            </span>
          )}
        </li>
      ))}
    </ul>
  );
} // prettier-ignore

function Review({ request, motion, onRedo, onReviewed }: {
  request: SwapRequest; motion: MotionView | null; onRedo: () => void; onReviewed: () => Promise<void>;
}) {
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  async function decide(decision: "approved" | "redo") {
    setBusy(true);
    setError(null);
    try {
      await api.reviewPersonSwap(request.id, decision, note.trim());
      if (decision === "redo") onRedo();
      else await onReviewed();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }
  if (request.review === "approved")
    return (
      <section className="guided-step" data-testid="video-approved">
        <h2 className="guided-step__title"><Check aria-hidden="true" size={18} /> Vídeo aprovado</h2>
        <video className="inf-video" src={request.video_url!} controls preload="metadata" />
        <div className="button-row">
          <a className="btn btn--secondary" href={request.video_url!} download><Download aria-hidden="true" size={16} /> Baixar o vídeo aprovado</a>
          <span className="inf-disabled">
            <Button variant="primary" icon={Megaphone} disabled data-testid="video-schedule">Agendar na Publicação</Button>
            <Why>Ainda não dá: a Publicação agenda hoje um MP4 por episódio; vídeo de influencer entra na agenda num próximo recorte.</Why>
          </span>
        </div>
        <NavLink to={paths.influencers} className="btn btn--ghost">Voltar aos Influencers</NavLink>
      </section>
    ); // prettier-ignore
  return (
    <section className="guided-step" data-testid="video-review">
      <h2 className="guided-step__title">Conferir</h2>
      <p className="guided-step__lead">
        Confira rosto, cabelo, corpo, roupa e o traço-marca em todos os quadros.
        {request.engine === "simulado" && " Teste grátis: é uma sobreposição para conferir tempo e enquadramento, não uma troca de identidade."}
      </p>
      <div className="inf-compare">
        {motion?.derived && (
          <figure className="inf-ref"><video className="inf-video" src={urls.motionFile(motion.id, "trecho", motion.derived.revision)} controls muted preload="metadata" /><figcaption>Vídeo de movimento</figcaption></figure>
        )}
        <figure className="inf-ref"><video className="inf-video" src={request.video_url!} controls preload="metadata" data-testid="video-result" /><figcaption>Resultado</figcaption></figure>
        <figure className="inf-ref inf-ref--wide"><ImagePreview src={request.sheet_url!} alt="Folha do resultado, 1 quadro por segundo" caption={`Post ${request.post_id} · folha do resultado · ${request.engine}`} /><figcaption>Folha de conferência · 1 quadro por segundo</figcaption></figure>
      </div>
      <BodyReview notes={request.body_result} />
      <label className="field">
        <span className="field__label">Comentário (obrigatório para aprovar ou refazer; fica no histórico)</span>
        <textarea rows={2} maxLength={1000} value={note} onChange={(e) => setNote(e.target.value)} placeholder="ex.: rosto fiel, ombros certos" data-testid="review-note" />
      </label>
      <div className="button-row">
        <Button variant="primary" icon={Check} disabled={busy || !note.trim()} onClick={() => void decide("approved")} data-testid="review-approve-video">Aprovar</Button>
        <Button icon={RefreshCw} disabled={busy || !note.trim()} onClick={() => void decide("redo")}>Refazer</Button>
        {!note.trim() && <Why>Escreva o comentário para decidir.</Why>}
      </div>
      {error && <Callout tone="error" role="alert"><p>{error} — <NavLink to={paths.influencers}>Conferir a galeria em Influencers</NavLink>.</p></Callout>}
    </section>
  );
} // prettier-ignore

export function NewInfluencerVideo({ projectId, entityId, motionId }: { projectId?: string; entityId?: string; motionId?: string }) {
  const hub = useResource(() => api.influencerHub(), "influencer-hub:video");
  const [who, setWho] = useState<string | null>(entityId ?? null);
  const [motion, setMotion] = useState<string | null>(motionId ?? null);
  const [step, setStep] = useState(entityId ? (motionId ? 2 : 1) : 0);
  const [tab, setTab] = useState<"bank" | "search" | "upload">("bank");
  const [engine, setEngine] = useState("simulado");
  const [replace, setReplace] = useState("");
  const [duration, setDuration] = useState<5 | 10>(5);
  const [resolution, setResolution] = useState<"480p" | "720p">("480p");
  const [keepAudio, setKeepAudio] = useState(false);
  const [request, setRequest] = useState<SwapRequest | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const chosen = hub.data?.influencers.find((i) => i.entity_id === who) ?? null;
  const project = chosen?.project_id ?? projectId ?? null;
  const swaps = useResource(() => (project ? api.personSwaps(project) : Promise.resolve(null)), `video-engines:${project ?? ""}`);
  // Motor pago no passo 3: o valor vem do backend (o mesmo cálculo do pedido), nunca de uma conta feita aqui.
  const paidEngine = !!swaps.data?.engines.some((e) => e.id === engine && e.enabled && e.paid);
  const motionRevision = hub.data?.motions.find((m) => m.id === motion)?.revision;
  const quoteKey = project && motion && paidEngine && step === 2 ? `${project}:${who}:${chosen?.revision}:${motion}:${motionRevision}:${engine}:${duration}:${resolution}` : null;
  const quote = useResource(
    () => (quoteKey ? api.personSwapQuote(project!, { motion_id: motion!, engine, duration, resolution, entity_id: who! }) : Promise.resolve(null)),
    `video-quote:${quoteKey ?? ""}`,
  ); // prettier-ignore

  // Gerando: acompanha o pedido enviado até ficar pronto ou falhar.
  useEffect(() => {
    if (request?.state !== "sent") return;
    const timer = setInterval(() => void api.personSwap(request.id).then(setRequest).catch(() => undefined), 1500);
    return () => clearInterval(timer);
  }, [request?.id, request?.state]);

  if (!hub.data) {
    return (
      <div className="page" role="status">
        {hub.error ? <Callout tone="error" title="Não foi possível abrir o Novo vídeo." role="alert"><p>{errorMessage(hub.error)} — <NavLink to={paths.influencers}>Voltar aos Influencers</NavLink>.</p></Callout> : <p className="page-loading">Carregando…</p>}
      </div>
    );
  } // prettier-ignore
  const motions = hub.data.motions.filter((m) => m.project_id === project);
  const picked = motions.find((m) => m.id === motion) ?? null;
  const problems = picked ? motionProblems(picked) : [];
  const trim = picked ? picked.trim_end_us - picked.trim_start_us : 0;
  const engines = swaps.data?.engines ?? [];
  const current = engines.find((e) => e.id === engine);
  const engineIssue = !current ? "Escolha o motor." : !current.enabled ? "Este motor está desligado (falta a configuração no servidor)." : picked ? engineProblem(engine, picked) : "Escolha um vídeo.";
  const goBlocked = [
    ...(!replace.trim() ? ["Diga quem trocar no vídeo."] : []),
    ...(engineIssue ? [engineIssue] : []),
  ];
  // Endereço com influencer ou vídeo que ainda não servem: abre no passo que falta, nunca adiante.
  const at = !chosen?.ready ? 0 : step === 2 && (!picked || problems.length > 0) ? 1 : step;

  // Só o valor cotado para as escolhas atuais vale para o botão (nunca o de uma escolha anterior).
  const price = quote.confirmed && quote.data ? { ...quote.data, cents: quote.data.estimate_cents, credits: quote.data.estimate_credits, seconds: quote.data.duration_s,
    seams: quote.data.seams.map((s) => seamView(s.time_us, s)) } : null; // prettier-ignore

  /** Pago: um clique propõe e envia com o valor mostrado; o backend confere o valor, recusa agente e, se o teto do
   *  projeto não cobre, autoriza o valor só para este pedido. Grátis: propõe e envia. */
  async function generate() {
    if (!chosen || !picked || !current || (current.paid && !price)) return;
    setBusy(true);
    setError(null);
    try {
      const proposed = await api.createInfluencerVideo(chosen.project_id, {
        id: crypto.randomUUID(), entity_id: chosen.entity_id, motion_id: picked.id, motion_revision: picked.revision, replace: replace.trim(),
        engine, duration, resolution, keep_audio: keepAudio,
      }); // prettier-ignore
      setRequest(proposed);
      setRequest(current.paid ? await api.sendPersonSwap(proposed.id, amountOf(price!), true) : await api.sendPersonSwap(proposed.id, ""));
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }
  /** Pedido proposto e ainda não enviado (ex.: o valor mudou entre a cotação e o pedido): confirma o valor do pedido. */
  async function confirm(r: SwapRequest) {
    setBusy(true);
    setError(null);
    try {
      setRequest(r.engine === "simulado" ? await api.sendPersonSwap(r.id, "") : await api.sendPersonSwap(r.id, amountOf(priceOf(r)), true));
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }
  /** Falhou antes do envio ao Flow: o mesmo pedido volta à fila com um clique (mesmo valor, reserva refeita). */
  async function retry(r: SwapRequest) {
    setBusy(true);
    setError(null);
    try {
      setRequest(await api.retryPersonSwap(r.id, amountOf(priceOf(r))));
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }
  const crumbs = (
    <nav className="crumbs" aria-label="Caminho">
      <NavLink to={paths.influencers}>Influencers</NavLink> › <span aria-current="page">Novo vídeo</span>
    </nav>
  );

  if (request) {
    const requestProject = chosen?.project_id ?? project!;
    return (
      <div className="page inf-page">
        {crumbs}
        <header className="page-header"><div><h1>{chosen?.entity_name} · {picked?.title}</h1>
          <p className="page-header__lead">{ENGINE_LABELS[request.engine] ?? request.engine} · {request.state_label}</p></div></header>
        {request.engine === "flow_omni" && (request.state === "sent" || (request.state === "ready" && request.review === "candidate")) && (
          <FlowTrack request={request} projectId={requestProject} />
        )}
        {request.state === "sent" && request.engine === "flow_omni" ? null : request.state === "sent" ? (
          <section className="guided-step" role="status" data-testid="video-generating">
            <h2 className="guided-step__title">Gerando o vídeo de {chosen?.entity_name}…</h2>
            <p className="guided-step__lead">Pode sair desta tela: acompanhe em <NavLink to={paths.influencers}>Influencers → Em andamento</NavLink> ou <NavLink to={paths.influencer(requestProject, who)}>na ficha do influencer</NavLink>.</p>
          </section>
        ) : request.state === "awaiting_confirmation" ? (
          <section className="guided-step" data-testid="video-confirm">
            <h2 className="guided-step__title">Falta confirmar o gasto</h2>
            {request.engine === "simulado" ? (
              <p className="guided-step__lead">Teste grátis, sem custo. Nada foi enviado.</p>
            ) : (
              <Callout tone="info" title={priceLine(priceOf(request))} testId="video-confirm-price">
                {seamLine(priceOf(request).seams) && <p data-testid="video-seams">{seamLine(priceOf(request).seams)}</p>}
                {request.body_compatibility?.map((note, i) => <p key={i}><BodyNote note={note} /></p>)}
                <p>Nada foi enviado. O clique registra a sua confirmação deste valor e põe o pedido na fila. Se o teto do projeto não cobrir, o valor vale como teto só deste pedido.</p>
              </Callout>
            )}
            <div className="button-row">
              <Button variant="primary" icon={Play} disabled={busy} onClick={() => void confirm(request)} data-testid="video-confirm-send">
                {request.engine === "simulado" ? "Gerar teste grátis" : `Confirmar e enviar (${cost(priceOf(request))})`}
              </Button>
              <NavLink to={paths.influencer(requestProject, who)} className="btn btn--ghost">Ver pedido na ficha</NavLink>
            </div>
            {error && <Callout tone="error" title="Não foi enviado" role="alert"><p>{error} — <NavLink to={paths.influencer(requestProject, who)}>Conferir pedido na ficha</NavLink>.</p></Callout>}
          </section>
        ) : request.state === "failed" ? (
          <Callout tone="error" title={request.retryable ? "Não chegou a ser enviado ao Flow" : "O pedido falhou"} role="alert" testId="video-failed">
            <p>{request.error} — <NavLink to={paths.influencer(requestProject, who)}>Conferir pedido na ficha</NavLink>.</p>
            <div className="button-row">
              {request.retryable && (
                <Button variant="primary" icon={RefreshCw} disabled={busy} onClick={() => void retry(request)} data-testid="video-retry">
                  {`Tentar de novo (${cost(priceOf(request))})`}
                </Button>
              )}
              <Button icon={RefreshCw} onClick={() => setRequest(null)}>Refazer como pedido novo</Button>
            </div>
            {error && <p className="field-error">{error} — <NavLink to={paths.influencer(requestProject, who)}>Ver andamento na ficha</NavLink>.</p>}
          </Callout>
        ) : (
          <Review request={request} motion={picked} onRedo={() => { setRequest(null); setStep(2); }}
            onReviewed={async () => setRequest(await api.personSwap(request.id))} />
        )}
      </div>
    );
  } // prettier-ignore

  return (
    <div className="page inf-page">
      {crumbs}
      <header className="page-header">
        <div>
          <h1>Novo vídeo do influencer</h1>
          <p className="page-header__lead">Três passos. O rascunho de post é criado junto; nada é postado sozinho e o resultado volta para você conferir.</p>
        </div>
      </header>
      <Stepper steps={STEPS} current={at} />
      <div className="inf-wizard">
        <div className="inf-wizard__main">
          {at === 0 && (
            <section className="guided-step" aria-label={STEPS[0]}>
              <h2 className="guided-step__title">1. Quem</h2>
              <Who items={hub.data.influencers} chosen={chosen} pick={(i) => {
                setWho(i.entity_id);
                setMotion((m) => (hub.data!.motions.some((x) => x.id === m && x.project_id === i.project_id) ? m : null));
              }} />
              <div className="button-row">
                <Button variant="primary" disabled={!chosen?.ready} onClick={() => setStep(1)} data-testid="video-next-1">Continuar</Button>
                {!chosen?.ready && <Why>Escolha um influencer pronto para vídeos.</Why>}
              </div>
            </section>
          )}
          {at === 1 && chosen && (
            <section className="guided-step" aria-label={STEPS[1]}>
              <h2 className="guided-step__title">2. Vídeo de movimento</h2>
              <div className="inf-tabs" role="tablist">
                <button type="button" role="tab" aria-selected={tab === "bank"} className={cx("inf-tab", tab === "bank" && "is-active")} onClick={() => setTab("bank")}>
                  <Clapperboard aria-hidden="true" size={15} /> Do banco ({motions.length})
                </button>
                <button type="button" role="tab" aria-selected={tab === "search"} className={cx("inf-tab", tab === "search" && "is-active")} onClick={() => setTab("search")} data-testid="video-tab-search">
                  <Search aria-hidden="true" size={15} /> Buscar vídeos
                </button>
                <button type="button" role="tab" aria-selected={tab === "upload"} className={cx("inf-tab", tab === "upload" && "is-active")} onClick={() => setTab("upload")} data-testid="video-tab-upload">
                  <Upload aria-hidden="true" size={15} /> Colar link ou subir
                </button>
              </div>
              {tab === "bank" ? (
                <>
                  <MotionGallery projectId={chosen.project_id} motions={motions} chosen={motion} influencer={chosen} onChanged={() => hub.reload()}
                    onUse={(m) => setMotion(m.id)} />
                  {motions.length === 0 && (
                    <EmptyState icon={Clapperboard} title="Nenhum vídeo de movimento no banco"
                      actions={<Button variant="primary" size="sm" icon={Upload} onClick={() => setTab("upload")}>Subir um vídeo</Button>}>
                      <p>Importe o conjunto Fenaky acima, busque no Pexels ou suba um vídeo: entra no banco de “{chosen.project_name}”, com os direitos.</p>
                    </EmptyState>
                  )}
                </>
              ) : tab === "search" ? (
                <PexelsSearchPanel projectId={chosen.project_id} onImported={async (made) => {
                  await hub.reload();
                  setMotion(made.id);
                  setTab("bank");
                }} />
              ) : (
                <MotionImport projectId={chosen.project_id} onImported={async () => {
                  const before = new Set(motions.map((m) => m.id));
                  await hub.reload();
                  const fresh = await api.influencerMotions(chosen.project_id);
                  const added = fresh.find((m) => !before.has(m.id));
                  if (added) setMotion(added.id);
                  setTab("bank");
                }} />
              )}
              {picked && problems.length > 0 && (
                <MotionConfirm key={`${picked.id}:${picked.revision}`} motion={picked} problems={problems} onConfirmed={async (next) => {
                  await hub.reload();
                  setMotion(next.id);
                  if (next.compat.usable && motionProblems(next).length === 0) setStep(2);
                }} />
              )}
              <div className="button-row">
                <Button icon={ArrowLeft} onClick={() => setStep(0)}>Voltar</Button>
                {!(picked && problems.length > 0) && (
                  <Button variant="primary" disabled={!picked} onClick={() => setStep(2)} data-testid="video-next-2">Continuar</Button>
                )}
                {!picked && <Why>Escolha um vídeo do banco ou suba um.</Why>}
              </div>
            </section>
          )}
          {at === 2 && chosen && picked && (
            <section className="guided-step" aria-label={STEPS[2]}>
              <h2 className="guided-step__title">3. Motor e gerar</h2>
              {!swaps.data ? (
                <p role="status">{swaps.error ? errorMessage(swaps.error) : "Carregando motores…"}</p>
              ) : (
                <fieldset className="influencer-route" data-testid="video-engines">
                  <legend className="field__label">Motor</legend>
                  {engines.map((e) => (
                    <label key={e.id} className={cx("influencer-rights__option", !e.enabled && "is-disabled")}>
                      <input type="radio" name="engine" value={e.id} checked={engine === e.id} disabled={!e.enabled} onChange={() => setEngine(e.id)} />{" "}
                      <strong>{ENGINE_LABELS[e.id] ?? e.id}</strong>
                      {!e.enabled && <span className="field__hint"> — desligado: falta a configuração no servidor</span>}
                      {e.enabled && e.paid && <span className="field__hint"> — pago: mostra o valor e só envia com o seu clique</span>}
                    </label>
                  ))}
                </fieldset>
              )}
              {engine === "flow_omni" && picked.checks.anonymous_person !== true && (
                <PublicFigureCheck key={`${picked.id}:${picked.revision}`} motion={picked} onChecked={() => hub.reload()} />
              )}
              <label className="field">
                <span className="field__label">Quem trocar no vídeo</span>
                <input value={replace} maxLength={1000} onChange={(e) => setReplace(e.target.value)} placeholder="ex.: a pessoa dançando no centro" data-testid="video-replace" />
              </label>
              {engine !== "flow_omni" && (
                <div className="field-row">
                  <label className="field field--narrow"><span className="field__label">Duração</span>
                    <select value={duration} onChange={(e) => setDuration(Number(e.target.value) as 5 | 10)}><option value={5}>5 s</option><option value={10}>10 s</option></select></label>
                  <label className="field field--narrow"><span className="field__label">Resolução</span>
                    <select value={resolution} onChange={(e) => setResolution(e.target.value as "480p" | "720p")}><option>480p</option><option>720p</option></select></label>
                </div>
              )}
              <label className="influencer-check">
                <input type="checkbox" checked={keepAudio} disabled={!picked.has_audio} onChange={(e) => setKeepAudio(e.target.checked)} /> Manter o áudio original
                {!picked.has_audio && <span className="field__hint"> (o vídeo não tem áudio)</span>}
              </label>
              {current?.paid && (
                price ? (
                  <Callout tone="info" title={priceLine(price)} testId="video-cost">
                    {seamLine(price.seams) && <p data-testid="video-seams">{seamLine(price.seams)}</p>}
                    {price.body_compatibility?.map((note, i) => <p key={i}><BodyNote note={note} /></p>)}
                    <p className="ws-meta-note">Triagem corporal provisória; aviso, não bloqueio. Confira a identidade no resultado.</p>
                    <p>O clique registra a sua confirmação deste valor e põe o pedido na fila da extensão. Nada é enviado antes.
                      {price.project_covers ? " Cabe no teto do projeto." : ` O teto do projeto não cobre: o clique autoriza ${cost(price)} só para este pedido; o teto do projeto não muda.`}</p>
                  </Callout>
                ) : (
                  <p role="status" data-testid="video-cost">{quote.error ? `Não foi possível calcular o valor: ${errorMessage(quote.error)}` : "Calculando o valor…"}</p>
                )
              )}
              <div className="button-row">
                <Button icon={ArrowLeft} onClick={() => setStep(1)}>Voltar</Button>
                <Button variant="primary" icon={Play} disabled={busy || goBlocked.length > 0 || (!!current?.paid && !price)} onClick={() => void generate()} data-testid="video-generate">
                  {!current?.paid ? "Gerar teste grátis" : price ? `Confirmar e enviar (${cost(price)})` : "Confirmar e enviar"}
                </Button>
                {goBlocked.length > 0 ? <Why>{`Falta: ${goBlocked.join(" ")}`}</Why> : current?.paid && !price ? <Why>Falta o valor calculado.</Why> : null}
              </div>
              {error && <Callout tone="error" title="Pedido não feito" role="alert"><p>{error} — <NavLink to={paths.influencer(chosen.project_id, chosen.entity_id)}>Conferir ficha e pedidos</NavLink> ou volte ao passo 2 para conferir o vídeo.</p></Callout>}
            </section>
          )}
        </div>
        <aside className="inf-summary" aria-label="Resumo">
          <h2>Resumo</h2>
          <dl>
            <dt>Quem</dt><dd>{chosen?.entity_name ?? "—"}</dd>
            <dt>Vídeo</dt><dd>{picked ? `${picked.title} · ${formatSeconds(trim)} s` : "—"}</dd>
            <dt>Motor</dt><dd>{at === 2 ? (ENGINE_LABELS[engine] ?? engine) : "—"}</dd>
          </dl>
          <p className="ws-meta-note">Nada é postado sozinho. O resultado volta para você aprovar.</p>
        </aside>
      </div>
    </div>
  );
} // prettier-ignore
