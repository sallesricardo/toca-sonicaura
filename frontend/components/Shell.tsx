"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useScan } from "@/lib/useScan";
import { useHealth } from "@/lib/useHealth";
import { usePlayerQueue } from "@/lib/usePlayerQueue";
import { useShortcuts } from "@/lib/useShortcuts";
import { loadQueue, restoreQueue, saveQueue } from "@/lib/queueStorage";
import { UNAUTHORIZED_EVENT, deleteTrack, fetchMe, fetchTracks, logout as apiLogout, type Me, type Track } from "@/lib/api";
import InfoDialog from "./InfoDialog";
import LicenseDialog from "./LicenseDialog";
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
import ScanBar from "./ScanBar";

type Tab = "library" | "playlists" | "settings";
type Notice = { kind: "ok" | "error"; text: string };

type ShellProps = {
  /** Perfil já conhecido (a porta de entrada o buscou ao entrar) */
  initialMe?: Me | null;
  /** Login obrigatório: a porta de entrada cuida de entrar/sair */
  loginRequired?: boolean;
  onLogout?: () => void;
};

export default function Shell({ initialMe = null, loginRequired = false, onLogout }: ShellProps = {}) {
  const [tab, setTab] = useState<Tab>("library");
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
  const [notice, setNotice] = useState<Notice | null>(null);
  const [addingTracks, setAddingTracks] = useState<Track[] | null>(null); // diálogo "adicionar à playlist"
  const [plVersion, setPlVersion] = useState(0);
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

  // Fila persistente: restaura ao abrir (sem tocar sozinho) e salva a cada mudança.
  // `queueReady` evita gravar a fila vazia antes de terminar de restaurar a salva.
  const [queueReady, setQueueReady] = useState(false);
  const { restore: restoreQ } = pq;
  useEffect(() => {
    const controller = new AbortController();
    const saved = loadQueue();
    (saved ? restoreQueue(saved, controller.signal) : Promise.resolve(null))
      .then((r) => r && restoreQ(r))
      .catch(() => {}) // backend fora do ar: segue sem fila; a salva continua guardada
      .finally(() => !controller.signal.aborted && setQueueReady(true));
    return () => controller.abort();
  }, [restoreQ]);

  const { queue: q, index: qi, shuffle: qs, repeat: qr } = pq;
  useEffect(() => {
    if (queueReady) saveQueue({ queue: q, index: qi, shuffle: qs, repeat: qr }, playerRef.current?.getPosition() ?? 0);
  }, [queueReady, q, qi, qs, qr]);

  // A posição dentro da faixa muda o tempo todo: grava de poucos em poucos segundos e ao sair
  useEffect(() => {
    if (!queueReady) return;
    const save = () =>
      saveQueue({ queue: q, index: qi, shuffle: qs, repeat: qr }, playerRef.current?.getPosition() ?? 0);
    const timer = setInterval(() => playing && save(), 3000);
    window.addEventListener("pagehide", save);
    return () => {
      clearInterval(timer);
      window.removeEventListener("pagehide", save);
    };
  }, [queueReady, q, qi, qs, qr, playing]);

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
  useEffect(() => {
    if (!username) return;
    const c = new AbortController();
    fetchFavoriteIds(c.signal)
      .then((ids) => setFavIds(new Set(ids)))
      .catch(() => {});
    return () => c.abort();
  }, [username, dataVersion]);
  const favorites = me ? favIds : null; // null = recurso indisponível (sem login)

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

  useShortcuts({
    toggle: () => playerRef.current?.toggle(),
    seekBy: (s) => playerRef.current?.seekBy(s),
    volumeBy: (d) => playerRef.current?.volumeBy(d),
    mute: () => playerRef.current?.toggleMute(),
    next: () => pq.next(),
    prev: () => pq.prev(),
    shuffle: pq.toggleShuffle,
    repeat: pq.cycleRepeat,
    queue: () => setQueueOpen((o) => !o),
    favorite: () => {
      if (pq.current) void toggleFavorite(pq.current.id);
    },
    focusSearch: () => {
      setTab("library");
      // a aba ainda está "hidden" neste instante: espera o React exibi-la
      requestAnimationFrame(() => document.getElementById("library-search")?.focus());
    },
    help: () => setHelpOpen(true),
  });

  const tabBtn = (id: Tab, label: string) => (
    <button
      onClick={() => setTab(id)}
      aria-current={tab === id ? "page" : undefined}
      className={`shrink-0 rounded-full px-3 py-1.5 text-sm transition ${tab === id ? "bg-white/10 text-white" : "text-zinc-400 hover:text-white"}`}
    >
      {label}
    </button>
  );

  return (
    <div className="flex h-dvh flex-col bg-zinc-950 text-zinc-100">
      <header className="border-b border-white/10">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center gap-x-3 gap-y-2 px-4 py-3">
          <h1 className="text-lg font-semibold tracking-tight">
            Toca <span className="text-emerald-400">SonicAura</span>
          </h1>
          <nav className="order-last -mx-1 flex w-full gap-1 overflow-x-auto px-1 sm:order-none sm:mx-0 sm:mr-auto sm:w-auto sm:px-0" aria-label="Seções">
            {tabBtn("library", "Biblioteca")}
            {tabBtn("playlists", "Playlists")}
            <button
              onClick={() => setTab("settings")}
              aria-current={tab === "settings" ? "page" : undefined}
              aria-label="Configurações"
              title="Configurações"
              className={`shrink-0 rounded-full px-2.5 py-1.5 transition ${tab === "settings" ? "bg-white/10 text-white" : "text-zinc-400 hover:text-white"}`}
            >
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
                <circle cx="12" cy="12" r="3" />
                <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33h0a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51h0a1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82v0a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" />
              </svg>
            </button>
          </nav>
          <div className="ml-auto flex items-center gap-2 sm:ml-0">
            <button
              onClick={() => setHelpOpen(true)}
              aria-label="Atalhos de teclado"
              title="Atalhos de teclado (?)"
              className="hidden h-8 w-8 rounded-full border border-white/15 text-sm text-zinc-400 transition hover:bg-white/10 hover:text-white sm:block"
            >
              ?
            </button>
            {user ? (
              <button onClick={logout} title="Sair" className="rounded-full border border-white/15 px-3 py-1.5 text-xs text-zinc-300 transition hover:bg-white/10">
                {user} · Sair
              </button>
            ) : (
              <button onClick={() => setLoginOpen(true)} className="rounded-full border border-white/15 px-3 py-1.5 text-xs text-zinc-300 transition hover:bg-white/10">
                Entrar
              </button>
            )}
            <button
              onClick={() => start("scan")}
              disabled={running}
              className="rounded-full border border-white/15 px-4 py-2 text-sm transition hover:bg-white/10 disabled:opacity-50"
            >
              {running ? "Trabalhando…" : "Escanear biblioteca"}
            </button>
          </div>
        </div>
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
          />
        </div>
        <div hidden={tab !== "playlists"}>
          <Playlists
            version={dataVersion + plVersion}
            active={tab === "playlists"}
            currentId={pq.current?.id ?? null}
            playing={playing}
            onPlay={pq.play}
            onEnqueue={pq.enqueue}
            favorites={favorites}
            onToggleFavorite={toggleFavorite}
            onNotice={notify}
            onChanged={bumpPlaylists}
          />
        </div>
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
            onChanged={bump}
            onNotice={notify}
            onSelfChanged={refreshMe}
          />
        </div>
      </main>

      {licenseFor && (
        <LicenseDialog key={licenseFor.id} track={licenseFor} onClose={() => setLicenseFor(null)} onSaved={() => { setLicenseFor(null); bump(); }} />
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
        onPrev={pq.prev}
        onNext={() => pq.next()}
        onEnded={() => pq.next(true)}
        onToggleShuffle={pq.toggleShuffle}
        onCycleRepeat={pq.cycleRepeat}
        onToggleQueue={() => setQueueOpen((o) => !o)}
        onPlayingChange={setPlaying}
      />
    </div>
  );
}
