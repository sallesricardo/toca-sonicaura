import { apiFetch, type Track } from "./api";

export type PlaylistSummary = {
  id: number;
  nome: string;
  descricao: string | null;
  total_faixas: number;
  duracao_total: number;
  capa_album_id: number | null;
  updated_at: string;
};
export type PlaylistItem = { entry_id: number; posicao: number; track: Track };
export type PlaylistDetail = PlaylistSummary & { itens: PlaylistItem[] };

async function fail(res: Response, fallback: string): Promise<never> {
  let msg = fallback;
  try {
    const body = await res.json();
    if (typeof body?.detail === "string") msg = body.detail;
    else if (Array.isArray(body?.detail) && body.detail[0]?.msg) msg = body.detail[0].msg;
  } catch {}
  throw new Error(msg);
}

const json = { "Content-Type": "application/json" };

export async function fetchPlaylists(signal?: AbortSignal): Promise<PlaylistSummary[]> {
  const res = await apiFetch("/api/playlists", { signal, cache: "no-store" });
  if (!res.ok) return fail(res, "Falha ao listar as playlists");
  return res.json();
}

export async function fetchPlaylist(id: number, signal?: AbortSignal): Promise<PlaylistDetail> {
  const res = await apiFetch(`/api/playlists/${id}`, { signal, cache: "no-store" });
  if (!res.ok) return fail(res, "Falha ao abrir a playlist");
  return res.json();
}

export async function createPlaylist(nome: string, descricao?: string): Promise<PlaylistSummary> {
  const res = await apiFetch("/api/playlists", { method: "POST", headers: json, body: JSON.stringify({ nome, descricao }) });
  if (!res.ok) return fail(res, "Falha ao criar a playlist");
  return res.json();
}

export async function updatePlaylist(id: number, changes: { nome?: string; descricao?: string | null }): Promise<PlaylistSummary> {
  const res = await apiFetch(`/api/playlists/${id}`, { method: "PATCH", headers: json, body: JSON.stringify(changes) });
  if (!res.ok) return fail(res, "Falha ao salvar a playlist");
  return res.json();
}

export async function deletePlaylist(id: number): Promise<void> {
  const res = await apiFetch(`/api/playlists/${id}`, { method: "DELETE" });
  if (!res.ok) return fail(res, "Falha ao apagar a playlist");
}

export async function addToPlaylist(id: number, trackIds: number[]): Promise<{ added: number; skipped: number }> {
  const res = await apiFetch(`/api/playlists/${id}/tracks`, { method: "POST", headers: json, body: JSON.stringify({ track_ids: trackIds }) });
  if (!res.ok) return fail(res, "Falha ao adicionar à playlist");
  return res.json();
}

export async function removeFromPlaylist(id: number, entryId: number): Promise<void> {
  const res = await apiFetch(`/api/playlists/${id}/entries/${entryId}`, { method: "DELETE" });
  if (!res.ok) return fail(res, "Falha ao remover da playlist");
}

export async function reorderPlaylist(id: number, entryIds: number[]): Promise<void> {
  const res = await apiFetch(`/api/playlists/${id}/order`, { method: "PUT", headers: json, body: JSON.stringify({ entry_ids: entryIds }) });
  if (!res.ok) return fail(res, "Falha ao reordenar");
}
