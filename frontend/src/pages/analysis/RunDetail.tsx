// Uma execução da análise: o que foi usado, limitações, pontos de atenção, limites com evidência, frames com as
// medidas (adotar, numa proposta), falas e a comparação com a referência do projeto.
import { ArrowRight, CircleAlert, ClipboardCheck, ImagePlus, Info, Scale, SquareStack } from "lucide-react";
import { useState } from "react";
import { api, errorMessage, urls } from "../../api/client";
import type { AnalysisFrameView, AnalysisRunView, Workspace } from "../../api/types";
import { useToast } from "../../components/feedback";
import { Button, Callout, Section, cx } from "../../components/ui";
import {
  METHOD_LABELS,
  POINT_LABELS,
  blockAt,
  boundarySummary,
  describeBoundary,
  speechComparisonText,
  speechSummary,
  verifiedBoundariesText,
  verifiedSpeechText,
} from "../../lib/analysis";
import { formatDateTime, formatRange, formatSeconds } from "../../lib/time";
import { paths, useNavigation } from "../../navigation";

const STEP_NAMES: Record<string, string> = {
  prepare: "preparar",
  audio: "áudio",
  transcribe: "falas",
  scan: "imagens",
  blocks: "blocos",
  frames: "frames",
  points: "pontos",
  save: "gravar",
};

/** Acima disto, a lista de frames abre só com os representativos dos blocos. */
const COLLAPSE_FRAMES_OVER = 12;

function n(value: number | null | undefined, decimals = 2): string {
  return value === null || value === undefined ? "—" : value.toFixed(decimals).replace(".", ",");
}

