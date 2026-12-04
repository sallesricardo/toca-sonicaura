"use client";

import { useEffect, useRef, useState } from "react";
import { formatTime, type Track } from "@/lib/api";
import Cover from "./Cover";

type Props = {
  queue: Track[];
  index: number;
  playing: boolean;
  /** A aba está visível (a rolagem até a faixa atual só importa então) */
  active: boolean;
  onJump: (i: number) => void;
  onMove: (from: number, to: number) => void;
  onRemove: (id: number) => void;
  onClear: () => void;
  onSave: () => void;
};

const small = "rounded-full px-2 py-1 text-xs text-zinc-400 transition hover:bg-white/10 hover:text-white disabled:opacity-30 disabled:hover:bg-transparent";

/** Fila de reprodução em tela cheia: a barra de ações fica fixa ao rolar, a lista acompanha a faixa que
 *  está tocando e a ordem se edita arrastando ou pelos botões ↑ ↓. */
export default function QueueView({ queue, index, playing, active, onJump, onMove, onRemove, onClear, onSave }: Props) {
  const [follow, setFollow] = useState(true);
  const [dragFrom, setDragFrom] = useState<number | null>(null);
  const [over, setOver] = useState<number | null>(null);
  const rows = useRef<(HTMLLIElement | null)[]>([]);

  const scrollToCurrent = () => {
    const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    rows.current[index]?.scrollIntoView({ block: "center", behavior: reduce ? "auto" : "smooth" });
  };

  // acompanha a reprodução: ao trocar de faixa (e ao abrir a aba) rola até a atual
  useEffect(() => {
    if (!active || !follow || index < 0) return;
    const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    rows.current[index]?.scrollIntoView({ block: "center", behavior: reduce ? "auto" : "smooth" });
  }, [active, follow, index]);

  const current = index >= 0 ? queue[index] : null;

  return (
    <section aria-labelledby="queue-title" className="mx-auto max-w-3xl">
      <div className="sticky top-0 z-10 -mx-4 border-b border-white/10 bg-zinc-950/95 px-4 py-2 backdrop-blur">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
          <h2 id="queue-title" className="text-lg font-semibold">Fila ({queue.length})</h2>
          <label className="flex items-center gap-1.5 text-xs text-zinc-300">
            <input type="checkbox" checked={follow} onChange={(e) => setFollow(e.target.checked)} className="accent-emerald-400" />
            Acompanhar a faixa atual
          </label>
          <button onClick={scrollToCurrent} disabled={!current} className={small}>Ir para a atual</button>
          <button onClick={onClear} disabled={queue.length <= 1} className={small}>Limpar o que vem depois</button>
          <button onClick={onSave} disabled={queue.length === 0} className={small}>Salvar como playlist</button>
        </div>
        {current && (
          <p className="mt-1 truncate text-xs text-zinc-400" aria-live="polite">
            {playing ? "Tocando" : "Atual"}: <span className="text-emerald-400">{current.titulo}</span> · {current.artista_nome ?? "Artista Desconhecido"}
          </p>
        )}
      </div>

      {queue.length === 0 ? (
        <p className="py-10 text-center text-sm text-zinc-500">
          A fila está vazia. Toque uma faixa ou use “Adicionar à fila” na biblioteca.
        </p>
      ) : (
        <ol className="mt-2">
          {queue.map((t, i) => {
            const isCurrent = i === index;
            return (
              <li
                key={`${t.id}-${i}`}
                ref={(el) => { rows.current[i] = el; }}
                draggable
                onDragStart={(e) => {
                  e.dataTransfer.effectAllowed = "move";
                  e.dataTransfer.setData("text/plain", String(i));
                  setDragFrom(i);
                }}
                onDragOver={(e) => {
                  if (dragFrom === null) return;
                  e.preventDefault();
                  setOver(i);
                }}
                onDrop={(e) => {
                  e.preventDefault();
                  if (dragFrom !== null) onMove(dragFrom, i);
                  setDragFrom(null);
                  setOver(null);
                }}
                onDragEnd={() => {
                  setDragFrom(null);
                  setOver(null);
                }}
                className={`flex scroll-mt-20 items-center rounded border-t-2 ${
                  over === i && dragFrom !== null && dragFrom !== i ? "border-emerald-400" : "border-transparent"
                } ${dragFrom === i ? "opacity-40" : ""} ${isCurrent ? "bg-white/10" : "hover:bg-white/5"}`}
              >
                <span aria-hidden className="cursor-grab select-none px-2 text-zinc-600" title="Arraste para mudar a ordem">⠿</span>
                <button
                  onClick={() => onJump(i)}
                  data-global-keys
                  aria-current={isCurrent ? "true" : undefined}
                  aria-label={`Tocar ${t.titulo}`}
                  className="flex min-w-0 flex-1 items-center gap-3 py-1.5 text-left"
                >
                  <span className="w-6 text-center text-xs tabular-nums text-zinc-500">
                    {isCurrent && playing ? <span className="text-emerald-400">▶</span> : i + 1}
                  </span>
                  <Cover albumId={t.album_id} hasCover={t.has_cover} size={36} />
                  <span className="min-w-0 flex-1">
                    <span className={`block truncate text-sm ${isCurrent ? "text-emerald-400" : ""}`}>{t.titulo}</span>
                    <span className="block truncate text-xs text-zinc-500">{t.artista_nome ?? "Artista Desconhecido"}</span>
                  </span>
                  <span className="text-xs tabular-nums text-zinc-500">{formatTime(t.duracao_segundos)}</span>
                </button>
                <button onClick={() => onMove(i, i - 1)} disabled={i === 0} aria-label={`Subir ${t.titulo}`} className={small}>↑</button>
                <button onClick={() => onMove(i, i + 1)} disabled={i === queue.length - 1} aria-label={`Descer ${t.titulo}`} className={small}>↓</button>
                {!isCurrent ? (
                  <button onClick={() => onRemove(t.id)} aria-label={`Remover ${t.titulo} da fila`} className={`${small} hover:text-red-300`}>✕</button>
                ) : (
                  <span className="w-7" />
                )}
              </li>
            );
          })}
        </ol>
      )}
    </section>
  );
}
