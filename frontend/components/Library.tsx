"use client";

import { useCallback, useEffect, useState } from "react";
import {
  fetchScanStatus,
  fetchTracks,
  formatTime,
  startScan,
  type ScanStatus,
  type Track,
} from "@/lib/api";
import Player from "./Player";

export default function Library() {
  const [query, setQuery] = useState("");
  const [tracks, setTracks] = useState<Track[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [currentId, setCurrentId] = useState<number | null>(null);
  const [playing, setPlaying] = useState(false);
  const [scan, setScan] = useState<ScanStatus | null>(null);
  const [scanError, setScanError] = useState<string | null>(null);
  // Só mostra o resumo de um scan que acompanhamos nesta sessão (não um antigo)
  const [showScanResult, setShowScanResult] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);

  // Busca com debounce; cancela requisições antigas
  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(
      async () => {
        setLoading(true);
        try {
          const data = await fetchTracks(query, controller.signal);
          setTracks(data);
          setError(null);
        } catch (e) {
          if (controller.signal.aborted) return;
          setError(
            e instanceof Error
              ? e.message
              : "Não foi possível conectar ao backend.",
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
  }, [query, reloadKey]);

  const currentIndex = tracks.findIndex((t) => t.id === currentId);
  const currentTrack = currentIndex >= 0 ? tracks[currentIndex] : null;
  // Mantém a faixa tocando mesmo que a busca a tire da lista
  const [lastTrack, setLastTrack] = useState<Track | null>(null);
  const playerTrack = currentTrack ?? lastTrack;

  const play = useCallback((t: Track) => {
    setCurrentId(t.id);
    setLastTrack(t);
  }, []);

  const step = (delta: number) => {
    const next = tracks[currentIndex + delta];
    if (next) play(next);
  };

  const scanning = scan?.state === "running";

  // Ao abrir a página, retoma o acompanhamento se já houver um scan rodando
  useEffect(() => {
    fetchScanStatus()
      .then((st) => {
        if (st.state === "running") {
          setScan(st);
          setShowScanResult(true);
        }
      })
      .catch(() => {});
  }, []);

  // Polling enquanto o scan roda; atualiza a lista periodicamente e ao terminar
  useEffect(() => {
    if (!scanning) return;
    let ticks = 0;
    const timer = setInterval(async () => {
      try {
        const st = await fetchScanStatus();
        setScan(st);
        ticks += 1;
        if (st.state !== "running") {
          setReloadKey((k) => k + 1);
        } else if (ticks % 2 === 0) {
          setReloadKey((k) => k + 1);
        }
      } catch {
        setScanError("Conexão com o backend perdida durante o scan.");
      }
    }, 500);
    return () => clearInterval(timer);
  }, [scanning]);

  async function handleScan() {
    setScanError(null);
    setShowScanResult(true);
    try {
      setScan(await startScan());
    } catch (e) {
      setScanError(e instanceof Error ? e.message : "Falha ao escanear.");
    }
  }

  const pct =
    scan && scan.total > 0 ? Math.round((scan.processed / scan.total) * 100) : 0;

  return (
    <div className="flex h-dvh flex-col bg-zinc-950 text-zinc-100">
      <header className="border-b border-white/10">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center gap-3 px-4 py-3">
          <h1 className="mr-auto text-lg font-semibold tracking-tight">
            Toca <span className="text-emerald-400">SonicAura</span>
          </h1>
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Buscar título, artista ou álbum…"
            aria-label="Buscar"
            className="w-full rounded-full border border-white/10 bg-white/5 px-4 py-2 text-sm outline-none placeholder:text-zinc-500 focus:border-emerald-400/60 sm:w-80"
          />
          <button
            onClick={handleScan}
            disabled={scanning}
            className="rounded-full border border-white/15 px-4 py-2 text-sm transition hover:bg-white/10 disabled:opacity-50"
          >
            {scanning ? "Escaneando…" : "Escanear biblioteca"}
          </button>
        </div>
        {(scanError || (showScanResult && scan && scan.state !== "idle")) && (
          <div className="mx-auto max-w-5xl px-4 pb-3" role="status">
            {scanError ? (
              <p className="text-xs text-red-400">{scanError}</p>
            ) : scan?.state === "running" ? (
              <>
                <div
                  className="h-1.5 overflow-hidden rounded-full bg-white/10"
                  role="progressbar"
                  aria-valuemin={0}
                  aria-valuemax={100}
                  aria-valuenow={pct}
                  aria-label="Progresso do scan"
                >
                  <div
                    className="h-full bg-emerald-400 transition-[width] duration-300"
                    style={{ width: `${scan.total ? pct : 5}%` }}
                  />
                </div>
                <p className="mt-1 truncate text-xs text-zinc-400">
                  {scan.total
                    ? `Escaneando ${scan.processed}/${scan.total}`
                    : "Procurando arquivos…"}
                  {scan.current_file ? ` · ${scan.current_file}` : ""}
                </p>
              </>
            ) : scan?.state === "failed" ? (
              <p className="text-xs text-red-400">
                O scan falhou: {scan.fatal_error ?? "erro desconhecido"}
              </p>
            ) : scan ? (
              <p className="text-xs text-zinc-400">
                Scan concluído · {scan.total} arquivos · {scan.added} novos ·{" "}
                {scan.updated} atualizados · {scan.unchanged} inalterados
                {scan.missing ? ` · ${scan.missing} ausentes` : ""}
                {scan.error_count ? ` · ${scan.error_count} erros` : ""}
              </p>
            ) : null}
          </div>
        )}
      </header>

      <main className="flex-1 overflow-y-auto">
        <div className="mx-auto max-w-5xl px-2 py-2 sm:px-4">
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
                  <li key={t.id}>
                    <button
                      onClick={() => play(t)}
                      aria-current={active ? "true" : undefined}
                      className={`grid w-full grid-cols-[2rem_1fr_auto] items-center gap-3 rounded-md px-3 py-2 text-left transition hover:bg-white/5 sm:grid-cols-[2rem_2fr_1.5fr_auto] ${active ? "bg-white/10" : ""}`}
                    >
                      <span className="text-center text-xs tabular-nums text-zinc-500">
                        {active && playing ? (
                          <span className="text-emerald-400">▶</span>
                        ) : (
                          i + 1
                        )}
                      </span>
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
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </main>

      <Player
        track={playerTrack}
        hasPrev={currentIndex > 0}
        hasNext={currentIndex >= 0 && currentIndex < tracks.length - 1}
        onPrev={() => step(-1)}
        onNext={() => step(1)}
        onPlayingChange={setPlaying}
      />
    </div>
  );
}
