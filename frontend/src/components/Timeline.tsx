import { Clock } from "lucide-react";
import { useEffect, useMemo, useRef, useState, type MouseEvent, type RefObject } from "react";
import type { BlockView, ReviewState, SegmentView, Workspace } from "../api/types";
import { REVIEW_STATES, STATE_ORDER, stateLabel } from "../lib/labels";
import { formatClock, formatRange, formatSeconds } from "../lib/time";
import { usePlayer } from "./player";
import { cx } from "./ui";

const pad = (n: number) => String(n).padStart(2, "0");

function tickStep(durationUs: number): number {
  const seconds = durationUs / 1_000_000;
  if (seconds <= 30) return 5_000_000;
  if (seconds <= 150) return 10_000_000;
  if (seconds <= 600) return 30_000_000;
  return 60_000_000;
}

/** Largura atual do elemento em px (0 enquanto desconhecida). */
function useWidth(ref: RefObject<HTMLElement | null>): number {
  const [width, setWidth] = useState(0);
  useEffect(() => {
    const element = ref.current;
    if (!element || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(([entry]) => setWidth(entry?.contentRect.width ?? 0));
    observer.observe(element);
    return () => observer.disconnect();
  }, [ref]);
  return width;
}

interface TimelineProps {
  workspace: Workspace;
  selectedBlockId: string | null;
  onSelectBlock: (blockId: string) => void;
}

/**
 * Linha do tempo: régua, trilha de blocos (cor = estado de revisão, com ícone) e trilha de falas.
 * Falas que atravessam o limite entre dois blocos aparecem listradas — continuam sendo uma fala só.
 * É um atalho de mouse; pelo teclado, a lista de blocos e a transcrição dão acesso ao mesmo conteúdo.
 */
export function Timeline({ workspace, selectedBlockId, onSelectBlock }: TimelineProps) {
  const player = usePlayer();
  const duration = workspace.project.duration_us ?? workspace.blocks.at(-1)?.source_end_us ?? 0;
  const [hoverUs, setHoverUs] = useState<number | null>(null);
  const area = useRef<HTMLDivElement>(null);
  const width = useWidth(area);
  const selected = workspace.blocks.find((b) => b.id === selectedBlockId) ?? null;

  const ticks = useMemo(() => {
    if (!duration) return [];
    const step = tickStep(duration);
    const list: number[] = [];
    for (let t = 0; t < duration - step / 3; t += step) list.push(t);
    return list;
  }, [duration]);

  if (!duration) return null;
  const pct = (us: number) => `${(Math.min(Math.max(us, 0), duration) / duration) * 100}%`;

  const timeAt = (event: MouseEvent) => {
    const rect = area.current?.getBoundingClientRect();
    if (!rect || rect.width === 0) return null;
    const ratio = Math.min(Math.max((event.clientX - rect.left) / rect.width, 0), 1);
    return Math.round(ratio * duration);
  };

  const hoverBlock = hoverUs === null ? null : workspace.blocks.find((b) => b.source_start_us <= hoverUs && hoverUs < b.source_end_us);
  const hoverSegment = hoverUs === null ? null : workspace.segments.find((s) => s.start_us <= hoverUs && hoverUs < s.end_us);
  const usedStates = new Set<ReviewState>(workspace.blocks.map((b) => b.review.state));

  return (
    <section className="timeline" aria-label="Linha do tempo">
      <header className="timeline__header">
        <h2 className="timeline__title">
          <Clock aria-hidden="true" size={15} strokeWidth={2} />
          Linha do tempo
        </h2>
        <p className="timeline__readout" data-testid="timeline-readout">
          {hoverUs === null ? (
            <span className="muted">Passe o mouse para ver o bloco e a fala; clique para levar o vídeo ao instante.</span>
          ) : (
            <>
              <span className="mono">{formatClock(hoverUs)}</span>
              {hoverBlock && (
                <span>
                  {" "}
                  · Bloco {pad(hoverBlock.position)} “{hoverBlock.title}”
                </span>
              )}
              {hoverSegment && <span className="timeline__readout-speech"> · “{hoverSegment.text}”</span>}
            </>
          )}
        </p>
      </header>

      <div
        className="timeline__body"
        aria-hidden="true"
        onMouseMove={(event) => setHoverUs(timeAt(event))}
        onMouseLeave={() => setHoverUs(null)}
      >
        <span className="timeline__label">Tempo</span>
        <div className="timeline__ruler">
          {ticks.map((t) => (
            <span
              key={t}
              className={cx("timeline__tick", (duration - t) / duration < 0.16 && "timeline__tick--near-end")}
              style={{ left: pct(t) }}
            >
              {formatSeconds(t, 0)} s
            </span>
          ))}
          <span className="timeline__tick timeline__tick--end">{formatSeconds(duration, 1)} s</span>
        </div>

        <span className="timeline__label">Blocos</span>
        <div
          className="timeline__track timeline__track--blocks"
          ref={area}
          data-testid="timeline"
          onClick={(event) => {
            const at = timeAt(event);
            if (at === null) return;
            const block = workspace.blocks.find((b) => b.source_start_us <= at && at < b.source_end_us);
            if (block && block.id !== selectedBlockId) onSelectBlock(block.id);
            player.seekTo(at);
          }}
        >
          {workspace.blocks.map((block: BlockView) => {
            const Icon = REVIEW_STATES[block.review.state].Icon;
            const ratio = (block.source_end_us - block.source_start_us) / duration;
            // Com a largura medida, número e ícone aparecem só se couberem; sem ela, vale a proporção.
            const px = width > 0 ? ratio * width : ratio * 1000;
            return (
              <div
                key={block.id}
                className={cx("tl-block", `tl-block--${block.review.state}`, block.id === selectedBlockId && "is-selected")}
                style={{ left: pct(block.source_start_us), width: pct(block.source_end_us - block.source_start_us) }}
                title={`Bloco ${pad(block.position)} · ${block.title} · ${formatRange(block.source_start_us, block.source_end_us)} · ${stateLabel(block.review.state)}`}
              >
                {px >= 20 && <span className="tl-block__n">{pad(block.position)}</span>}
                {px >= 44 && <Icon size={12} strokeWidth={2.25} />}
              </div>
            );
          })}
          <span className="timeline__playhead" style={{ left: pct(player.currentUs) }} />
          {hoverUs !== null && <span className="timeline__hover" style={{ left: pct(hoverUs) }} />}
        </div>

        <span className="timeline__label">Falas</span>
        <div
          className="timeline__track timeline__track--speech"
          onClick={(event) => {
            const at = timeAt(event);
            if (at !== null) player.seekTo(at);
          }}
        >
          {workspace.segments.map((segment: SegmentView) => {
            const active = selected !== null && segment.block_ids.includes(selected.id);
            return (
              <span
                key={segment.id}
                className={cx("tl-speech", active && "is-active", segment.crosses_boundary && "is-crossing")}
                style={{ left: pct(segment.start_us), width: pct(segment.end_us - segment.start_us) }}
                title={`${formatRange(segment.start_us, segment.end_us)} · “${segment.text}”${segment.crosses_boundary ? " · atravessa o limite entre blocos (é uma fala só)" : ""}`}
              />
            );
          })}
          {selected && (
            <span
              className="timeline__selection"
              style={{ left: pct(selected.source_start_us), width: pct(selected.source_end_us - selected.source_start_us) }}
            />
          )}
          <span className="timeline__playhead" style={{ left: pct(player.currentUs) }} />
        </div>
      </div>

      <ul className="legend" aria-label="Legenda da linha do tempo">
        {STATE_ORDER.filter((state) => usedStates.has(state)).map((state) => {
          const Icon = REVIEW_STATES[state].Icon;
          return (
            <li key={state} className="legend__item">
              <span className={`legend__swatch tl-block--${state}`} aria-hidden="true">
                <Icon size={11} strokeWidth={2.25} />
              </span>
              Bloco: {stateLabel(state).toLowerCase()}
            </li>
          );
        })}
        <li className="legend__item">
          <span className="legend__speech" aria-hidden="true" />
          Fala
        </li>
        <li className="legend__item">
          <span className="legend__speech legend__speech--active" aria-hidden="true" />
          Fala do bloco selecionado
        </li>
        <li className="legend__item">
          <span className="legend__speech legend__speech--crossing" aria-hidden="true" />
          Fala que atravessa o limite entre dois blocos (é uma fala só)
        </li>
        <li className="legend__item">
          <span className="legend__playhead" aria-hidden="true" />
          Posição do vídeo
        </li>
      </ul>
    </section>
  );
}
