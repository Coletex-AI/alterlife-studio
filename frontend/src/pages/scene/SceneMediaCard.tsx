// Mídias efetivas de produção (Antigravity rev. 4): Quadro A, Quadro B e o vídeo da cena, cada um com a mídia que vale
// agora, a decisão (critérios, uso provisório com nota, rejeitar — a mesma revisão de resultado de sempre), o pacote,
// “Gerar no Flow” (abre a Fila; só “Iniciar” envia) e as tentativas no Flow: a ÚLTIMA de cada operação e, à parte, o
// histórico de ocorrências (falha antiga não trava a cena; Enter incerto nunca vira “nada enviado”). No fim, os textos
// integrais e o histórico dos pacotes desta cena.
import { Film, ImageIcon, ScrollText, Send, Video } from "lucide-react";
import { useState } from "react";
import { api, errorMessage, urls } from "../../api/client";
import type { AudioPolicy, ContinuationView, FlowExport, FlowExportMode, FlowOccurrence, FrameSlot, GenerationResult, PipelineScene, PipelineView, PromptView, SceneContinuation, TimelineClip, VideoMode } from "../../api/types";
import { useToast } from "../../components/feedback";
import { cx } from "../../components/ui";
import { useMutationGuard } from "../../lib/mutationGuard";
import { formatDateTime, formatSeconds } from "../../lib/time";
import { NavLink, paths, useNavigation } from "../../navigation";
import { ResultCard } from "../production/FlowSection";
import { IdentityCompare, useIdentitySheet } from "../production/IdentityCompare";
import { PRODUCTION, ResultImport } from "../pipeline/shared";
import { occurrenceTone, type SceneFlow, type Tone } from "../script/sceneInfo";
import { currentPack, scenePacks } from "./sceneLogic";

const VIDEO_BADGE: Record<PipelineScene["production"], [string, Tone]> = {
  sem_pacote: ["Sem pacote", "gray"],
  pacote_pronto: ["Pacote pronto", "warn"],
  pacote_desatualizado: ["Pacote desatualizado", "warn"],
  aguarda_quadro: ["Aguarda o Quadro A", "purple"],
  video_em_revisao: ["Em revisão", "warn"],
  video_provisorio: ["Uso provisório", "warn"],
  video_validado: ["Validado", "ok"],
};

function resultLine(r: GenerationResult) {
  const provisional = r.stages?.review.status === "provisorio";
  return (
    <p>
      Resultado <span className="mono">{r.id.slice(0, 8)}</span> · {r.original_name ?? "sem nome"} · {provisional ? "uso provisório" : r.status_label}
      {r.decided_by ? ` · decidido por ${r.decided_by}${r.decided_kind === "agent" ? " (agente)" : ""}` : ""}
      {r.decided_at ? ` em ${formatDateTime(r.decided_at)}` : ""}
      {r.export_code ? ` · pacote ${r.export_code}/${r.item_code}` : ""}
      {r.prompt_revision ? ` · roteiro rev. ${r.prompt_revision}` : ""}
      {r.decision_note ? ` · nota: ${r.decision_note}` : ""}
    </p>
  );
}

