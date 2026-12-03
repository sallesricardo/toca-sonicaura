"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { deleteLyrics, fetchLyrics, fetchLyricsOnline, type Lyrics, type Track } from "@/lib/api";
import { activeLine, parseLrc } from "@/lib/lrc";

/** Texto para ler: a letra simples ou, se só houver a sincronizada, ela sem as marcas de tempo. */
function readable(l: Lyrics): string {
  if (l.plain) return l.plain;
  return (l.synced ?? "").replace(/^\s*(\[[^\]]*\])+\s?/gm, "");
}

/** Letra da faixa: guardada no app, ou buscada no LRCLIB quando alguém pede. */
export default function LyricsDialog({
  track,
  canManage,
  playing,
  getPosition,
  onSeek,
  onClose,
}: {
  track: Track;
  canManage: boolean;
  /** Esta é a faixa que está carregada no player: a letra sincronizada acompanha o tempo */
  playing: boolean;
  getPosition: () => number;
  onSeek: (seconds: number) => void;
  onClose: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const [lyrics, setLyrics] = useState<Lyrics | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [active, setActive] = useState(-1);
  const activeRef = useRef<HTMLLIElement>(null);
  const lines = useMemo(() => parseLrc(lyrics?.synced), [lyrics?.synced]);
  const follow = playing && lines.length > 0;

  useEffect(() => {
    const dialog = ref.current;
    if (dialog && !dialog.open) dialog.showModal();
    const c = new AbortController();
    fetchLyrics(track.id, c.signal)
      .then(setLyrics)
      .catch((e) => !c.signal.aborted && setError(e instanceof Error ? e.message : "Falha ao carregar."));
    return () => c.abort();
  }, [track.id]);

  // acompanha o tempo do player (4x por segundo) enquanto esta é a faixa carregada
  useEffect(() => {
    if (!follow) return;
    const tick = () => setActive(activeLine(lines, getPosition()));
    const id = setInterval(tick, 250);
    tick();
    return () => clearInterval(id);
  }, [follow, lines, getPosition]);

  useEffect(() => {
    const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    activeRef.current?.scrollIntoView({ block: "center", behavior: reduce ? "auto" : "smooth" });
  }, [active]);

  async function run(action: () => Promise<Lyrics | void>, onDone: (r: Lyrics | void) => void) {
    setBusy(true);
    setError(null);
    try {
      onDone(await action());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Falha na operação.");
    } finally {
      setBusy(false);
    }
  }

  const btn = "rounded-full border border-white/15 px-4 py-2 text-sm transition hover:bg-white/10 disabled:opacity-50";

  return (
    <dialog
      ref={ref}
      onClose={onClose}
      onClick={(e) => e.target === ref.current && onClose()}
      aria-labelledby="lyrics-title"
      className="m-auto max-h-[90dvh] w-[min(36rem,calc(100vw-2rem))] rounded-xl border border-white/10 bg-zinc-900 p-0 text-zinc-100 backdrop:bg-black/70"
    >
      <div className="p-5">
        <h2 id="lyrics-title" className="text-base font-semibold">Letra</h2>
        <p className="mb-4 truncate text-xs text-zinc-400">
          {track.titulo} · {track.artista_nome ?? "Artista Desconhecido"}
        </p>

        {!lyrics && !error && <p className="text-sm text-zinc-400">Carregando…</p>}

        {lyrics?.disponivel && (
          lyrics.instrumental && !lyrics.plain && !lyrics.synced ? (
            <p className="text-sm text-zinc-400">Faixa instrumental.</p>
          ) : (
            follow ? (
              <ul aria-label="Letra sincronizada" className="mb-3 max-h-[55dvh] space-y-1 overflow-y-auto text-sm leading-relaxed">
                {lines.map((l, i) => (
                  <li key={`${l.time}-${i}`} ref={i === active ? activeRef : undefined}>
                    <button
                      onClick={() => onSeek(l.time)}
                      aria-current={i === active ? "true" : undefined}
                      className={`block w-full rounded px-2 py-0.5 text-left transition ${i === active ? "bg-emerald-400/10 font-medium text-emerald-300" : "text-zinc-400 hover:text-zinc-100"}`}
                    >
                      {l.text || "♪"}
                    </button>
                  </li>
                ))}
              </ul>
            ) : (
              <pre className="mb-3 max-h-[55dvh] overflow-y-auto whitespace-pre-wrap font-sans text-sm leading-relaxed">{readable(lyrics)}</pre>
            )
          )
        )}

        {lyrics && !lyrics.disponivel && (
          <p className="mb-3 text-sm text-zinc-400">
            Ainda não há letra guardada para esta faixa. Ao buscar, o título, o artista, o álbum e a duração são enviados ao LRCLIB.
          </p>
        )}

        {error && <p role="alert" className="mb-3 text-sm text-red-400">{error}</p>}

        <div className="flex flex-wrap justify-end gap-2">
          {lyrics?.disponivel && canManage && (
            <button
              disabled={busy}
              onClick={() => run(() => deleteLyrics(track.id), () => setLyrics({ ...lyrics, disponivel: false, plain: null, synced: null }))}
              className={btn}
            >
              Remover a letra guardada
            </button>
          )}
          {lyrics && (
            <button disabled={busy} onClick={() => run(() => fetchLyricsOnline(track.id), (r) => r && setLyrics(r))} className={btn}>
              {busy ? "Buscando…" : lyrics.disponivel ? "Buscar de novo" : "Buscar letra online"}
            </button>
          )}
          <button onClick={onClose} className={btn}>Fechar</button>
        </div>
      </div>
    </dialog>
  );
}
