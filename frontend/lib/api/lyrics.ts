import { apiFetch, errorMessage } from "./client";

export type Lyrics = {
  disponivel: boolean;
  plain: string | null;
  synced: string | null;
  instrumental: boolean;
  fonte: string | null;
  atualizado_em: string | null;
};

/** Letra já guardada da faixa (`disponivel: false` se ainda não foi buscada). */
export async function fetchLyrics(trackId: number, signal?: AbortSignal): Promise<Lyrics> {
  const res = await apiFetch(`/api/tracks/${trackId}/lyrics`, { signal, cache: "no-store" });
  if (!res.ok) throw new Error(await errorMessage(res, "Falha ao carregar a letra"));
  return res.json();
}

/** Busca a letra no LRCLIB e guarda. */
export async function fetchLyricsOnline(trackId: number): Promise<Lyrics> {
  const res = await apiFetch(`/api/tracks/${trackId}/lyrics/fetch`, { method: "POST" });
  if (!res.ok) throw new Error(await errorMessage(res, "Falha ao buscar a letra"));
  return res.json();
}

export async function deleteLyrics(trackId: number): Promise<void> {
  const res = await apiFetch(`/api/tracks/${trackId}/lyrics`, { method: "DELETE" });
  if (!res.ok) throw new Error(await errorMessage(res, "Falha ao remover a letra"));
}
