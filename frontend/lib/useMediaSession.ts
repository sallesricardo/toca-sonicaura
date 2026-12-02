import { useEffect, useRef, type RefObject } from "react";
import { coverUrl, type Track } from "@/lib/api";

type Options = {
  track: Track | null;
  playing: boolean;
  audioRef: RefObject<HTMLAudioElement | null>;
  onPrev: () => void;
  onNext: () => void;
};

/** Media Session: título/capa e botões na tela de bloqueio e nas notificações do celular. */
export function useMediaSession({ track, playing, audioRef, onPrev, onNext }: Options) {
  const cb = useRef({ onPrev, onNext });
  useEffect(() => {
    cb.current = { onPrev, onNext };
  });
  useEffect(() => {
    if (!("mediaSession" in navigator)) return;
    navigator.mediaSession.metadata = track
      ? new MediaMetadata({
          title: track.titulo,
          artist: track.artista_nome ?? "Artista Desconhecido",
          album: track.album_titulo ?? "",
          artwork:
            track.has_cover && track.album_id != null
              ? [{ src: new URL(coverUrl(track.album_id), location.href).href }]
              : [],
        })
      : null;
  }, [track?.id, track?.titulo, track?.artista_nome, track?.album_titulo, track?.album_id, track?.has_cover]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!("mediaSession" in navigator)) return;
    navigator.mediaSession.playbackState = track ? (playing ? "playing" : "paused") : "none";
  }, [playing, track != null]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!("mediaSession" in navigator)) return;
    const ms = navigator.mediaSession;
    const audio = () => audioRef.current;
    const set = (a: MediaSessionAction, h: MediaSessionActionHandler | null) => {
      try {
        ms.setActionHandler(a, h);
      } catch {}
    };
    set("play", () => void audio()?.play().catch(() => {}));
    set("pause", () => audio()?.pause());
    set("previoustrack", () => cb.current.onPrev());
    set("nexttrack", () => cb.current.onNext());
    set("seekto", (d) => {
      if (d.seekTime != null && audio()) audio()!.currentTime = d.seekTime;
    });
    return () => {
      (["play", "pause", "previoustrack", "nexttrack", "seekto"] as const).forEach((a) => set(a, null));
    };
  }, [audioRef]);
}
