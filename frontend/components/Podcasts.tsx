"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  addPodcast,
  checkPodcast,
  deletePodcast,
  downloadEpisode,
  fetchEpisodes,
  fetchPodcasts,
  formatTime,
  parseServerDate,
  podcastCoverUrl,
  setListened,
  setPodcastActive,
  type Episode,
  type Podcast,
  type Track,
} from "@/lib/api";

type Props = {
  active: boolean;
  /** Muda quando algo de fora alterou o "ouvido" (ex.: um episódio terminou de tocar) */
  version: number;
  /** Cadastrar, pausar, checar e remover (administradores) */
  canManage: boolean;
  /** "Já ouvi" é por usuário: só existe com login */
  loggedIn: boolean;
  currentId: number | null;
  playing: boolean;
  onPlay: (track: Track, queue: Track[]) => void;
  onNotice: (kind: "ok" | "error", text: string) => void;
};

const PAGE = 50;
const btn = "rounded-full border border-white/15 px-3 py-1.5 text-xs transition hover:bg-white/10 disabled:opacity-40";
const small = "rounded-full px-2 py-1 text-xs text-zinc-400 transition hover:bg-white/10 hover:text-white disabled:opacity-30";

function day(iso: string | null): string {
  return iso ? parseServerDate(iso).toLocaleDateString("pt-BR") : "";
}

