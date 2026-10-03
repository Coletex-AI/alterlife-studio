// "Ajustar início e fim" de um bloco: área dedicada com o vídeo ao lado. Mostra os vizinhos, os frames e as falas
// perto de cada limite e o efeito de salvar. Abrir não altera nada; salvar usa a mesma edição do bloco (nova
// revisão, vizinho ajustado, sem lacuna). Limite do bloco, tempo da fala e frame de referência são coisas separadas.
import { ChevronLeft, ChevronRight, ChevronsLeft, ChevronsRight, Crosshair, Headphones, Info, Lock, Save, Scissors, StepBack, StepForward, X } from "lucide-react";
import { useEffect, useId, useMemo, useState } from "react";
import { api, ApiError, errorMessage, urls } from "../api/client";
import type { AnalysisBoundaryView, BlockView, SegmentView, Workspace } from "../api/types";
import { boundaryEffects, cutEvidenceAt, describeRelation, framesBetween, framesNear, speechNear, speechOwnerText, speechRelation } from "../lib/boundaries";
import { formatRange, formatSeconds, formatSecondsInput, parseTimeToUs } from "../lib/time";
import { useResource } from "../lib/useResource";
import { useToast } from "./feedback";
import { usePlayer } from "./player";
import { StatusBadge } from "./ReviewStatus";
import { Button, Callout, cx } from "./ui";

const pad = (n: number) => String(n).padStart(2, "0");
/** O que se sabe dos tempos da fala (nada aqui valida por áudio). */
const SPEECH_STATE: Record<string, string> = {
  needs_review: "tempos automáticos, sem revisão",
  draft: "editada no estúdio, ainda sem aprovação",
  approved: "aprovada no estúdio",
  stale: "editada depois da aprovação",
  rejected: "rejeitada",
};
const precise = (us: number) => `${formatSeconds(us, 3)} s`;

/** Duração de um quadro a partir do "fps" do vídeo ("30", "30000/1001"); 1/30 s quando não se sabe. */
export function frameDurationUs(fps: string | null | undefined): { us: number; known: boolean } {
  const match = /^(\d+(?:\.\d+)?)(?:\/(\d+(?:\.\d+)?))?$/.exec((fps ?? "").trim());
  const value = match ? Number(match[1]) / Number(match[2] ?? 1) : NaN;
  if (!Number.isFinite(value) || value < 1 || value > 240) return { us: Math.round(1_000_000 / 30), known: false };
  return { us: Math.round(1_000_000 / value), known: true };
}

interface Props {
  workspace: Workspace;
  block: BlockView;
  onClose: () => void;
  onSaved: () => Promise<void>;
  onOpenSegment: (segmentId: string) => void;
  onDirtyChange: (dirty: boolean) => void;
}

