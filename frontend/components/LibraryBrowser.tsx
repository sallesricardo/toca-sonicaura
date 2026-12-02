"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  deleteTrack,
  fetchAlbums,
  fetchArtists,
  fetchStats,
  fetchTracks,
  formatTime,
  type AlbumItem,
  type ArtistItem,
  type Page,
  type Stats,
  type Track,
  type TrackQuery,
} from "@/lib/api";
import BulkEditDialog from "./BulkEditDialog";
import FavoriteButton from "./FavoriteButton";
import Cover from "./Cover";
import RowMenu from "./RowMenu";

const PAGE = 100;
type View = "tracks" | "artists" | "albums";
type Filters = {
  artist: { id: number; nome: string } | null;
  album: { id: number; titulo: string } | null;
  genero: string;
  ano: string;
  formato: string;
  favoritas: boolean;
};
const NO_FILTERS: Filters = { artist: null, album: null, genero: "", ano: "", formato: "", favoritas: false };

type Props = {
  dataVersion: number;
  scanning: boolean;
  currentId: number | null;
  playing: boolean;
  onPlay: (track: Track, queue: Track[]) => void;
  onEdit: (track: Track) => void;
  onInfo: (track: Track) => void;
  /** Administra licenças e origem das faixas */
  canManage: boolean;
  onLicense: (track: Track) => void;
  onTrash: (track: Track) => void;
  onEnqueue: (tracks: Track[]) => void;
  onPlayNext: (tracks: Track[]) => void;
  onAddToPlaylist: (tracks: Track[]) => void;
  /** null = sem login (sem favoritas) */
  favorites: Set<number> | null;
  /** muda quando uma favorita é gravada, para recarregar a lista filtrada */
  favoritesVersion: number;
  onToggleFavorite: (trackId: number) => void;
  onBulkTrashed: (ids: number[]) => void;
  /** Faixas cujos metadados foram alterados em lote (para atualizar a fila) */
  onBulkEdited: (ids: number[]) => void;
  onChanged: () => void;
  onNotice: (kind: "ok" | "error", text: string) => void;
};

