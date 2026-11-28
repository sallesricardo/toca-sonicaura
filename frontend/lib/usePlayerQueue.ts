"use client";

import { useCallback, useMemo, useState } from "react";
import type { Track } from "./api";

export type RepeatMode = "off" | "all" | "one";

type State = {
  queue: Track[];
  index: number; // -1 = nada selecionado
  nonce: number; // muda para forçar o reinício da mesma faixa
  shuffle: boolean;
  repeat: RepeatMode;
};

const INITIAL: State = { queue: [], index: -1, nonce: 0, shuffle: false, repeat: "off" };

/** Fila de reprodução baseada em índice, com aleatório e repetição. */
export function usePlayerQueue() {
  const [st, setSt] = useState<State>(INITIAL);

  const current = st.index >= 0 ? (st.queue[st.index] ?? null) : null;

  const play = useCallback((track: Track, list: Track[]) => {
    setSt((s) => {
      const i = list.findIndex((t) => t.id === track.id);
      return i < 0
        ? { ...s, queue: [track], index: 0, nonce: s.nonce + 1 }
        : { ...s, queue: list, index: i, nonce: s.nonce + 1 };
    });
  }, []);

  /** Avança. `auto` = terminou sozinha (respeita "repetir uma"). Devolve nada: o estado decide. */
  const next = useCallback((auto = false) => {
    setSt((s) => {
      if (s.index < 0) return s;
      if (auto && s.repeat === "one") return { ...s, nonce: s.nonce + 1 };
      const n = s.queue.length;
      if (s.shuffle && n > 1) {
        let j = s.index;
        while (j === s.index) j = Math.floor(Math.random() * n);
        return { ...s, index: j, nonce: s.nonce + 1 };
      }
      if (s.index + 1 < n) return { ...s, index: s.index + 1, nonce: s.nonce + 1 };
      if (s.repeat === "all" && n > 0) return { ...s, index: 0, nonce: s.nonce + 1 };
      return s; // fim da fila
    });
  }, []);

  const prev = useCallback(() => {
    setSt((s) => {
      if (s.index > 0) return { ...s, index: s.index - 1, nonce: s.nonce + 1 };
      if (s.repeat === "all" && s.queue.length > 1)
        return { ...s, index: s.queue.length - 1, nonce: s.nonce + 1 };
      return { ...s, nonce: s.nonce + 1 }; // recomeça a atual
    });
  }, []);

  const jump = useCallback((i: number) => {
    setSt((s) => (i >= 0 && i < s.queue.length ? { ...s, index: i, nonce: s.nonce + 1 } : s));
  }, []);

  /** Coloca ao final da fila (ignora o que já está na fila). Se não há fila, só enfileira. */
  const enqueue = useCallback((tracks: Track[]) => {
    setSt((s) => {
      const have = new Set(s.queue.map((t) => t.id));
      const add = tracks.filter((t) => !have.has(t.id));
      return add.length ? { ...s, queue: [...s.queue, ...add] } : s;
    });
  }, []);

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
  }, []);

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
  }, []);

  const clear = useCallback(() => {
    setSt((s) => {
      const cur = s.index >= 0 ? s.queue[s.index] : null;
      return { ...s, queue: cur ? [cur] : [], index: cur ? 0 : -1 };
    });
  }, []);

  const update = useCallback((t: Track) => {
    setSt((s) => ({ ...s, queue: s.queue.map((x) => (x.id === t.id ? t : x)) }));
  }, []);

  const toggleShuffle = useCallback(() => setSt((s) => ({ ...s, shuffle: !s.shuffle })), []);
  const cycleRepeat = useCallback(
    () =>
      setSt((s) => ({
        ...s,
        repeat: s.repeat === "off" ? "all" : s.repeat === "all" ? "one" : "off",
      })),
    [],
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
      shuffle: st.shuffle,
      repeat: st.repeat,
      current,
      hasPrev,
      hasNext,
      play,
      next,
      prev,
      jump,
      enqueue,
      playNext,
      removeIds,
      clear,
      update,
      toggleShuffle,
      cycleRepeat,
    }),
    [st, current, hasPrev, hasNext, play, next, prev, jump, enqueue, playNext, removeIds, clear, update, toggleShuffle, cycleRepeat],
  );
}
