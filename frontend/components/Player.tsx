"use client";

import { useEffect, useRef, useState } from "react";
import { formatTime, streamUrl, type Track } from "@/lib/api";
import Cover from "./Cover";

type Props = {
  track: Track | null;
  hasPrev: boolean;
  hasNext: boolean;
  onPrev: () => void;
  onNext: () => void;
  onPlayingChange: (playing: boolean) => void;
};

const VOLUME_KEY = "sonicaura:volume";

export default function Player({
  track,
  hasPrev,
  hasNext,
  onPrev,
  onNext,
  onPlayingChange,
}: Props) {
  const audioRef = useRef<HTMLAudioElement>(null);
  const [playing, setPlaying] = useState(false);
  const [current, setCurrent] = useState(0);
  const [duration, setDuration] = useState(0);
  const [volume, setVolume] = useState(1);
  const [error, setError] = useState<string | null>(null);

  // Restaura o volume salvo (localStorage só existe no cliente; ler no mount
  // evita divergência de hidratação com o HTML renderizado no servidor)
  useEffect(() => {
    try {
      const saved = Number(localStorage.getItem(VOLUME_KEY));
      // eslint-disable-next-line react-hooks/set-state-in-effect
      if (saved > 0 && saved <= 1) setVolume(saved);
    } catch {}
  }, []);

  useEffect(() => {
    if (audioRef.current) audioRef.current.volume = volume;
    try {
      localStorage.setItem(VOLUME_KEY, String(volume));
    } catch {}
  }, [volume]);

  // Troca de faixa: carrega e toca. Depende só do id: editar os metadados da faixa
  // que está tocando atualiza `track`, mas não pode reiniciar a música.
  const trackId = track?.id;
  useEffect(() => {
    const audio = audioRef.current;
    if (!audio || trackId == null) return;
    setError(null);
    setCurrent(0);
    setDuration(0);
    audio.src = streamUrl(trackId);
    audio.play().catch(() => {
      /* autoplay bloqueado ou erro: o evento "error"/botão cuidam disso */
    });
  }, [trackId]);

  function togglePlay() {
    const audio = audioRef.current;
    if (!audio || !track) return;
    if (audio.paused) audio.play().catch(() => {});
    else audio.pause();
  }

  function seek(value: number) {
    const audio = audioRef.current;
    if (!audio) return;
    audio.currentTime = value;
    setCurrent(value);
  }

  return (
    <div className="border-t border-white/10 bg-zinc-950/90 backdrop-blur">
      <audio
        ref={audioRef}
        preload="metadata"
        onPlay={() => {
          setPlaying(true);
          onPlayingChange(true);
        }}
        onPause={() => {
          setPlaying(false);
          onPlayingChange(false);
        }}
        onTimeUpdate={(e) => setCurrent(e.currentTarget.currentTime)}
        onLoadedMetadata={(e) => {
          if (Number.isFinite(e.currentTarget.duration))
            setDuration(e.currentTarget.duration);
        }}
        onEnded={() => (hasNext ? onNext() : setPlaying(false))}
        onError={() => setError("Não foi possível reproduzir esta faixa.")}
      />

      <div className="mx-auto flex max-w-5xl flex-col gap-2 px-4 py-3 sm:flex-row sm:items-center sm:gap-6">
        <div className="flex min-w-0 items-center gap-3 sm:w-1/4">
          {track ? (
            <>
              <Cover albumId={track.album_id} hasCover={track.has_cover} size={44} />
              <div className="min-w-0">
                <p className="truncate text-sm font-medium text-white">
                  {track.titulo}
                </p>
                <p className="truncate text-xs text-zinc-400">
                  {error ?? track.artista_nome ?? "Artista Desconhecido"}
                </p>
              </div>
            </>
          ) : (
            <p className="text-sm text-zinc-500">Nada tocando</p>
          )}
        </div>

        <div className="flex flex-1 flex-col gap-1">
          <div className="flex items-center justify-center gap-3">
            <button
              onClick={onPrev}
              disabled={!hasPrev}
              aria-label="Faixa anterior"
              className="rounded-full p-2 text-zinc-300 transition hover:text-white disabled:opacity-30"
            >
              <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><path d="M6 6h2v12H6zM9.5 12 18 6v12z" /></svg>
            </button>
            <button
              onClick={togglePlay}
              disabled={!track}
              aria-label={playing ? "Pausar" : "Tocar"}
              className="flex h-10 w-10 items-center justify-center rounded-full bg-emerald-400 text-zinc-950 transition hover:bg-emerald-300 disabled:opacity-30"
            >
              {playing ? (
                <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><path d="M6 5h4v14H6zM14 5h4v14h-4z" /></svg>
              ) : (
                <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><path d="M8 5v14l11-7z" /></svg>
              )}
            </button>
            <button
              onClick={onNext}
              disabled={!hasNext}
              aria-label="Próxima faixa"
              className="rounded-full p-2 text-zinc-300 transition hover:text-white disabled:opacity-30"
            >
              <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><path d="M16 6h2v12h-2zM6 18V6l8.5 6z" /></svg>
            </button>
          </div>

          <div className="flex items-center gap-2 text-xs tabular-nums text-zinc-400">
            <span className="w-10 text-right">{formatTime(current)}</span>
            <input
              type="range"
              min={0}
              max={duration || 0}
              step={0.1}
              value={Math.min(current, duration || 0)}
              onChange={(e) => seek(Number(e.target.value))}
              disabled={!track || !duration}
              aria-label="Posição da faixa"
              className="h-1 flex-1 cursor-pointer accent-emerald-400 disabled:cursor-default"
            />
            <span className="w-10">{formatTime(duration)}</span>
          </div>
        </div>

        <div className="hidden items-center gap-2 sm:flex sm:w-1/4 sm:justify-end">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" className="text-zinc-400"><path d="M3 9v6h4l5 5V4L7 9zm13.5 3A4.5 4.5 0 0 0 14 8v8a4.5 4.5 0 0 0 2.5-4z" /></svg>
          <input
            type="range"
            min={0}
            max={1}
            step={0.01}
            value={volume}
            onChange={(e) => setVolume(Number(e.target.value))}
            aria-label="Volume"
            className="h-1 w-24 cursor-pointer accent-emerald-400"
          />
        </div>
      </div>
    </div>
  );
}
