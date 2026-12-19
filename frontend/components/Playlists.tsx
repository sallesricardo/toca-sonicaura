"use client";

import { useCallback, useEffect, useState } from "react";
import { formatBytes, formatTime, type Track } from "@/lib/api";
import {
  createPlaylist,
  deletePlaylist,
  fetchPlaylist,
  fetchPlaylists,
  removeFromPlaylist,
  reorderPlaylist,
  updatePlaylist,
  type PlaylistDetail,
  type PlaylistSummary,
} from "@/lib/playlists";
import Cover from "./Cover";
import ExportPlaylistDialog from "./ExportPlaylistDialog";
import FavoriteButton from "./FavoriteButton";

type Props = {
  /** Muda quando algo fora desta aba alterou playlists ou faixas (adicionar, scan, lixeira…) */
  version: number;
  active: boolean;
  currentId: number | null;
  playing: boolean;
  onPlay: (track: Track, queue: Track[]) => void;
  onEnqueue: (tracks: Track[]) => void;
  /** Exportar para uma pasta do servidor (administradores) */
  canManage: boolean;
  favorites: Set<number> | null;
  onToggleFavorite: (trackId: number) => void;
  onNotice: (kind: "ok" | "error", text: string) => void;
  onChanged: () => void;
};

const btn = "rounded-full border border-white/15 px-3 py-1.5 text-xs transition hover:bg-white/10 disabled:opacity-40";
const iconBtn = "rounded-full px-2 py-1 text-xs text-zinc-400 transition hover:bg-white/10 hover:text-white disabled:opacity-30";

function duration(seconds: number): string {
  const m = Math.round(seconds / 60);
  return m >= 60 ? `${Math.floor(m / 60)} h ${m % 60} min` : `${m} min`;
}

/** "3 faixa(s) · 1 h 12 min · 340 MB" */
function totals(p: { total_faixas: number; duracao_total: number; tamanho_total: number }): string {
  return `${p.total_faixas} faixa(s)${p.total_faixas ? ` · ${duration(p.duracao_total)} · ${formatBytes(p.tamanho_total)}` : ""}`;
}

