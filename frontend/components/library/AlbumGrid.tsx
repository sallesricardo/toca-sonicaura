"use client";

import { formatTime, type AlbumItem } from "@/lib/api";
import Cover from "../Cover";

type Props = {
  items: AlbumItem[];
  loading: boolean;
  onOpen: (album: AlbumItem) => void;
  onPlay: (album: AlbumItem) => void;
  onEnqueue: (album: AlbumItem) => void;
};

export default function AlbumGrid(p: Props) {
  return (
      <ul className={`grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4 ${p.loading ? "opacity-60" : ""}`}>
        {p.items.map((a) => (
          <li key={a.id} className="group rounded-lg border border-white/10 bg-white/[0.03] p-2">
            <button onClick={() => p.onOpen(a)} className="block w-full text-left" aria-label={`Abrir álbum ${a.titulo}`}>
              <div className="relative mb-2 aspect-square w-full overflow-hidden rounded">
                <Cover albumId={a.id} hasCover={a.has_cover} size={200} className="h-full! w-full!" />
              </div>
              <span className="block truncate text-sm font-medium">{a.titulo}</span>
              <span className="block truncate text-xs text-zinc-400">{a.artista_nome ?? "Artista Desconhecido"}</span>
              <span className="block text-xs text-zinc-500">
                {a.ano ? `${a.ano} · ` : ""}{a.total_faixas} faixa(s) · {formatTime(a.duracao_total)}
              </span>
            </button>
            <div className="mt-2 flex gap-2">
              <button onClick={() => p.onPlay(a)} className="flex-1 rounded-full bg-emerald-400 px-2 py-1 text-xs font-medium text-zinc-950 hover:bg-emerald-300">
                ▶ Tocar
              </button>
              <button onClick={() => p.onEnqueue(a)} className="rounded-full border border-white/15 px-2 py-1 text-xs hover:bg-white/10" aria-label={`Adicionar ${a.titulo} à fila`}>
                + Fila
              </button>
            </div>
          </li>
        ))}
      </ul>
  );
}
