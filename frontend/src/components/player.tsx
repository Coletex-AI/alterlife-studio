import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { US_PER_SECOND } from "../lib/time";

/** Prévia de um trecho ("Tocar bloco", "Ouvir em volta do limite"). */
export interface PreviewState {
  label: string;
  startUs: number;
  /** Fim exclusivo: a prévia não mostra o que começa neste instante. */
  endUs: number;
  status: "playing" | "ended";
  /** Onde o vídeo de fato parou (pode passar do fim por uma fração de quadro). */
  stoppedAtUs?: number;
  /** Para onde o vídeo voltou ao terminar (último quadro dentro do trecho). */
  restUs?: number;
}

/** Ao terminar a prévia, o vídeo volta um pouco para mostrar um quadro de dentro do trecho (~1 quadro a 25 fps). */
export const PREVIEW_BACKOFF_US = 40_000;

/** Controle do vídeo compartilhado pela tela de revisão (lista de blocos, falas, frames). */
export interface PlayerApi {
  currentUs: number;
  playing: boolean;
  /** Há vídeo carregado capaz de buscar/tocar. */
  ready: boolean;
  /** Prévia em curso ou recém-terminada; some ao buscar ou tocar de outro jeito. */
  preview: PreviewState | null;
  /** Tempo do quadro na tela com o vídeo parado (requestVideoFrameCallback), quando o navegador informa; null se não. */
  frameUs: number | null;
  seekTo: (us: number) => void;
  /** Toca de `startUs` e pausa sozinho antes de `endUs` (fim exclusivo). */
  playRange: (startUs: number, endUs: number, label?: string) => void;
  togglePlay: () => void;
  pause: () => void;
}

interface PlayerInternals extends PlayerApi {
  attach: (element: HTMLVideoElement | null) => void;
  setReady: (ready: boolean) => void;
}

const PlayerContext = createContext<PlayerInternals | null>(null);

