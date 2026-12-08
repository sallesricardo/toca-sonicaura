"use client";

import { useEffect, useState } from "react";
import {
  deleteTrack,
  fetchAlbums,
  fetchArtists,
  fetchStats,
  fetchTracks,
  type AlbumItem,
  type ArtistItem,
  type QueueSource,
  type Stats,
  type Track,
  type TrackQuery,
} from "@/lib/api";
import { usePaged } from "@/lib/usePaged";
import BulkEditDialog from "./BulkEditDialog";
import BulkLicenseDialog from "./BulkLicenseDialog";
import AlbumGrid from "./library/AlbumGrid";
import ArtistGrid from "./library/ArtistGrid";
import BulkBar from "./library/BulkBar";
import TrackList from "./library/TrackList";
import { control } from "./library/styles";
import { DEFAULT_LIBRARY, readLibrary, updateUrl, writeLibrary } from "@/lib/urlState";

type View = "tracks" | "artists" | "albums";
type Filters = {
  artist: { id: number; nome: string } | null;
  album: { id: number; titulo: string } | null;
  genero: string;
  ano: string;
  formato: string;
};
const NO_FILTERS: Filters = { artist: null, album: null, genero: "", ano: "", formato: "" };

type Props = {
  dataVersion: number;
  scanning: boolean;
  currentId: number | null;
  playing: boolean;
  onPlay: (track: Track, queue: Track[], source?: QueueSource | null) => void;
  onEdit: (track: Track) => void;
  onInfo: (track: Track) => void;
  /** Administra licenças e origem das faixas */
  canManage: boolean;
  onLicense: (track: Track) => void;
  onMusicBrainz?: (track: Track) => void;
  onLyrics?: (track: Track) => void;
  onTrash: (track: Track) => void;
  onEnqueue: (tracks: Track[]) => void;
  onPlayNext: (tracks: Track[]) => void;
  onAddToPlaylist: (tracks: Track[]) => void;
  /** null = sem login (sem favoritas) */
  favorites: Set<number> | null;
  /** Aba Favoritas: só as favoritas de quem está logado, sempre na visão de faixas */
  onlyFavorites?: boolean;
  /** Espelha busca, filtros e ordem na URL (só a biblioteca, quando visível) */
  syncUrl?: boolean;
  /** Avisa os filtros da lista quando ela está na tela (o aleatório sorteia da última lista vista) */
  onSource?: (source: QueueSource) => void;
  /** muda quando uma favorita é gravada, para recarregar a lista filtrada */
  favoritesVersion: number;
  onToggleFavorite: (trackId: number) => void;
  onBulkTrashed: (ids: number[]) => void;
  /** Faixas cujos metadados foram alterados em lote (para atualizar a fila) */
  onBulkEdited: (ids: number[]) => void;
  onChanged: () => void;
  onNotice: (kind: "ok" | "error", text: string) => void;
};



