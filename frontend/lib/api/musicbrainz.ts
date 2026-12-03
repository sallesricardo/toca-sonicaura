import { apiFetch, errorMessage } from "./client";

export type MusicBrainzCandidate = {
  recording_id: string;
  release_id: string | null;
  score: number;
  titulo: string | null;
  artista: string | null;
  album: string | null;
  ano: number | null;
  numero_faixa: number | null;
  genero: string | null;
  duracao_segundos: number | null;
};

/** Candidatos do MusicBrainz para a faixa (só sugestões; nada é gravado). */
export async function searchMusicBrainz(trackId: number, signal?: AbortSignal): Promise<MusicBrainzCandidate[]> {
  const res = await apiFetch(`/api/musicbrainz/tracks/${trackId}`, { signal, cache: "no-store" });
  if (!res.ok) throw new Error(await errorMessage(res, "Falha na consulta ao MusicBrainz"));
  return (await res.json()).candidatos;
}

/** Usa a capa frontal do lançamento (Cover Art Archive) como capa do álbum da faixa. */
export async function applyMusicBrainzCover(trackId: number, releaseId: string): Promise<void> {
  const res = await apiFetch(`/api/musicbrainz/tracks/${trackId}/cover`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ release_id: releaseId }),
  });
  if (!res.ok) throw new Error(await errorMessage(res, "Falha na consulta ao MusicBrainz"));
}

/** Identifica a faixa pelo som (AcoustID): serve para arquivos sem tags. Só sugere; nada é gravado. */
export async function identifyByAcoustId(trackId: number, signal?: AbortSignal): Promise<MusicBrainzCandidate[]> {
  const res = await apiFetch(`/api/musicbrainz/tracks/${trackId}/acoustid`, { signal, cache: "no-store" });
  if (!res.ok) throw new Error(await errorMessage(res, "Falha na identificação pelo som"));
  return (await res.json()).candidatos;
}
