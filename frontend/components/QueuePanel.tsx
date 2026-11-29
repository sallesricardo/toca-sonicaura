"use client";

import { formatTime, type Track } from "@/lib/api";
import Cover from "./Cover";

type Props = {
  queue: Track[];
  index: number;
  playing: boolean;
  onJump: (i: number) => void;
  onRemove: (id: number) => void;
  onClear: () => void;
  onSave: () => void;
  onClose: () => void;
};

export default function QueuePanel({ queue, index, playing, onJump, onRemove, onClear, onSave, onClose }: Props) {
  return (
    <section
      aria-label="Fila de reprodução"
      className="border-t border-white/10 bg-zinc-900/95 backdrop-blur"
    >
      <div className="mx-auto max-w-5xl px-4 py-2">
        <div className="mb-1 flex items-center gap-3">
          <h2 className="text-sm font-semibold">Fila ({queue.length})</h2>
          <button
            onClick={onClear}
            disabled={queue.length <= 1}
            className="text-xs text-zinc-400 transition hover:text-white disabled:opacity-40"
          >
            Limpar o que vem depois
          </button>
          <button
            onClick={onSave}
            disabled={queue.length === 0}
            className="text-xs text-zinc-400 transition hover:text-white disabled:opacity-40"
          >
            Salvar como playlist
          </button>
          <button onClick={onClose} aria-label="Fechar a fila" className="ml-auto text-xs text-zinc-400 hover:text-white">
            ✕
          </button>
        </div>
        {queue.length === 0 ? (
          <p className="py-3 text-center text-sm text-zinc-500">
            A fila está vazia. Toque uma faixa ou use “Adicionar à fila” na biblioteca.
          </p>
        ) : (
          <ol className="max-h-56 overflow-y-auto">
            {queue.map((t, i) => {
              const active = i === index;
              return (
                <li key={`${t.id}-${i}`} className={`flex items-center rounded ${active ? "bg-white/10" : "hover:bg-white/5"}`}>
                  <button
                    onClick={() => onJump(i)}
                    data-global-keys
                    aria-current={active ? "true" : undefined}
                    className="flex min-w-0 flex-1 items-center gap-3 px-2 py-1.5 text-left"
                  >
                    <span className="w-6 text-center text-xs tabular-nums text-zinc-500">
                      {active && playing ? <span className="text-emerald-400">▶</span> : i + 1}
                    </span>
                    <Cover albumId={t.album_id} hasCover={t.has_cover} size={28} />
                    <span className="min-w-0 flex-1">
                      <span className={`block truncate text-sm ${active ? "text-emerald-400" : ""}`}>{t.titulo}</span>
                      <span className="block truncate text-xs text-zinc-500">{t.artista_nome ?? "Artista Desconhecido"}</span>
                    </span>
                    <span className="text-xs tabular-nums text-zinc-500">{formatTime(t.duracao_segundos)}</span>
                  </button>
                  {!active && (
                    <button
                      onClick={() => onRemove(t.id)}
                      aria-label={`Remover ${t.titulo} da fila`}
                      className="mr-1 rounded-full px-2 py-1 text-xs text-zinc-500 hover:bg-white/10 hover:text-red-300"
                    >
                      ✕
                    </button>
                  )}
                </li>
              );
            })}
          </ol>
        )}
      </div>
    </section>
  );
}
