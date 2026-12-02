import { useCallback, useEffect, useRef, useState } from "react";
import type { Page } from "@/lib/api";

export const PAGE = 100;

/** Lista paginada com recarga automática (filtros, busca, mudanças no backend). */
export function usePaged<T>(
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
      // Recarga em segundo plano (os dados mudaram, o filtro não): mantém a lista como está, sem esmaecer
      if (!same) setLoading(true);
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
