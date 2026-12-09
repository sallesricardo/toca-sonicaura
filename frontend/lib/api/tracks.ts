import { API_URL, apiFetch, errorMessage } from "./client";
import { DuplicateMethod } from "./duplicates";

export type Track = {
  id: number;
  titulo: string;
  artista_nome: string | null;
  album_titulo: string | null;
  album_id: number | null;
  album_artista_nome: string | null;
  has_cover: boolean;
  genero: string | null;
  numero_faixa: number | null;
  ano: number | null;
  formato: string | null;
  bitrate: number | null;
  tamanho_bytes: number | null;
  duracao_segundos: number | null;
  caminho_arquivo: string;
  duplicate_of_id: number | null;
  duplicate_method: DuplicateMethod | null;
  duplicate_confidence: number | null;
  /** "podcast" = episódio baixado (fora das listas da biblioteca) */
  kind?: "music" | "podcast";
  editavel: boolean;
  licenca_id: number | null;
  licenca_codigo: string | null;
  url_origem: string | null;
};

export type TrackQuery = {
  q?: string;
  artistaId?: number;
  albumId?: number;
  ids?: number[];
  genero?: string;
  ano?: number;
  formato?: string;
  /** só as favoritas de quem está logado */
  favoritas?: boolean;
  sort?: "artista" | "titulo" | "album" | "ano" | "duracao" | "adicionada" | "tocadas" | "recentes";
  order?: "asc" | "desc";
  skip?: number;
  limit?: number;
};

/** Filtros da lista de onde a fila saiu: o modo aleatório sorteia entre as faixas que passam por eles. */
export type QueueSource = {
  q?: string | null;
  artista_id?: number | null;
  album_id?: number | null;
  genero?: string | null;
  ano?: number | null;
  formato?: string | null;
  favoritas?: boolean;
  /** Fila normal: a ordem da lista e a posição (offset) da próxima faixa a entrar na fila */
  sort?: NonNullable<TrackQuery["sort"]> | null;
  order?: "asc" | "desc" | null;
  offset?: number | null;
};

/** Os filtros de uma origem como consulta de lista (a ordem e a posição vão à parte). */
export function sourceQuery(source: QueueSource): TrackQuery {
  return {
    q: source.q || undefined,
    artistaId: source.artista_id ?? undefined,
    albumId: source.album_id ?? undefined,
    genero: source.genero || undefined,
    ano: source.ano ?? undefined,
    formato: source.formato || undefined,
    favoritas: source.favoritas || undefined,
  };
}

/** Sorteia faixas (sem as de `exclude`) entre as que passam pelos filtros da origem. */
export async function fetchRandomTracks(source: QueueSource, count: number, exclude: number[], signal?: AbortSignal): Promise<Track[]> {
  const { q, artista_id, album_id, genero, ano, formato, favoritas } = source; // o sorteio só usa os filtros
  const filters = { q, artista_id, album_id, genero, ano, formato, favoritas };
  const body = { count, exclude, ...Object.fromEntries(Object.entries(filters).filter(([, v]) => v != null && v !== "")) };
  const res = await apiFetch("/api/tracks/random", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
    silent: true,
  });
  if (!res.ok) throw new Error(await errorMessage(res, "Falha ao sortear faixas"));
  return res.json();
}

export type Page<T> = { items: T[]; total: number };

export async function fetchTracks(opts: TrackQuery, signal?: AbortSignal): Promise<Page<Track>> {
  const params = new URLSearchParams({ limit: String(opts.limit ?? 100) });
  if (opts.q?.trim()) params.set("q", opts.q.trim());
  if (opts.artistaId != null) params.set("artista_id", String(opts.artistaId));
  if (opts.albumId != null) params.set("album_id", String(opts.albumId));
  if (opts.ids) params.set("ids", opts.ids.join(","));
  if (opts.favoritas) params.set("favoritas", "true");
  if (opts.genero) params.set("genero", opts.genero);
  if (opts.ano != null) params.set("ano", String(opts.ano));
  if (opts.formato) params.set("formato", opts.formato);
  if (opts.sort) params.set("sort", opts.sort);
  if (opts.order) params.set("order", opts.order);
  if (opts.skip) params.set("skip", String(opts.skip));
  const res = await apiFetch(`/api/tracks?${params}`, { signal, cache: "no-store" });
  if (!res.ok) throw new Error(await errorMessage(res, "Falha ao listar faixas"));
  const items: Track[] = await res.json();
  return { items, total: Number(res.headers.get("X-Total-Count") ?? items.length) };
}

