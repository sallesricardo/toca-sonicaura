"use client";

import { useCallback, useEffect, useRef, useState, type RefObject } from "react";
import { fetchServerQueue, saveServerQueue } from "./api";
import { clearLocalQueue, loadQueue, restoreQueue, saveQueue, toSaved, type SavedQueue } from "./queueStorage";
import type { usePlayerQueue } from "./usePlayerQueue";

type Queue = ReturnType<typeof usePlayerQueue>;

/**
 * Persistência da fila de reprodução.
 *  - Com login: fica no servidor (uma por usuário), então acompanha a pessoa entre dispositivos.
 *    Grava 1,5 s depois de cada mudança, a cada 15 s enquanto toca (posição) e ao fechar a página.
 *    Se o servidor não responder ao abrir, nada é gravado (para não apagar a fila salva por engano).
 *    Uma fila antiga do navegador (localStorage) é importada uma vez.
 *  - Sem login (`AUTH_REQUIRED=false`): fica só no navegador, como antes.
 * Restaura sem tocar sozinho, e só se a fila atual ainda estiver vazia.
 */
export function useQueueSync(pq: Queue, username: string | undefined, playerRef: RefObject<{ getPosition: () => number } | null>, playing: boolean) {
  const key = username ?? "";
  const server = !!username;
  const { queue: q, index: qi, shuffle: qs, repeat: qr, source: qsrc, restore } = pq;
  const [readyKey, setReadyKey] = useState<string | null>(null);
  const ready = readyKey === key;

  const latest = useRef({ queue: q, index: qi, shuffle: qs, repeat: qr, source: qsrc });
  const length = useRef(0);
  useEffect(() => {
    latest.current = { queue: q, index: qi, shuffle: qs, repeat: qr, source: qsrc };
    length.current = q.length;
  });

  useEffect(() => {
    const c = new AbortController();
    (async () => {
      let failed = false;
      try {
        let saved: SavedQueue | null = server ? await fetchServerQueue(c.signal) : loadQueue();
        if (!saved && server) saved = loadQueue(); // importa a fila antiga do navegador
        if (saved && length.current === 0) {
          const r = await restoreQueue(saved, c.signal);
          if (r && !c.signal.aborted) restore(r);
        }
      } catch {
        failed = server && !c.signal.aborted; // servidor fora do ar: não grava por cima da fila salva
      }
      if (!c.signal.aborted && !failed) setReadyKey(key);
    })();
    return () => c.abort();
  }, [key, server, restore]);

  const persist = useCallback(
    (keepalive = false) => {
      const position = playerRef.current?.getPosition() ?? 0;
      if (server) {
        saveServerQueue(toSaved(latest.current, position), keepalive).then(clearLocalQueue).catch(() => {});
      } else {
        saveQueue(latest.current, position);
      }
    },
    [server, playerRef],
  );

  // a cada mudança (no navegador, na hora; no servidor, depois de uma pausa)
  useEffect(() => {
    if (!ready) return;
    const t = setTimeout(() => persist(), server ? 1500 : 0);
    return () => clearTimeout(t);
  }, [ready, q, qi, qs, qr, qsrc, server, persist]);

  // a posição dentro da faixa muda o tempo todo: grava de tempos em tempos e ao sair
  useEffect(() => {
    if (!ready) return;
    const timer = setInterval(() => playing && persist(), server ? 15000 : 3000);
    const onHide = () => persist(true);
    window.addEventListener("pagehide", onHide);
    return () => {
      clearInterval(timer);
      window.removeEventListener("pagehide", onHide);
    };
  }, [ready, playing, server, persist]);
}