/** A última tentativa da operação e, à parte, as ocorrências históricas (consulta só de leitura, L4). */
function FlowAttempts({ operation, flow, testId }: { operation: FlowOccurrence["operation"]; flow: SceneFlow; testId: string }) {
  const last = flow.last.find((o) => o.operation === operation);
  const history = flow.history.filter((o) => o.operation === operation);
  if (!last && history.length === 0) return null;
  return (
    <div className="ws-occ" data-testid={testId}>
      {last && (
        <p data-testid={`${testId}-last`}>
          <span className={cx("ws-badge", `ws-badge--${occurrenceTone(last)}`)}>Última tentativa no Flow</span> {last.state_label}
          {last.may_have_spent && last.occurrence ? " · pode ter gastado crédito" : ""} · pacote {last.export_code}/{last.item_code}
          {last.prompt_revision ? `, roteiro rev. ${last.prompt_revision}` : ""} · tentativa {last.attempt_number} · {formatDateTime(last.updated_at)}
          {last.message && last.occurrence ? <span className="ws-meta-note"> — {last.message}</span> : null}
        </p>
      )}
      {history.length > 0 && (
        <details className="ws-fold" data-testid={`${testId}-history`}>
          <summary>
            <span>Ocorrências no Flow — histórico ({history.length})</span>
            <span className="ws-badge ws-badge--gray">não trava a cena</span>
          </summary>
          <div className="ws-fold__content">
            <ul>
              {history.map((o) => (
                <li key={o.attempt_id}>
                  <strong>{o.occurrence_label}</strong> — {formatDateTime(o.updated_at)} · pacote {o.export_code}/{o.item_code}
                  {o.prompt_revision ? `, roteiro rev. ${o.prompt_revision}` : ""} · tentativa {o.attempt_number}
                  {o.may_have_spent ? " · pode ter gastado crédito" : ""}
                  {o.message ? <span className="ws-meta-note"> — {o.message}</span> : null}
                </li>
              ))}
            </ul>
          </div>
        </details>
      )}
    </div>
  );
}

/** O quadro que vale agora ao lado da referência aprovada de cada personagem, com a conferência registrada (F2-24). */
function FrameIdentity({ result }: { result: GenerationResult }) {
  const { sheet, error } = useIdentitySheet(result.id, result.revision, true);
  return <IdentityCompare sheet={sheet} error={error} />;
}

function code(position: number | null) {
  return position ? `C${String(position).padStart(2, "0")}` : "C??";
}

/** F2-34: de onde veio o quadro de continuação (vídeo, instante e como foi escolhido). */
function ContinuationOrigin({ from }: { from: ContinuationView }) {
  const chosen = from.selection.chosen_frames_from_end;
  return (
    <p data-testid="scene-frame-continuation">
      <strong>Continuação de {code(from.source_position)}</strong>: último quadro nítido do vídeo{" "}
      <span className="mono">{from.source_result_id.slice(0, 8)}</span> em {formatSeconds(from.frame_time_us, 2)} s (
      {chosen === 0 ? "o último quadro" : `${chosen} quadro(s) antes do fim, o mais nítido dos últimos ${formatSeconds(from.selection.window_us, 1)} s`}) · sha256{" "}
      <span className="mono">{from.frame_sha256.slice(0, 12)}…</span>. O vídeo desta cena continua exatamente desta pose, sem corte.
      {!from.source_current && <span className="pipeline-warn"> O vídeo aprovado de {code(from.source_position)} mudou depois: continue de novo do vídeo novo.</span>}
    </p>
  );
}

