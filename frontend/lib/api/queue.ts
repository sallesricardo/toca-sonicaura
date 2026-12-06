import type { SavedQueue } from "../queueStorage";
import { apiFetch, errorMessage } from "./client";

/** Fila salva no servidor para quem está logado; null se nunca salvou. */
export async function fetchServerQueue(signal?: AbortSignal): Promise<SavedQueue | null> {
  const res = await apiFetch("/api/queue", { signal, cache: "no-store", silent: true });
  if (!res.ok) throw new Error(await errorMessage(res, "Falha ao carregar a fila"));
  const d = await res.json();
  if (!d.ids?.length) return null;
  // o servidor devolve os filtros não usados como null: guardamos só os que valem
  const source = d.source ? Object.fromEntries(Object.entries(d.source).filter(([, v]) => v != null && v !== false)) : null;
  return { v: 1, ids: d.ids, index: d.index, shuffle: d.shuffle, repeat: d.repeat, position: d.position, source: source && Object.keys(source).length ? source : null };
}

/** Grava a fila (a última gravação vence). `keepalive` deixa o pedido terminar ao fechar a página. */
export async function saveServerQueue(q: SavedQueue | null, keepalive = false): Promise<void> {
  const body = q
    ? { ids: q.ids, index: q.index, position: q.position, shuffle: q.shuffle, repeat: q.repeat, source: q.source ?? null }
    : { ids: [] };
  const res = await apiFetch("/api/queue", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    keepalive,
    silent: true,
  });
  if (!res.ok) throw new Error(await errorMessage(res, "Falha ao salvar a fila"));
}
