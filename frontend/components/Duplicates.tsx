"use client";

import { useCallback, useEffect, useState } from "react";
import {
  fetchDuplicates,
  formatSize,
  formatTime,
  resolveDuplicate,
  type DuplicateGroup,
  type DuplicateMethod,
  type ResolveAction,
  type Track,
} from "@/lib/api";

type Props = {
  dataVersion: number;
  scanning: boolean;
  currentId: number | null;
  playing: boolean;
  onPlay: (track: Track, queue: Track[]) => void;
  onDetect: () => void;
  onChanged: () => void;
};

const METHOD_LABEL: Record<DuplicateMethod, string> = {
  hash: "Arquivo idêntico",
  partial_hash: "Início/fim idênticos",
  fingerprint: "Mesma gravação (acústico)",
  filename_size: "Mesmo nome e tamanho",
};

function TrackInfo({
  t,
  badge,
  active,
  playing,
  onPlay,
}: {
  t: Track;
  badge: React.ReactNode;
  active: boolean;
  playing: boolean;
  onPlay: () => void;
}) {
  return (
    <div className="flex items-center gap-3">
      <button
        onClick={onPlay}
        aria-label={`Ouvir ${t.titulo} (${t.formato ?? "?"})`}
        className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-full border text-xs transition hover:bg-white/10 ${active ? "border-emerald-400 text-emerald-400" : "border-white/15 text-zinc-300"}`}
      >
        {active && playing ? "❚❚" : "▶"}
      </button>
      <div className="min-w-0 flex-1">
        <p className="flex flex-wrap items-center gap-x-2 text-sm">
          <span className="truncate font-medium">{t.titulo}</span>
          <span className="rounded bg-white/10 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-zinc-200">
            {t.formato ?? "?"}
          </span>
          {t.bitrate ? (
            <span className="text-xs text-zinc-400">{t.bitrate} kbps</span>
          ) : null}
          <span className="text-xs text-zinc-500">
            {formatSize(t.tamanho_bytes)} · {formatTime(t.duracao_segundos)}
          </span>
          {badge}
        </p>
        <p className="truncate text-xs text-zinc-500">
          {t.artista_nome ?? "Artista Desconhecido"} · {t.album_titulo ?? "Álbum Desconhecido"}
        </p>
        <p className="truncate font-mono text-[11px] text-zinc-600" title={t.caminho_arquivo}>
          {t.caminho_arquivo}
        </p>
      </div>
    </div>
  );
}

export default function Duplicates({
  dataVersion,
  scanning,
  currentId,
  playing,
  onPlay,
  onDetect,
  onChanged,
}: Props) {
  const [groups, setGroups] = useState<DuplicateGroup[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    fetchDuplicates(controller.signal)
      .then((g) => {
        setGroups(g);
        setError(null);
      })
      .catch((e) => {
        if (!controller.signal.aborted)
          setError(e instanceof Error ? e.message : "Falha ao carregar duplicatas.");
      });
    return () => controller.abort();
  }, [dataVersion]);

  const act = useCallback(
    async (dup: Track, orig: Track, action: ResolveAction) => {
      if (action !== "ignore") {
        const gone = action === "keep" ? dup : orig;
        const kept = action === "keep" ? orig : dup;
        const ok = window.confirm(
          `Manter:\n${kept.caminho_arquivo}\n\nMover para a lixeira:\n${gone.caminho_arquivo}\n\nO arquivo vai para a lixeira, não é apagado: dá para restaurar na aba Lixeira.`,
        );
        if (!ok) return;
      }
      setBusyId(dup.id);
      try {
        await resolveDuplicate(dup.id, action);
        setError(null);
        onChanged();
      } catch (e) {
        setError(e instanceof Error ? e.message : "Falha ao resolver.");
      } finally {
        setBusyId(null);
      }
    },
    [onChanged],
  );

  const btn =
    "rounded-full border border-white/15 px-3 py-1 text-xs transition hover:bg-white/10 disabled:opacity-40";

  return (
    <div className="mx-auto max-w-5xl px-4 py-3">
      <div className="mb-3 flex flex-wrap items-center gap-3">
        <p className="mr-auto text-sm text-zinc-400">
          {groups
            ? groups.length
              ? `${groups.length} grupo(s) de duplicatas para revisar`
              : "Nenhuma duplicata pendente"
            : "Carregando…"}
        </p>
        <button onClick={onDetect} disabled={scanning} className={btn}>
          {scanning ? "Trabalhando…" : "Detectar duplicatas"}
        </button>
      </div>

      {error && (
        <p className="mb-3 rounded-md border border-red-400/30 bg-red-400/10 p-3 text-sm text-red-300" role="alert">
          {error}
        </p>
      )}

      {groups && groups.length === 0 && !error && (
        <p className="p-6 text-center text-sm text-zinc-500">
          Depois de escanear a biblioteca, as duplicatas aparecem aqui. Use “Detectar
          duplicatas” para reanalisar sem reescanear o disco.
        </p>
      )}

      <ul className="space-y-4">
        {groups?.map((g) => (
          <li key={g.original.id} className="rounded-lg border border-white/10 bg-white/[0.03] p-3">
            <TrackInfo
              t={g.original}
              active={g.original.id === currentId}
              playing={playing}
              onPlay={() => onPlay(g.original, [g.original])}
              badge={
                <span className="rounded bg-emerald-400/15 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-emerald-300">
                  Recomendada
                </span>
              }
            />
            {g.duplicates.map((d) => (
              <div key={d.id} className="mt-3 border-t border-white/10 pt-3">
                <TrackInfo
                  t={d}
                  active={d.id === currentId}
                  playing={playing}
                  onPlay={() => onPlay(d, [d])}
                  badge={
                    <span className="rounded bg-amber-400/15 px-1.5 py-0.5 text-[10px] font-semibold text-amber-300">
                      {d.duplicate_method ? METHOD_LABEL[d.duplicate_method] : "Duplicata"}
                      {d.duplicate_confidence != null
                        ? ` · ${Math.round(d.duplicate_confidence * 100)}%`
                        : ""}
                    </span>
                  }
                />
                <div className="mt-2 flex flex-wrap gap-2 pl-12">
                  <button
                    className={btn}
                    disabled={busyId === d.id}
                    onClick={() => act(d, g.original, "keep")}
                  >
                    Manter recomendada
                  </button>
                  <button
                    className={btn}
                    disabled={busyId === d.id}
                    onClick={() => act(d, g.original, "invert")}
                  >
                    Manter esta
                  </button>
                  <button
                    className={btn}
                    disabled={busyId === d.id}
                    onClick={() => act(d, g.original, "ignore")}
                  >
                    Não é duplicata
                  </button>
                </div>
              </div>
            ))}
          </li>
        ))}
      </ul>
    </div>
  );
}