/** Lista paginada com recarga automática (filtros, busca, mudanças no backend). */
function usePaged<T>(
  enabled: boolean,
  key: string,
  dataVersion: number,
  delay: number,
  fetcher: (skip: number, limit: number, signal: AbortSignal) => Promise<Page<T>>,
) {
  const [items, setItems] = useState<T[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const fetchRef = useRef(fetcher);
  const keyRef = useRef("");
  const countRef = useRef(0);

  useEffect(() => {
    fetchRef.current = fetcher;
  });

  useEffect(() => {
    if (!enabled) return;
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      // Mesmo filtro (só os dados mudaram): recarrega tudo o que já estava visível
      const same = keyRef.current === key;
      keyRef.current = key;
      const limit = same ? Math.min(1000, Math.max(PAGE, countRef.current)) : PAGE;
      setLoading(true);
      try {
        const r = await fetchRef.current(0, limit, controller.signal);
        setItems(r.items);
        setTotal(r.total);
        countRef.current = r.items.length;
        setError(null);
      } catch (e) {
        if (!controller.signal.aborted)
          setError(e instanceof Error ? e.message : "Não foi possível conectar ao backend.");
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }, delay);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [enabled, key, dataVersion, delay]);

  const more = useCallback(async () => {
    setLoading(true);
    try {
      const r = await fetchRef.current(countRef.current, PAGE, new AbortController().signal);
      setItems((cur) => [...cur, ...r.items]);
      countRef.current += r.items.length;
      setTotal(r.total);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Falha ao carregar mais.");
    } finally {
      setLoading(false);
    }
  }, []);

  return { items, total, loading, error, more };
}

const svg = (d: string) => (
  <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d={d} /></svg>
);
const svgQueue = svg("M3 13h12v-2H3zm0-6v2h12V7zm0 10h8v-2H3zm14-4v-2h-2v2h-2v2h2v2h2v-2h2v-2z");
const svgPlaylist = svg("M4 6h12v2H4zm0 4h12v2H4zm0 4h8v2H4zm13-1v3h-3v2h3v3h2v-3h3v-2h-3v-3z");
const svgEdit = svg("M3 17.25V21h3.75L17.8 9.94l-3.75-3.75zM20.7 7.04a1 1 0 0 0 0-1.41l-2.34-2.34a1 1 0 0 0-1.41 0l-1.83 1.83 3.75 3.75z");
const svgInfo = svg("M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zm1 15h-2v-6h2zm0-8h-2V7h2z");
const svgLicense = svg("M12 1 3 5v6c0 5.55 3.84 10.74 9 12 5.16-1.26 9-6.45 9-12V5zm-1 15-4-4 1.41-1.41L11 13.17l5.59-5.58L18 9z");
const svgTrash = svg("M6 19a2 2 0 0 0 2 2h8a2 2 0 0 0 2-2V7H6zM19 4h-3.5l-1-1h-5l-1 1H5v2h14z");

const control =
  "rounded-full border border-white/10 bg-zinc-900 px-3 py-1.5 text-sm outline-none focus:border-emerald-400/60";

export default function LibraryBrowser(p: Props) {
  const { dataVersion, scanning, currentId, playing, onNotice } = p;
  const [view, setView] = useState<View>("tracks");
  const [query, setQuery] = useState("");
  const [filters, setFilters] = useState<Filters>(NO_FILTERS);
  const [trackSort, setTrackSort] = useState<NonNullable<TrackQuery["sort"]>>("artista");
  const [order, setOrder] = useState<"asc" | "desc">("asc");
  const [artistSort, setArtistSort] = useState<"nome" | "faixas" | "albuns">("nome");
  const [albumSort, setAlbumSort] = useState<"titulo" | "artista" | "ano" | "recentes">("titulo");
  const [stats, setStats] = useState<Stats | null>(null);

  const [selectMode, setSelectMode] = useState(false);
  const [selected, setSelected] = useState<Map<number, Track>>(new Map());
  const [bulkEditing, setBulkEditing] = useState(false);
  const [selectingAll, setSelectingAll] = useState(false);
  const [progress, setProgress] = useState<{ done: number; total: number } | null>(null);

  useEffect(() => {
    const c = new AbortController();
    fetchStats(c.signal)
      .then(setStats)
      .catch(() => {});
    return () => c.abort();
  }, [dataVersion]);

  const delay = query ? 250 : 0;
  const f = filters;
  const trackQuery = (skip: number, limit: number): TrackQuery => ({
    q: query,
    artistaId: f.artist?.id,
    albumId: f.album?.id,
    genero: f.genero || undefined,
    ano: f.ano ? Number(f.ano) : undefined,
    formato: f.formato || undefined,
    favoritas: f.favoritas || undefined,
    sort: trackSort,
    order,
    skip,
    limit,
  });
  const tracks = usePaged<Track>(
    view === "tracks",
    JSON.stringify([query, f.artist?.id, f.album?.id, f.genero, f.ano, f.formato, f.favoritas, trackSort, order]),
    dataVersion + (f.favoritas ? p.favoritesVersion : 0),
    delay,
    (skip, limit, signal) => fetchTracks(trackQuery(skip, limit), signal),
  );
  const artists = usePaged<ArtistItem>(
    view === "artists",
    JSON.stringify([query, artistSort]),
    dataVersion,
    delay,
    (skip, limit, signal) => fetchArtists({ q: query, sort: artistSort, skip, limit }, signal),
  );
  const albums = usePaged<AlbumItem>(
    view === "albums",
    JSON.stringify([query, f.artist?.id, albumSort]),
    dataVersion,
    delay,
    (skip, limit, signal) =>
      fetchAlbums({ q: query, artistaId: f.artist?.id, sort: albumSort, skip, limit }, signal),
  );

  const cur = view === "tracks" ? tracks : view === "artists" ? artists : albums;
  const hasFilters = !!(f.artist || f.album || f.genero || f.ano || f.formato || f.favoritas);

  function exitSelect() {
    setSelectMode(false);
    setSelected(new Map());
  }

  function openArtist(a: ArtistItem) {
    setFilters({ ...NO_FILTERS, artist: { id: a.id, nome: a.nome } });
    setQuery("");
    setView("albums");
  }

  function openAlbum(a: AlbumItem) {
    setFilters({ ...NO_FILTERS, album: { id: a.id, titulo: a.titulo } });
    setQuery("");
    setView("tracks");
  }

  async function albumTracks(a: AlbumItem): Promise<Track[]> {
    const r = await fetchTracks({ albumId: a.id, sort: "album", limit: 1000 });
    return r.items;
  }

  async function playAlbum(a: AlbumItem) {
    try {
      const list = await albumTracks(a);
      if (list.length) p.onPlay(list[0], list);
    } catch (e) {
      onNotice("error", e instanceof Error ? e.message : "Falha ao carregar o álbum.");
    }
  }

  async function enqueueAlbum(a: AlbumItem) {
    try {
      p.onEnqueue(await albumTracks(a));
      onNotice("ok", `“${a.titulo}” adicionado à fila.`);
    } catch (e) {
      onNotice("error", e instanceof Error ? e.message : "Falha ao carregar o álbum.");
    }
  }

  const chosen = [...selected.values()];
  function toggle(t: Track) {
    setSelected((s) => {
      const n = new Map(s);
      if (!n.delete(t.id)) n.set(t.id, t);
      return n;
    });
  }

  /** Seleciona TODAS as faixas do filtro atual (não só as já carregadas na tela). */
  async function selectAllFiltered() {
    setSelectingAll(true);
    try {
      const all = new Map<number, Track>();
      for (let skip = 0; ; skip += 1000) {
        const page = await fetchTracks(trackQuery(skip, 1000));
        page.items.forEach((t) => all.set(t.id, t));
        if (page.items.length === 0 || all.size >= page.total) break;
      }
      setSelected(all);
    } catch (e) {
      onNotice("error", e instanceof Error ? e.message : "Falha ao selecionar as faixas.");
    } finally {
      setSelectingAll(false);
    }
  }

  async function bulkTrash() {
    if (!chosen.length) return;
    const ok = window.confirm(
      `Mover ${chosen.length} faixa(s) para a lixeira?\n\nNenhum arquivo é apagado: dá para restaurar na aba Lixeira.`,
    );
    if (!ok) return;
    const done: number[] = [];
    const failed: string[] = [];
    setProgress({ done: 0, total: chosen.length });
    for (const t of chosen) {
      try {
        await deleteTrack(t.id);
        done.push(t.id);
      } catch (e) {
        failed.push(`${t.titulo}: ${e instanceof Error ? e.message : "erro"}`);
      }
      setProgress({ done: done.length + failed.length, total: chosen.length });
    }
    setProgress(null);
    if (done.length) p.onBulkTrashed(done);
    if (failed.length) {
      onNotice(
        "error",
        `${done.length} movida(s); ${failed.length} falharam. ${failed.slice(0, 2).join(" | ")}${failed.length > 2 ? " …" : ""}`,
      );
    } else {
      onNotice("ok", `${done.length} faixa(s) movidas para a lixeira.`);
    }
    exitSelect();
    p.onChanged();
  }

  const tab = (id: View, label: string, count?: number) => (
    <button
      onClick={() => {
        setView(id);
        exitSelect();
      }}
      aria-pressed={view === id}
      className={`rounded-full px-3 py-1 text-sm transition ${view === id ? "bg-emerald-400 text-zinc-950" : "text-zinc-300 hover:bg-white/10"}`}
    >
      {label}
      {count != null && <span className="ml-1 text-xs opacity-70">{count}</span>}
    </button>
  );

  const chip = (label: string, clear: () => void) => (
    <button
      key={label}
      onClick={clear}
      title="Remover filtro"
      className="flex items-center gap-1 rounded-full bg-emerald-400/15 px-2.5 py-1 text-xs text-emerald-300 hover:bg-emerald-400/25"
    >
      {label} <span aria-hidden>✕</span>
    </button>
  );

  const empty = scanning
    ? "Indexando sua biblioteca… as faixas aparecem aqui em instantes."
    : query || hasFilters
      ? "Nada encontrado para esses filtros."
      : "Nada indexado ainda. Coloque músicas em MUSIC_DIR e clique em “Escanear biblioteca”.";

  return (
    <div className="mx-auto max-w-5xl px-2 py-2 sm:px-4">
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <div className="flex gap-1" role="group" aria-label="Visão da biblioteca">
          {tab("tracks", "Faixas", stats?.total_faixas)}
          {tab("artists", "Artistas", stats?.total_artistas)}
          {tab("albums", "Álbuns", stats?.total_albuns)}
        </div>
        <input
          id="library-search"
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={
            view === "tracks" ? "Buscar título, artista ou álbum…" : view === "artists" ? "Buscar artista…" : "Buscar álbum ou artista…"
          }
          aria-label="Buscar"
          className="min-w-40 flex-1 rounded-full border border-white/10 bg-white/5 px-4 py-2 text-sm outline-none placeholder:text-zinc-500 focus:border-emerald-400/60"
        />
      </div>

      <div className="mb-2 flex flex-wrap items-center gap-2">
        {view === "tracks" && (
          <>
            {p.favorites && (
              <button
                onClick={() => setFilters({ ...f, favoritas: !f.favoritas })}
                aria-pressed={f.favoritas}
                className={`${control} ${f.favoritas ? "border-rose-400/60 text-rose-300" : ""}`}
              >
                ♥ Favoritas
              </button>
            )}
            <select aria-label="Gênero" value={f.genero} onChange={(e) => setFilters({ ...f, genero: e.target.value })} className={control}>
              <option value="">Gênero</option>
              {stats?.generos.map((g) => <option key={g.valor} value={g.valor}>{g.valor} ({g.total})</option>)}
            </select>
            <select aria-label="Ano" value={f.ano} onChange={(e) => setFilters({ ...f, ano: e.target.value })} className={control}>
              <option value="">Ano</option>
              {stats?.anos.map((a) => <option key={a.valor} value={a.valor}>{a.valor} ({a.total})</option>)}
            </select>
            <select aria-label="Formato" value={f.formato} onChange={(e) => setFilters({ ...f, formato: e.target.value })} className={control}>
              <option value="">Formato</option>
              {stats?.formatos.map((x) => <option key={x.valor} value={x.valor}>{x.valor.toUpperCase()} ({x.total})</option>)}
            </select>
            <select aria-label="Ordenar por" value={trackSort} onChange={(e) => setTrackSort(e.target.value as typeof trackSort)} className={control}>
              <option value="artista">Ordem: artista</option>
              <option value="titulo">Ordem: título</option>
              <option value="album">Ordem: álbum</option>
              <option value="ano">Ordem: ano</option>
              <option value="duracao">Ordem: duração</option>
              <option value="adicionada">Ordem: adicionadas</option>
            </select>
            <button
              onClick={() => setOrder(order === "asc" ? "desc" : "asc")}
              aria-label={order === "asc" ? "Ordem crescente" : "Ordem decrescente"}
              title="Inverter a ordem"
              className={control}
            >
              {order === "asc" ? "↑" : "↓"}
            </button>
            <button
              onClick={() => (selectMode ? exitSelect() : setSelectMode(true))}
              aria-pressed={selectMode}
              className={`${control} ${selectMode ? "border-emerald-400/60 text-emerald-300" : ""}`}
            >
              Selecionar
            </button>
          </>
        )}
        {view === "artists" && (
          <select aria-label="Ordenar por" value={artistSort} onChange={(e) => setArtistSort(e.target.value as typeof artistSort)} className={control}>
            <option value="nome">Ordem: nome</option>
            <option value="faixas">Ordem: mais faixas</option>
            <option value="albuns">Ordem: mais álbuns</option>
          </select>
        )}
        {view === "albums" && (
          <select aria-label="Ordenar por" value={albumSort} onChange={(e) => setAlbumSort(e.target.value as typeof albumSort)} className={control}>
            <option value="titulo">Ordem: título</option>
            <option value="artista">Ordem: artista</option>
            <option value="ano">Ordem: ano</option>
            <option value="recentes">Ordem: recentes</option>
          </select>
        )}
        {f.artist && chip(`Artista: ${f.artist.nome}`, () => setFilters({ ...f, artist: null }))}
        {f.album && chip(`Álbum: ${f.album.titulo}`, () => setFilters({ ...f, album: null }))}
        {hasFilters && (
          <button onClick={() => setFilters(NO_FILTERS)} className="text-xs text-zinc-400 underline hover:text-white">
            Limpar filtros
          </button>
        )}
        {!cur.error && <span className="ml-auto text-xs text-zinc-500">{cur.total} resultado(s)</span>}
      </div>

      {selectMode && view === "tracks" && (
        <div className="sticky top-0 z-10 mb-2 flex flex-wrap items-center gap-2 rounded-lg border border-white/10 bg-zinc-900/95 px-3 py-2 text-sm backdrop-blur" role="toolbar" aria-label="Ações em massa">
          <span className="mr-auto" aria-live="polite">
            {progress
              ? `Movendo ${progress.done}/${progress.total}…`
              : `${chosen.length} selecionada(s)`}
          </span>
          {progress && (
            <progress value={progress.done} max={progress.total} className="h-1.5 w-32 accent-emerald-400" aria-label="Progresso" />
          )}
          <button
            disabled={!!progress}
            onClick={() => setSelected(new Map(tracks.items.map((t) => [t.id, t])))}
            className="text-xs underline text-zinc-300 disabled:opacity-40"
          >
            Selecionar carregadas
          </button>
          {tracks.total > tracks.items.length && (
            <button
              disabled={!!progress || selectingAll}
              onClick={selectAllFiltered}
              className="text-xs underline text-zinc-300 disabled:opacity-40"
            >
              {selectingAll ? "Selecionando…" : `Selecionar todas (${tracks.total})`}
            </button>
          )}
          <button disabled={!chosen.length || !!progress} onClick={() => { p.onPlayNext(chosen); onNotice("ok", `${chosen.length} faixa(s) tocam a seguir.`); }} className={`${control} disabled:opacity-40`}>
            Tocar a seguir
          </button>
          <button disabled={!chosen.length || !!progress} onClick={() => { p.onEnqueue(chosen); onNotice("ok", `${chosen.length} faixa(s) adicionadas à fila.`); }} className={`${control} disabled:opacity-40`}>
            Adicionar à fila
          </button>
          <button disabled={!chosen.length || !!progress} onClick={() => p.onAddToPlaylist(chosen)} className={`${control} disabled:opacity-40`}>
            Adicionar à playlist
          </button>
          <button disabled={!chosen.length || !!progress} onClick={() => setBulkEditing(true)} className={`${control} disabled:opacity-40`}>
            Editar metadados
          </button>
          <button disabled={!chosen.length || !!progress} onClick={bulkTrash} className={`${control} text-red-300 disabled:opacity-40`}>
            Mover para a lixeira
          </button>
          <button disabled={!!progress} onClick={exitSelect} className="text-xs text-zinc-400 hover:text-white disabled:opacity-40">
            Cancelar
          </button>
        </div>
      )}

      {cur.error ? (
        <p className="p-6 text-center text-sm text-red-400" role="alert">
          {cur.error}
          <br />
          <span className="text-zinc-500">Verifique se o backend está rodando e se o CORS permite esta origem.</span>
        </p>
      ) : cur.loading && cur.items.length === 0 ? (
        <p className="p-6 text-center text-sm text-zinc-500">Carregando…</p>
      ) : cur.items.length === 0 ? (
        <p className="p-6 text-center text-sm text-zinc-500">{empty}</p>
      ) : view === "tracks" ? (
        <ul className={cur.loading ? "opacity-60 transition" : "transition"}>
          {tracks.items.map((t, i) => {
            const active = t.id === currentId;
            const checked = selected.has(t.id);
            return (
              <li key={t.id} className={`flex items-center rounded-md transition hover:bg-white/5 ${active ? "bg-white/10" : ""}`}>
                {selectMode && (
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => toggle(t)}
                    aria-label={`Selecionar ${t.titulo}`}
                    className="ml-3 h-4 w-4 accent-emerald-400"
                  />
                )}
                <button
                  onClick={() => (selectMode ? toggle(t) : p.onPlay(t, tracks.items))}
                  data-global-keys
                  aria-current={active ? "true" : undefined}
                  className="grid min-w-0 flex-1 grid-cols-[2rem_2.5rem_1fr_auto] items-center gap-3 px-3 py-2 text-left sm:grid-cols-[2rem_2.5rem_2fr_1.5fr_auto]"
                >
                  <span className="text-center text-xs tabular-nums text-zinc-500">
                    {active && playing ? <span className="text-emerald-400">▶</span> : i + 1}
                  </span>
                  <Cover albumId={t.album_id} hasCover={t.has_cover} size={40} />
                  <span className="min-w-0">
                    <span className={`block truncate text-sm ${active ? "text-emerald-400" : ""}`}>{t.titulo}</span>
                    <span className="block truncate text-xs text-zinc-400 sm:hidden">{t.artista_nome ?? "Artista Desconhecido"}</span>
                  </span>
                  <span className="hidden min-w-0 sm:block">
                    <span className="block truncate text-sm text-zinc-300">{t.artista_nome ?? "Artista Desconhecido"}</span>
                    <span className="block truncate text-xs text-zinc-500">{t.album_titulo ?? "Álbum Desconhecido"}</span>
                  </span>
                  <span className="text-xs tabular-nums text-zinc-500">{formatTime(t.duracao_segundos)}</span>
                </button>
                {!selectMode && (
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
      ) : view === "artists" ? (
        <ul className={`grid gap-2 sm:grid-cols-2 ${cur.loading ? "opacity-60" : ""}`}>
          {artists.items.map((a) => (
            <li key={a.id}>
              <button
                onClick={() => openArtist(a)}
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
      ) : (
        <ul className={`grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4 ${cur.loading ? "opacity-60" : ""}`}>
          {albums.items.map((a) => (
            <li key={a.id} className="group rounded-lg border border-white/10 bg-white/[0.03] p-2">
              <button onClick={() => openAlbum(a)} className="block w-full text-left" aria-label={`Abrir álbum ${a.titulo}`}>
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
                <button onClick={() => playAlbum(a)} className="flex-1 rounded-full bg-emerald-400 px-2 py-1 text-xs font-medium text-zinc-950 hover:bg-emerald-300">
                  ▶ Tocar
                </button>
                <button onClick={() => enqueueAlbum(a)} className="rounded-full border border-white/15 px-2 py-1 text-xs hover:bg-white/10" aria-label={`Adicionar ${a.titulo} à fila`}>
                  + Fila
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}

      {!cur.error && cur.items.length > 0 && cur.items.length < cur.total && (
        <button
          onClick={cur.more}
          disabled={cur.loading}
          className="mx-auto my-3 block rounded-full border border-white/15 px-4 py-1.5 text-sm hover:bg-white/10 disabled:opacity-50"
        >
          {cur.loading ? "Carregando…" : `Carregar mais (${cur.items.length}/${cur.total})`}
        </button>
      )}
      {bulkEditing && (
        <BulkEditDialog
          ids={chosen.map((t) => t.id)}
          onClose={() => {
            setBulkEditing(false);
            exitSelect();
          }}
          onDone={(attempted, r) => {
            p.onBulkEdited(attempted);
            onNotice(
              r.failed.length ? "error" : "ok",
              r.failed.length
                ? `${r.updated} faixa(s) editadas; ${r.failed.length} falharam.`
                : `${r.updated} faixa(s) editadas.`,
            );
            p.onChanged();
          }}
        />
      )}
    </div>
  );
}
