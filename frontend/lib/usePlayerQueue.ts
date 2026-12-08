"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { fetchRandomTracks, fetchTracks, sourceQuery, type QueueSource, type Track } from "./api";

export type RepeatMode = "off" | "all" | "one";

type State = {
  queue: Track[];
  index: number; // -1 = nada selecionado
  nonce: number; // muda para forçar o reinício da mesma faixa
  /** false só logo após restaurar a fila salva: carrega a faixa sem tocar */
  autoplay: boolean;
  /** segundos em que a faixa deve começar (retomada) */
  startAt: number;
  shuffle: boolean;
  repeat: RepeatMode;
  /** Filtros da lista de onde a fila saiu; o aleatório sorteia entre as faixas que passam por eles */
  source: QueueSource | null;
};

const INITIAL: State = { queue: [], index: -1, nonce: 0, autoplay: true, startAt: 0, shuffle: false, repeat: "off", source: null };

const MAX_EXCLUDE = 1500; // limite do backend

/** A fila (sequencial ou aleatória) é independente da lista na tela: nasce com a faixa atual e 30 a seguir,
 *  quando restam menos de 30 entram mais 20 por vez, e as últimas 30 já tocadas ficam para voltar. */
const ORDERED_AHEAD = 30;
const ORDERED_CHUNK = 20;
const ORDERED_BEHIND = 30;

/** Mesma lista (filtros e ordem), sem contar até onde a fila já avançou. */
const sameList = (a: QueueSource | null, b: QueueSource | null) =>
  !!a && !!b && JSON.stringify({ ...a, offset: 0 }) === JSON.stringify({ ...b, offset: 0 });

