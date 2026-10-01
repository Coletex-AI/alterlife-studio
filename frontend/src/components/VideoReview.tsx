import { useCallback, useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { api, errorMessage, urls } from "../api/client";
import type { BlockView, CompatFormat, Diagnostics, FrameInfo, MediaInfo, SegmentView, Workspace } from "../api/types";
import { revealInContainer } from "../lib/scroll";
import { formatClock, formatSeconds } from "../lib/time";
import { usePlayer, usePlayerInternals } from "./player";

const PROBES = {
  h264: 'video/mp4; codecs="avc1.640028, mp4a.40.2"',
  vp9: 'video/webm; codecs="vp9, opus"',
} as const;

const FORMAT_TEXT: Record<CompatFormat, string> = {
  h264_aac_mp4: "H.264/AAC (MP4)",
  vp9_opus_webm: "VP9/Opus (WebM)",
};

function canPlay(probe: HTMLVideoElement, media: MediaInfo): string {
  const type = media.codecs ? `${media.mime_type}; codecs="${media.codecs}"` : media.mime_type;
  return probe.canPlayType(type);
}

function describe(media: MediaInfo): string {
  const codecs = [media.video_codec, media.audio_codec].filter(Boolean).join("/").toUpperCase() || "codecs desconhecidos";
  const size = media.size_bytes ? ` · ${(media.size_bytes / 1_048_576).toFixed(1).replace(".", ",")} MB` : "";
  if (media.role === "original") return `Original (${codecs})${size}`;
  const format = media.provenance.format as CompatFormat | undefined;
  return `Cópia de compatibilidade ${format ? FORMAT_TEXT[format] : codecs}${size}`;
}

interface Failure {
  mediaId: string;
  reason: string;
}

interface VideoReviewProps {
  workspace: Workspace;
  diagnostics: Diagnostics | null;
  selectedBlock: BlockView | null;
  onReload: () => Promise<void> | void;
}

/** Player com detecção real de falha de reprodução e cópia de compatibilidade sob demanda. */
export function VideoReview({ workspace, diagnostics, selectedBlock, onReload }: VideoReviewProps) {
  const player = usePlayerInternals();
  const probe = useMemo(() => document.createElement("video"), []);
  const original = workspace.media.find((m) => m.role === "original") ?? null;
  const copies = workspace.media.filter((m) => m.role === "compat_copy" && m.availability === "available");
  const playable = [original, ...copies].filter((m): m is MediaInfo => m !== null && m.availability === "available");

  const [failures, setFailures] = useState<Failure[]>([]);
  const failedIds = new Set(failures.map((f) => f.mediaId));
  const [chosenId, setChosenId] = useState<string | null>(null);
  const [generating, setGenerating] = useState<CompatFormat | null>(null);
  const [compatError, setCompatError] = useState<string | null>(null);

  // Primeiro o que o navegador declara tocar; depois qualquer versão que ainda não falhou aqui.
  const automatic =
    playable.find((m) => !failedIds.has(m.id) && canPlay(probe, m) !== "") ??
    playable.find((m) => !failedIds.has(m.id)) ??
    null;
  const active = playable.find((m) => m.id === chosenId && !failedIds.has(m.id)) ?? automatic;
  const { setReady, attach } = player;

  useEffect(() => {
    setReady(false);
  }, [active?.id, setReady]);

  const markFailure = useCallback(
    (media: MediaInfo, reason: string) => {
      setFailures((current) =>
        current.some((f) => f.mediaId === media.id) ? current : [...current, { mediaId: media.id, reason }],
      );
      setReady(false);
    },
    [setReady],
  );

  const support = {
    h264: probe.canPlayType(PROBES.h264),
    vp9: probe.canPlayType(PROBES.vp9),
    original: original ? canPlay(probe, original) : "",
  };
  const formats: CompatFormat[] = [];
  if (support.h264) formats.push("h264_aac_mp4");
  if (support.vp9) formats.push("vp9_opus_webm");
  const originalFailure = original ? failures.find((f) => f.mediaId === original.id) : undefined;
  const ffmpeg = diagnostics?.ffmpeg;

  async function generate(format: CompatFormat) {
    if (!original) return;
    setGenerating(format);
    setCompatError(null);
    try {
      const result = await api.createCompatCopy(original.id, format, {
        user_agent: navigator.userAgent.slice(0, 400),
        can_play: {
          original: support.original || "não",
          h264_aac: support.h264 || "não",
          vp9_opus: support.vp9 || "não",
        },
        error: originalFailure?.reason ?? null,
      });
      await onReload();
      setChosenId(result.media.id);
    } catch (error) {
      setCompatError(errorMessage(error));
    } finally {
      setGenerating(null);
    }
  }

  const selectable = playable.length > 1;

  return (
    <section className="player" aria-label="Vídeo de referência">
      <div className="player__frame">
        {active ? (
          <video
            key={active.id}
            ref={attach}
            className="player__video"
            src={urls.media(active.id)}
            controls
            preload="metadata"
            playsInline
            data-testid="player-video"
            onLoadedMetadata={(event) => {
              const video = event.currentTarget;
              if (video.videoWidth === 0) {
                markFailure(active, "o navegador carregou só o áudio: o vídeo não pôde ser decodificado");
              } else {
                setReady(true);
              }
            }}
            onError={(event) => {
              const code = event.currentTarget.error?.code;
              const reason =
                code === 4
                  ? "formato ou codec não suportado por este navegador"
                  : code === 3
                    ? "erro ao decodificar o vídeo"
                    : code === 2
                      ? "erro de rede ao carregar o vídeo"
                      : "o navegador não conseguiu carregar o vídeo";
              markFailure(active, reason);
            }}
          />
        ) : (
          <div className="player__empty" role="status">
            {original?.availability === "missing" ? (
              <>
                <strong>Arquivo ausente.</strong>
                <span>
                  {original.file_name} não está no local registrado
                  {original.storage === "linked" ? " (o pacote vinculado pode ter sido movido)" : ""}. Frames,
                  blocos e falas continuam revisáveis.
                </span>
              </>
            ) : original ? (
              <>
                <strong>Codec sem reprodução.</strong>
                <span>Este navegador não reproduziu nenhuma das versões disponíveis do vídeo.</span>
              </>
            ) : (
              <>
                <strong>Sem vídeo.</strong>
                <span>Este projeto ainda não tem mídia.</span>
              </>
            )}
          </div>
        )}
      </div>

      {selectable && (
        <label className="player__source">
          <span>Fonte</span>
          <select value={active?.id ?? ""} onChange={(event) => setChosenId(event.target.value)}>
            {playable.map((media) => (
              <option key={media.id} value={media.id} disabled={failedIds.has(media.id)}>
                {describe(media)}
                {failedIds.has(media.id) ? " — não tocou aqui" : ""}
              </option>
            ))}
          </select>
        </label>
      )}
      {active?.role === "compat_copy" && (
        <div className="note note--info" data-testid="compat-active">
          <p>
            Reproduzindo a <strong>cópia de compatibilidade</strong>{" "}
            {FORMAT_TEXT[(active.provenance.format as CompatFormat) ?? "h264_aac_mp4"] ?? ""}. O original
            {original?.codecs ? ` (${original.codecs})` : ""} foi preservado sem alterações e continua sendo a referência.
          </p>
          {originalFailure && <p className="small">O original não tocou neste navegador: {originalFailure.reason}.</p>}
          {original && original.availability === "available" && (
            <button
              type="button"
              className="link-button small"
              onClick={() => {
                setFailures((current) => current.filter((f) => f.mediaId !== original.id));
                setChosenId(original.id);
              }}
            >
              Tentar o original de novo
            </button>
          )}
        </div>
      )}

      {originalFailure && active?.role !== "compat_copy" && (
        <div className="codec-panel" role="alert" data-testid="codec-panel">
          <p>
            <strong>O vídeo original não tocou neste navegador</strong> ({originalFailure.reason}). Codecs do arquivo:{" "}
            {original?.codecs ?? "desconhecidos"}.
          </p>
          {copies.length > 0 ? (
            <p>Há uma cópia de compatibilidade disponível; use o seletor de fonte acima.</p>
          ) : ffmpeg && !ffmpeg.available ? (
            <p className="note note--warning">
              <strong>Ferramenta indisponível:</strong> {ffmpeg.problem}
            </p>
          ) : formats.length === 0 ? (
            <p className="note note--warning">
              Este navegador não declara suporte a H.264 nem a VP9. Tente abrir o estúdio no Chrome ou no Edge.
            </p>
          ) : (
            <>
              <p>
                Você pode gerar uma cópia de compatibilidade no seu computador, com FFmpeg. O original não é
                alterado; a cópia fica registrada com a sua origem.
              </p>
              <div className="button-row">
                {formats.map((format, index) => (
                  <button
                    key={format}
                    type="button"
                    className={index === 0 ? "button" : "button button--quiet"}
                    disabled={generating !== null || !ffmpeg}
                    onClick={() => void generate(format)}
                  >
                    {generating === format ? "Gerando cópia… (pode levar alguns minutos)" : `Gerar cópia ${FORMAT_TEXT[format]}`}
                  </button>
                ))}
              </div>
            </>
          )}
          {compatError && <p className="note note--error">{compatError}</p>}
          <button
            type="button"
            className="link-button"
            onClick={() => {
              setFailures((current) => current.filter((f) => f.mediaId !== original?.id));
              setChosenId(original?.id ?? null);
            }}
          >
            Tentar o original de novo
          </button>
        </div>
      )}

      <PlayerReadout workspace={workspace} selectedBlock={selectedBlock} />
    </section>
  );
}

function currentItems(workspace: Workspace, us: number) {
  const block = workspace.blocks.find((b) => b.source_start_us <= us && us < b.source_end_us) ?? null;
  const segments = workspace.segments.filter((s) => s.start_us <= us && us < s.end_us);
  return { block, segments };
}

function PlayerReadout({ workspace, selectedBlock }: { workspace: Workspace; selectedBlock: BlockView | null }) {
  const player = usePlayer();
  const { block, segments } = currentItems(workspace, player.currentUs);
  const duration = workspace.project.duration_us ?? 0;
  return (
    <div className="readout">
      <div className="readout__row">
        <span className="readout__time" aria-label="Tempo atual">
          {formatClock(player.currentUs)} / {formatClock(duration)}
        </span>
        {selectedBlock && (
          <button
            type="button"
            className="button button--small"
            disabled={!player.ready}
            onClick={() => player.playRange(selectedBlock.source_start_us, selectedBlock.source_end_us)}
          >
            ▶ Tocar bloco {String(selectedBlock.position).padStart(2, "0")}
          </button>
        )}
      </div>
      <p className="readout__caption" aria-live="off" data-testid="current-caption">
        {block ? <span className="readout__block">Bloco {String(block.position).padStart(2, "0")}</span> : null}
        {segments.length > 0 ? segments.map((s) => s.text).join(" / ") : <span className="muted">— sem fala neste instante —</span>}
      </p>
    </div>
  );
}

interface TimelineProps {
  workspace: Workspace;
  selectedBlockId: string | null;
  onSelectBlock: (blockId: string) => void;
}

/** Linha do tempo com blocos proporcionais, falas e cursor. Atalho visual; a lista de blocos é o acesso por teclado. */
export function Timeline({ workspace, selectedBlockId, onSelectBlock }: TimelineProps) {
  const player = usePlayer();
  const duration = workspace.project.duration_us ?? workspace.blocks.at(-1)?.source_end_us ?? 0;
  const ref = useRef<HTMLDivElement>(null);
  if (!duration) return null;
  const pct = (us: number) => `${(us / duration) * 100}%`;
  return (
    <div className="timeline" aria-hidden="true" data-testid="timeline">
      <div
        className="timeline__track"
        ref={ref}
        onClick={(event) => {
          const rect = ref.current?.getBoundingClientRect();
          if (!rect || rect.width === 0) return;
          player.seekTo(((event.clientX - rect.left) / rect.width) * duration);
        }}
      >
        {workspace.blocks.map((block) => (
          <div
            key={block.id}
            className={`timeline__block timeline__block--${block.review.state}${block.id === selectedBlockId ? " is-selected" : ""}`}
            style={{ left: pct(block.source_start_us), width: pct(block.source_end_us - block.source_start_us) }}
            title={`Bloco ${block.position}: ${block.title}`}
            onClick={(event) => {
              event.stopPropagation();
              onSelectBlock(block.id);
              player.seekTo(block.source_start_us);
            }}
          >
            {String(block.position).padStart(2, "0")}
          </div>
        ))}
        <div className="timeline__playhead" style={{ left: pct(Math.min(player.currentUs, duration)) }} />
      </div>
      <div className="timeline__segments">
        {workspace.segments.map((segment: SegmentView) => (
          <span
            key={segment.id}
            className={`timeline__segment${segment.crosses_boundary ? " timeline__segment--crossing" : ""}`}
            style={{ left: pct(segment.start_us), width: pct(segment.end_us - segment.start_us) }}
          />
        ))}
      </div>
    </div>
  );
}

interface FrameStripProps {
  frames: FrameInfo[];
  selectedBlock: BlockView | null;
}

/** Os frames observados, em ordem; setas navegam, Enter busca o instante no vídeo. */
export function FrameStrip({ frames, selectedBlock }: FrameStripProps) {
  const player = usePlayer();
  const [focusIndex, setFocusIndex] = useState(0);
  const buttons = useRef<(HTMLButtonElement | null)[]>([]);
  const inBlock = (frame: FrameInfo) =>
    selectedBlock !== null && selectedBlock.source_start_us <= frame.time_us && frame.time_us < selectedBlock.source_end_us;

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

  if (frames.length === 0) {
    return <p className="muted">Nenhum frame observado neste projeto.</p>;
  }
  return (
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
            className={`frames__item${inBlock(frame) ? " is-in-block" : ""}${candidate ? " is-candidate" : ""}`}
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
            <span className="frames__time">{formatSeconds(frame.time_us, 0)} s</span>
            {candidate && <span className="frames__tag">candidato</span>}
          </button>
        );
      })}
    </div>
  );
}
