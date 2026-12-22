"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useScan } from "@/lib/useScan";
import { useHealth } from "@/lib/useHealth";
import { usePlayerQueue } from "@/lib/usePlayerQueue";
import { useShortcuts } from "@/lib/useShortcuts";
import { useQueueSync } from "@/lib/useQueueSync";
import { UNAUTHORIZED_EVENT, deleteTrack, fetchMe, fetchTracks, logout as apiLogout, markTrackListened, type Me, type QueueSource, type Track } from "@/lib/api";
import InfoDialog from "./InfoDialog";
import LicenseDialog from "./LicenseDialog";
import LyricsDialog from "./LyricsDialog";
import MusicBrainzDialog from "./MusicBrainzDialog";
import Settings from "./Settings";
import AddToPlaylistDialog from "./AddToPlaylistDialog";
import { fetchFavoriteIds, setFavorite } from "@/lib/favorites";
import EditDialog from "./EditDialog";
import HelpDialog from "./HelpDialog";
import LibraryBrowser from "./LibraryBrowser";
import LoginDialog from "./LoginDialog";
import OtherDevices from "./OtherDevices";
import Playlists from "./Playlists";
import Player, { type PlayerHandle } from "./Player";
import QueuePanel from "./QueuePanel";
import QueueView from "./QueueView";
import Podcasts from "./Podcasts";
import Credits from "./Credits";
import Header, { type Tab } from "./Header";
import { readTab, resetUrl, updateUrl, writeTab } from "@/lib/urlState";
import ScanBar from "./ScanBar";

type Notice = { kind: "ok" | "error"; text: string };

type ShellProps = {
  /** Perfil já conhecido (a porta de entrada o buscou ao entrar) */
  initialMe?: Me | null;
  /** Login obrigatório: a porta de entrada cuida de entrar/sair */
  loginRequired?: boolean;
  onLogout?: () => void;
};