export default function LibraryBrowser(p: Props) {
  const { dataVersion, scanning, currentId, playing, onNotice } = p;
  // a biblioteca parte do que a URL traz; a lista de favoritas começa limpa
  const [initial] = useState(() => (p.onlyFavorites ? DEFAULT_LIBRARY : readLibrary()));
  const [view, setView] = useState<View>(initial.view);
  const [query, setQuery] = useState(initial.query);
  const [filters, setFilters] = useState<Filters>({
    artist: initial.artist, album: initial.album, genero: initial.genero, ano: initial.ano, formato: initial.formato,
  });
  const [trackSort, setTrackSort] = useState<NonNullable<TrackQuery["sort"]>>(initial.sort);
  const [order, setOrder] = useState<"asc" | "desc">(initial.order);
  const [artistSort, setArtistSort] = useState<"nome" | "faixas" | "albuns">("nome");
  const [albumSort, setAlbumSort] = useState<"titulo" | "artista" | "ano" | "recentes">("titulo");
  const [stats, setStats] = useState<Stats | null>(null);

  const [selectMode, setSelectMode] = useState(false);
  const [selected, setSelected] = useState<Map<number, Track>>(new Map());
  const [bulkEditing, setBulkEditing] = useState(false);
  const [bulkLicensing, setBulkLicensing] = useState(false);
  const [selectingAll, setSelectingAll] = useState(false);
  const [progress, setProgress] = useState<{ done: number; total: number } | null>(null);

  useEffect(() => {
    const c = new AbortController();
    fetchStats(c.signal)
      .then(setStats)
      .catch(() => {});
    return () => c.abort();
  }, [dataVersion]);

  useEffect(() => {
    if (!p.syncUrl) return;
    updateUrl((u) =>
      writeLibrary(u, { view, query, artist: filters.artist, album: filters.album, genero: filters.genero, ano: filters.ano, formato: filters.formato, sort: trackSort, order }),
    );
  }, [p.syncUrl, view, query, filters, trackSort, order]);

  const delay = query ? 250 : 0;
  const f = filters;
  const favOnly = !!p.onlyFavorites;
  const trackQuery = (skip: number, limit: number): TrackQuery => ({
    q: query,
    artistaId: f.artist?.id,
    albumId: f.album?.id,
    genero: f.genero || undefined,
    ano: f.ano ? Number(f.ano) : undefined,
    formato: f.formato || undefined,
    favoritas: favOnly || undefined,
    sort: trackSort,
    order,
    skip,
    limit,
  });
  // de onde o aleatório sorteia: a lista que está na tela (busca e filtros), não só as páginas carregadas
  const playSource: QueueSource = {
    q: query.trim() || null,
    artista_id: f.artist?.id ?? null,
    album_id: f.album?.id ?? null,
    genero: f.genero || null,
    ano: f.ano ? Number(f.ano) : null,
    formato: f.formato || null,
    favoritas: favOnly || undefined,
    sort: trackSort, // a fila segue a ordem da lista na tela
    order,
  };
  const sourceKey = JSON.stringify(playSource);
  const { syncUrl, onlyFavorites, onSource } = p;
  useEffect(() => {
    if (syncUrl || onlyFavorites) onSource?.(JSON.parse(sourceKey));
  }, [syncUrl, onlyFavorites, onSource, sourceKey]);
  const tracks = usePaged<Track>(
    view === "tracks",
    JSON.stringify([query, f.artist?.id, f.album?.id, f.genero, f.ano, f.formato, favOnly, trackSort, order]),
    dataVersion + (favOnly ? p.favoritesVersion : 0),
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
  const hasFilters = !!(f.artist || f.album || f.genero || f.ano || f.formato);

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
      : favOnly
        ? "Você ainda não favoritou nenhuma faixa. Use o ♥ nas faixas para reuni-las aqui."
        : "Nada indexado ainda. Coloque músicas em MUSIC_DIR e clique em “Escanear biblioteca”.";

  return (
    <div className="mx-auto max-w-5xl px-2 py-2 sm:px-4">
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <div className={`flex gap-1 ${favOnly ? "hidden" : ""}`} role="group" aria-label="Visão da biblioteca">
          {tab("tracks", "Faixas", stats?.total_faixas)}
          {tab("artists", "Artistas", stats?.total_artistas)}
          {tab("albums", "Álbuns", stats?.total_albuns)}
        </div>
        <input
          id={favOnly ? "favorites-search" : "library-search"}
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
            <select aria-label="Ordenar por" value={trackSort} onChange={(e) => {
                const next = e.target.value as typeof trackSort;
                setTrackSort(next);
                // por uso, o natural é começar pelas mais tocadas / mais recentes
                if (next === "tocadas" || next === "recentes") setOrder("desc");
              }} className={control}>
              <option value="artista">Ordem: artista</option>
              <option value="titulo">Ordem: título</option>
              <option value="album">Ordem: álbum</option>
              <option value="ano">Ordem: ano</option>
              <option value="duracao">Ordem: duração</option>
              <option value="adicionada">Ordem: adicionadas</option>
              <option value="tocadas">Ordem: mais tocadas</option>
              <option value="recentes">Ordem: tocadas recentemente</option>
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
        <BulkBar
          chosen={chosen}
          progress={progress}
          loadedCount={tracks.items.length}
          total={tracks.total}
          selectingAll={selectingAll}
          onSelectLoaded={() => setSelected(new Map(tracks.items.map((t) => [t.id, t])))}
          onSelectAll={selectAllFiltered}
          onPlayNext={() => { p.onPlayNext(chosen); onNotice("ok", `${chosen.length} faixa(s) tocam a seguir.`); }}
          onEnqueue={() => { p.onEnqueue(chosen); onNotice("ok", `${chosen.length} faixa(s) adicionadas à fila.`); }}
          onAddToPlaylist={() => p.onAddToPlaylist(chosen)}
          onEdit={() => setBulkEditing(true)}
          canManage={p.canManage}
          onLicense={() => setBulkLicensing(true)}
          onTrash={bulkTrash}
          onCancel={exitSelect}
        />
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
        <TrackList
          items={tracks.items}
          loading={cur.loading}
          currentId={currentId}
          playing={playing}
          selectMode={selectMode}
          selected={selected}
          onToggle={toggle}
          onPlay={(t, list) => p.onPlay(t, list, playSource)}
          favorites={p.favorites}
          onToggleFavorite={p.onToggleFavorite}
          canManage={p.canManage}
          onEnqueue={p.onEnqueue}
          onAddToPlaylist={p.onAddToPlaylist}
          onEdit={p.onEdit}
          onInfo={p.onInfo}
          onLicense={p.onLicense}
          onMusicBrainz={p.onMusicBrainz}
          onLyrics={p.onLyrics}
          onTrash={p.onTrash}
        />
      ) : view === "artists" ? (
        <ArtistGrid items={artists.items} loading={cur.loading} onOpen={openArtist} />
      ) : (
        <AlbumGrid items={albums.items} loading={cur.loading} onOpen={openAlbum} onPlay={playAlbum} onEnqueue={enqueueAlbum} />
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
      {bulkLicensing && (
        <BulkLicenseDialog
          ids={chosen.map((t) => t.id)}
          onClose={() => setBulkLicensing(false)}
          onDone={(r) => {
            setBulkLicensing(false);
            exitSelect();
            onNotice(
              r.failed.length ? "error" : "ok",
              r.failed.length ? `${r.updated} faixa(s) atualizadas; ${r.failed.length} falharam.` : `${r.updated} faixa(s) atualizadas.`,
            );
            p.onChanged();
          }}
        />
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
