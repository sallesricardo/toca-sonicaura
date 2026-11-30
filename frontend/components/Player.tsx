"use client";

import { useEffect, useImperativeHandle, useRef, useState, type Ref } from "react";
import { coverUrl, formatTime, streamUrl, type Track } from "@/lib/api";
import type { RepeatMode } from "@/lib/usePlayerQueue";
import { sendNowPlaying, uid } from "@/lib/nowPlaying";
import Cover from "./Cover";
import FavoriteButton from "./FavoriteButton";

/** Controles expostos ao Shell (atalhos de teclado). */
export type PlayerHandle = {
  toggle: () => void;
  seekBy: (seconds: number) => void;
  volumeBy: (delta: number) => void;
  toggleMute: () => void;
  /** Segundos já tocados da faixa atual */
  getPosition: () => number;
};

type Props = {
  ref?: Ref<PlayerHandle>;
  track: Track | null;
  /** Muda para reiniciar a mesma faixa (ex.: "repetir uma", clicar de novo) */
  nonce: number;
  /** false = carrega a faixa sem tocar (fila restaurada ao abrir a página) */
  autoplay: boolean;
  /** segundos em que a faixa começa */
  startAt: number;
  hasPrev: boolean;
  hasNext: boolean;
  shuffle: boolean;
  repeat: RepeatMode;
  queueCount: number;
  queueOpen: boolean;
  isFavorite: boolean;
  /** false = sem login: não há favoritas */
  canFavorite: boolean;
  onToggleFavorite: () => void;
  onPrev: () => void;
  onNext: () => void;
  /** Avança sozinho; devolve a faixa que passa a tocar (ou null no fim da fila) */
  onEnded: () => { track: Track; nonce: number } | null;
  onToggleShuffle: () => void;
  onCycleRepeat: () => void;
  onToggleQueue: () => void;
  onPlayingChange: (playing: boolean) => void;
};

const VOLUME_KEY = "sonicaura:volume";

