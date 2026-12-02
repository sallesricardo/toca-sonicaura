"use client";

import type { ArtistItem } from "@/lib/api";

type Props = { items: ArtistItem[]; loading: boolean; onOpen: (artist: ArtistItem) => void };

export default function ArtistGrid(p: Props) {
  return (
      <ul className={`grid gap-2 sm:grid-cols-2 ${p.loading ? "opacity-60" : ""}`}>
        {p.items.map((a) => (
          <li key={a.id}>
            <button
              onClick={() => p.onOpen(a)}
              className="flex w-full items-center gap-3 rounded-lg border border-white/10 bg-white/[0.03] px-3 py-3 text-left transition hover:bg-white/10"
            >
              <span aria-hidden className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-white/10 text-sm font-semibold text-zinc-300">
                {a.nome.trim().charAt(0).toUpperCase() || "?"}
              </span>
              <span className="min-w-0">
                <span className="block truncate text-sm font-medium">{a.nome}</span>
                <span className="block text-xs text-zinc-500">
                  {a.total_albuns} álbum(ns) · {a.total_faixas} faixa(s)
                </span>
              </span>
            </button>
          </li>
        ))}
      </ul>
  );
}