export function RunDetail({ run, workspace, onChanged }: { run: AnalysisRunView; workspace: Workspace; onChanged: () => Promise<void> }) {
  const { navigate } = useNavigation();
  const projectId = workspace.project.id;
  const goTo = (timeUs: number) => void navigate(paths.projectAt(projectId, timeUs, blockAt(workspace.blocks, timeUs)?.id));
  const track = run.media.audio_track !== null ? run.media.audio_tracks.find((t) => t.position === run.media.audio_track) : null;
  const changes = run.visual.changes ?? [];
  // Na ordem do pipeline, não na ordem em que o JSON chegou.
  const timings = Object.entries(STEP_NAMES)
    .filter(([step]) => run.timings[step] !== undefined)
    .map(([step, name]) => `${name} ${n(run.timings[step]! / 1000, 1)} s`)
    .join(" · ");
  const attention = run.points.filter((p) => p.level === "attention");
  const info = run.points.filter((p) => p.level === "info");

  return (
    <article className="analysis-run" aria-label={`Análise de ${formatDateTime(run.created_at)}`} data-testid="analysis-run">
      <div className={cx("mode-banner", `mode-banner--${run.mode}`)}>
        {run.mode === "initial" ? (
          <p>
            <strong>Rascunho no projeto.</strong> Os blocos, as falas e os frames desta análise entraram no Estúdio como
            “Precisa revisar”. Nada foi aprovado.
          </p>
        ) : (
          <p>
            <strong>Proposta para comparar.</strong> O projeto já tinha conteúdo, então nada no Estúdio mudou: blocos, falas,
            revisões e aprovações continuam iguais. Você pode adotar frames desta análise, um a um.
          </p>
        )}
      </div>

      <dl className="summary analysis-summary">
        <div>
          <dt>Vídeo</dt>
          <dd>
            {formatSeconds(run.media.duration_us, 1)} s · {run.media.width}×{run.media.height} · {run.media.fps ?? "?"} fps ·{" "}
            {run.media.video_codec}
          </dd>
        </div>
        <div>
          <dt>Áudio</dt>
          <dd>
            {run.media.audio_tracks.length === 0
              ? "sem trilha de áudio"
              : `trilha ${(track?.position ?? 0) + 1} de ${run.media.audio_tracks.length}${track?.language && track.language !== "und" ? ` (idioma marcado: ${track.language})` : ""}`}
            {run.audio.available ? ` · ${run.audio.pauses.length} pausa(s) medida(s)` : ""}
          </dd>
        </div>
        <div>
          <dt>Falas</dt>
          <dd data-testid="speech-summary">{speechSummary(run)}</dd>
        </div>
        <div>
          <dt>Imagens</dt>
          <dd>
            {run.visual.stats.frames} quadros lidos a {n(run.visual.analysis_fps, 1)} por segundo ·{" "}
            {changes.filter((c) => c.kind === "cut").length} corte(s) e {changes.filter((c) => c.kind === "gradual").length} transição(ões)
            gradual(is) encontrados · {run.frames.length} frames escolhidos
          </dd>
        </div>
        {timings && (
          <div>
            <dt>Tempo</dt>
            <dd className="small">{timings}</dd>
          </div>
        )}
      </dl>

      {run.limitations.length > 0 && (
        <Callout tone="warning" title="Limitações desta análise">
          <ul>
            {run.limitations.map((text) => (
              <li key={text}>{text}</li>
            ))}
          </ul>
        </Callout>
      )}
      {(run.speech.notes ?? []).length > 0 && (
        <Callout tone="info" title="Conferência das falas devolvidas pela ferramenta">
          <ul>
            {(run.speech.notes ?? []).map((text) => (
              <li key={text}>{text}</li>
            ))}
          </ul>
        </Callout>
      )}

      {run.mode === "proposal" && run.comparison && <ComparisonSection run={run} />}

      <Section icon={CircleAlert} title={`Pontos de atenção (${attention.length})`} hint="Cada ponto diz o motivo; “Ir ao trecho” abre o Estúdio nesse instante.">
        {run.points.length === 0 ? (
          <p className="muted">Nenhum ponto marcado.</p>
        ) : (
          <ul className="points" data-testid="analysis-points">
            {[...attention, ...info].map((point) => (
              <li key={point.position} className={cx("point", `point--${point.level}`)}>
                {point.level === "attention" ? (
                  <CircleAlert aria-hidden="true" size={16} strokeWidth={2} />
                ) : (
                  <Info aria-hidden="true" size={16} strokeWidth={2} />
                )}
                <div className="point__body">
                  <p className="point__title">
                    <strong>{POINT_LABELS[point.kind] ?? point.kind}</strong>{" "}
                    <span className="mono small">
                      {point.end_us > point.start_us ? formatRange(point.start_us, point.end_us) : `${formatSeconds(point.start_us)} s`}
                    </span>
                    <span className="sr-only">{point.level === "attention" ? " (atenção)" : " (informação)"}</span>
                  </p>
                  <p className="point__message">{point.message}</p>
                </div>
                {workspace.blocks.length > 0 && (
                  <Button size="sm" variant="ghost" trailingIcon={ArrowRight} onClick={() => goTo(point.start_us)} aria-label={`Ir ao trecho de ${formatSeconds(point.start_us)} s no Estúdio`}>
                    Ir ao trecho
                  </Button>
                )}
              </li>
            ))}
          </ul>
        )}
      </Section>

      <Section icon={SquareStack} title={`Limites sugeridos (${run.boundaries.length})`} hint="Limite visual, tempo da fala e frame de referência são coisas separadas: o limite pode ir para uma pausa perto, mas a fala nunca é cortada.">
        {run.boundaries.length === 0 ? (
          <p className="muted">Um bloco só, de 0 a {formatSeconds(run.media.duration_us)} s.</p>
        ) : (
          <div className="table-wrap">
            <table className="data-table" data-testid="analysis-boundaries">
              <thead>
                <tr>
                  <th scope="col">Entre</th>
                  <th scope="col">Instante</th>
                  <th scope="col">Pista</th>
                  <th scope="col">Evidência</th>
                </tr>
              </thead>
              <tbody>
                {run.boundaries.map((boundary) => (
                  <tr key={boundary.position}>
                    <td className="mono">
                      {String(boundary.position).padStart(2, "0")}/{String(boundary.position + 1).padStart(2, "0")}
                    </td>
                    <td className="mono">{formatSeconds(boundary.time_us)} s</td>
                    <td>
                      {METHOD_LABELS[boundary.method] ?? boundary.method}
                      {boundary.crosses_speech && <span className="tag tag--warn">fala atravessa</span>}
                    </td>
                    <td className="small">{describeBoundary(boundary)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Section>

      <FramesSection run={run} onChanged={onChanged} />

      {run.segments.length > 0 && (
        <details className="analysis-details">
          <summary>
            Falas desta análise ({run.segments.length}){run.speech.words_available ? " · com tempo por palavra" : ""}
          </summary>
          <ol className="analysis-segments">
            {run.segments.map((segment) => (
              <li key={segment.position}>
                <span className="mono small">{formatRange(segment.start_us, segment.end_us)}</span> {segment.text}
                {segment.words === null && run.speech.words_available && <span className="tag">sem tempo por palavra</span>}
              </li>
            ))}
          </ol>
        </details>
      )}

      {run.mode !== "proposal" && run.comparison && <ComparisonSection run={run} />}
    </article>
  );
}

function FrameCard({ frame, selectable, checked, onToggle }: { frame: AnalysisFrameView; selectable: boolean; checked: boolean; onToggle: () => void }) {
  const m = frame.measures;
  const flags = [m.dark && "escuro", m.blurry && "pouco nítido", m.in_transition && "em transição"].filter(Boolean) as string[];
  return (
    <li className={cx("analysis-frame", flags.length > 0 && "analysis-frame--weak", frame.block_position !== null && "analysis-frame--rep")}>
      <img src={urls.analysisFrame(frame.id)} alt={`Frame observado em ${formatSeconds(frame.time_us)} s`} loading="lazy" width={frame.width ?? undefined} height={frame.height ?? undefined} />
      <div className="analysis-frame__body">
        <p className="mono small">
          {formatSeconds(frame.time_us)} s · grupo {frame.group}
        </p>
        <p className="small">{frame.reasons.join("; ")}</p>
        <p className="small muted">
          nitidez {m.sharpness_relative !== null ? `${n(m.sharpness_relative)}× a mediana` : n(m.sharpness)} · exposição {Math.round(m.exposure)}/255
        </p>
        {flags.length > 0 && <p className="small analysis-frame__flags">{flags.join(", ")}</p>}
        {frame.asset_id ? (
          <span className="tag">nos frames do projeto</span>
        ) : (
          selectable && (
            <label className="checkbox small">
              <input type="checkbox" checked={checked} onChange={onToggle} /> adotar
            </label>
          )
        )}
      </div>
    </li>
  );
}

function FramesSection({ run, onChanged }: { run: AnalysisRunView; onChanged: () => Promise<void> }) {
  const notify = useToast();
  const [chosen, setChosen] = useState<Set<string>>(new Set());
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const groups = new Set(run.frames.map((f) => f.group)).size;
  const representatives = run.frames.filter((f) => f.block_position !== null);
  const canCollapse = run.frames.length > COLLAPSE_FRAMES_OVER && representatives.length > 0;
  const [showAll, setShowAll] = useState(false);
  const visible = canCollapse && !showAll ? representatives : run.frames;

  async function adopt() {
    setBusy(true);
    setError(null);
    try {
      await api.adoptFrames(run.id, [...chosen]);
      notify(`${chosen.size} frame(s) acrescentado(s) aos frames observados do projeto.`, "success");
      setChosen(new Set());
      await onChanged();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Section
      icon={ImagePlus}
      title={`Frames observados (${run.frames.length}, em ${groups} grupos de parecidos)`}
      hint="Observações do vídeo, não imagens-âncora. Amostragem regular, antes e depois de cada mudança e um representativo por bloco; frames parecidos ficam no mesmo grupo, sem descartar instantes."
      actions={
        run.mode === "proposal" && chosen.size > 0 ? (
          <Button size="sm" variant="primary" icon={ImagePlus} disabled={busy} onClick={() => void adopt()}>
            Acrescentar {chosen.size} ao projeto
          </Button>
        ) : undefined
      }
    >
      {error && (
        <Callout tone="error" role="alert">
          <p>{error}</p>
        </Callout>
      )}
      {canCollapse && (
        <div className="frames-toggle">
          <p className="muted small">
            {showAll
              ? `Mostrando os ${run.frames.length} frames.`
              : `Mostrando o frame representativo de cada bloco (${representatives.length} de ${run.frames.length}).`}
          </p>
          <Button size="sm" variant="ghost" aria-expanded={showAll} onClick={() => setShowAll((v) => !v)}>
            {showAll ? "Mostrar só os representativos" : `Mostrar todos (${run.frames.length})`}
          </Button>
        </div>
      )}
      <ul className="analysis-frames" data-testid="analysis-frames">
        {visible.map((frame) => (
          <FrameCard
            key={frame.id}
            frame={frame}
            selectable={run.mode === "proposal"}
            checked={chosen.has(frame.id)}
            onToggle={() =>
              setChosen((current) => {
                const next = new Set(current);
                if (next.has(frame.id)) next.delete(frame.id);
                else next.add(frame.id);
                return next;
              })
            }
          />
        ))}
      </ul>
    </Section>
  );
}

function ComparisonSection({ run }: { run: AnalysisRunView }) {
  const report = run.comparison!;
  const tone = report.reference.kind === "human" ? "success" : report.reference.kind === "partial" ? "info" : "warning";
  return (
    <Section icon={Scale} title="Comparação com a referência do projeto" hint="Medidas descritivas. Mais frames ou blocos não é sinal de qualidade maior.">
      <div data-testid="comparison">
        <Callout tone={tone} title={report.reference.kind === "human" ? "Referência humana" : report.reference.kind === "partial" ? "Referência parcial" : "Sem referência humana"}>
          <p>{report.reference.label}</p>
        </Callout>
        <h4 className="subhead">Limites</h4>
        <p>{boundarySummary(report)}</p>
        {report.boundaries.reference.length > 0 && (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th scope="col">Limite da referência</th>
                  <th scope="col">Sugerido mais perto</th>
                  <th scope="col">Distância</th>
                </tr>
              </thead>
              <tbody>
                {report.boundaries.reference.map((row) => (
                  <tr key={row.time_us}>
                    <td className="mono">{formatSeconds(row.time_us)} s</td>
                    <td>
                      {row.nearest_us !== null ? (
                        <>
                          <span className="mono">{formatSeconds(row.nearest_us)} s</span>{" "}
                          <span className="small muted">{METHOD_LABELS[row.nearest_method ?? ""] ?? row.nearest_method}</span>
                        </>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td className="mono">{row.delta_us !== null ? `${row.delta_us >= 0 ? "+" : "−"}${formatSeconds(Math.abs(row.delta_us))} s` : "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {report.boundaries.verified && <p data-testid="verified-boundaries">{verifiedBoundariesText(report.boundaries.verified)}</p>}
        <h4 className="subhead">Frames</h4>
        <p>
          {report.frames.blocks_with_good_frame} de {report.frames.reference_blocks} blocos da referência têm pelo menos um frame
          nítido, bem exposto e fora de transição
          {report.frames.blocks_without_good_frame.length > 0 ? ` (faltam: blocos ${report.frames.blocks_without_good_frame.map((b) => String(b).padStart(2, "0")).join(", ")})` : ""}. {report.frames.candidates} frames em{" "}
          {report.frames.groups} grupos; {report.frames.dark} escuro(s), {report.frames.blurry} pouco nítido(s), {report.frames.in_transition} em transição.
        </p>
        <h4 className="subhead">Falas</h4>
        {report.speech.compared ? (
          <div data-testid="speech-comparison">
            {speechComparisonText(report.speech).map((line) => (
              <p key={line}>{line}</p>
            ))}
            <p className="small muted">
              Como foi medido: {report.speech.measure ?? "distância de edição em palavras"}. {report.speech.note}
            </p>
            {report.speech.verified && (
              <p data-testid="verified-speech">
                <strong>Precisão conferida:</strong> {verifiedSpeechText(report.speech.verified)}
              </p>
            )}
          </div>
        ) : (
          <p className="muted" data-testid="speech-comparison">
            {report.speech.reason}
          </p>
        )}
        {report.inspection.length > 0 && (
          <>
            <h4 className="subhead">
              <ClipboardCheck aria-hidden="true" size={15} strokeWidth={2} /> Pontos de inspeção conhecidos do piloto
            </h4>
            <ul className="inspection" data-testid="inspection">
              {report.inspection.map((item) => (
                <li key={item.id}>
                  <strong>{item.title}:</strong> {item.finding}
                </li>
              ))}
            </ul>
          </>
        )}
        <ul className="small muted">
          {report.notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>
      </div>
    </Section>
  );
}