export function BoundaryEditor({ workspace, block, onClose, onSaved, onOpenSegment, onDirtyChange }: Props) {
  const player = usePlayer();
  const notify = useToast();
  const index = workspace.blocks.findIndex((b) => b.id === block.id);
  const previous = index > 0 ? workspace.blocks[index - 1] : undefined;
  const next = workspace.blocks[index + 1];
  const [start, setStart] = useState(formatSecondsInput(block.source_start_us));
  const [end, setEnd] = useState(formatSecondsInput(block.source_end_us));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const adaptation = useResource(() => api.adaptation(workspace.project.id), `${workspace.project.id}:adaptacao`);
  const promptStates = useMemo(
    () => new Map((adaptation.data ?? []).map((item) => [item.block_id, item.prompt_state ?? null])),
    [adaptation.data],
  );
  const original = workspace.media.find((m) => m.role === "original");
  const frame = frameDurationUs(original?.fps);
  // Evidência da análise mais recente do vídeo (cortes de imagem e por que o limite ficou onde está).
  const analysis = useResource(async () => {
    const runs = (await api.listAnalyses(workspace.project.id)).filter((r) => !original || r.source_media_id === original.id);
    const latest = [...runs].sort((a, b) => b.created_at.localeCompare(a.created_at))[0];
    return latest ? (await api.getAnalysis(latest.id)).boundaries : [];
  }, `${workspace.project.id}:limites-da-analise`);
  const analysisBoundaries = analysis.data ?? [];

  const startUs = parseTimeToUs(start);
  const endUs = parseTimeToUs(end);
  const parseErrors = [
    startUs === null ? "Início: use segundos, ex.: 5,5 ou 0:05,5." : null,
    endUs === null ? "Fim: use segundos, ex.: 16,5 ou 0:16,5." : null,
  ].filter((m): m is string => m !== null);
  const result =
    startUs !== null && endUs !== null
      ? boundaryEffects(workspace.blocks, block, { startUs, endUs }, promptStates)
      : { errors: [], effects: [], stale: [], changed: false };
  const errors = [...parseErrors, ...result.errors];
  const dirty = start !== formatSecondsInput(block.source_start_us) || end !== formatSecondsInput(block.source_end_us);
  useEffect(() => onDirtyChange(dirty), [dirty, onDirtyChange]);
  useEffect(() => () => onDirtyChange(false), [onDirtyChange]);

  async function save() {
    if (startUs === null || endUs === null || errors.length > 0 || !result.changed) return;
    setBusy(true);
    setError(null);
    try {
      const patch: { source_start_us?: number; source_end_us?: number } = {};
      if (startUs !== block.source_start_us) patch.source_start_us = startUs;
      if (endUs !== block.source_end_us) patch.source_end_us = endUs;
      const saved = await api.updateBlock(block.id, block.revision, patch);
      notify(`Limites do bloco ${pad(block.position)} salvos na revisão ${saved.revision}.`);
      onDirtyChange(false);
      await onSaved();
      onClose();
    } catch (failure) {
      setError(failure instanceof ApiError && failure.isConflict ? `${failure.message} Feche e recarregue o bloco.` : errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  const chosenFrames = block.frame_asset_ids
    .map((id) => workspace.frames.find((f) => f.id === id))
    .filter((f): f is NonNullable<typeof f> => f !== undefined);

  return (
    <section className="boundary-editor" aria-label={`Ajustar início e fim do bloco ${pad(block.position)}`}>
      <header className="boundary-editor__head">
        <div>
          <p className="eyebrow">Bloco {pad(block.position)} · revisão {block.revision}</p>
          <h3 className="boundary-editor__title">Ajustar início e fim</h3>
        </div>
        <Button variant="ghost" icon={X} onClick={onClose}>
          Fechar
        </Button>
      </header>
      <p className="muted small">
        Use o vídeo ao lado: busque, ouça em volta do limite e escolha o instante. Abrir este painel não muda nada; só “Salvar limites”
        cria uma revisão nova.
      </p>

      <ol className="boundary-blocks" aria-label="Bloco anterior, atual e seguinte">
        {[previous, block, next].map((item, i) =>
          item ? (
            <li key={item.id} className={cx("boundary-blocks__item", item.id === block.id && "is-current")}>
              <span className="mono small">Bloco {pad(item.position)}</span>
              <strong>{item.title}</strong>
              <span className="mono small muted">{formatRange(item.source_start_us, item.source_end_us)}</span>
              <StatusBadge state={item.review.state} compact />
            </li>
          ) : (
            <li key={i === 0 ? "inicio" : "fim"} className="boundary-blocks__item boundary-blocks__item--edge">
              <span className="small muted">{i === 0 ? "Começo do vídeo" : "Fim do vídeo"}</span>
            </li>
          ),
        )}
      </ol>

      <div className="boundary-limits">
        <LimitPanel
          kind="start"
          block={block}
          analysisBoundaries={analysisBoundaries}
          locked={!previous}
          neighbor={previous}
          value={start}
          savedUs={block.source_start_us}
          draftUs={startUs}
          onChange={setStart}
          workspace={workspace}
          frameUs={frame.us}
          frameKnown={frame.known}
          onOpenSegment={onOpenSegment}
        />
        <LimitPanel
          kind="end"
          block={block}
          analysisBoundaries={analysisBoundaries}
          locked={!next}
          neighbor={next}
          value={end}
          savedUs={block.source_end_us}
          draftUs={endUs}
          onChange={setEnd}
          workspace={workspace}
          frameUs={frame.us}
          frameKnown={frame.known}
          onOpenSegment={onOpenSegment}
        />
      </div>

      <section className="boundary-reference" aria-label="Frame de referência escolhido">
        <h4>Frame de referência escolhido</h4>
        <p className="muted small">
          É o frame que representa o bloco; não muda junto com o limite. Numa transição gradual o começo pode ter imagens misturadas:
          escolha um frame nítido mais para dentro do bloco em “Frame de referência”, abaixo, sem mover o início.
        </p>
        {chosenFrames.length === 0 ? (
          <p className="small">Nenhum frame escolhido.</p>
        ) : (
          <ul className="boundary-frames">
            {chosenFrames.map((f) => (
              <li key={f.id}>
                <button type="button" className="boundary-frame" onClick={() => player.seekTo(f.time_us)} title="Levar o vídeo a este frame">
                  {f.availability === "available" ? <img src={urls.asset(f.id)} alt="" /> : <span className="frames__missing">ausente</span>}
                  <span className="mono small">{formatSeconds(f.time_us)} s</span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>

      {(result.changed || errors.length > 0) && (
        <Callout tone={errors.length > 0 ? "error" : "warning"} title={errors.length > 0 ? "Ainda não dá para salvar:" : "Ao salvar:"} testId="boundary-effects">
          <ul>
            {(errors.length > 0 ? errors : [...result.effects, ...result.stale]).map((line) => (
              <li key={line}>{line}</li>
            ))}
            {errors.length === 0 && (
              <li>As falas não mudam: continuam uma fala só cada uma; as listras são recalculadas pelos tempos novos.</li>
            )}
          </ul>
        </Callout>
      )}
      {error && (
        <Callout tone="error" role="alert">
          <p>{error}</p>
        </Callout>
      )}
      <div className="button-row">
        <Button variant="primary" icon={Save} disabled={busy || !result.changed || errors.length > 0} onClick={() => void save()}>
          Salvar limites
        </Button>
        <Button
          variant="ghost"
          disabled={!dirty}
          onClick={() => {
            setStart(formatSecondsInput(block.source_start_us));
            setEnd(formatSecondsInput(block.source_end_us));
          }}
        >
          Descartar
        </Button>
      </div>
    </section>
  );
}

// ------------------------------------------------------------------ um limite

function LimitPanel({
  kind,
  block,
  analysisBoundaries,
  locked,
  neighbor,
  value,
  savedUs,
  draftUs,
  onChange,
  workspace,
  frameUs,
  frameKnown,
  onOpenSegment,
}: {
  kind: "start" | "end";
  block: BlockView;
  analysisBoundaries: AnalysisBoundaryView[];
  locked: boolean;
  neighbor?: BlockView;
  value: string;
  savedUs: number;
  draftUs: number | null;
  onChange: (value: string) => void;
  workspace: Workspace;
  frameUs: number;
  frameKnown: boolean;
  onOpenSegment: (segmentId: string) => void;
}) {
  const player = usePlayer();
  const inputId = useId();
  const title = kind === "start" ? "Início" : "Fim";
  const limitUs = draftUs ?? savedUs;
  const near = framesNear(workspace.frames, limitUs);
  const cut = locked ? null : cutEvidenceAt(analysisBoundaries, savedUs);
  // Frames entre o limite salvo e o corte de imagem mostram o plano do outro lado do limite.
  const otherShot = (timeUs: number): BlockView | null => {
    if (!cut || !neighbor) return null;
    const left = kind === "start" ? neighbor : block;
    const right = kind === "start" ? block : neighbor;
    if (cut.cutUs > savedUs && timeUs >= savedUs && timeUs < cut.cutUs) return left;
    if (cut.cutUs < savedUs && timeUs >= cut.cutUs && timeUs < savedUs) return right;
    return null;
  };
  const speech: SegmentView[] = speechNear(workspace.segments, limitUs);
  const duration = workspace.project.duration_us ?? 0;
  const seek = (us: number) => player.seekTo(Math.min(Math.max(0, us), duration || us));

  if (locked) {
    return (
      <section className="limit limit--locked" aria-label={`${title} do bloco`}>
        <h4>
          <Lock aria-hidden="true" size={14} strokeWidth={2} /> {title}: {precise(savedUs)}
        </h4>
        <p className="muted small">
          {kind === "start" ? "O primeiro bloco começa sempre no começo do vídeo." : "O último bloco termina sempre no fim do vídeo."} Para separar
          {kind === "start" ? " o começo" : " o final"}, divida o bloco.
        </p>
      </section>
    );
  }

  const moved = draftUs !== null && draftUs !== savedUs;
  return (
    <section className={cx("limit", moved && "is-moved")} aria-label={`${title} do bloco — limite com o bloco ${pad(neighbor!.position)}`}>
      <h4>
        {title} — limite com o bloco {pad(neighbor!.position)}
      </h4>
      <p className="limit__saved small">
        Salvo: <span className="mono">{precise(savedUs)}</span>
        {moved && (
          <>
            {" "}
            → novo: <span className="mono">{precise(draftUs!)}</span>
          </>
        )}
      </p>
      <div className="field">
        <label className="field__label" htmlFor={inputId}>
          {title} (s)
        </label>
        <div className="input-group">
          <input id={inputId} className="mono" value={value} onChange={(e) => onChange(e.target.value)} inputMode="decimal" />
          <button type="button" className="input-group__btn" onClick={() => onChange(formatSecondsInput(Math.round(player.currentUs / 1000) * 1000))}>
            <Crosshair aria-hidden="true" size={14} strokeWidth={2} />
            Usar este instante ({precise(Math.round(player.currentUs / 1000) * 1000)})
          </button>
        </div>
      </div>

      <div className="limit__controls" role="group" aria-label={`Buscar perto do ${title.toLowerCase()}`}>
        <Button size="sm" onClick={() => seek(limitUs)}>
          Ir ao limite
        </Button>
        <Button size="sm" variant="ghost" icon={ChevronsLeft} onClick={() => seek(player.currentUs - 1_000_000)} aria-label="Voltar 1 segundo">
          1 s
        </Button>
        <Button size="sm" variant="ghost" icon={ChevronLeft} onClick={() => seek(player.currentUs - 100_000)} aria-label="Voltar 0,1 segundo">
          0,1 s
        </Button>
        <Button size="sm" variant="ghost" icon={StepBack} onClick={() => seek(player.currentUs - frameUs)} aria-label="Voltar cerca de 1 quadro">
          1 quadro
        </Button>
        <Button size="sm" variant="ghost" icon={StepForward} onClick={() => seek(player.currentUs + frameUs)} aria-label="Avançar cerca de 1 quadro">
          1 quadro
        </Button>
        <Button size="sm" variant="ghost" icon={ChevronRight} onClick={() => seek(player.currentUs + 100_000)} aria-label="Avançar 0,1 segundo">
          0,1 s
        </Button>
        <Button size="sm" variant="ghost" icon={ChevronsRight} onClick={() => seek(player.currentUs + 1_000_000)} aria-label="Avançar 1 segundo">
          1 s
        </Button>
        <Button
          size="sm"
          icon={Headphones}
          onClick={() => player.playRange(Math.max(0, limitUs - 1_500_000), Math.min(duration || limitUs + 1_500_000, limitUs + 1_500_000), `em volta do ${title.toLowerCase()}`)}
        >
          Ouvir em volta (±1,5 s)
        </Button>
      </div>
      <p className="limit__now small" data-testid={`limit-now-${kind}`}>
        Vídeo em <span className="mono">{precise(player.currentUs)}</span>
        {player.frameUs !== null && (
          <>
            {" "}
            · quadro exibido em <span className="mono">{precise(player.frameUs)}</span>
          </>
        )}
        <span className="muted">
          {" "}
          · “1 quadro” ≈ {formatSeconds(frameUs, 3)} s{frameKnown ? "" : " (taxa do vídeo desconhecida)"}; o navegador pode parar no quadro mais
          próximo — confira o tempo exibido.
        </span>
      </p>

      <CutEvidencePanel
        evidence={cut}
        savedUs={savedUs}
        left={kind === "start" ? neighbor! : block}
        right={kind === "start" ? block : neighbor!}
        workspace={workspace}
        onUse={(us) => onChange(formatSecondsInput(us))}
      />

      <div className="limit__frames" aria-label={`Frames perto do ${title.toLowerCase()}`}>
        {[...near.before.map((f) => ({ f, side: "antes" })), ...near.after.map((f) => ({ f, side: "depois" }))].map(({ f, side }) => (
          <button key={f.id} type="button" className={cx("boundary-frame", side === "depois" && "is-after")} onClick={() => seek(f.time_us)} title="Levar o vídeo a este frame">
            {f.availability === "available" ? <img src={urls.asset(f.id)} alt="" loading="lazy" /> : <span className="frames__missing">ausente</span>}
            <span className="mono small">{formatSeconds(f.time_us)} s</span>
            <span className="small muted">{side} do limite</span>
            {otherShot(f.time_us) && (
              <span className="small story-proposal__warn" data-testid="frame-other-shot">
                plano do bloco {pad(otherShot(f.time_us)!.position)}
              </span>
            )}
          </button>
        ))}
      </div>
      <p className="muted small">
        <Info aria-hidden="true" size={13} strokeWidth={2} /> Perto de um limite pode haver imagens misturadas (transição gradual). O instante
        do limite é uma escolha sua; frames são observações do vídeo, não imagens-âncora.
      </p>

      <div className="limit__speech">
        <h5>Falas perto deste limite</h5>
        {speech.length === 0 ? (
          <p className="muted small">Nenhuma fala registrada a até 3 s do limite.</p>
        ) : (
          <ul>
            {speech.map((segment) => {
              const relation = speechRelation(segment, limitUs);
              return (
                <li key={segment.id} className={cx("limit-speech", relation.kind === "crosses" && "is-crossing")}>
                  <div className="limit-speech__head">
                    <span className="mono small">Fala {pad(segment.position)} · {formatRange(segment.start_us, segment.end_us)}</span>
                    <StatusBadge state={segment.review.state} feminine compact />
                    <span className="small muted">{SPEECH_STATE[segment.review.state]}</span>
                  </div>
                  <p className="limit-speech__text">“{segment.text}”</p>
                  <p className="small">{describeRelation(relation, limitUs)}</p>
                  {neighbor && relation.kind === "crosses" && (
                    <p className="small muted" data-testid="speech-owner">
                      {speechOwnerText(segment, kind === "start" ? neighbor : block, kind === "start" ? block : neighbor, limitUs)}
                    </p>
                  )}
                  <div className="button-row">
                    <Button size="sm" variant="ghost" icon={Headphones} onClick={() => player.playRange(segment.start_us, segment.end_us, `fala ${pad(segment.position)}`)}>
                      Ouvir a fala
                    </Button>
                    <button type="button" className="link-button" onClick={() => onOpenSegment(segment.id)}>
                      Revisar início e fim desta fala
                    </button>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </div>
    </section>
  );
}

// ------------------------------------------------------------------ corte de imagem × limite

/** O que a análise viu neste limite: onde a imagem corta e por que o limite ficou em outro instante. Não move nada. */
function CutEvidencePanel({
  evidence,
  savedUs,
  left,
  right,
  workspace,
  onUse,
}: {
  evidence: ReturnType<typeof cutEvidenceAt>;
  savedUs: number;
  left: BlockView;
  right: BlockView;
  workspace: Workspace;
  onUse: (us: number) => void;
}) {
  const player = usePlayer();
  if (!evidence) return null;
  const { cutUs } = evidence;
  const gapUs = Math.abs(cutUs - savedUs);
  const between = framesBetween(workspace.frames, savedUs, cutUs);
  const lo = Math.min(savedUs, cutUs);
  const hi = Math.max(savedUs, cutUs);
  const what =
    cutUs > savedUs
      ? `Entre ${precise(savedUs)} e ${precise(cutUs)}, o bloco ${pad(right.position)} ainda mostra o plano do bloco ${pad(left.position)}.`
      : `Entre ${precise(cutUs)} e ${precise(savedUs)}, o bloco ${pad(left.position)} já mostra o plano do bloco ${pad(right.position)}.`;
  return (
    <section className="limit-evidence" aria-label="Corte de imagem detectado pela análise" data-testid="limit-cut-evidence">
      <h5>
        <Scissors aria-hidden="true" size={13} strokeWidth={2} /> Corte de imagem × limite
      </h5>
      <p className="small">
        A análise detectou {evidence.transition === "gradual" ? "uma transição gradual" : "um corte seco"} em <span className="mono">{precise(cutUs)}</span>. O limite
        foi levado {precise(gapUs)} para {evidence.shiftUs < 0 ? "antes" : "depois"} ({evidence.to}), para não cortar uma fala. {what}
      </p>
      {between.length > 0 && (
        <p className="small">
          Frames nesse trecho: {between.map((f) => `${formatSeconds(f.time_us)} s`).join(", ")} (são do plano do outro lado do limite).
        </p>
      )}
      <p className="small muted">
        Nada foi movido. Manter o limite deixa a fala inteira de um lado; levar o limite ao corte deixa a imagem certa de cada lado, mas a fala perto do corte
        passa a atravessar o limite (veja “Falas perto deste limite”). A escolha é sua.
      </p>
      <div className="button-row">
        <Button size="sm" onClick={() => player.seekTo(cutUs)}>
          Ir ao corte ({precise(cutUs)})
        </Button>
        <Button size="sm" variant="ghost" icon={Headphones} onClick={() => player.playRange(Math.max(0, lo - 500_000), hi + 500_000, "entre o limite e o corte")}>
          Ver o trecho (±0,5 s)
        </Button>
        <Button size="sm" variant="ghost" icon={Crosshair} onClick={() => onUse(cutUs)} data-testid="limit-use-cut">
          Usar o corte como limite (ainda não salva)
        </Button>
      </div>
    </section>
  );
}