function FrameCard({
  projectId,
  which,
  scene,
  exports,
  results,
  flow,
  mode,
  exportMode,
  continuedFrom,
  onChanged,
}: {
  projectId: string;
  which: FrameSlot;
  scene: PipelineScene;
  exports: FlowExport[];
  results: GenerationResult[];
  flow: SceneFlow;
  mode: VideoMode;
  exportMode: FlowExportMode | null;
  continuedFrom: ContinuationView | null;
  onChanged: () => void;
}) {
  const notify = useToast();
  const [busy, setBusy] = useState(false);
  const { guard, blocked } = useMutationGuard();
  const off = busy || blocked(["results", "exports"]);
  const [error, setError] = useState<string | null>(null);
  const isA = which === "inicio";
  const current = currentPack(exports, scene.block_id, "image", which);
  const mine = results.filter((r) => r.block_id === scene.block_id && r.frame === which).reverse();
  const approved = mine.find((r) => r.status === "approved");
  const toReview = mine.filter((r) => r.status === "needs_review" || r.stages?.review.status === "pendente" || r.stages?.review.status === "provisorio");
  const shown = approved ?? mine[0] ?? null;
  const provisional = approved?.stages?.review.status === "provisorio";
  const name = isA ? "Quadro A" : "Quadro B";
  const fromVideo = isA && continuedFrom && shown?.id === continuedFrom.frame_result_id ? continuedFrom : null;
  // Na continuação, o Fim é opcional também em Frames (o Início é o último quadro do vídeo anterior).
  const endOptional = !isA && !!continuedFrom;

  let title: string;
  let badge: [string, Tone];
  if (isA) {
    title = fromVideo ? `Quadro A (último quadro de ${code(fromVideo.source_position)} · continuação)` : "Quadro A (referência principal / início)";
    badge = approved ? [provisional ? "Aprovado (uso provisório)" : "Aprovado", "ok"] : mine.length ? [`Em revisão (${mine.length})`, "warn"] : current ? ["Pacote montado, não gerado", "gray"] : ["Não gerado", "gray"];
  } else if (approved) {
    title = mode === "Frames" ? `Quadro B (aprovado · ${endOptional ? "opcional na continuação" : "obrigatório em Frames"})` : "Quadro B (aprovado · sob demanda no próximo pacote)";
    badge = [provisional ? "Aprovado (uso provisório)" : "Aprovado", "ok"];
  } else {
    title = mode === "Frames" ? (endOptional ? "Quadro B (fim do movimento · opcional na continuação)" : "Quadro B (fim do movimento · obrigatório em Frames)") : "Quadro B (fim do movimento)";
    badge = mode === "Frames" ? (endOptional ? ["Opcional na continuação", "gray"] : ["Obrigatório em Frames", "purple"]) : ["Dispensável em Elementos", "gray"];
    if (mine.length) badge = [`Em revisão (${mine.length})`, mode === "Frames" && !endOptional ? "warn" : "gray"];
  }
  const last = flow.last.find((o) => o.operation === (isA ? "quadro_a" : "quadro_b"));
  const tone = approved ? "approved" : last?.occurrence === "falhou" ? "failed" : mine.length || (isA && !approved) || (mode === "Frames" && !approved && !endOptional) ? "pending" : null;

  async function build() {
    setBusy(true);
    setError(null);
    try {
      const pack = await guard(
        "createFlowExport",
        ["results", "exports"],
        () => api.createFlowExport(projectId, { media_kind: "image", block_ids: [scene.block_id], frame: which, ...(exportMode ? { mode: exportMode } : {}) }),
        scene.block_id,
      );
      notify(`Pacote ${pack.code} montado (${isA ? "quadro inicial" : "quadro final"}). Nada foi enviado.`, "success");
      onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className={cx("ws-media", tone && `ws-media--${tone}`)} data-testid={`scene-frame-${which}`} id={isA ? "cena-quadro" : undefined}>
      <div className="ws-media__head">
        <h3 className="ws-media__title">
          <ImageIcon aria-hidden="true" size={14} /> {title}
        </h3>
        <span className={cx("ws-badge", `ws-badge--${badge[1]}`)} data-testid={`scene-frame-${which}-badge`}>
          {badge[0]}
        </span>
      </div>
      {shown ? (
        <div className="ws-media__preview">
          <img src={urls.result(shown.id)} alt={`${name}: ${shown.original_name ?? "imagem gerada"}`} loading="lazy" />
        </div>
      ) : (
        <div className="ws-media__placeholder">
          {isA
            ? "Quadro A ainda não gerado: monte o pacote do quadro e gere na Fila do Flow (imagem não gasta créditos)."
            : mode === "Frames" && !endOptional
              ? "Quadro B pendente (obrigatório no modo Frames)."
              : endOptional
                ? "Quadro B — opcional na continuação: o vídeo parte do último quadro da cena anterior; o Fim só vai se um quadro final for aprovado."
                : "Quadro B — opcional — só para vídeo em Frames. No padrão Elementos, ele é dispensável/sob demanda."}
        </div>
      )}
      <div className="ws-media__meta">
        {shown ? resultLine(shown) : <p>
            {isA
              ? "A referência principal do vídeo (Elementos) e o Início em Frames."
              : mode === "Frames"
                ? "O Fim do movimento: obrigatório no modo Frames (aprovado antes de montar o pacote de vídeo)."
                : "Opcional — só para vídeo em Frames (o Fim do movimento)."}
          </p>}
        {fromVideo && <ContinuationOrigin from={fromVideo} />}
        {current && (
          <p>
            Pacote atual do quadro: <span className="mono">{current.pack.code}</span>, item {current.item.code} · roteiro rev. {current.item.prompt_revision}
          </p>
        )}
      </div>
      {shown && <FrameIdentity key={`${shown.id}:${shown.revision}`} result={shown} />}
      <div className="ws-media__actions">
        {current ? (
          <>
            <NavLink className="ws-btn ws-btn--primary ws-btn--sm" to={paths.queue(projectId, { packId: current.pack.id, itemCodes: [current.item.code] })}>
              <Send aria-hidden="true" size={12} /> Gerar {isA ? "o quadro inicial" : "o quadro final"} no Flow
            </NavLink>
            <button type="button" className="ws-btn ws-btn--outline ws-btn--sm" disabled={off} onClick={() => void build()}>
              Montar de novo
            </button>
          </>
        ) : (
          <button type="button" className="ws-btn ws-btn--outline ws-btn--sm" disabled={off} onClick={() => void build()}>
            Montar o pacote do {isA ? "quadro inicial" : "quadro final"}
          </button>
        )}
      </div>
      {current && (current.item.reference_warnings?.length ?? 0) > 0 && (
        <ul className="ws-occ pipeline-warn">
          {current.item.reference_warnings!.map((w) => (
            <li key={w}>{w}</li>
          ))}
        </ul>
      )}
      <FlowAttempts operation={isA ? "quadro_a" : "quadro_b"} flow={flow} testId={`scene-frame-${which}-flow`} />
      {mine.length > 0 && (
        <details className="ws-fold" open={toReview.length > 0 || undefined} data-testid={`scene-frame-${which}-results`}>
          <summary>
            <span>
              Tentativas importadas e decisão ({mine.length}){toReview.length ? ` — ${toReview.length} para revisar ou concluir` : ""}
            </span>
          </summary>
          <div className="ws-fold__content">
            <ul className="result-list">
              {mine.map((r) => (
                <ResultCard key={`${r.id}:${r.revision}`} result={r} exports={exports} onChanged={onChanged} compact />
              ))}
            </ul>
          </div>
        </details>
      )}
      {error && <p className="field-error">{error}</p>}
    </div>
  );
}

/** F2-34: “Continuar deste vídeo” — o último quadro nítido deste vídeo (escolhido pelo revisor) vira o quadro inicial
 * aprovado da cena seguinte: criada no roteiro autoral (mesmo elenco, cenário e aparências; Ação vazia) ou indicada.
 * Nada é gerado nem enviado. */
function ContinueFromVideo({
  projectId,
  scene,
  scenes,
  video,
  results,
  authored,
}: {
  projectId: string;
  scene: PipelineScene;
  scenes: PipelineScene[];
  video: GenerationResult;
  results: GenerationResult[];
  authored: boolean;
}) {
  const notify = useToast();
  const { navigate } = useNavigation();
  const { guard, blocked } = useMutationGuard();
  const others = scenes.filter((s) => s.block_id !== scene.block_id);
  const following = scenes[scenes.findIndex((s) => s.block_id === scene.block_id) + 1];
  const [target, setTarget] = useState<string>(authored ? "" : (following?.block_id ?? ""));
  const [replace, setReplace] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const targetHasStart = !!target && results.some((r) => r.block_id === target && r.frame === "inicio" && r.status === "approved");
  const ready = (authored || !!target) && (!targetHasStart || replace);

  async function run() {
    setBusy(true);
    setError(null);
    try {
      const out = await guard(
        "continueFromVideo",
        ["results", "exports"],
        () => api.continueFromVideo(video.id, { expected_revision: video.revision, ...(target ? { target_block_id: target, replace: targetHasStart && replace } : {}) }),
        scene.block_id,
      );
      notify(out.message, "success");
      for (const warning of out.warnings) notify(warning, "info");
      void navigate(paths.scene(projectId, out.continuation.block_id));
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="ws-occ" data-testid="scene-continue">
      <p className="ws-meta-note">
        <strong>Continuar deste vídeo</strong>: o quadro mais nítido dos últimos 0,5 s vira o quadro inicial aprovado da cena que continua (o vídeo dela
        começa exatamente desta pose, sem corte). Nada é gerado.
      </p>
      <label className="field field--inline">
        <span>Cena que continua</span>
        <select aria-label="Cena que continua deste vídeo" value={target} onChange={(e) => { setTarget(e.target.value); setReplace(false); }}>
          {authored && <option value="">Criar a cena seguinte no roteiro autoral (mesmo elenco, cenário e aparências; Ação vazia)</option>}
          {!authored && !target && <option value="">Escolha a cena</option>}
          {others.map((s) => (
            <option key={s.block_id} value={s.block_id}>
              Usar a cena {String(s.position).padStart(2, "0")} · {s.production_title ?? s.title}
            </option>
          ))}
        </select>
      </label>
      {targetHasStart && (
        <label className="checkbox-row">
          <input type="checkbox" checked={replace} onChange={(e) => setReplace(e.target.checked)} /> A cena indicada já tem quadro inicial aprovado: trocar pelo
          último quadro deste vídeo (o anterior vira substituído)
        </label>
      )}
      <button type="button" className="ws-btn ws-btn--outline ws-btn--sm" disabled={busy || !ready || blocked(["results", "exports"])} data-testid="scene-continue-run" onClick={() => void run()}>
        Continuar deste vídeo
      </button>
      {error && <p className="field-error">{error}</p>}
    </div>
  );
}

export function SceneMediaCard({
  projectId,
  scene,
  data,
  prompt,
  exports,
  results,
  flow,
  mode,
  clip,
  castIds,
  onChanged,
  continuation = null,
  authored = false,
}: {
  projectId: string;
  scene: PipelineScene;
  data: PipelineView;
  /** Elenco da cena: a importação aceita imagens deles (além do vídeo e dos quadros). */
  castIds: string[];
  prompt: PromptView | null;
  exports: FlowExport[];
  results: GenerationResult[];
  flow: SceneFlow;
  mode: VideoMode;
  clip: TimelineClip | undefined;
  onChanged: () => void;
  /** F2-34: de onde esta cena continua, quem continua dela e a corrente (null = sem continuação ou sem leitura). */
  continuation?: SceneContinuation | null;
  /** Obra autoral: “continuar deste vídeo” pode criar a cena seguinte no roteiro autoral. */
  authored?: boolean;
}) {
  const notify = useToast();
  const [busy, setBusy] = useState(false);
  const { guard, blocked } = useMutationGuard();
  const [error, setError] = useState<string | null>(null);
  const exportMode = (data.export_defaults.mode as FlowExportMode | null) ?? null;
  const videos = results.filter((r) => r.block_id === scene.block_id && !r.frame).reverse();
  const shownVideo = videos.find((r) => r.status === "approved") ?? videos[0] ?? null;
  const startFrame = results.find((r) => r.block_id === scene.block_id && r.frame === "inicio" && r.status === "approved");
  const endFrame = results.find((r) => r.block_id === scene.block_id && r.frame === "fim" && r.status === "approved");
  const videoPack = currentPack(exports, scene.block_id, "video", null);
  const packs = scenePacks(exports, scene.block_id);
  const framePacks = (["inicio", "fim"] as FrameSlot[]).map((w) => ({ which: w, current: currentPack(exports, scene.block_id, "image", w) }));
  const videoLast = flow.last.find((o) => o.operation === "video");
  const [label, tone] = VIDEO_BADGE[scene.production];
  const continuedFrom = continuation?.continues_from?.active ? continuation.continues_from : null;
  // Frames: o Fim é obrigatório, menos na continuação (o Início é o último quadro do vídeo anterior).
  const canBuild = !!startFrame && (mode === "Elementos" || !!endFrame || !!continuedFrom);

  async function buildVideo() {
    setBusy(true);
    setError(null);
    try {
      const pack = await guard(
        "createFlowExport",
        ["results", "exports"],
        () =>
          api.createFlowExport(projectId, {
            media_kind: "video",
            block_ids: [scene.block_id],
            video_mode: mode,
            ...(data.export_defaults.model ? { model: data.export_defaults.model } : {}),
            ...(exportMode ? { mode: exportMode } : {}),
          }),
        scene.block_id,
      );
      notify(`Pacote de vídeo ${pack.code} montado em ${mode}. Nada foi enviado.`, "success");
      onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  async function setAudio(policy: AudioPolicy) {
    try {
      await guard("setTimelineAudio", ["timeline"], () => api.setTimelineAudio(projectId, scene.block_id, policy), scene.block_id);
      onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
    }
  }

  return (
    <section className="ws-card" data-testid="scene-media" aria-labelledby="cena-midias">
      <h2 className="ws-card__title" id="cena-midias">
        <span>
          <Film aria-hidden="true" size={16} /> Mídias efetivas de produção
        </span>
        <span className={cx("ws-badge", `ws-badge--${tone}`)}>{label}</span>
      </h2>

      <div data-testid="scene-frames">
        <FrameCard projectId={projectId} which="inicio" scene={scene} exports={exports} results={results} flow={flow} mode={mode} exportMode={exportMode} continuedFrom={continuedFrom} onChanged={onChanged} />
        <FrameCard projectId={projectId} which="fim" scene={scene} exports={exports} results={results} flow={flow} mode={mode} exportMode={exportMode} continuedFrom={continuedFrom} onChanged={onChanged} />
      </div>

      <div
        className={cx("ws-media", scene.production === "video_validado" ? "ws-media--approved" : videoLast && occurrenceTone(videoLast) === "danger" ? "ws-media--failed" : videoLast?.occurrence || videos.length ? "ws-media--pending" : null)}
        id="cena-video"
        data-testid="scene-video"
      >
        <div className="ws-media__head">
          <h3 className="ws-media__title">
            <Video aria-hidden="true" size={14} /> Vídeo gerado no Flow
          </h3>
          <span className={cx("ws-badge", `ws-badge--${tone}`)}>{label}</span>
        </div>
        {shownVideo ? (
          <div className="ws-media__preview">
            <video src={urls.result(shownVideo.id)} controls preload="metadata" aria-label={`Vídeo da cena: ${shownVideo.original_name ?? "resultado"}`} style={{ width: "100%" }} />
          </div>
        ) : (
          <div className="ws-media__placeholder">
            {!startFrame ? "Aguardando a aprovação do Quadro A para liberar o pacote de vídeo." : "Nenhum vídeo importado para esta cena ainda."}
          </div>
        )}
        <div className="ws-media__meta">
          <p data-testid="scene-production">
            <strong>{PRODUCTION[scene.production]}</strong>
            {scene.package && (
              <>
                {" "}
                · pacote <span className="mono">{scene.package.code}</span>, item {scene.package.item_code}{" "}
                <a className="ws-btn ws-btn--outline ws-btn--sm" href={urls.flowPackage(scene.package.export_id)} download>
                  Baixar o pacote
                </a>
              </>
            )}
          </p>
          {shownVideo && resultLine(shownVideo)}
        </div>
        <div className="ws-media__actions" data-testid="scene-video-flow">
          {!startFrame ? (
            <span className="ws-meta-note">Vídeo no Flow ({mode}): aprove antes o Quadro A, acima — ele é a referência principal do vídeo.</span>
          ) : !videoPack ? (
            <span className="ws-meta-note">Quadro A aprovado. Falta o pacote de vídeo atual desta cena.</span>
          ) : (
            <>
              <NavLink className="ws-btn ws-btn--primary ws-btn--sm" to={paths.queue(projectId, { packId: videoPack.pack.id, itemCodes: [videoPack.item.code] })}>
                <Send aria-hidden="true" size={12} /> Gerar vídeo no Flow ({videoPack.pack.video_mode ?? "modo não registrado"})
              </NavLink>
              <span className="ws-meta-note">
                Pacote <span className="mono">{videoPack.pack.code}</span>. Na fila: modelo e duração, com o custo da tabela antes de criar.
              </span>
            </>
          )}
          {startFrame && prompt && (
            <button
              type="button"
              className="ws-btn ws-btn--outline ws-btn--sm"
              disabled={busy || !canBuild || blocked(["results", "exports"])}
              title={canBuild ? `Monta um pacote de vídeo novo só desta cena, em ${mode}. Nada é enviado.` : "Frames precisa do Quadro B aprovado."}
              data-testid="scene-video-build"
              onClick={() => void buildVideo()}
            >
              {videoPack ? `Montar novo pacote de vídeo (${mode})` : `Montar o pacote de vídeo (${mode})`}
            </button>
          )}
          {mode === "Frames" && startFrame && !endFrame && !continuedFrom && <span className="ws-meta-note">Frames precisa do Quadro B aprovado.</span>}
        </div>
        {shownVideo?.status === "approved" && (
          <ContinueFromVideo projectId={projectId} scene={scene} scenes={data.scenes} video={shownVideo} results={results} authored={authored} />
        )}
        {(continuation?.continued_by.length ?? 0) > 0 && (
          <p className="ws-meta-note" data-testid="scene-continued-by">
            Continuam deste vídeo:{" "}
            {continuation!.continued_by.map((c, n) => (
              <span key={c.id}>
                {n > 0 ? ", " : ""}
                <NavLink to={paths.scene(projectId, c.block_id)}>
                  {code(c.block_position)} · {c.block_title}
                </NavLink>{" "}
                ({c.join.label} na montagem)
              </span>
            ))}
          </p>
        )}
        <FlowAttempts operation="video" flow={flow} testId="scene-video-occurrences" />
        {videos.length > 0 ? (
          <details className="ws-fold" open={videos.some((r) => r.status === "needs_review" || r.stages?.review.status === "provisorio") || undefined} data-testid="scene-video-results">
            <summary>
              <span>Vídeos importados e decisão ({videos.length})</span>
            </summary>
            <div className="ws-fold__content">
              <ul className="result-list">
                {videos.map((r) => (
                  <ResultCard key={`${r.id}:${r.revision}`} result={r} exports={exports} onChanged={onChanged} compact />
                ))}
              </ul>
            </div>
          </details>
        ) : (
          <p className="ws-meta-note">Nenhum vídeo importado para esta cena. Importe abaixo (o nome com o prefixo do item, ou escolha o item).</p>
        )}
        {clip?.has_generated_audio && (
          <div className="ws-occ scene-audio" data-testid="scene-audio">
            <label className="field field--inline">
              <span>Áudio na montagem</span>
              <select aria-label="Áudio desta cena na montagem" value={clip.audio_policy} disabled={blocked(["timeline"])} onChange={(e) => void setAudio(e.target.value as AudioPolicy)}>
                <option value="preserve">Preservar o áudio aprovado (no lugar do original)</option>
                <option value="mute">Mudo (fica o áudio original)</option>
                <option value="generated">Somar ao original (risco de dupla voz)</option>
              </select>
            </label>
            <span className="ws-meta-note">
              {" "}
              {clip.audio_policy_is_default ? "padrão" : "escolha"}: {clip.audio_policy_reason}
              {clip.audio_origin && ` · origem: ${clip.audio_origin} · tratamento: ${clip.audio_treatment ?? "desconhecido"}`}
            </span>
          </div>
        )}
        {error && <p className="field-error">{error}</p>}
      </div>

      <div className="scene-import" data-testid="scene-import">
        <ResultImport projectId={projectId} data={data} onChanged={onChanged} label="Importar imagem, vídeo ou recibo desta cena" only={{ blockId: scene.block_id, entityIds: castIds }} />
      </div>

      <details className="ws-fold" data-testid="scene-texts">
        <summary>
          <span>
            <ScrollText aria-hidden="true" size={13} /> Textos integrais e histórico de pacotes
          </span>
          <span className="ws-badge ws-badge--gray">Auditável</span>
        </summary>
        <div className="ws-fold__content">
          {prompt && (
            <div data-testid="scene-final-text">
              <h4>
                1. Texto completo do roteiro de produção (revisão {prompt.revision}, {prompt.text.length} caracteres)
              </h4>
              <pre className="ws-code">{prompt.text}</pre>
            </div>
          )}
          <h4>2. Texto do pacote de vídeo atual{videoPack ? ` (${videoPack.pack.code}/${videoPack.item.code}, ${videoPack.pack.video_mode ?? "modo não registrado"}, ${videoPack.item.text.length} caracteres)` : ""}</h4>
          {videoPack ? (
            <div data-testid="scene-video-package">
              {(videoPack.item.pinned_frames ?? []).map((pin) => (
                <p key={pin.role} className="ws-meta-note" data-testid="scene-video-pinned">
                  Quadro {pin.role === "inicio" ? "inicial" : "final"} fixado: pacote {pin.export_code}/{pin.item_code} · {pin.review ?? pin.decision}
                  {pin.decided_by ? ` por ${pin.decided_by}` : ""}
                </p>
              ))}
              {(videoPack.item.text_changes ?? []).length > 0 && (
                <ul className="ws-meta-note" data-testid="scene-video-text-changes">
                  {videoPack.item.text_changes!.map((c) => (
                    <li key={c}>{c}</li>
                  ))}
                </ul>
              )}
              <pre className="ws-code" data-testid="scene-video-text">
                {videoPack.item.text}
              </pre>
            </div>
          ) : (
            <p className="ws-meta-note">Sem pacote de vídeo atual desta cena.</p>
          )}
          {framePacks.map(({ which, current }) => (
            <div key={which}>
              <h4>
                {which === "inicio" ? "3. Texto do pacote do Quadro A" : "4. Texto do pacote do Quadro B"}
                {current ? ` (${current.pack.code}/${current.item.code}, ${current.item.text.length} caracteres)` : ""}
              </h4>
              {current ? (
                <pre className="ws-code" data-testid={`scene-frame-text-${which}`}>
                  {current.item.text}
                </pre>
              ) : (
                <p className="ws-meta-note">Sem pacote atual deste quadro.</p>
              )}
            </div>
          ))}
          <h4>5. Pacotes exportados com esta cena ({packs.length})</h4>
          {packs.length ? (
            <div style={{ overflowX: "auto" }}>
              <table className="ws-mini-table" data-testid="scene-packages">
                <thead>
                  <tr>
                    <th>Código</th>
                    <th>Tipo</th>
                    <th>Rev. roteiro</th>
                    <th>Data</th>
                    <th>Situação</th>
                    <th>Arquivo</th>
                  </tr>
                </thead>
                <tbody>
                  {packs.map(({ pack, item }) => (
                    <tr key={`${pack.id}:${item.code}`}>
                      <td className="mono">
                        {pack.code}/{item.code}
                      </td>
                      <td>
                        {pack.media_kind === "video" ? `vídeo${pack.video_mode ? ` (${pack.video_mode})` : ""}` : pack.frame === "inicio" ? "quadro A" : pack.frame === "fim" ? "quadro B" : "imagem"}
                      </td>
                      <td>{item.prompt_revision}</td>
                      <td>{formatDateTime(pack.created_at)}</td>
                      <td>{pack.superseded_by ? `substituído por ${pack.superseded_by_code ?? "outro"}` : item.stale_reason ? `desatualizado: ${item.stale_reason}` : "atual"}</td>
                      <td>
                        <a href={urls.flowPackage(pack.id)} download>
                          baixar
                        </a>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="ws-meta-note">Nenhum pacote exportado com esta cena.</p>
          )}
        </div>
      </details>
    </section>
  );
}