function when(iso: string | null): string {
  return iso ? parseServerDate(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" }) : "nunca";
}

/** Podcasts: o administrador cadastra feeds; o episódio mais recente baixa na hora, os novos baixam sozinhos e os
 *  antigos sob demanda. Os arquivos são apagados depois de um tempo (a lista continua e dá para baixar de novo). */
export default function Podcasts({ active, version, canManage, loggedIn, currentId, playing, onPlay, onNotice }: Props) {
  const [podcasts, setPodcasts] = useState<Podcast[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [url, setUrl] = useState("");
  const [adding, setAdding] = useState(false);
  const [addError, setAddError] = useState<string | null>(null);
  const [openId, setOpenId] = useState<number | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [rev, setRev] = useState(0); // força recarregar a lista

  useEffect(() => {
    if (!active) return;
    const c = new AbortController();
    fetchPodcasts(c.signal)
      .then((list) => {
        setPodcasts(list);
        setError(null);
      })
      .catch((e) => !c.signal.aborted && setError(e instanceof Error ? e.message : "Falha ao carregar."));
    return () => c.abort();
  }, [active, version, rev]);

  const reload = useCallback(() => setRev((r) => r + 1), []);

  // enquanto algum podcast baixa episódios, os contadores são atualizados a cada poucos segundos
  const downloading = podcasts?.some((p) => p.baixando > 0) ?? false;
  useEffect(() => {
    if (!active || !downloading) return;
    const t = setInterval(reload, 2500);
    return () => clearInterval(t);
  }, [active, downloading, reload]);

  async function add(e: React.FormEvent) {
    e.preventDefault();
    if (!url.trim() || adding) return;
    setAdding(true);
    setAddError(null);
    try {
      const p = await addPodcast(url.trim());
      setUrl("");
      setOpenId(p.id);
      onNotice("ok", `“${p.titulo}” adicionado. O episódio mais recente está sendo baixado.`);
      reload();
    } catch (err) {
      setAddError(err instanceof Error ? err.message : "Não foi possível adicionar o podcast.");
    } finally {
      setAdding(false);
    }
  }

  async function check(p: Podcast) {
    setBusyId(p.id);
    try {
      const r = await checkPodcast(p.id);
      if (r.erro) onNotice("error", `Não consegui consultar “${p.titulo}”: ${r.erro}`);
      else onNotice("ok", r.novos ? `${r.novos} episódio(s) novo(s) em “${p.titulo}”.` : `“${p.titulo}” está em dia.`);
      reload();
    } catch (err) {
      onNotice("error", err instanceof Error ? err.message : "Falha ao checar.");
    } finally {
      setBusyId(null);
    }
  }

  async function toggleActive(p: Podcast) {
    setBusyId(p.id);
    try {
      await setPodcastActive(p.id, !p.ativo);
      reload();
    } catch (err) {
      onNotice("error", err instanceof Error ? err.message : "Falha ao alterar.");
    } finally {
      setBusyId(null);
    }
  }

  async function remove(p: Podcast) {
    if (!window.confirm(`Remover “${p.titulo}”? Os episódios baixados serão apagados do disco.`)) return;
    setBusyId(p.id);
    try {
      await deletePodcast(p.id);
      if (openId === p.id) setOpenId(null);
      onNotice("ok", `“${p.titulo}” removido.`);
      reload();
    } catch (err) {
      onNotice("error", err instanceof Error ? err.message : "Falha ao remover.");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <section aria-labelledby="podcasts-title" className="mx-auto max-w-3xl">
      <div className="mb-4">
        <h2 id="podcasts-title" className="text-lg font-semibold">Podcasts</h2>
        <p className="text-sm text-zinc-400">
          Os episódios novos são baixados sozinhos; os antigos, quando você pedir. Depois de um tempo o arquivo é apagado
          para poupar espaço, e dá para baixar de novo.
        </p>
      </div>

      {canManage && (
        <form onSubmit={add} className="mb-5">
          <label htmlFor="podcast-url" className="mb-1 block text-xs text-zinc-400">Endereço do feed (RSS)</label>
          <div className="flex gap-2">
            <input
              id="podcast-url"
              type="url"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="https://exemplo.com/podcast/feed.xml"
              className="min-w-0 flex-1 rounded-lg border border-white/15 bg-zinc-900 px-3 py-2 text-sm outline-none focus:border-emerald-400"
            />
            <button type="submit" disabled={adding || !url.trim()} className="rounded-full bg-emerald-500 px-4 py-2 text-sm font-medium text-zinc-950 transition hover:bg-emerald-400 disabled:opacity-50">
              {adding ? "Adicionando…" : "Adicionar"}
            </button>
          </div>
          {addError && <p role="alert" className="mt-2 text-sm text-red-400">{addError}</p>}
        </form>
      )}

      {error && <p role="alert" className="text-sm text-red-400">{error}</p>}
      {!podcasts && !error && <p className="text-sm text-zinc-400">Carregando…</p>}
      {podcasts?.length === 0 && (
        <p className="text-sm text-zinc-400">
          {canManage ? "Nenhum podcast ainda. Cole o endereço de um feed acima." : "Nenhum podcast cadastrado. Peça a um administrador."}
        </p>
      )}

      <ul className="space-y-3">
        {podcasts?.map((p) => (
          <li key={p.id} className="rounded-lg border border-white/10 bg-zinc-900/60">
            <div className="flex gap-3 p-3">
              {p.has_cover ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={podcastCoverUrl(p.id)} alt="" width={64} height={64} loading="lazy" className="h-16 w-16 shrink-0 rounded object-cover" />
              ) : (
                <span aria-hidden className="flex h-16 w-16 shrink-0 items-center justify-center rounded bg-white/5 text-2xl text-zinc-600">🎙</span>
              )}
              <div className="min-w-0 flex-1">
                <h3 className="truncate font-medium">{p.titulo}</h3>
                <p className="truncate text-xs text-zinc-400">{p.autor ?? "Autor desconhecido"}</p>
                <p className="mt-1 text-xs text-zinc-500">
                  {p.total_episodios} episódios · {p.baixados} baixado(s)
                  {loggedIn && p.nao_ouvidos > 0 && <span className="text-emerald-400"> · {p.nao_ouvidos} não ouvido(s)</span>}
                  {" · checado em "}{when(p.verificado_em)}
                  {!p.ativo && <span className="ml-2 rounded bg-white/10 px-1.5 py-0.5 text-zinc-300">pausado</span>}
                </p>
                {p.erro && <p role="alert" className="mt-1 text-xs text-red-400">Última checagem falhou: {p.erro}</p>}
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-2 border-t border-white/5 px-3 py-2">
              <button
                onClick={() => setOpenId(openId === p.id ? null : p.id)}
                aria-expanded={openId === p.id}
                aria-label={`Episódios de ${p.titulo}`}
                className={btn}
              >
                {openId === p.id ? "Ocultar episódios" : "Ver episódios"}
              </button>
              {canManage && (
                <>
                  <button onClick={() => check(p)} disabled={busyId === p.id} aria-label={`Checar ${p.titulo} agora`} className={btn}>
                    {busyId === p.id ? "Checando…" : "Checar agora"}
                  </button>
                  <button onClick={() => toggleActive(p)} disabled={busyId === p.id} aria-label={`${p.ativo ? "Pausar" : "Retomar"} ${p.titulo}`} className={btn}>
                    {p.ativo ? "Pausar" : "Retomar"}
                  </button>
                  <button onClick={() => remove(p)} disabled={busyId === p.id} aria-label={`Remover ${p.titulo}`} className={`${btn} ml-auto text-red-300`}>
                    Remover
                  </button>
                </>
              )}
            </div>
            {openId === p.id && (
              <Episodes
                podcast={p}
                version={version}
                loggedIn={loggedIn}
                currentId={currentId}
                playing={playing}
                onPlay={onPlay}
                onNotice={onNotice}
                onChanged={reload}
              />
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}

function Episodes({
  podcast,
  version,
  loggedIn,
  currentId,
  playing,
  onPlay,
  onNotice,
  onChanged,
}: {
  podcast: Podcast;
  version: number;
  loggedIn: boolean;
  currentId: number | null;
  playing: boolean;
  onPlay: Props["onPlay"];
  onNotice: Props["onNotice"];
  onChanged: () => void;
}) {
  const [items, setItems] = useState<Episode[] | null>(null);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [rev, setRev] = useState(0);
  const loaded = useRef(PAGE); // quantos já pedimos (a recarga mantém "carregar mais")

  const refresh = useCallback(() => setRev((r) => r + 1), []);

  useEffect(() => {
    const c = new AbortController();
    fetchEpisodes(podcast.id, 0, loaded.current, c.signal)
      .then((r) => {
        setItems(r.items);
        setTotal(r.total);
        setError(null);
      })
      .catch((e) => !c.signal.aborted && setError(e instanceof Error ? e.message : "Falha ao carregar."));
    return () => c.abort();
  }, [podcast.id, version, rev]);

  // enquanto algum episódio baixa, consulta de novo a cada poucos segundos
  const downloading = items?.some((e) => e.status === "baixando") ?? false;
  useEffect(() => {
    if (!downloading) return;
    const t = setInterval(refresh, 2500);
    return () => clearInterval(t);
  }, [downloading, refresh]);

  function more() {
    loaded.current += PAGE;
    refresh();
  }

  async function download(e: Episode) {
    try {
      const updated = await downloadEpisode(e.id);
      setItems((list) => list?.map((x) => (x.id === e.id ? updated : x)) ?? list);
      refresh();
      onChanged(); // os contadores do podcast passam a acompanhar o download
    } catch (err) {
      onNotice("error", err instanceof Error ? err.message : "Falha ao baixar.");
    }
  }

  async function toggleListened(e: Episode) {
    const next = !e.ouvido;
    setItems((list) => list?.map((x) => (x.id === e.id ? { ...x, ouvido: next } : x)) ?? list);
    try {
      await setListened(e.id, next);
      onChanged();
    } catch (err) {
      setItems((list) => list?.map((x) => (x.id === e.id ? { ...x, ouvido: !next } : x)) ?? list);
      onNotice("error", err instanceof Error ? err.message : "Falha ao marcar.");
    }
  }

  function play(e: Episode) {
    if (!e.track) return;
    // a fila segue para os episódios mais novos (a ordem natural de quem está acompanhando o podcast)
    const queue = (items ?? [])
      .filter((x) => x.track)
      .map((x) => x.track as Track)
      .reverse();
    onPlay(e.track, queue);
  }

  return (
    <div className="border-t border-white/5 px-3 py-2">
      {error && <p role="alert" className="py-2 text-sm text-red-400">{error}</p>}
      {!items && !error && <p className="py-2 text-sm text-zinc-400">Carregando episódios…</p>}
      <ul className="divide-y divide-white/5" aria-label={`Episódios de ${podcast.titulo}`}>
        {items?.map((e) => {
          const current = e.track?.id === currentId;
          return (
            <li key={e.id} className="flex items-start gap-3 py-2.5">
              <div className="min-w-0 flex-1">
                <p className={`truncate text-sm ${current ? "text-emerald-400" : e.ouvido ? "text-zinc-500" : "text-zinc-100"}`}>
                  {e.titulo}
                </p>
                <p className="text-xs text-zinc-500">
                  {day(e.publicado_em)}
                  {e.duracao_segundos ? ` · ${formatTime(e.duracao_segundos)}` : ""}
                  {e.status === "baixado" && e.expira_em && ` · apagado em ${day(e.expira_em)}`}
                  {e.ouvido && " · ouvido"}
                </p>
                {e.descricao && <p className="mt-0.5 line-clamp-2 text-xs text-zinc-500">{e.descricao}</p>}
                {e.status === "erro" && <p className="mt-0.5 text-xs text-red-400">Falha no download: {e.erro}</p>}
              </div>
              <div className="flex shrink-0 items-center gap-1">
                {e.status === "baixado" && e.track && (
                  <>
                    <button onClick={() => play(e)} aria-label={`${current && playing ? "Tocando" : "Tocar"} episódio ${e.titulo}`} className={btn}>
                      {current && playing ? "Tocando" : "Tocar"}
                    </button>
                    {loggedIn && (
                      <button onClick={() => toggleListened(e)} aria-label={`${e.ouvido ? "Marcar como não ouvido" : "Marcar como ouvido"}: ${e.titulo}`} title={e.ouvido ? "Marcar como não ouvido" : "Marcar como ouvido"} className={small}>
                        {e.ouvido ? "↺" : "✓"}
                      </button>
                    )}
                  </>
                )}
                {e.status === "baixando" && <span className="px-2 text-xs text-zinc-400" role="status">Baixando…</span>}
                {(e.status === "disponivel" || e.status === "erro" || e.status === "removido") && (
                  <button onClick={() => download(e)} aria-label={`${e.status === "erro" ? "Tentar baixar de novo" : "Baixar"} episódio ${e.titulo}`} className={btn}>
                    {e.status === "erro" ? "Tentar de novo" : "Baixar"}
                  </button>
                )}
              </div>
            </li>
          );
        })}
      </ul>
      {items && items.length < total && (
        <button onClick={more} className={`${btn} mt-2`}>Carregar mais ({total - items.length})</button>
      )}
    </div>
  );
}