export default function Shell({ initialMe = null, loginRequired = false, onLogout }: ShellProps = {}) {
  const [tabState, setTabState] = useState<Tab>(readTab); // a aba vem da URL (recarregar e links mantêm a tela)
  const { scan, running, error, showResult, dataVersion, bump, start } = useScan();
  const health = useHealth();
  const pq = usePlayerQueue();
  const playerRef = useRef<PlayerHandle>(null);

  const [playing, setPlaying] = useState(false);
  const [queueOpen, setQueueOpen] = useState(false);
  const [helpOpen, setHelpOpen] = useState(false);
  const [editing, setEditing] = useState<Track | null>(null);
  const [infoFor, setInfoFor] = useState<Track | null>(null);
  const [licenseFor, setLicenseFor] = useState<Track | null>(null);
  const [mbFor, setMbFor] = useState<Track | null>(null);
  const [lyricsFor, setLyricsFor] = useState<Track | null>(null);
  const [notice, setNotice] = useState<Notice | null>(null);
  const [addingTracks, setAddingTracks] = useState<Track[] | null>(null); // diálogo "adicionar à playlist"
  const [plVersion, setPlVersion] = useState(0);
  const [podVersion, setPodVersion] = useState(0); // um episódio terminou: a aba Podcasts recarrega o "ouvido"
  // Favoritas de quem está logado (só ids; as listas do servidor aplicam o filtro)
  const [favIds, setFavIds] = useState<Set<number>>(new Set());
  const [favVersion, setFavVersion] = useState(0); // muda quando uma favorita foi gravada: a lista filtrada recarrega
  const bumpPlaylists = useCallback(() => setPlVersion((v) => v + 1), []);
  const [me, setMe] = useState<Me | null>(initialMe);
  const user = me?.username ?? null;
  const refreshMe = useCallback(() => {
    fetchMe().then(setMe).catch(() => {});
  }, []);
  const [loginOpen, setLoginOpen] = useState(false);
  const notify = useCallback((kind: Notice["kind"], text: string) => setNotice({ kind, text }), []);

  // Avisos de sucesso somem sozinhos; erros ficam até serem dispensados
  useEffect(() => {
    if (notice?.kind !== "ok") return;
    const t = setTimeout(() => setNotice(null), 6000);
    return () => clearTimeout(t);
  }, [notice]);

  // Usuário logado (token guardado) e pedido de login quando o backend responde 401
  useEffect(() => {
    refreshMe();
    const onUnauthorized = () => {
      if (loginRequired) return; // a porta de entrada mostra a tela de login
      setMe(null);
      setLoginOpen(true);
      notify("error", "Essa ação exige login. Entre para continuar.");
    };
    window.addEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
  }, [notify, refreshMe, loginRequired]);

  const username = me?.username;
  useQueueSync(pq, username, playerRef, playing); // fila: no servidor (com login) ou no navegador
  useEffect(() => {
    if (!username) return;
    const c = new AbortController();
    fetchFavoriteIds(c.signal)
      .then((ids) => setFavIds(new Set(ids)))
      .catch(() => {});
    return () => c.abort();
  }, [username, dataVersion]);
  const favorites = me ? favIds : null; // null = recurso indisponível (sem login)
  // "Favoritas" não existe sem login: um link para ela cai na biblioteca
  const tab: Tab = tabState === "favorites" && !favorites ? "library" : tabState;
  const setTab = useCallback((t: Tab) => {
    setTabState(t);
    updateUrl((p) => writeTab(p, t), "push");
  }, []);
  useEffect(() => {
    const onPop = () => setTabState(readTab());
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  async function toggleFavorite(trackId: number) {
    if (!me) return;
    const on = !favIds.has(trackId);
    const apply = (value: boolean) =>
      setFavIds((cur) => {
        const next = new Set(cur);
        if (value) next.add(trackId);
        else next.delete(trackId);
        return next;
      });
    apply(on); // otimista
    try {
      await setFavorite(trackId, on);
      setFavVersion((v) => v + 1);
    } catch (e) {
      apply(!on);
      notify("error", e instanceof Error ? e.message : "Não foi possível alterar a favorita.");
    }
  }

  function logout() {
    void apiLogout();
    resetUrl();
    setMe(null);
    if (onLogout) onLogout();
    else notify("ok", "Você saiu.");
  }

  async function trashTrack(t: Track) {
    const ok = window.confirm(
      `Mover “${t.titulo}” para a lixeira?\n\nO arquivo não é apagado: dá para restaurar na aba Lixeira.`,
    );
    if (!ok) return;
    try {
      await deleteTrack(t.id);
      pq.removeIds([t.id], true);
      notify("ok", `“${t.titulo}” foi para a lixeira.`);
      bump();
    } catch (e) {
      notify("error", e instanceof Error ? e.message : "Falha ao mover para a lixeira.");
    }
  }

  // Faixa salva: atualiza o que está na fila/tocando (sem reiniciar) e recarrega as listas
  const { update: updateQueued } = pq;
  const saved = useCallback(
    (t: Track) => {
      setEditing(null);
      updateQueued(t);
      bump();
    },
    [bump, updateQueued],
  );

  // Após editar em lote, o que está na fila (título do player, painel da fila) fica desatualizado:
  // busca de novo só as faixas que estão na fila.
  const queuedIds = pq.queue;
  const refreshQueued = useCallback(
    async (edited: number[]) => {
      const inQueue = new Set(queuedIds.map((t) => t.id));
      const ids = edited.filter((id) => inQueue.has(id)).slice(0, 200);
      if (!ids.length) return;
      try {
        (await fetchTracks({ ids, limit: 200 })).items.forEach(updateQueued);
      } catch {
        /* só atrasa a atualização visual; a próxima recarga corrige */
      }
    },
    [queuedIds, updateQueued],
  );

  // filtros da última lista (biblioteca ou favoritas) que esteve na tela: de onde o aleatório sorteia
  const listSource = useRef<QueueSource | null>(null);
  const onListSource = useCallback((s: QueueSource) => {
    listSource.current = s;
  }, []);
  const toggleShuffle = useCallback(
    () => pq.toggleShuffle({ playing, listSource: listSource.current }),
    [pq.toggleShuffle, playing], // eslint-disable-line react-hooks/exhaustive-deps
  );

  useShortcuts({
    toggle: () => playerRef.current?.toggle(),
    seekBy: (s) => playerRef.current?.seekBy(s),
    volumeBy: (d) => playerRef.current?.volumeBy(d),
    mute: () => playerRef.current?.toggleMute(),
    next: () => pq.next(),
    prev: () => pq.prev(),
    shuffle: toggleShuffle,
    repeat: pq.cycleRepeat,
    queue: () => setQueueOpen((o) => !o),
    favorite: () => {
      if (pq.current) void toggleFavorite(pq.current.id);
    },
    focusSearch: () => {
      const id = tab === "favorites" ? "favorites-search" : "library-search";
      if (tab !== "favorites") setTab("library");
      // a aba ainda está "hidden" neste instante: espera o React exibi-la
      requestAnimationFrame(() => document.getElementById(id)?.focus());
    },
    help: () => setHelpOpen(true),
  });

  const getPosition = useCallback(() => playerRef.current?.getPosition() ?? 0, []);

  const library = (onlyFavorites: boolean) => (
    <LibraryBrowser
    dataVersion={dataVersion}
    scanning={running}
    currentId={pq.current?.id ?? null}
    playing={playing}
    onPlay={pq.play}
    onEdit={setEditing}
    onInfo={setInfoFor}
    canManage={me?.role === "admin" || !health.authRequired}
    onLicense={setLicenseFor}
    onMusicBrainz={health.musicbrainzEnabled ? setMbFor : undefined}
    onLyrics={health.lyricsEnabled ? setLyricsFor : undefined}
    onTrash={trashTrack}
    onEnqueue={pq.enqueue}
    onPlayNext={pq.playNext}
    onAddToPlaylist={setAddingTracks}
    favorites={favorites}
    favoritesVersion={favVersion}
    onToggleFavorite={toggleFavorite}
    onBulkTrashed={(ids) => pq.removeIds(ids, true)}
    onBulkEdited={refreshQueued}
    onChanged={bump}
    onNotice={notify}
    onlyFavorites={onlyFavorites}
    onSource={onListSource}
    syncUrl={!onlyFavorites && tab === "library"}
    />
  );

  return (
    <div className="flex h-dvh flex-col bg-zinc-950 text-zinc-100">
      <header className="border-b border-white/10">
        <Header
          tab={tab}
          onTab={setTab}
          showFavorites={!!favorites}
          user={user}
          onLogin={() => setLoginOpen(true)}
          onLogout={logout}
          onHelp={() => setHelpOpen(true)}
        />
        {health.online === false && (
          <div className="border-t border-red-400/20 bg-red-400/10 px-4 py-2 text-center text-xs text-red-200" role="alert">
            Sem conexão com o backend. Tentando reconectar… (a música em reprodução continua se já foi carregada)
          </div>
        )}
        <ScanBar scan={scan} error={error} show={showResult} />
        {notice && (
          <div className="mx-auto flex max-w-5xl items-start gap-3 px-4 pb-3" role="status">
            <p className={`flex-1 text-xs ${notice.kind === "ok" ? "text-emerald-300" : "text-red-300"}`}>{notice.text}</p>
            <button onClick={() => setNotice(null)} aria-label="Dispensar aviso" className="text-xs text-zinc-500 hover:text-white">
              ✕
            </button>
          </div>
        )}
      </header>

      <main className="flex-1 overflow-y-auto">
        {/* Todas as abas ficam montadas para preservar busca, filtros e rolagem */}
        <div hidden={tab !== "library"}>
          {library(false)}
        </div>
        {tab === "queue" && (
          <QueueView
            queue={pq.queue}
            index={pq.index}
            playing={playing}
            active
            onJump={pq.jump}
            onMove={pq.move}
            onRemove={(id) => pq.removeIds([id])}
            onClear={() => pq.clear()}
            onSave={() => setAddingTracks(pq.queue)}
          />
        )}
        <div hidden={tab !== "playlists"}>
          <Playlists
            version={dataVersion + plVersion}
            active={tab === "playlists"}
            currentId={pq.current?.id ?? null}
            playing={playing}
            onPlay={pq.play}
            onEnqueue={pq.enqueue}
            canManage={me?.role === "admin" || !health.authRequired}
            favorites={favorites}
            onToggleFavorite={toggleFavorite}
            onNotice={notify}
            onChanged={bumpPlaylists}
          />
        </div>
        {favorites && tab === "favorites" && <div>{library(true)}</div>}
        <div hidden={tab !== "podcasts"}>
          <Podcasts
            active={tab === "podcasts"}
            version={podVersion}
            canManage={me?.role === "admin" || !health.authRequired}
            loggedIn={!!me}
            currentId={pq.current?.id ?? null}
            playing={playing}
            onPlay={pq.play}
            onNotice={notify}
          />
        </div>
        {tab === "credits" && <Credits active version={dataVersion} />}
        <div hidden={tab !== "settings"}>
          <Settings
            active={tab === "settings"}
            dataVersion={dataVersion}
            busy={running}
            canManage={me?.role === "admin" || !health.authRequired}
            isAdmin={me?.role === "admin"}
            username={user}
            role={me?.role ?? null}
            currentId={pq.current?.id ?? null}
            playing={playing}
            onPlay={pq.play}
            onDetect={() => start("detect")}
            onScan={() => start("scan")}
            onRereadLicenses={() => start("licenses")}
            onChanged={bump}
            onNotice={notify}
            onSelfChanged={refreshMe}
          />
        </div>
      </main>

      {licenseFor && (
        <LicenseDialog key={licenseFor.id} track={licenseFor} onClose={() => setLicenseFor(null)} onSaved={() => { setLicenseFor(null); bump(); }} />
      )}
      {lyricsFor && (
        <LyricsDialog
          key={lyricsFor.id}
          track={lyricsFor}
          canManage={me?.role === "admin" || !health.authRequired}
          playing={pq.current?.id === lyricsFor.id}
          getPosition={getPosition}
          onSeek={(s) => playerRef.current?.seekTo(s)}
          onClose={() => setLyricsFor(null)}
        />
      )}
      {mbFor && (
        <MusicBrainzDialog
          key={mbFor.id}
          track={mbFor}
          acoustid={health.acoustidEnabled}
          onClose={() => setMbFor(null)}
          onChanged={(t) => {
            if (t) updateQueued(t);
            bump();
          }}
        />
      )}
      {infoFor && <InfoDialog key={infoFor.id} track={infoFor} onClose={() => setInfoFor(null)} />}
      {editing && (
        <EditDialog key={editing.id} track={editing} onClose={() => setEditing(null)} onSaved={saved} onCoverChanged={bump} />
      )}
      {addingTracks && (
        <AddToPlaylistDialog
          tracks={addingTracks}
          onClose={() => setAddingTracks(null)}
          onDone={(text) => {
            setAddingTracks(null);
            bumpPlaylists();
            notify("ok", text);
          }}
        />
      )}
      {helpOpen && <HelpDialog onClose={() => setHelpOpen(false)} />}
      {loginOpen && (
        <LoginDialog
          registrationOpen={health.registrationOpen}
          authRequired={health.authRequired}
          onClose={() => setLoginOpen(false)}
          onLoggedIn={(name) => {
            setMe({ username: name, role: "user" }); // provisório até o perfil chegar
            refreshMe();
            setLoginOpen(false);
            notify("ok", `Olá, ${name}!`);
            bump();
          }}
        />
      )}

      {queueOpen && (
        <QueuePanel
          queue={pq.queue}
          index={pq.index}
          playing={playing}
          onJump={pq.jump}
          onSave={() => setAddingTracks(pq.queue)}
          onRemove={(id) => pq.removeIds([id])}
          onClear={() => pq.clear()}
          onClose={() => setQueueOpen(false)}
        />
      )}
      <OtherDevices
        onContinue={async (d) => {
          try {
            const { items } = await fetchTracks({ ids: [d.track.id], limit: 1 });
            if (!items[0]) return notify("error", "Esta faixa não está mais na biblioteca.");
            pq.restore({ queue: items, index: 0, shuffle: pq.shuffle, repeat: pq.repeat, position: d.position });
            notify("ok", "Faixa carregada, pausada na mesma posição. Toque em play para continuar.");
          } catch {
            notify("error", "Não foi possível carregar a faixa.");
          }
        }}
      />
      <Player
        ref={playerRef}
        track={pq.current}
        nonce={pq.nonce}
        autoplay={pq.autoplay}
        startAt={pq.startAt}
        hasPrev={pq.hasPrev}
        hasNext={pq.hasNext}
        shuffle={pq.shuffle}
        repeat={pq.repeat}
        queueCount={pq.queue.length}
        queueOpen={queueOpen}
        isFavorite={!!pq.current && !!favorites?.has(pq.current.id)}
        canFavorite={favorites !== null}
        onToggleFavorite={() => pq.current && void toggleFavorite(pq.current.id)}
        onAddToPlaylist={(t) => setAddingTracks([t])}
        onPrev={pq.prev}
        onNext={() => pq.next()}
        onEnded={() => {
          // episódio de podcast que terminou: marca como ouvido para quem está logado
          const ended = pq.current;
          if (me && ended?.kind === "podcast") void markTrackListened(ended.id).then(() => setPodVersion((v) => v + 1));
          return pq.next(true);
        }}
        onToggleShuffle={toggleShuffle}
        onCycleRepeat={pq.cycleRepeat}
        onToggleQueue={() => setQueueOpen((o) => !o)}
        onPlayingChange={setPlaying}
      />
    </div>
  );
}