/** Embaralha uma cópia (Fisher–Yates). */
function shuffled<T>(items: T[]): T[] {
  const a = [...items];
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

/** Fila embaralhada com a faixa atual no topo (sem faixa atual, só embaralha). */
function shuffleAll(queue: Track[], index: number): { queue: Track[]; index: number } {
  const cur = index >= 0 ? queue[index] : null;
  if (!cur) return { queue: shuffled(queue), index: -1 };
  return { queue: [cur, ...shuffled(queue.filter((t) => t.id !== cur.id))], index: 0 };
}

/** Toda troca de faixa pedida pelo usuário/fim da faixa: toca do começo. */
const go = (s: State, patch: Partial<State>): State => ({ ...s, ...patch, nonce: s.nonce + 1, autoplay: true, startAt: 0 });

/** Fila de reprodução baseada em índice, com aleatório e repetição. */
export function usePlayerQueue() {
  const [st, setState] = useState<State>(INITIAL);
  // Espelho síncrono do estado: o fim da faixa precisa saber qual é a próxima NA HORA,
  // sem esperar o React renderizar (com a tela bloqueada o navegador atrasa a renderização
  // e o sistema pode suspender o áudio nesse intervalo).
  const stRef = useRef<State>(INITIAL);
  const setSt = useCallback((fn: (s: State) => State) => {
    stRef.current = fn(stRef.current);
    setState(stRef.current);
  }, []);

  const current = st.index >= 0 ? (st.queue[st.index] ?? null) : null;

  /** `source` = filtros da lista tocada (para o aleatório sortear entre toda a lista, não só o que está carregado). */
  const play = useCallback((track: Track, list: Track[], source: QueueSource | null = null) => {
    setSt((s) => {
      const i = list.findIndex((t) => t.id === track.id);
      if (i < 0) return go(s, { queue: [track], index: 0, source: null });
      // aleatório ligado: a fila nova já nasce embaralhada, começando pela faixa clicada
      if (s.shuffle) {
        const sh = shuffleAll(list, i);
        // com origem, a fila nasce com 31 e o servidor sorteia o resto aos poucos; sem origem (playlist) vai inteira
        return source
          ? go(s, { source: { ...source, sort: null, order: null, offset: null }, queue: sh.queue.slice(0, ORDERED_AHEAD + 1), index: sh.index })
          : go(s, { source, ...sh });
      }
      if (!source?.sort) return go(s, { queue: list, index: i, source }); // lista completa (playlist, álbum…)
      // clicou na que já era a próxima da mesma lista: só avança, mantendo o que já tocou
      if (sameList(s.source, source) && s.queue[s.index + 1]?.id === track.id) return go(s, { index: s.index + 1 });
      // fila normal: a clicada e as próximas da lista; o resto entra aos poucos
      const queue = list.slice(i, i + 1 + ORDERED_AHEAD);
      return go(s, { queue, index: 0, source: { ...source, offset: i + queue.length } });
    });
  }, [setSt]);

  /**
   * Avança. `auto` = terminou sozinha (respeita "repetir uma").
   * Devolve a faixa que passa a tocar (e o `nonce` dela) ou null no fim da fila,
   * para o player já carregá-la sem esperar a renderização.
   */
  const next = useCallback(
    (auto = false): { track: Track; nonce: number } | null => {
      const before = stRef.current;
      setSt((s) => {
        if (s.index < 0) return s;
        if (auto && s.repeat === "one") return go(s, {});
        const n = s.queue.length;
        if (s.index + 1 < n) return go(s, { index: s.index + 1 });
        if (s.repeat === "all" && n > 0) {
          // aleatório: a volta ao começo sorteia uma ordem nova
          return go(s, s.shuffle ? { queue: shuffled(s.queue), index: 0 } : { index: 0 });
        }
        return s; // fim da fila
      });
      const after = stRef.current;
      if (after === before) return null;
      const track = after.queue[after.index];
      return track ? { track, nonce: after.nonce } : null;
    },
    [setSt],
  );

  const prev = useCallback(() => {
    setSt((s) => {
      if (s.index > 0) return go(s, { index: s.index - 1 });
      if (s.repeat === "all" && s.queue.length > 1)
        return go(s, { index: s.queue.length - 1 });
      return go(s, {}); // recomeça a atual
    });
  }, [setSt]);

  const jump = useCallback((i: number) => {
    setSt((s) => (i >= 0 && i < s.queue.length ? go(s, { index: i }) : s));
  }, [setSt]);

  /** Move a faixa de `from` para `to` (índices da fila), mantendo a faixa atual tocando. */
  const move = useCallback((from: number, to: number) => {
    setSt((s) => {
      const n = s.queue.length;
      if (from === to || from < 0 || to < 0 || from >= n || to >= n) return s;
      const queue = [...s.queue];
      const [item] = queue.splice(from, 1);
      queue.splice(to, 0, item);
      let index = s.index;
      if (index === from) index = to;
      else if (from < index && to >= index) index -= 1;
      else if (from > index && to <= index) index += 1;
      return { ...s, queue, index };
    });
  }, [setSt]);

  /** Coloca ao final da fila (ignora o que já está na fila). Se não há fila, só enfileira. */
  const enqueue = useCallback((tracks: Track[]) => {
    setSt((s) => {
      const have = new Set(s.queue.map((t) => t.id));
      const add = tracks.filter((t) => !have.has(t.id));
      return add.length ? { ...s, queue: [...s.queue, ...add] } : s;
    });
  }, [setSt]);

  /** Insere logo depois da faixa atual (move para lá as que já estavam na fila). */
  const playNext = useCallback((tracks: Track[]) => {
    setSt((s) => {
      const cur = s.index >= 0 ? s.queue[s.index] : null;
      const ids = new Set(tracks.map((t) => t.id));
      if (cur) ids.delete(cur.id);
      const rest = s.queue.filter((t) => !ids.has(t.id));
      const at = cur ? rest.findIndex((t) => t.id === cur.id) + 1 : 0;
      const add = tracks.filter((t) => ids.has(t.id));
      const queue = [...rest.slice(0, at), ...add, ...rest.slice(at)];
      return { ...s, queue, index: cur ? at - 1 : s.index };
    });
  }, [setSt]);

  /** Remove da fila as faixas indicadas (a atual não sai por aqui). */
  const removeIds = useCallback((ids: number[], includeCurrent = false) => {
    setSt((s) => {
      const drop = new Set(ids);
      const cur = s.index >= 0 ? s.queue[s.index] : null;
      if (cur && !includeCurrent) drop.delete(cur.id);
      const queue = s.queue.filter((t) => !drop.has(t.id));
      const index = cur && !drop.has(cur.id) ? queue.findIndex((t) => t.id === cur.id) : -1;
      return { ...s, queue, index };
    });
  }, [setSt]);

  /** Esvazia o que vem depois e para de reabastecer (senão a fila encheria de novo na hora). */
  const clear = useCallback(() => {
    setSt((s) => {
      const cur = s.index >= 0 ? s.queue[s.index] : null;
      return { ...s, queue: cur ? [cur] : [], index: cur ? 0 : -1, source: null };
    });
  }, [setSt]);

  const update = useCallback((t: Track) => {
    setSt((s) => ({ ...s, queue: s.queue.map((x) => (x.id === t.id ? t : x)) }));
  }, [setSt]);

  /** Restaura a fila salva: carrega a faixa atual sem tocar e retoma da posição guardada. */
  const restore = useCallback(
    (r: { queue: Track[]; index: number; shuffle: boolean; repeat: RepeatMode; position: number; source?: QueueSource | null }) => {
      setSt((s) => ({
        ...s,
        queue: r.queue,
        index: r.index,
        shuffle: r.shuffle,
        repeat: r.repeat,
        source: r.source ?? null,
        nonce: s.nonce + 1,
        autoplay: false,
        startAt: r.position,
      }));
    },
    [setSt],
  );

  const freshQueue = useRef(0);

  /**
   * Ligar: com reprodução ativa, embaralha a fila (a faixa atual fica no topo). Sem reprodução ativa (pausado
   * ou nada tocando), descarta a fila e cria uma nova toda aleatória, com 31 faixas e a primeira pronta
   * para tocar. Desligar deixa a fila como está e a deixa de reabastecer (a ordem da lista se perdeu).
   * `listSource` = filtros da lista que estava na tela, de onde sai o sorteio.
   */
  const toggleShuffle = useCallback(
    (opts?: { playing: boolean; listSource: QueueSource | null }) => {
      const now = stRef.current;
      if (now.shuffle) {
        freshQueue.current++;
        setSt((s) => ({ ...s, shuffle: false, source: s.source ? { ...s.source, offset: null } : null }));
        return;
      }
      if (!opts || opts.playing) {
        setSt((s) => ({ ...s, shuffle: true, ...shuffleAll(s.queue, s.index) }));
        return;
      }
      const base = opts.listSource ?? now.source ?? {};
      const source: QueueSource = { ...base, sort: null, order: null, offset: null };
      const token = ++freshQueue.current;
      setSt((s) => ({ ...s, shuffle: true, source }));
      fetchRandomTracks(source, ORDERED_AHEAD + 1, [])
        .then((tracks) =>
          setSt((s) =>
            !s.shuffle || freshQueue.current !== token
              ? s
              : { ...s, queue: tracks, index: tracks.length ? 0 : -1, nonce: s.nonce + 1, autoplay: false, startAt: 0 },
          ),
        )
        .catch(() => setSt((s) => (!s.shuffle || freshQueue.current !== token ? s : { ...s, ...shuffleAll(s.queue, s.index) })));
    },
    [setSt],
  );

  // Reabastece o aleatório: quando restam poucas a seguir, sorteia mais da origem (em lote) e descarta o histórico antigo.
  const refilling = useRef(false);
  const exhausted = useRef<{ source: QueueSource; size: number } | null>(null);
  const { shuffle: shuffleOn, source: queueSource, index: queueIndex } = st;
  const queueSize = st.queue.length;
  useEffect(() => {
    if (!shuffleOn || !queueSource || queueIndex < 0 || refilling.current) return;
    const ahead = queueSize - queueIndex - 1;
    if (ahead >= ORDERED_AHEAD) return;
    const done = exhausted.current;
    if (done && done.source === queueSource && done.size === queueSize) return; // já não há o que sortear
    refilling.current = true;
    const q = stRef.current.queue;
    const exclude = [...q.slice(queueIndex + 1), ...q.slice(0, queueIndex + 1)].slice(0, MAX_EXCLUDE).map((t) => t.id);
    fetchRandomTracks(queueSource, ORDERED_CHUNK, exclude)
      .then((more) => {
        setSt((s) => {
          if (!s.shuffle || s.source !== queueSource) return s;
          const have = new Set(s.queue.map((t) => t.id));
          const add = more.filter((t) => !have.has(t.id));
          if (!add.length) {
            exhausted.current = { source: queueSource, size: s.queue.length };
            return s;
          }
          const drop = Math.max(0, s.index - ORDERED_BEHIND);
          return { ...s, queue: [...s.queue.slice(drop), ...add], index: s.index - drop };
        });
      })
      .catch(() => {
        exhausted.current = { source: queueSource, size: queueSize }; // servidor fora: tenta de novo quando a fila mudar
      })
      .finally(() => {
        refilling.current = false;
      });
  }, [shuffleOn, queueSource, queueIndex, queueSize, setSt]);

  // Reabastece a fila normal: quando restam menos de 30 a seguir, busca mais 20 da lista, na ordem em que ela está.
  const fetching = useRef(false);
  const ended = useRef<{ source: QueueSource; size: number } | null>(null);
  const queueOffset = queueSource?.offset;
  useEffect(() => {
    if (shuffleOn || !queueSource || queueOffset == null || !queueSource.sort || queueIndex < 0 || fetching.current) return;
    if (queueSize - queueIndex - 1 >= ORDERED_AHEAD) return;
    const done = ended.current;
    if (done && done.source === queueSource && done.size === queueSize) return; // a lista acabou
    fetching.current = true;
    const query = {
      ...sourceQuery(queueSource),
      sort: queueSource.sort,
      order: queueSource.order ?? "asc",
      skip: queueOffset,
      limit: ORDERED_CHUNK,
    };
    fetchTracks(query)
      .then(({ items }) => {
        setSt((s) => {
          if (s.shuffle || s.source !== queueSource) return s;
          const have = new Set(s.queue.map((t) => t.id));
          const add = items.filter((t) => !have.has(t.id));
          // fim da lista: com "repetir tudo" ela recomeça do começo
          const wrapped = items.length < ORDERED_CHUNK && s.repeat === "all";
          const offset = wrapped ? 0 : queueOffset + items.length;
          if (!add.length && offset === queueOffset) {
            ended.current = { source: queueSource, size: s.queue.length };
            return s;
          }
          const drop = Math.max(0, s.index - ORDERED_BEHIND);
          return { ...s, queue: [...s.queue.slice(drop), ...add], index: s.index - drop, source: { ...queueSource, offset } };
        });
      })
      .catch(() => {
        ended.current = { source: queueSource, size: queueSize }; // servidor fora: tenta de novo quando a fila mudar
      })
      .finally(() => {
        fetching.current = false;
      });
  }, [shuffleOn, queueSource, queueOffset, queueIndex, queueSize, setSt]);
  const cycleRepeat = useCallback(
    () =>
      setSt((s) => ({
        ...s,
        repeat: s.repeat === "off" ? "all" : s.repeat === "all" ? "one" : "off",
      })),
    [setSt],
  );

  const hasPrev = st.index > 0 || (st.repeat === "all" && st.queue.length > 1);
  const hasNext =
    st.index >= 0 &&
    (st.index < st.queue.length - 1 || st.repeat !== "off");

  return useMemo(
    () => ({
      queue: st.queue,
      index: st.index,
      nonce: st.nonce,
      autoplay: st.autoplay,
      startAt: st.startAt,
      shuffle: st.shuffle,
      repeat: st.repeat,
      source: st.source,
      current,
      hasPrev,
      hasNext,
      play,
      next,
      prev,
      jump,
      move,
      enqueue,
      playNext,
      removeIds,
      clear,
      update,
      restore,
      toggleShuffle,
      cycleRepeat,
    }),
    [st, current, hasPrev, hasNext, play, next, prev, jump, move, enqueue, playNext, removeIds, clear, update, restore, toggleShuffle, cycleRepeat],
  );
}
