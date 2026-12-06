import { fetchTracks, type QueueSource, type Track } from "./api";
import type { RepeatMode } from "./usePlayerQueue";

const KEY = "sonicaura:queue:v1";
const MAX_IDS = 1000;
const CHUNK = 200; // limite de ids por requisição no backend

export type SavedQueue = {
  v: 1;
  ids: number[];
  /** Posição da faixa atual dentro de `ids` (-1 = nenhuma) */
  index: number;
  shuffle: boolean;
  repeat: RepeatMode;
  /** Segundos já tocados da faixa atual */
  position: number;
  /** Origem do modo aleatório (filtros da lista); null = só a própria fila */
  source?: QueueSource | null;
};

type QueueLike = { queue: Track[]; index: number; shuffle: boolean; repeat: RepeatMode; source?: QueueSource | null };

/** A fila no formato guardado (até MAX_IDS ids ao redor da faixa atual); null se estiver vazia. */
export function toSaved(q: QueueLike, position: number): SavedQueue | null {
  if (q.queue.length === 0) return null;
  // Filas enormes: guarda uma janela ao redor da faixa atual
  let from = 0;
  if (q.queue.length > MAX_IDS) from = Math.min(Math.max(0, q.index - 100), q.queue.length - MAX_IDS);
  const ids = q.queue.slice(from, from + MAX_IDS).map((t) => t.id);
  return {
    v: 1,
    ids,
    index: q.index >= from && q.index < from + ids.length ? q.index - from : -1,
    shuffle: q.shuffle,
    repeat: q.repeat,
    position: Math.max(0, Math.floor(position)),
    source: q.source ?? null,
  };
}

export function saveQueue(q: QueueLike, position: number) {
  try {
    const data = toSaved(q, position);
    if (!data) localStorage.removeItem(KEY);
    else localStorage.setItem(KEY, JSON.stringify(data));
  } catch {
    /* localStorage indisponível ou cheio: a fila só não persiste */
  }
}

export function clearLocalQueue() {
  try {
    localStorage.removeItem(KEY);
  } catch {}
}

export function loadQueue(): SavedQueue | null {
  try {
    const raw = localStorage.getItem(KEY);
    if (!raw) return null;
    const d = JSON.parse(raw);
    if (d?.v !== 1 || !Array.isArray(d.ids) || !d.ids.every((x: unknown) => Number.isInteger(x))) return null;
    return {
      v: 1,
      ids: d.ids,
      index: Number.isInteger(d.index) ? d.index : -1,
      shuffle: !!d.shuffle,
      repeat: d.repeat === "all" || d.repeat === "one" ? d.repeat : "off",
      position: typeof d.position === "number" && d.position > 0 ? d.position : 0,
      source: d.source && typeof d.source === "object" ? d.source : null,
    };
  } catch {
    return null;
  }
}

export type RestoredQueue = {
  queue: Track[];
  index: number;
  shuffle: boolean;
  repeat: RepeatMode;
  position: number;
  source: QueueSource | null;
};

/** Recarrega as faixas salvas do backend, na ordem original, descartando as que sumiram
 *  (lixeira, arquivo removido). Se a faixa atual sumiu, segue para a próxima que existir. */
export async function restoreQueue(saved: SavedQueue, signal?: AbortSignal): Promise<RestoredQueue | null> {
  const found = new Map<number, Track>();
  for (let i = 0; i < saved.ids.length; i += CHUNK) {
    const page = await fetchTracks({ ids: saved.ids.slice(i, i + CHUNK), limit: CHUNK }, signal);
    for (const t of page.items) found.set(t.id, t);
  }
  const queue = saved.ids.map((id) => found.get(id)).filter((t): t is Track => !!t);
  if (queue.length === 0) return null;

  const currentId = saved.index >= 0 ? saved.ids[saved.index] : undefined;
  let index = currentId != null ? queue.findIndex((t) => t.id === currentId) : -1;
  let position = saved.position;
  if (index < 0 && saved.index >= 0) {
    // a faixa atual sumiu: a primeira sobrevivente a partir da posição antiga (ou a última)
    const next = saved.ids.slice(saved.index).map((id) => found.get(id)).find(Boolean);
    index = next ? queue.findIndex((t) => t.id === next.id) : queue.length - 1;
    position = 0;
  }
  return { queue, index, shuffle: saved.shuffle, repeat: saved.repeat, position, source: saved.source ?? null };
}
