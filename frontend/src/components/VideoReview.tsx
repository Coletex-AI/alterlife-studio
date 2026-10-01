import { CircleSlash, FileVideo, Film, Play, RotateCcw, Wand2 } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { api, errorMessage, urls } from "../api/client";
import type { BlockView, CompatFormat, Diagnostics, MediaInfo, Workspace } from "../api/types";
import { formatClock, formatRange, formatSeconds } from "../lib/time";
import { usePlayer, usePlayerInternals } from "./player";
import { Button, Callout } from "./ui";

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

function codecsText(media: MediaInfo): string {
  return [media.video_codec, media.audio_codec].filter(Boolean).join(" + ").toUpperCase() || "codecs desconhecidos";
}

function describe(media: MediaInfo): string {
  const size = media.size_bytes ? ` · ${(media.size_bytes / 1_048_576).toFixed(1).replace(".", ",")} MB` : "";
  if (media.role === "original") return `Original (${codecsText(media)})${size}`;
  const format = media.provenance.format as CompatFormat | undefined;
  return `Cópia de compatibilidade ${format ? FORMAT_TEXT[format] : codecsText(media)}${size}`;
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

  const retryOriginal = () => {
    setFailures((current) => current.filter((f) => f.mediaId !== original?.id));
    setChosenId(original?.id ?? null);
  };

  return (
    <section className="panel player" aria-label="Vídeo de referência">
      <header className="panel__header">
        <h2 className="panel__title">
          <Film aria-hidden="true" size={15} strokeWidth={2} />
          Vídeo de referência
        </h2>
        {active && (
          <span className={`source-chip${active.role === "compat_copy" ? " source-chip--copy" : ""}`} title={describe(active)}>
            {active.role === "original" ? "Original" : "Cópia de compatibilidade"}
          </span>
        )}
      </header>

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
                <FileVideo aria-hidden="true" size={28} strokeWidth={1.5} />
                <strong>Arquivo ausente.</strong>
                <span>
                  {original.file_name} não está no local registrado
                  {original.storage === "linked" ? " (o pacote vinculado pode ter sido movido)" : ""}. Frames,
                  blocos e falas continuam revisáveis.
                </span>
              </>
            ) : original ? (
              <>
                <CircleSlash aria-hidden="true" size={28} strokeWidth={1.5} />
                <strong>Codec sem reprodução.</strong>
                <span>Este navegador não reproduziu nenhuma das versões disponíveis do vídeo.</span>
              </>
            ) : (
              <>
                <FileVideo aria-hidden="true" size={28} strokeWidth={1.5} />
                <strong>Sem vídeo.</strong>
                <span>Este projeto ainda não tem mídia.</span>
              </>
            )}
          </div>
        )}
      </div>

      <PlayerReadout workspace={workspace} selectedBlock={selectedBlock} />

      {playable.filter((m) => !failedIds.has(m.id)).length > 1 && (
        <label className="field field--compact">
          <span>Fonte do vídeo</span>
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
        <Callout tone="info" testId="compat-active" className="callout--compact">
          <p title={originalFailure ? `O original não tocou neste navegador: ${originalFailure.reason}.` : undefined}>
            Tocando a <strong>cópia de compatibilidade</strong>{" "}
            {FORMAT_TEXT[(active.provenance.format as CompatFormat) ?? "h264_aac_mp4"] ?? ""}. O original
            {original?.video_codec ? ` (${original.video_codec.toUpperCase()})` : ""} continua preservado como referência.
          </p>
          {original && original.availability === "available" && (
            <Button size="sm" variant="ghost" icon={RotateCcw} onClick={retryOriginal}>
              Tentar o original de novo
            </Button>
          )}
        </Callout>
      )}

      {originalFailure && active?.role !== "compat_copy" && (
        <Callout tone="warning" title="O vídeo original não tocou neste navegador" role="alert" testId="codec-panel">
          <p>
            Motivo: {originalFailure.reason}. Codecs do arquivo: <span className="mono">{original?.codecs ?? "desconhecidos"}</span>.
          </p>
          {copies.length > 0 ? (
            <p>Há uma cópia de compatibilidade disponível; escolha-a em “Fonte do vídeo”.</p>
          ) : ffmpeg && !ffmpeg.available ? (
            <p>
              <strong>Ferramenta indisponível:</strong> {ffmpeg.problem}
            </p>
          ) : formats.length === 0 ? (
            <p>Este navegador não declara suporte a H.264 nem a VP9. Tente abrir o estúdio no Chrome ou no Edge.</p>
          ) : (
            <>
              <p>
                Dá para gerar uma cópia de compatibilidade no seu computador, com FFmpeg. O original não é alterado; a
                cópia fica registrada com a sua origem.
              </p>
              <div className="callout__actions">
                {formats.map((format, index) => (
                  <Button
                    key={format}
                    size="sm"
                    variant={index === 0 ? "primary" : "secondary"}
                    icon={Wand2}
                    disabled={generating !== null || !ffmpeg}
                    onClick={() => void generate(format)}
                  >
                    {generating === format ? "Gerando cópia… (pode levar alguns minutos)" : `Gerar cópia ${FORMAT_TEXT[format]}`}
                  </Button>
                ))}
              </div>
            </>
          )}
          {compatError && <p className="callout__error">{compatError}</p>}
          <Button size="sm" variant="ghost" icon={RotateCcw} onClick={retryOriginal}>
            Tentar o original de novo
          </Button>
        </Callout>
      )}
    </section>
  );
}

function PlayerReadout({ workspace, selectedBlock }: { workspace: Workspace; selectedBlock: BlockView | null }) {
  const player = usePlayer();
  const block = workspace.blocks.find((b) => b.source_start_us <= player.currentUs && player.currentUs < b.source_end_us) ?? null;
  const segments = workspace.segments.filter((s) => s.start_us <= player.currentUs && player.currentUs < s.end_us);
  const duration = workspace.project.duration_us ?? 0;
  return (
    <div className="readout">
      <div className="readout__row">
        <span className="readout__time mono" aria-label="Tempo atual">
          {formatClock(player.currentUs)} <span className="muted">/ {formatClock(duration)}</span>
        </span>
        {selectedBlock && (
          <Button
            size="sm"
            variant="primary"
            icon={Play}
            disabled={!player.ready}
            onClick={() =>
              player.playRange(selectedBlock.source_start_us, selectedBlock.source_end_us, `Bloco ${String(selectedBlock.position).padStart(2, "0")}`)
            }
          >
            Tocar bloco {String(selectedBlock.position).padStart(2, "0")}
          </Button>
        )}
      </div>
      {player.preview?.status === "ended" && (
        <p className="readout__preview" data-testid="preview-ended" role="status">
          Fim da prévia: {player.preview.label} ({formatRange(player.preview.startUs, player.preview.endUs)}). O vídeo parou em{" "}
          {formatSeconds(player.preview.stoppedAtUs ?? player.preview.endUs, 3)} s e voltou para{" "}
          {formatSeconds(player.preview.restUs ?? player.currentUs, 3)} s, o último quadro do trecho; o fim continua em{" "}
          {formatSeconds(player.preview.endUs, 2)} s.
        </p>
      )}
      <p className="readout__caption" data-testid="current-caption">
        {block ? <span className="readout__block mono">Bloco {String(block.position).padStart(2, "0")}</span> : null}
        {segments.length > 0 ? (
          <span>{segments.map((s) => s.text).join(" / ")}</span>
        ) : (
          <span className="muted">sem fala neste instante</span>
        )}
      </p>
    </div>
  );
}
