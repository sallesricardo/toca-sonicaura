"use client";

import { formatTime, type Track } from "@/lib/api";
import Cover from "../Cover";
import FavoriteButton from "../FavoriteButton";
import RowMenu from "../RowMenu";

const svg = (d: string) => (
  <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d={d} /></svg>
);
const svgQueue = svg("M3 13h12v-2H3zm0-6v2h12V7zm0 10h8v-2H3zm14-4v-2h-2v2h-2v2h2v2h2v-2h2v-2z");
const svgPlaylist = svg("M4 6h12v2H4zm0 4h12v2H4zm0 4h8v2H4zm13-1v3h-3v2h3v3h2v-3h3v-2h-3v-3z");
const svgEdit = svg("M3 17.25V21h3.75L17.8 9.94l-3.75-3.75zM20.7 7.04a1 1 0 0 0 0-1.41l-2.34-2.34a1 1 0 0 0-1.41 0l-1.83 1.83 3.75 3.75z");
const svgInfo = svg("M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zm1 15h-2v-6h2zm0-8h-2V7h2z");
const svgLicense = svg("M12 1 3 5v6c0 5.55 3.84 10.74 9 12 5.16-1.26 9-6.45 9-12V5zm-1 15-4-4 1.41-1.41L11 13.17l5.59-5.58L18 9z");
const svgSearch = svg("M15.5 14h-.79l-.28-.27A6.47 6.47 0 0 0 16 9.5 6.5 6.5 0 1 0 9.5 16c1.61 0 3.09-.59 4.23-1.57l.27.28v.79l5 4.99L20.49 19zm-6 0C7.01 14 5 11.99 5 9.5S7.01 5 9.5 5 14 7.01 14 9.5 11.99 14 9.5 14z");
const svgLyrics = svg("M4 4h16v2H4zm0 4h16v2H4zm0 4h10v2H4zm0 4h16v2H4zm13-4a3 3 0 1 1 0 6 3 3 0 0 1 0-6z");
const svgTrash = svg("M6 19a2 2 0 0 0 2 2h8a2 2 0 0 0 2-2V7H6zM19 4h-3.5l-1-1h-5l-1 1H5v2h14z");

type Props = {
  items: Track[];
  loading: boolean;
  currentId: number | null;
  playing: boolean;
  selectMode: boolean;
  selected: Map<number, Track>;
  onToggle: (track: Track) => void;
  onPlay: (track: Track, queue: Track[]) => void;
  /** null = sem login (sem favoritas) */
  favorites: Set<number> | null;
  onToggleFavorite: (trackId: number) => void;
  /** Administra licenças e origem das faixas */
  canManage: boolean;
  onEnqueue: (tracks: Track[]) => void;
  onAddToPlaylist: (tracks: Track[]) => void;
  onEdit: (track: Track) => void;
  onInfo: (track: Track) => void;
  onLicense: (track: Track) => void;
  /** Só quando o backend tem o MusicBrainz ligado (e para quem administra) */
  onMusicBrainz?: (track: Track) => void;
  /** Só quando o backend tem as letras (LRCLIB) ligadas */
  onLyrics?: (track: Track) => void;
  onTrash: (track: Track) => void;
};

/** Faixas em lista: tocar, selecionar (modo em massa), favoritar e o menu de ações da linha. */
export default function TrackList(p: Props) {
  return (
      <ul className={p.loading ? "opacity-60 transition" : "transition"}>
        {p.items.map((t, i) => {
          const active = t.id === p.currentId;
          const checked = p.selected.has(t.id);
          return (
            <li key={t.id} className={`flex items-center rounded-md transition hover:bg-white/5 ${active ? "bg-white/10" : ""}`}>
              {p.selectMode && (
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={() => p.onToggle(t)}
                  aria-label={`Selecionar ${t.titulo}`}
                  className="ml-3 h-4 w-4 accent-emerald-400"
                />
              )}
              <button
                onClick={() => (p.selectMode ? p.onToggle(t) : p.onPlay(t, p.items))}
                data-global-keys
                aria-current={active ? "true" : undefined}
                className="grid min-w-0 flex-1 grid-cols-[2rem_2.5rem_1fr_auto] items-center gap-3 px-3 py-2 text-left sm:grid-cols-[2rem_2.5rem_2fr_1.5fr_auto]"
              >
                <span className="text-center text-xs tabular-nums text-zinc-500">
                  {active && p.playing ? <span className="text-emerald-400">▶</span> : i + 1}
                </span>
                <Cover albumId={t.album_id} hasCover={t.has_cover} size={40} />
                <span className="min-w-0">
                  <span className="flex min-w-0 items-center gap-2">
                    <span className={`truncate text-sm ${active ? "text-emerald-400" : ""}`}>{t.titulo}</span>
                    {t.licenca_codigo && (
                      <span
                        aria-hidden="true"
                        title={`Licença: ${t.licenca_codigo}`}
                        className="shrink-0 rounded border border-white/15 px-1.5 text-[10px] font-medium leading-4 text-zinc-400"
                      >
                        {t.licenca_codigo}
                      </span>
                    )}
                  </span>
                  <span className="block truncate text-xs text-zinc-400 sm:hidden">{t.artista_nome ?? "Artista Desconhecido"}</span>
                </span>
                <span className="hidden min-w-0 sm:block">
                  <span className="block truncate text-sm text-zinc-300">{t.artista_nome ?? "Artista Desconhecido"}</span>
                  <span className="block truncate text-xs text-zinc-500">{t.album_titulo ?? "Álbum Desconhecido"}</span>
                </span>
                <span className="text-xs tabular-nums text-zinc-500">{formatTime(t.duracao_segundos)}</span>
              </button>
              {!p.selectMode && (
                <>
                  {p.favorites && <FavoriteButton active={p.favorites.has(t.id)} title={t.titulo} onToggle={() => p.onToggleFavorite(t.id)} />}
                  <RowMenu
                    label={`Ações de ${t.titulo}`}
                    className="mr-2"
                    items={[
                      { label: "Adicionar à fila", icon: svgQueue, onSelect: () => p.onEnqueue([t]) },
                      { label: "Adicionar à playlist", icon: svgPlaylist, onSelect: () => p.onAddToPlaylist([t]) },
                      {
                        label: "Editar metadados", icon: svgEdit, onSelect: () => p.onEdit(t),
                        disabled: !t.editavel, hint: t.editavel ? undefined : "Arquivo marcado como não editável",
                      },
                      { label: "Informações", icon: svgInfo, onSelect: () => p.onInfo(t) },
                      ...(p.onLyrics ? [{ label: "Letra", icon: svgLyrics, onSelect: () => p.onLyrics?.(t) }] : []),
                      ...(p.canManage && p.onMusicBrainz
                        ? [{ label: "Buscar no MusicBrainz", icon: svgSearch, onSelect: () => p.onMusicBrainz?.(t) }]
                        : []),
                      ...(p.canManage ? [{ label: "Licença e origem", icon: svgLicense, onSelect: () => p.onLicense(t) }] : []),
                      { label: "Mover para a lixeira", icon: svgTrash, onSelect: () => p.onTrash(t), danger: true },
                    ]}
                  />
                </>
              )}
            </li>
          );
        })}
      </ul>
  );
}