export default function Player({
  ref,
  track,
  nonce,
  autoplay,
  startAt,
  hasNext,
  shuffle,
  repeat,
  queueCount,
  queueOpen,
  isFavorite,
  canFavorite,
  onToggleFavorite,
  onPrev,
  onNext,
  onEnded,
  onToggleShuffle,
  onCycleRepeat,
  onToggleQueue,
  onPlayingChange,
}: Props) {
  const audioRef = useRef<HTMLAudioElement>(null);
  const [playing, setPlaying] = useState(false);
  const [current, setCurrent] = useState(0);
  const [duration, setDuration] = useState(0);
  const [volume, setVolume] = useState(1);
  const [muted, setMuted] = useState(false);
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

  // "id:nonce" da faixa que o fim-da-faixa já carregou, para o efeito abaixo não recarregá-la
  const preloadedKey = useRef<string | null>(null);
  // "Tocando agora" (outros dispositivos): qual faixa/execução está carregada, sem esperar o React
  const currentId = useRef<number | null>(null);
  const playId = useRef<string | null>(null);
  const lastBeat = useRef(0);
  const pendingStart = useRef<number | null>(null); // posição de retomada ainda não aplicada
  const startRef = useRef({ autoplay, startAt });
  useEffect(() => {
    startRef.current = { autoplay, startAt };
  });

  // Troca de faixa: carrega e toca. Depende só do id: editar os metadados da faixa
  // que está tocando atualiza `track`, mas não pode reiniciar a música.
  const trackId = track?.id;
  useEffect(() => {
    const audio = audioRef.current;
    if (!audio) return;
    currentId.current = trackId ?? null;
    if (trackId == null) {
      playId.current = null;
      // A fila ficou sem faixa atual: para e solta o arquivo
      audio.pause();
      audio.removeAttribute("src");
      audio.load();
      return;
    }
    if (preloadedKey.current === `${trackId}:${nonce}`) {
      preloadedKey.current = null; // já carregada pelo handler de "ended"
      return;
    }
    playId.current = uid();
    audio.src = streamUrl(trackId);
    const { autoplay: auto, startAt: from } = startRef.current;
    pendingStart.current = from > 0 ? from : null;
    // retomada: posiciona assim que a duração for conhecida
    const onMeta = () => {
      audio.currentTime = from;
      setCurrent(from);
      pendingStart.current = null;
    };
    if (from > 0) audio.addEventListener("loadedmetadata", onMeta, { once: true });
    if (auto) {
      audio.play().catch(() => {
        /* autoplay bloqueado ou erro: o evento "error"/botão cuidam disso */
      });
    }
    // trocou de faixa antes de carregar: a retomada antiga não pode atingir a nova
    return () => audio.removeEventListener("loadedmetadata", onMeta);
  }, [trackId, nonce]);

  useEffect(() => {
    if (audioRef.current) audioRef.current.muted = muted;
  }, [muted]);

  // A fila ficou sem faixa: o servidor deixa de mostrar este dispositivo
  useEffect(() => {
    if (trackId == null && lastBeat.current > 0) beat();
  }, [trackId]);

  // Título da aba: "Música — Artista" enquanto há faixa
  useEffect(() => {
    document.title = track
      ? `${track.titulo} — ${track.artista_nome ?? "Artista Desconhecido"} · Toca SonicAura`
      : "Toca SonicAura";
  }, [track?.titulo, track?.artista_nome, track != null]); // eslint-disable-line react-hooks/exhaustive-deps

  // Media Session: título/capa e botões na tela de bloqueio e nas notificações do celular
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
  }, []);

  useImperativeHandle(ref, () => ({
    toggle: togglePlay,
    seekBy: (sec) => {
      const a = audioRef.current;
      if (!a || !a.duration || !Number.isFinite(a.duration)) return;
      seek(Math.min(Math.max(a.currentTime + sec, 0), a.duration));
    },
    volumeBy: (d) => setVolume((v) => Math.min(1, Math.max(0, Math.round((v + d) * 100) / 100))),
    toggleMute: () => setMuted((m) => !m),
    // enquanto a retomada não foi aplicada, a posição "real" ainda é a guardada
    getPosition: () => pendingStart.current ?? audioRef.current?.currentTime ?? 0,
  }));

  /** Informa o servidor (a cada ~5 s tocando e a cada play/pause). Falhas são ignoradas. */
  function beat() {
    const audio = audioRef.current;
    if (!audio) return;
    lastBeat.current = Date.now();
    const id = currentId.current;
    void sendNowPlaying({
      track_id: id,
      play_id: playId.current,
      playing: id != null && !audio.paused && !audio.ended,
      position: Number.isFinite(audio.currentTime) ? audio.currentTime : 0,
      duration: Number.isFinite(audio.duration) ? audio.duration : null,
    });
  }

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
        onLoadStart={() => {
          // nova faixa (ou reinício): zera o estado exibido
          setError(null);
          setCurrent(0);
          setDuration(0);
        }}
        onPlay={() => {
          setPlaying(true);
          onPlayingChange(true);
          beat();
        }}
        onPause={() => {
          setPlaying(false);
          onPlayingChange(false);
          beat();
        }}
        onTimeUpdate={(e) => {
          setCurrent(e.currentTarget.currentTime);
          if (Date.now() - lastBeat.current >= 5000) beat();
        }}
        onLoadedMetadata={(e) => {
          if (Number.isFinite(e.currentTarget.duration))
            setDuration(e.currentTarget.duration);
        }}
        onEnded={(e) => {
          // Troca a faixa aqui mesmo, de forma síncrona: com a tela bloqueada o React pode
          // demorar a renderizar e o sistema suspende o áudio se nada tocar logo em seguida.
          const audio = e.currentTarget;
          const nxt = onEnded();
          if (!nxt) return;
          preloadedKey.current = `${nxt.track.id}:${nxt.nonce}`;
          currentId.current = nxt.track.id;
          playId.current = uid();
          pendingStart.current = null;
          audio.src = streamUrl(nxt.track.id);
          audio.play().catch(() => {});
        }}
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
              {canFavorite && <FavoriteButton active={isFavorite} title={track.titulo} onToggle={onToggleFavorite} className="shrink-0" />}
            </>
          ) : (
            <p className="text-sm text-zinc-500">Nada tocando</p>
          )}
        </div>

        <div className="flex flex-1 flex-col gap-1">
          <div className="flex items-center justify-center gap-3">
            <button
              onClick={onToggleShuffle}
              aria-label="Ordem aleatória"
              aria-pressed={shuffle}
              title="Aleatório (S)"
              className={`rounded-full p-2 transition hover:text-white ${shuffle ? "text-emerald-400" : "text-zinc-500"}`}
            >
              <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M10.6 9.2 5.4 4 4 5.4l5.2 5.2zM14.5 4l2.05 2.05L4 18.6 5.4 20 17.95 7.45 20 9.5V4zm.33 9.4-1.4 1.4 3.12 3.15L14.5 20H20v-5.5l-2.05 2.05z" /></svg>
            </button>
            <button
              onClick={onPrev}
              disabled={!track}
              aria-label="Faixa anterior"
              title="Anterior (P)"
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
              title="Próxima (N)"
              className="rounded-full p-2 text-zinc-300 transition hover:text-white disabled:opacity-30"
            >
              <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><path d="M16 6h2v12h-2zM6 18V6l8.5 6z" /></svg>
            </button>
            <button
              onClick={onCycleRepeat}
              aria-label={`Repetir: ${repeat === "off" ? "desligado" : repeat === "all" ? "fila toda" : "uma faixa"}`}
              aria-pressed={repeat !== "off"}
              title="Repetir (R)"
              className={`relative rounded-full p-2 transition hover:text-white ${repeat !== "off" ? "text-emerald-400" : "text-zinc-500"}`}
            >
              <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M7 7h10v3l4-4-4-4v3H5v6h2zm10 10H7v-3l-4 4 4 4v-3h12v-6h-2z" /></svg>
              {repeat === "one" && (
                <span className="absolute right-0.5 top-0.5 text-[9px] font-bold leading-none">1</span>
              )}
            </button>
          </div>

          <div className="flex items-center gap-2 text-xs tabular-nums text-zinc-400">
            <span className="w-10 text-right">{formatTime(track ? current : 0)}</span>
            <input
              type="range"
              min={0}
              max={duration || 0}
              step={0.1}
              value={track ? Math.min(current, duration || 0) : 0}
              onChange={(e) => seek(Number(e.target.value))}
              disabled={!track || !duration}
              aria-label="Posição da faixa"
              className="h-1 flex-1 cursor-pointer accent-emerald-400 disabled:cursor-default"
            />
            <span className="w-10">{formatTime(track ? duration : 0)}</span>
          </div>
        </div>

        <div className="flex items-center justify-end gap-2 sm:w-1/4">
          <button
            onClick={onToggleQueue}
            aria-label="Fila de reprodução"
            aria-expanded={queueOpen}
            title="Fila (Q)"
            className={`mr-2 flex items-center gap-1 rounded-full px-2 py-1 text-xs transition hover:text-white ${queueOpen ? "bg-white/10 text-white" : "text-zinc-400"}`}
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M3 13h12v-2H3zm0-6v2h12V7zm0 10h8v-2H3zm14-4v6l5-3z" /></svg>
            {queueCount}
          </button>
          <button
            onClick={() => setMuted((m) => !m)}
            aria-label={muted ? "Reativar o som" : "Silenciar"}
            title="Silenciar (M)"
            className={`hidden sm:block ${muted ? "text-red-300" : "text-zinc-400 hover:text-white"}`}
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M3 9v6h4l5 5V4L7 9zm13.5 3A4.5 4.5 0 0 0 14 8v8a4.5 4.5 0 0 0 2.5-4z" /></svg>
          </button>
          <input
            type="range"
            min={0}
            max={1}
            step={0.01}
            value={volume}
            onChange={(e) => setVolume(Number(e.target.value))}
            aria-label="Volume"
            className="hidden h-1 w-24 cursor-pointer accent-emerald-400 sm:block"
          />
        </div>
      </div>
    </div>
  );
}