export default function Playlists({ version, active, currentId, playing, onPlay, onEnqueue, canManage, favorites, onToggleFavorite, onNotice, onChanged }: Props) {
  const [lists, setLists] = useState<PlaylistSummary[] | null>(null);
  const [openId, setOpenId] = useState<number | null>(null);
  const [detail, setDetail] = useState<PlaylistDetail | null>(null);
  const [exporting, setExporting] = useState(false);
  const [newName, setNewName] = useState("");
  const [renaming, setRenaming] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const fail = useCallback((e: unknown) => onNotice("error", e instanceof Error ? e.message : "Algo deu errado."), [onNotice]);

  const load = useCallback(
    async (signal?: AbortSignal) => {
      try {
        const all = await fetchPlaylists(signal);
        setLists(all);
        setError(null);
        if (openId != null) {
          if (all.some((p) => p.id === openId)) setDetail(await fetchPlaylist(openId, signal));
          else {
            setOpenId(null);
            setDetail(null);
          }
        }
      } catch (e) {
        if (!signal?.aborted) setError(e instanceof Error ? e.message : "Falha ao carregar as playlists");
      }
    },
    [openId],
  );

  // Recarrega ao abrir a aba, ao abrir uma playlist e quando algo externo mudou
  useEffect(() => {
    if (!active) return;
    const controller = new AbortController();
    // adiado um tick: o carregamento muda estado e não deve rodar de forma síncrona no efeito
    void Promise.resolve().then(() => load(controller.signal));
    return () => controller.abort();
  }, [active, version, load]);

  async function create(e: React.FormEvent) {
    e.preventDefault();
    if (!newName.trim()) return;
    try {
      const pl = await createPlaylist(newName);
      setNewName("");
      setOpenId(pl.id);
      onChanged();
    } catch (err) {
      fail(err);
    }
  }

  async function mutate(action: () => Promise<unknown>, okText?: string) {
    try {
      await action();
      if (okText) onNotice("ok", okText);
      onChanged();
    } catch (err) {
      fail(err);
    }
  }

  const tracks = detail?.itens.map((i) => i.track) ?? [];

  function move(index: number, delta: number) {
    if (!detail) return;
    const ids = detail.itens.map((i) => i.entry_id);
    const j = index + delta;
    if (j < 0 || j >= ids.length) return;
    [ids[index], ids[j]] = [ids[j], ids[index]];
    // mostra já na nova ordem; o reload confirma
    const byId = new Map(detail.itens.map((i) => [i.entry_id, i]));
    setDetail({ ...detail, itens: ids.map((id, n) => ({ ...byId.get(id)!, posicao: n })) });
    void mutate(() => reorderPlaylist(detail.id, ids));
  }

  if (openId != null && detail && detail.id === openId) {
    return (
      <div className="mx-auto max-w-5xl px-4 py-4">
        <button onClick={() => { setOpenId(null); setDetail(null); }} className="mb-3 text-xs text-zinc-400 hover:text-white">
          ← Todas as playlists
        </button>

        <div className="mb-3 flex flex-wrap items-center gap-3">
          {renaming === null ? (
            <>
              <h2 className="text-lg font-semibold">{detail.nome}</h2>
              <span className="text-xs text-zinc-500" data-testid="playlist-totals">
                {totals(detail)}
              </span>
            </>
          ) : (
            <form
              className="flex gap-2"
              onSubmit={(e) => {
                e.preventDefault();
                void mutate(async () => {
                  await updatePlaylist(detail.id, { nome: renaming });
                  setRenaming(null);
                });
              }}
            >
              <label htmlFor="pl-rename" className="sr-only">
                Nome da playlist
              </label>
              <input
                id="pl-rename"
                autoFocus
                value={renaming}
                onChange={(e) => setRenaming(e.target.value)}
                maxLength={200}
                className="rounded-md border border-white/15 bg-zinc-950 px-3 py-1.5 text-sm outline-none focus:border-emerald-400"
              />
              <button type="submit" className={btn}>Salvar</button>
              <button type="button" onClick={() => setRenaming(null)} className={btn}>Cancelar</button>
            </form>
          )}
          <span className="ml-auto flex flex-wrap gap-2">
            <button disabled={!tracks.length} onClick={() => onPlay(tracks[0], tracks)} className={`${btn} bg-emerald-400 text-zinc-950 hover:bg-emerald-300 border-transparent`}>
              Tocar
            </button>
            <button disabled={!tracks.length} onClick={() => { onEnqueue(tracks); onNotice("ok", `${tracks.length} faixa(s) adicionadas à fila.`); }} className={btn}>
              Adicionar à fila
            </button>
            {canManage && (
              <button disabled={!tracks.length} onClick={() => setExporting(true)} className={btn}>
                Exportar…
              </button>
            )}
            <button onClick={() => setRenaming(detail.nome)} className={btn}>Renomear</button>
            <button
              onClick={() => {
                if (window.confirm(`Apagar a playlist “${detail.nome}”? As músicas continuam na biblioteca.`))
                  void mutate(async () => {
                    await deletePlaylist(detail.id);
                    setOpenId(null);
                    setDetail(null);
                  }, "Playlist apagada.");
              }}
              className={`${btn} text-red-300`}
            >
              Apagar
            </button>
          </span>
        </div>

        {exporting && <ExportPlaylistDialog playlist={detail} onClose={() => setExporting(false)} />}

        {detail.itens.length === 0 ? (
          <p className="py-8 text-center text-sm text-zinc-500">
            Playlist vazia. Na Biblioteca, use “Adicionar à playlist” em uma faixa ou numa seleção.
          </p>
        ) : (
          <ol aria-label={`Faixas de ${detail.nome}`}>
            {detail.itens.map((it, i) => {
              const t = it.track;
              const isCurrent = t.id === currentId;
              return (
                <li key={it.entry_id} className={`flex items-center rounded ${isCurrent ? "bg-white/10" : "hover:bg-white/5"}`}>
                  <button
                    onClick={() => onPlay(t, tracks)}
                    aria-label={`Tocar ${t.titulo}`}
                    className="flex min-w-0 flex-1 items-center gap-3 px-2 py-1.5 text-left"
                  >
                    <span className="w-6 text-center text-xs tabular-nums text-zinc-500">
                      {isCurrent && playing ? <span className="text-emerald-400">▶</span> : i + 1}
                    </span>
                    <Cover albumId={t.album_id} hasCover={t.has_cover} size={32} />
                    <span className="min-w-0 flex-1">
                      <span className={`block truncate text-sm ${isCurrent ? "text-emerald-400" : ""}`}>{t.titulo}</span>
                      <span className="block truncate text-xs text-zinc-500">{t.artista_nome ?? "Artista Desconhecido"}</span>
                    </span>
                    <span className="text-xs tabular-nums text-zinc-500">{formatTime(t.duracao_segundos)}</span>
                  </button>
                  {favorites && <FavoriteButton active={favorites.has(t.id)} title={t.titulo} onToggle={() => onToggleFavorite(t.id)} />}
                  <button disabled={i === 0} onClick={() => move(i, -1)} aria-label={`Mover ${t.titulo} para cima`} className={iconBtn}>▲</button>
                  <button disabled={i === detail.itens.length - 1} onClick={() => move(i, 1)} aria-label={`Mover ${t.titulo} para baixo`} className={iconBtn}>▼</button>
                  <button onClick={() => void mutate(() => removeFromPlaylist(detail.id, it.entry_id))} aria-label={`Remover ${t.titulo} da playlist`} className={`${iconBtn} mr-1 hover:text-red-300`}>✕</button>
                </li>
              );
            })}
          </ol>
        )}
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-5xl px-4 py-4">
      <form onSubmit={create} className="mb-4 flex gap-2">
        <label htmlFor="pl-new" className="sr-only">
          Nome da nova playlist
        </label>
        <input
          id="pl-new"
          value={newName}
          onChange={(e) => setNewName(e.target.value)}
          maxLength={200}
          placeholder="Nova playlist…"
          className="min-w-0 flex-1 rounded-md border border-white/15 bg-zinc-950 px-3 py-2 text-sm outline-none focus:border-emerald-400 sm:max-w-xs"
        />
        <button type="submit" disabled={!newName.trim()} className="rounded-full bg-emerald-400 px-4 py-2 text-sm font-medium text-zinc-950 transition hover:bg-emerald-300 disabled:opacity-50">
          Criar
        </button>
      </form>

      {error && <p role="alert" className="mb-3 text-sm text-red-300">{error}</p>}
      {lists === null ? (
        <p className="py-8 text-center text-sm text-zinc-500">Carregando…</p>
      ) : lists.length === 0 ? (
        <p className="py-8 text-center text-sm text-zinc-500">
          Nenhuma playlist ainda. Crie uma acima, ou use “Adicionar à playlist” na Biblioteca.
        </p>
      ) : (
        <ul className="grid gap-2 sm:grid-cols-2">
          {lists.map((p) => (
            <li key={p.id}>
              <button
                onClick={() => setOpenId(p.id)}
                className="flex w-full items-center gap-3 rounded-lg border border-white/10 p-3 text-left transition hover:bg-white/5"
              >
                <Cover albumId={p.capa_album_id} hasCover={p.capa_album_id != null} size={48} />
                <span className="min-w-0">
                  <span className="block truncate text-sm font-medium">{p.nome}</span>
                  <span className="block text-xs text-zinc-500">
                    {totals(p)}
                  </span>
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
