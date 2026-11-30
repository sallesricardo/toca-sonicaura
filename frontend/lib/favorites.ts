import { apiFetch } from "./api";

export async function fetchFavoriteIds(signal?: AbortSignal): Promise<number[]> {
  const res = await apiFetch("/api/favorites/ids", { signal, cache: "no-store" });
  if (!res.ok) throw new Error(`Falha ao carregar as favoritas (HTTP ${res.status})`);
  return res.json();
}

export async function setFavorite(trackId: number, on: boolean): Promise<void> {
  const res = await apiFetch(`/api/favorites/${trackId}`, { method: on ? "PUT" : "DELETE" });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(typeof body?.detail === "string" ? body.detail : "Não foi possível alterar a favorita.");
  }
}
