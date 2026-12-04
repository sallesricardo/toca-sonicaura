"use client";

import { useCallback, useMemo, useRef, useState } from "react";
import type { Track } from "./api";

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
};

const INITIAL: State = { queue: [], index: -1, nonce: 0, autoplay: true, startAt: 0, shuffle: false, repeat: "off" };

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

  const play = useCallback((track: Track, list: Track[]) => {
    setSt((s) => {
      const i = list.findIndex((t) => t.id === track.id);
      return i < 0
        ? go(s, { queue: [track], index: 0 })
        : go(s, { queue: list, index: i });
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
        if (s.shuffle && n > 1) {
          let j = s.index;
          while (j === s.index) j = Math.floor(Math.random() * n);
          return go(s, { index: j });
        }
        if (s.index + 1 < n) return go(s, { index: s.index + 1 });
        if (s.repeat === "all" && n > 0) return go(s, { index: 0 });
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

  const clear = useCallback(() => {
    setSt((s) => {
      const cur = s.index >= 0 ? s.queue[s.index] : null;
      return { ...s, queue: cur ? [cur] : [], index: cur ? 0 : -1 };
    });
  }, [setSt]);

  const update = useCallback((t: Track) => {
    setSt((s) => ({ ...s, queue: s.queue.map((x) => (x.id === t.id ? t : x)) }));
  }, [setSt]);

  /** Restaura a fila salva: carrega a faixa atual sem tocar e retoma da posição guardada. */
  const restore = useCallback(
    (r: { queue: Track[]; index: number; shuffle: boolean; repeat: RepeatMode; position: number }) => {
      setSt((s) => ({
        ...s,
        queue: r.queue,
        index: r.index,
        shuffle: r.shuffle,
        repeat: r.repeat,
        nonce: s.nonce + 1,
        autoplay: false,
        startAt: r.position,
      }));
    },
    [setSt],
  );

  const toggleShuffle = useCallback(() => setSt((s) => ({ ...s, shuffle: !s.shuffle })), [setSt]);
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
    (st.index < st.queue.length - 1 || st.repeat !== "off" || (st.shuffle && st.queue.length > 1));

  return useMemo(
    () => ({
      queue: st.queue,
      index: st.index,
      nonce: st.nonce,
      autoplay: st.autoplay,
      startAt: st.startAt,
      shuffle: st.shuffle,
      repeat: st.repeat,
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
