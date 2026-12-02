import { apiFetch, errorMessage } from "./client";

export type TrashItem = {
  id: number;
  track_id: number;
  titulo: string;
  artista_nome: string | null;
  album_titulo: string | null;
  formato: string | null;
  tamanho_bytes: number | null;
  caminho_original: string;
  data_exclusao: string;
  arquivo_na_lixeira: boolean;
};

/** Move a faixa para a lixeira (o arquivo não é apagado). */
export async function deleteTrack(trackId: number): Promise<TrashItem> {
  const res = await apiFetch(`/api/tracks/${trackId}`, { method: "DELETE" });
  if (!res.ok) throw new Error(await errorMessage(res, "Falha ao mover para a lixeira"));
  return res.json();
}

export async function fetchTrash(signal?: AbortSignal): Promise<TrashItem[]> {
  const res = await apiFetch(`/api/trash`, { signal, cache: "no-store" });
  if (!res.ok) throw new Error(`Falha ao listar a lixeira (HTTP ${res.status})`);
  return res.json();
}

export async function restoreTrashItem(
  id: number,
): Promise<{ track_id: number; caminho_arquivo: string; renomeado: boolean }> {
  const res = await apiFetch(`/api/trash/${id}/restore`, { method: "POST" });
  if (!res.ok) throw new Error(await errorMessage(res, "Falha ao restaurar"));
  return res.json();
}

/** Exclusão DEFINITIVA do arquivo. */
export async function purgeTrashItem(id: number): Promise<void> {
  const res = await apiFetch(`/api/trash/${id}`, { method: "DELETE" });
  if (!res.ok) throw new Error(await errorMessage(res, "Falha ao excluir"));
}