export type MetadataPayload = {
  titulo?: string | null;
  artista?: string | null;
  album?: string | null;
  album_artista?: string | null;
  numero_faixa?: number | null;
  genero?: string | null;
  ano?: number | null;
};

/** Grava as tags no arquivo de áudio e devolve a faixa atualizada. */
export async function updateMetadata(trackId: number, payload: MetadataPayload): Promise<Track> {
  const res = await apiFetch(`/api/tracks/${trackId}/metadata`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    const detail = body?.detail;
    throw new Error(
      typeof detail === "string"
        ? detail
        : Array.isArray(detail)
          ? "Há valores inválidos no formulário."
          : `Falha ao salvar (HTTP ${res.status})`,
    );
  }
  return res.json();
}

export function streamUrl(trackId: number): string {
  return `${API_URL}/api/stream/${trackId}`;
}

export type BulkMetadataPayload = {
  artista?: string | null;
  album?: string | null;
  album_artista?: string | null;
  genero?: string | null;
  ano?: number | null;
};

export type BulkResult = { updated: number; failed: { id: number; titulo: string | null; error: string }[] };

/** Aplica os mesmos metadados a até 200 faixas (cada uma é gravada no próprio arquivo). */
export async function bulkUpdateMetadata(ids: number[], changes: BulkMetadataPayload): Promise<BulkResult> {
  const res = await apiFetch(`/api/tracks/bulk-metadata`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ids, ...changes }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    const d = body?.detail;
    throw new Error(
      typeof d === "string" ? d : Array.isArray(d) ? "Há valores inválidos no formulário." : `Falha ao salvar (HTTP ${res.status})`,
    );
  }
  return res.json();
}

export type TrackInfo = {
  id: number;
  etiquetas: {
    titulo: string; artista: string | null; album: string | null; artista_do_album: string | null;
    numero_faixa: number | null; genero: string | null; ano: number | null;
  };
  arquivo: {
    caminho: string; caminho_completo: string; nome: string; pasta: string; formato: string | null; bitrate_kbps: number | null;
    tamanho_bytes: number | null; duracao_segundos: number | null; modificado_em: string | null;
  };
  disco: {
    existe: boolean; tamanho_bytes: number | null; modificado_em: string | null; mudou_desde_o_scan: boolean | null;
    taxa_amostragem_hz: number | null; canais: number | null; bits_por_amostra: number | null; bitrate_kbps: number | null;
  };
  identificacao: { hash_completo: string | null; hash_parcial: string | null; tem_impressao_acustica: boolean };
  duplicata: {
    original_id: number | null; original: string | null; metodo: string | null;
    confianca: number | null; resolvida: boolean;
  };
  estado: { na_lixeira: boolean; arquivo_ausente: boolean; excluida: boolean };
  capa: { tem_capa: boolean; origem: string | null; arquivo: string | null };
  licenca: {
    editavel: boolean; codigo: string | null; nome: string | null; url: string | null;
    texto_exibicao: string | null; url_origem: string | null;
    /** O que o próprio arquivo declara (lido no scan). `diferente` = cita outra licença; a da faixa foi mantida. */
    arquivo: { texto: string; licenca_codigo: string | null; situacao: "igual" | "diferente" | "informativa" } | null;
  };
  uso: {
    favorita: boolean | null;
    playlists: { id: number; nome: string }[];
    reproducoes: { total: number; ultima: string | null };
  };
  registro: { adicionada_em: string; atualizada_em: string | null };
};

export async function fetchTrackInfo(trackId: number, signal?: AbortSignal): Promise<TrackInfo> {
  const res = await apiFetch(`/api/tracks/${trackId}/info`, { signal, cache: "no-store" });
  if (!res.ok) throw new Error(await errorMessage(res, "Falha ao carregar as informações"));
  return res.json();
}
