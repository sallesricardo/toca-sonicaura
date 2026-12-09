import { API_URL, apiFetch, errorMessage } from "./client";
import type { Track } from "./tracks";

export type Podcast = {
  id: number;
  url: string;
  titulo: string;
  autor: string | null;
  descricao: string | null;
  site: string | null;
  ativo: boolean;
  has_cover: boolean;
  verificado_em: string | null;
  proxima_verificacao: string | null;
  erro: string | null;
  total_episodios: number;
  baixados: number;
  /** downloads em andamento */
  baixando: number;
  /** baixados que quem está logado ainda não ouviu */
  nao_ouvidos: number;
  created_at: string;
};

export type EpisodeStatus = "disponivel" | "baixando" | "baixado" | "erro" | "removido";

export type Episode = {
  id: number;
  podcast_id: number;
  titulo: string;
  descricao: string | null;
  publicado_em: string | null;
  duracao_segundos: number | null;
  status: EpisodeStatus;
  erro: string | null;
  baixado_em: string | null;
  /** quando o arquivo será apagado pela retenção */
  expira_em: string | null;
  ouvido: boolean;
  track: Track | null;
};

const JSON_HEADERS = { "Content-Type": "application/json" };

async function ok(res: Response, fallback: string): Promise<Response> {
  if (!res.ok) throw new Error(await errorMessage(res, fallback));
  return res;
}

export function podcastCoverUrl(id: number): string {
  return `${API_URL}/api/podcasts/${id}/cover`;
}

export async function fetchPodcasts(signal?: AbortSignal): Promise<Podcast[]> {
  const res = await ok(await apiFetch("/api/podcasts", { signal, cache: "no-store" }), "Falha ao carregar os podcasts");
  return res.json();
}

export async function addPodcast(url: string): Promise<Podcast> {
  const res = await ok(
    await apiFetch("/api/podcasts", { method: "POST", headers: JSON_HEADERS, body: JSON.stringify({ url }) }),
    "Não foi possível adicionar o podcast",
  );
  return res.json();
}

export async function setPodcastActive(id: number, ativo: boolean): Promise<void> {
  await ok(
    await apiFetch(`/api/podcasts/${id}`, { method: "PATCH", headers: JSON_HEADERS, body: JSON.stringify({ ativo }) }),
    "Falha ao alterar o podcast",
  );
}

export async function deletePodcast(id: number): Promise<void> {
  await ok(await apiFetch(`/api/podcasts/${id}`, { method: "DELETE" }), "Falha ao remover o podcast");
}

/** Consulta o feed agora; devolve quantos episódios novos apareceram e o erro, se houve. */
export async function checkPodcast(id: number): Promise<{ novos: number; erro: string | null }> {
  const res = await ok(await apiFetch(`/api/podcasts/${id}/check`, { method: "POST" }), "Falha ao checar o podcast");
  return res.json();
}

export async function fetchEpisodes(
  podcastId: number,
  skip = 0,
  limit = 50,
  signal?: AbortSignal,
): Promise<{ items: Episode[]; total: number }> {
  const res = await ok(
    await apiFetch(`/api/podcasts/${podcastId}/episodes?skip=${skip}&limit=${limit}`, { signal, cache: "no-store" }),
    "Falha ao carregar os episódios",
  );
  const items: Episode[] = await res.json();
  return { items, total: Number(res.headers.get("X-Total-Count") ?? items.length) };
}

/** Pede o download (segue em segundo plano: o episódio fica "baixando" até terminar). */
export async function downloadEpisode(id: number): Promise<Episode> {
  const res = await ok(await apiFetch(`/api/podcasts/episodes/${id}/download`, { method: "POST" }), "Falha ao baixar o episódio");
  return res.json();
}

export async function setListened(id: number, listened: boolean): Promise<void> {
  await ok(
    await apiFetch(`/api/podcasts/episodes/${id}/listened`, { method: listened ? "PUT" : "DELETE", silent: true }),
    "Falha ao marcar o episódio",
  );
}

/** O player avisa que a faixa terminou; sem efeito se não for episódio de podcast. */
export async function markTrackListened(trackId: number): Promise<void> {
  await apiFetch(`/api/podcasts/tracks/${trackId}/listened`, { method: "PUT", silent: true }).catch(() => undefined);
}
