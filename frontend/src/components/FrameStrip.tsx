import { Images, Star } from "lucide-react";
import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { urls } from "../api/client";
import type { BlockView, FrameInfo } from "../api/types";
import { revealInContainer } from "../lib/scroll";
import { formatSeconds } from "../lib/time";
import { usePlayer } from "./player";
import { cx } from "./ui";

interface FrameStripProps {
  frames: FrameInfo[];
  selectedBlock: BlockView | null;
}

/** Faixa de frames observados: os do bloco selecionado ficam realçados; clique leva o vídeo ao instante. */
export function FrameStrip({ frames, selectedBlock }: FrameStripProps) {
  const player = usePlayer();
  const [focusIndex, setFocusIndex] = useState(0);
  const buttons = useRef<(HTMLButtonElement | null)[]>([]);
  const inBlock = (frame: FrameInfo) =>
    selectedBlock !== null && selectedBlock.source_start_us <= frame.time_us && frame.time_us < selectedBlock.source_end_us;
  const count = frames.filter(inBlock).length;

  useEffect(() => {
    if (!selectedBlock) return;
    const first = frames.findIndex(inBlock);
    if (first >= 0) {
      setFocusIndex(first);
      revealInContainer(buttons.current[first], "x");
    }
  }, [selectedBlock?.id, selectedBlock?.source_start_us]); // reage só à troca de bloco

  function onKey(event: KeyboardEvent<HTMLDivElement>) {
    const delta = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
    if (!delta) return;
    event.preventDefault();
    const next = Math.min(frames.length - 1, Math.max(0, focusIndex + delta));
    setFocusIndex(next);
    buttons.current[next]?.focus({ preventScroll: true });
    revealInContainer(buttons.current[next], "x");
  }

  return (
    <section className="panel frames-panel" aria-labelledby="frames-title">
      <header className="panel__header">
        <h2 className="panel__title" id="frames-title">
          <Images aria-hidden="true" size={15} strokeWidth={2} />
          Frames observados
        </h2>
        {selectedBlock && frames.length > 0 && (
          <span className="panel__aside">
            {count} no bloco {String(selectedBlock.position).padStart(2, "0")}
          </span>
        )}
      </header>
      {frames.length === 0 ? (
        <p className="muted small">Nenhum frame observado neste projeto.</p>
      ) : (
        <div className="frames" role="group" aria-label="Frames observados (setas para navegar)" onKeyDown={onKey}>
          {frames.map((frame, index) => {
            const candidate = selectedBlock?.frame_asset_ids.includes(frame.id) ?? false;
            return (
              <button
                key={frame.id}
                ref={(element) => {
                  buttons.current[index] = element;
                }}
                type="button"
                tabIndex={index === focusIndex ? 0 : -1}
                className={cx("frames__item", inBlock(frame) && "is-in-block", candidate && "is-candidate")}
                onClick={() => {
                  setFocusIndex(index);
                  player.seekTo(frame.time_us);
                }}
                aria-label={`Frame em ${formatSeconds(frame.time_us)} s${candidate ? ", candidato do bloco" : ""}${frame.availability === "missing" ? ", arquivo ausente" : ""}`}
              >
                {frame.availability === "available" ? (
                  <img src={urls.asset(frame.id)} alt="" loading="lazy" width={72} height={128} />
                ) : (
                  <span className="frames__missing">arquivo ausente</span>
                )}
                <span className="frames__time mono">{formatSeconds(frame.time_us, 0)} s</span>
                {candidate && (
                  <span className="frames__tag">
                    <Star aria-hidden="true" size={10} strokeWidth={2.5} />
                    candidato
                  </span>
                )}
              </button>
            );
          })}
        </div>
      )}
      <p className="panel__note">Extraídos do vídeo final: servem de referência, não são imagens-âncora de geração.</p>
    </section>
  );
}
