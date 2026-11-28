"use client";

import { useEffect, useState } from "react";
import { fetchTracks, formatTime, type Track } from "@/lib/api";
import Cover from "./Cover";

type Props = {
  dataVersion: number;
  scanning: boolean;
  currentId: number | null;
  playing: boolean;
  onPlay: (track: Track, queue: Track[]) => void;
  onEdit: (track: Track) => void;
  onDelete: (track: Track) => void;
};

export default function Library({ dataVersion, scanning, currentId, playing, onPlay, onEdit, onDelete }: Props) {
  const [query, setQuery] = useState("");
  const [tracks, setTracks] = useState<Track[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Busca com debounce; cancela requisições antigas
  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(
      async () => {
        setLoading(true);
        try {
          setTracks(await fetchTracks(query, controller.signal));
          setError(null);
        } catch (e) {
          if (controller.signal.aborted) return;
          setError(
            e instanceof Error ? e.message : "Não foi possível conectar ao backend.",
          );
        } finally {
          if (!controller.signal.aborted) setLoading(false);
        }
      },
      query ? 250 : 0,
    );
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [query, dataVersion]);

  return (
    <div className="mx-auto max-w-5xl px-2 py-2 sm:px-4">
      <input
        type="search"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        placeholder="Buscar título, artista ou álbum…"
        aria-label="Buscar"
        className="mb-2 w-full rounded-full border border-white/10 bg-white/5 px-4 py-2 text-sm outline-none placeholder:text-zinc-500 focus:border-emerald-400/60"
      />
      {error ? (
        <p className="p-6 text-center text-sm text-red-400" role="alert">
          {error}
          <br />
          <span className="text-zinc-500">
            Verifique se o backend está rodando e se o CORS permite esta origem.
          </span>
        </p>
      ) : loading && tracks.length === 0 ? (
        <p className="p-6 text-center text-sm text-zinc-500">Carregando…</p>
      ) : tracks.length === 0 ? (
        <p className="p-6 text-center text-sm text-zinc-500">
          {scanning
            ? "Indexando sua biblioteca… as faixas aparecem aqui em instantes."
            : query
              ? "Nenhuma faixa encontrada para essa busca."
              : "Nenhuma faixa indexada ainda. Coloque músicas em MUSIC_DIR e clique em “Escanear biblioteca”."}
        </p>
      ) : (
        <ul className={loading ? "opacity-60 transition" : "transition"}>
          {tracks.map((t, i) => {
            const active = t.id === currentId;
            return (
              <li key={t.id} className={`flex items-center rounded-md transition hover:bg-white/5 ${active ? "bg-white/10" : ""}`}>
                <button
                  onClick={() => onPlay(t, tracks)}
                  aria-current={active ? "true" : undefined}
                  className="grid min-w-0 flex-1 grid-cols-[2rem_2.5rem_1fr_auto] items-center gap-3 px-3 py-2 text-left sm:grid-cols-[2rem_2.5rem_2fr_1.5fr_auto]"
                >
                  <span className="text-center text-xs tabular-nums text-zinc-500">
                    {active && playing ? <span className="text-emerald-400">▶</span> : i + 1}
                  </span>
                  <Cover albumId={t.album_id} hasCover={t.has_cover} size={40} />
                  <span className="min-w-0">
                    <span className={`block truncate text-sm ${active ? "text-emerald-400" : ""}`}>
                      {t.titulo}
                    </span>
                    <span className="block truncate text-xs text-zinc-400 sm:hidden">
                      {t.artista_nome ?? "Artista Desconhecido"}
                    </span>
                  </span>
                  <span className="hidden min-w-0 sm:block">
                    <span className="block truncate text-sm text-zinc-300">
                      {t.artista_nome ?? "Artista Desconhecido"}
                    </span>
                    <span className="block truncate text-xs text-zinc-500">
                      {t.album_titulo ?? "Álbum Desconhecido"}
                    </span>
                  </span>
                  <span className="text-xs tabular-nums text-zinc-500">
                    {formatTime(t.duracao_segundos)}
                  </span>
                </button>
                <button
                  onClick={() => onEdit(t)}
                  aria-label={`Editar metadados de ${t.titulo}`}
                  title="Editar metadados"
                  className="rounded-full p-2 text-zinc-500 transition hover:bg-white/10 hover:text-white"
                >
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M3 17.25V21h3.75L17.8 9.94l-3.75-3.75zM20.7 7.04a1 1 0 0 0 0-1.41l-2.34-2.34a1 1 0 0 0-1.41 0l-1.83 1.83 3.75 3.75z" /></svg>
                </button>
                <button
                  onClick={() => onDelete(t)}
                  aria-label={`Mover ${t.titulo} para a lixeira`}
                  title="Mover para a lixeira"
                  className="mr-2 rounded-full p-2 text-zinc-500 transition hover:bg-white/10 hover:text-red-300"
                >
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M6 19a2 2 0 0 0 2 2h8a2 2 0 0 0 2-2V7H6zM19 4h-3.5l-1-1h-5l-1 1H5v2h14z" /></svg>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
