import { API_URL, apiFetch, errorMessage } from "./client";
import { Page } from "./tracks";

export type ArtistItem = { id: number; nome: string; total_albuns: number; total_faixas: number };
export type AlbumItem = {
  id: number;
  titulo: string;
  artista_nome: string | null;
  ano: number | null;
  total_faixas: number;
  duracao_total: number;
  has_cover: boolean;
};

export async function fetchArtists(
  opts: { q?: string; sort?: "nome" | "faixas" | "albuns"; skip?: number; limit?: number },
  signal?: AbortSignal,
): Promise<Page<ArtistItem>> {
  const params = new URLSearchParams({ limit: String(opts.limit ?? 100) });
  if (opts.q?.trim()) params.set("q", opts.q.trim());
  if (opts.sort) params.set("sort", opts.sort);
  if (opts.skip) params.set("skip", String(opts.skip));
  const res = await apiFetch(`/api/artists?${params}`, { signal, cache: "no-store" });
  if (!res.ok) throw new Error(await errorMessage(res, "Falha ao listar artistas"));
  const items: ArtistItem[] = await res.json();
  return { items, total: Number(res.headers.get("X-Total-Count") ?? items.length) };
}

export async function fetchAlbums(
  opts: {
    q?: string;
    artistaId?: number;
    sort?: "titulo" | "artista" | "ano" | "recentes";
    skip?: number;
    limit?: number;
  },
  signal?: AbortSignal,
): Promise<Page<AlbumItem>> {
  const params = new URLSearchParams({ limit: String(opts.limit ?? 100) });
  if (opts.q?.trim()) params.set("q", opts.q.trim());
  if (opts.artistaId != null) params.set("artista_id", String(opts.artistaId));
  if (opts.sort) params.set("sort", opts.sort);
  if (opts.skip) params.set("skip", String(opts.skip));
  const res = await apiFetch(`/api/albums?${params}`, { signal, cache: "no-store" });
  if (!res.ok) throw new Error(await errorMessage(res, "Falha ao listar álbuns"));
  const items: AlbumItem[] = await res.json();
  return { items, total: Number(res.headers.get("X-Total-Count") ?? items.length) };
}

export type Stats = {
  total_faixas: number;
  total_artistas: number;
  total_albuns: number;
  duracao_total: number;
  tamanho_total: number;
  formatos: { valor: string; total: number }[];
  generos: { valor: string; total: number }[];
  anos: { valor: string; total: number }[];
  grupos_duplicatas: number;
  itens_lixeira: number;
};

export async function fetchStats(signal?: AbortSignal): Promise<Stats> {
  const res = await apiFetch(`/api/stats`, { signal, cache: "no-store" });
  if (!res.ok) throw new Error(await errorMessage(res, "Falha ao carregar estatísticas"));
  return res.json();
}

export type Suggestions = {
  artistas: { id: number; nome: string; total_faixas: number }[];
  albuns: { id: number; titulo: string; artista_nome: string | null; total_faixas: number }[];
};

export async function fetchSuggestions(
  q: string,
  tipo: "artista" | "album",
  signal?: AbortSignal,
): Promise<Suggestions> {
  const params = new URLSearchParams({ q, tipo, limit: "6" });
  const res = await apiFetch(`/api/suggestions?${params}`, { signal });
  if (!res.ok) throw new Error(`Falha ao buscar sugestões (HTTP ${res.status})`);
  return res.json();
}

const coverRev = new Map<number, number>();

/** Muda a URL da capa para o navegador buscá-la de novo depois de uma troca. */
export function bumpCover(albumId: number): void {
  coverRev.set(albumId, (coverRev.get(albumId) ?? 0) + 1);
}

export function coverUrl(albumId: number): string {
  const rev = coverRev.get(albumId);
  const url = `${API_URL}/api/albums/${albumId}/cover`;
  return rev ? `${url}${url.includes("?") ? "&" : "?"}v=${rev}` : url;
}

/** Troca a capa do álbum (JPEG, PNG ou WebP até 5 MB); só altera o cache do app. */
export async function uploadCover(albumId: number, file: File): Promise<void> {
  const res = await apiFetch(`/api/albums/${albumId}/cover`, {
    method: "PUT",
    headers: { "Content-Type": file.type || "application/octet-stream" },
    body: file,
  });
  if (!res.ok) throw new Error(await errorMessage(res, "Falha ao enviar a capa"));
  bumpCover(albumId);
}

export async function removeCover(albumId: number): Promise<void> {
  const res = await apiFetch(`/api/albums/${albumId}/cover`, { method: "DELETE" });
  if (!res.ok) throw new Error(await errorMessage(res, "Falha ao remover a capa"));
  bumpCover(albumId);
}
