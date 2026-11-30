"use client";

import { useEffect, useRef } from "react";

const KEYS: [string, string][] = [
  ["Espaço", "Tocar / pausar"],
  ["← / →", "Voltar / avançar 5 s (com Shift: 30 s)"],
  ["Shift + ↑ / ↓", "Volume"],
  ["M", "Silenciar"],
  ["N / P", "Próxima / anterior"],
  ["S", "Aleatório"],
  ["R", "Repetir (desligado → fila → uma)"],
  ["Q", "Abrir / fechar a fila"],
  ["F", "Favoritar / desfavoritar a faixa atual"],
  ["/", "Ir para a busca"],
  ["?", "Esta ajuda"],
];

export default function HelpDialog({ onClose }: { onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current;
    if (d && !d.open) d.showModal();
  }, []);
  return (
    <dialog
      ref={ref}
      onClose={onClose}
      onClick={(e) => e.target === ref.current && onClose()}
      aria-labelledby="help-title"
      className="m-auto w-[min(26rem,calc(100vw-2rem))] rounded-xl border border-white/10 bg-zinc-900 p-5 text-zinc-100 backdrop:bg-black/70"
    >
      <h2 id="help-title" className="mb-3 text-base font-semibold">Atalhos de teclado</h2>
      <dl className="space-y-1.5 text-sm">
        {KEYS.map(([k, d]) => (
          <div key={k} className="flex items-baseline justify-between gap-4">
            <dt><kbd className="rounded border border-white/15 bg-white/5 px-1.5 py-0.5 font-mono text-xs">{k}</kbd></dt>
            <dd className="text-right text-zinc-400">{d}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-3 text-xs text-zinc-500">Os atalhos ficam desativados enquanto você digita ou com um diálogo aberto.</p>
      <button onClick={onClose} className="mt-4 rounded-full border border-white/15 px-4 py-1.5 text-sm hover:bg-white/10">
        Fechar
      </button>
    </dialog>
  );
}