export function PlayerProvider({ children }: { children: ReactNode }) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const pendingSeek = useRef<number | null>(null);
  const stopAt = useRef<number | null>(null);
  const previewRef = useRef<PreviewState | null>(null);
  const [preview, setPreviewState] = useState<PreviewState | null>(null);
  const [frameUs, setFrameUs] = useState<number | null>(null);
  const shownUs = useRef<number | null>(null);
  const setPreview = useCallback((next: PreviewState | null) => {
    previewRef.current = next;
    setPreviewState(next);
  }, []);
  const frame = useRef<number | null>(null);
  const lastPublished = useRef(0);
  const [currentUs, setCurrentUs] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [ready, setReadyState] = useState(false);

  const publish = useCallback((force = false) => {
    const video = videoRef.current;
    if (!video) return;
    const us = Math.round(video.currentTime * US_PER_SECOND);
    const now = performance.now();
    if (force || now - lastPublished.current > 90) {
      lastPublished.current = now;
      setCurrentUs(us);
    }
    if (stopAt.current !== null && us >= stopAt.current) {
      stopAt.current = null;
      video.pause();
      const current = previewRef.current;
      if (current) {
        // Fim exclusivo: o instante do fim já é do trecho seguinte. Volta ao último quadro de dentro do trecho,
        // sem mudar nenhum tempo editorial, e registra onde o vídeo de fato parou.
        const rest = Math.max(current.startUs, current.endUs - PREVIEW_BACKOFF_US);
        video.currentTime = rest / US_PER_SECOND;
        setCurrentUs(rest);
        setPreview({ ...current, status: "ended", stoppedAtUs: us, restUs: rest });
      }
    }
  }, [setPreview]);

  const loop = useCallback(() => {
    publish();
    frame.current = requestAnimationFrame(loop);
  }, [publish]);

  const stopLoop = useCallback(() => {
    if (frame.current !== null) cancelAnimationFrame(frame.current);
    frame.current = null;
  }, []);

  useEffect(() => stopLoop, [stopLoop]);

  const detach = useRef<(() => void) | null>(null);

  const attach = useCallback(
    (element: HTMLVideoElement | null) => {
      if (videoRef.current === element) return;
      detach.current?.();
      detach.current = null;
      stopLoop();
      videoRef.current = element;
      setPlaying(false);
      if (!element) return;
      const onPlay = () => {
        // Tocar pelo controle do vídeo depois de uma prévia: a prévia acabou de vez.
        if (previewRef.current?.status === "ended") setPreview(null);
        setPlaying(true);
        setFrameUs(null);
        stopLoop();
        frame.current = requestAnimationFrame(loop);
      };
      const onPause = () => {
        setPlaying(false);
        stopLoop();
        publish(true);
        setFrameUs(shownUs.current);
      };
      const onTime = () => publish(true);
      // Tempo do quadro de fato posto na tela, quando o navegador informa (Chromium, Safari). O Chromium às vezes
      // desenha o quadro buscado antes do evento "seeked"; por isso o pedido fica sempre armado, em vez de ser
      // feito só ao terminar a busca. Busca que não muda de quadro não desenha nada: continua valendo o anterior.
      const video = element as HTMLVideoElement & {
        requestVideoFrameCallback?: (callback: (now: number, meta: { mediaTime: number }) => void) => number;
        cancelVideoFrameCallback?: (handle: number) => void;
      };
      let frameRequest: number | null = null;
      const onFrame = (_now: number, meta: { mediaTime: number }) => {
        shownUs.current = Math.round(meta.mediaTime * US_PER_SECOND);
        if (video.paused) setFrameUs(shownUs.current);
        frameRequest = video.requestVideoFrameCallback!(onFrame);
      };
      if (typeof video.requestVideoFrameCallback === "function") frameRequest = video.requestVideoFrameCallback(onFrame);
      const onSeeked = () => {
        const current = previewRef.current;
        if (current?.status === "ended" && Math.abs(element.currentTime * US_PER_SECOND - (current.restUs ?? -1)) > 1_000) {
          setPreview(null); // a pessoa levou o vídeo a outro instante
        }
        publish(true);
      };
      const onMetadata = () => {
        if (pendingSeek.current !== null) {
          element.currentTime = pendingSeek.current / US_PER_SECOND;
          pendingSeek.current = null;
        }
      };
      const events: [string, () => void][] = [
        ["play", onPlay],
        ["pause", onPause],
        ["ended", onPause],
        ["seeked", onSeeked],
        ["timeupdate", onTime],
        ["loadedmetadata", onMetadata],
      ];
      for (const [name, handler] of events) element.addEventListener(name, handler);
      detach.current = () => {
        for (const [name, handler] of events) element.removeEventListener(name, handler);
        if (frameRequest !== null) video.cancelVideoFrameCallback?.(frameRequest);
        shownUs.current = null;
        setFrameUs(null);
      };
    },
    [loop, publish, stopLoop, setPreview],
  );

  const seekInternal = useCallback((us: number) => {
    const target = Math.max(0, Math.round(us));
    const video = videoRef.current;
    setCurrentUs(target);
    if (!video || video.readyState < 1) {
      pendingSeek.current = target;
      return;
    }
    video.currentTime = target / US_PER_SECOND;
  }, []);

  const seekTo = useCallback(
    (us: number) => {
      stopAt.current = null;
      setPreview(null);
      seekInternal(us);
    },
    [seekInternal, setPreview],
  );

  const playRange = useCallback(
    (startUs: number, endUs: number, label = "Trecho") => {
      seekInternal(startUs);
      stopAt.current = endUs;
      setPreview({ label, startUs, endUs, status: "playing" });
      void videoRef.current?.play().catch(() => undefined);
    },
    [seekInternal, setPreview],
  );

  const togglePlay = useCallback(() => {
    const video = videoRef.current;
    if (!video) return;
    if (video.paused) {
      stopAt.current = null;
      setPreview(null);
      void video.play().catch(() => undefined);
    } else {
      video.pause();
    }
  }, []);

  const pause = useCallback(() => videoRef.current?.pause(), []);
  const setReady = useCallback((value: boolean) => setReadyState(value), []);

  const value = useMemo<PlayerInternals>(
    () => ({ currentUs, playing, ready, preview, frameUs, seekTo, playRange, togglePlay, pause, attach, setReady }),
    [currentUs, playing, ready, preview, frameUs, seekTo, playRange, togglePlay, pause, attach, setReady],
  );
  return <PlayerContext.Provider value={value}>{children}</PlayerContext.Provider>;
}

export function usePlayer(): PlayerApi {
  const context = useContext(PlayerContext);
  if (!context) throw new Error("usePlayer fora de PlayerProvider");
  return context;
}

export function usePlayerInternals(): PlayerInternals {
  const context = useContext(PlayerContext);
  if (!context) throw new Error("usePlayerInternals fora de PlayerProvider");
  return context;
}
