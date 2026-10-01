import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { US_PER_SECOND } from "../lib/time";

/** Controle do vídeo compartilhado pela tela de revisão (lista de blocos, falas, frames). */
export interface PlayerApi {
  currentUs: number;
  playing: boolean;
  /** Há vídeo carregado capaz de buscar/tocar. */
  ready: boolean;
  seekTo: (us: number) => void;
  /** Toca de `startUs` e pausa sozinho em `endUs`. */
  playRange: (startUs: number, endUs: number) => void;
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
    }
  }, []);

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
        setPlaying(true);
        stopLoop();
        frame.current = requestAnimationFrame(loop);
      };
      const onPause = () => {
        setPlaying(false);
        stopLoop();
        publish(true);
      };
      const onTime = () => publish(true);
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
        ["seeked", onTime],
        ["timeupdate", onTime],
        ["loadedmetadata", onMetadata],
      ];
      for (const [name, handler] of events) element.addEventListener(name, handler);
      detach.current = () => {
        for (const [name, handler] of events) element.removeEventListener(name, handler);
      };
    },
    [loop, publish, stopLoop],
  );

  const seekTo = useCallback((us: number) => {
    const target = Math.max(0, Math.round(us));
    setCurrentUs(target);
    stopAt.current = null;
    const video = videoRef.current;
    if (!video || video.readyState < 1) {
      pendingSeek.current = target;
      return;
    }
    video.currentTime = target / US_PER_SECOND;
  }, []);

  const playRange = useCallback(
    (startUs: number, endUs: number) => {
      seekTo(startUs);
      stopAt.current = endUs;
      void videoRef.current?.play().catch(() => undefined);
    },
    [seekTo],
  );

  const togglePlay = useCallback(() => {
    const video = videoRef.current;
    if (!video) return;
    if (video.paused) {
      stopAt.current = null;
      void video.play().catch(() => undefined);
    } else {
      video.pause();
    }
  }, []);

  const pause = useCallback(() => videoRef.current?.pause(), []);
  const setReady = useCallback((value: boolean) => setReadyState(value), []);

  const value = useMemo<PlayerInternals>(
    () => ({ currentUs, playing, ready, seekTo, playRange, togglePlay, pause, attach, setReady }),
    [currentUs, playing, ready, seekTo, playRange, togglePlay, pause, attach, setReady],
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
