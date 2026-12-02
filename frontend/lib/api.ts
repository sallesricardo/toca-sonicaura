/** Vazio = mesma origem: o Next repassa /api/* ao backend (ver next.config.ts). */
export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "").replace(/\/$/, "");

export const UNAUTHORIZED_EVENT = "sonicaura:unauthorized";

// A sessão vive num cookie httpOnly que o backend grava no login; o JavaScript não vê o token.
// Métodos que alteram dados mandam este cabeçalho (proteção CSRF do backend).
const CSRF_HEADERS = { "X-Requested-With": "sonicaura" };

// Versões antigas guardavam o token no localStorage: apaga o resto, se houver.
try {
  if (typeof localStorage !== "undefined") localStorage.removeItem("sonicaura:token");
} catch {}

type ApiInit = RequestInit & { silent?: boolean };

/** fetch com o cookie de sessão. Um 401 avisa a UI para pedir login (a menos que `silent`). */
export async function apiFetch(path: string, init: ApiInit = {}): Promise<Response> {
  const { silent, ...rest } = init;
  const headers = new Headers(rest.headers);
  for (const [k, v] of Object.entries(CSRF_HEADERS)) headers.set(k, v);
  const res = await fetch(`${API_URL}${path}`, { ...rest, headers, credentials: "include" });
  if (res.status === 401 && !silent && typeof window !== "undefined" && !path.startsWith("/api/auth/login")) {
    window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
  }
  return res;
}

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
  editavel: boolean;
  licenca_id: number | null;
  licenca_codigo: string | null;
  url_origem: string | null;
};

export type DuplicateMethod = "filename_size" | "partial_hash" | "hash" | "fingerprint";

export type DuplicateGroup = { original: Track; duplicates: Track[] };
export type ResolveAction = "keep" | "invert" | "ignore";

export type ScanState = "idle" | "running" | "completed" | "failed";

export type ScanStatus = {
  id: string | null;
  state: ScanState;
  total: number;
  processed: number;
  added: number;
  updated: number;
  unchanged: number;
  missing: number;
  error_count: number;
  errors: string[];
  current_file: string | null;
  kind: "scan" | "detect";
  phase: "scan" | "duplicates" | null;
  scanned: number;
  duplicate_groups: number;
  duplicate_tracks: number;
  fingerprint_enabled: boolean;
  fatal_error: string | null;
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
  sort?: "artista" | "titulo" | "album" | "ano" | "duracao" | "adicionada";
  order?: "asc" | "desc";
  skip?: number;
  limit?: number;
};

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

export type Health = { status: string; auth_required: boolean; login_required: boolean; registration_open: boolean };

export async function fetchHealth(signal?: AbortSignal): Promise<Health> {
  const res = await apiFetch(`/api/health`, { signal, cache: "no-store" });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

export type AuditEntry = {
  id: number;
  created_at: string | null;
  username: string | null;
  action: string;
  target: string | null;
  detail: Record<string, unknown> | null;
  ip: string | null;
};

export async function fetchAudit(
  opts: { action?: string; q?: string; skip?: number; limit?: number },
  signal?: AbortSignal,
): Promise<{ total: number; items: AuditEntry[] }> {
  const params = new URLSearchParams({ limit: String(opts.limit ?? 50) });
  if (opts.action) params.set("action", opts.action);
  if (opts.q?.trim()) params.set("q", opts.q.trim());
  if (opts.skip) params.set("skip", String(opts.skip));
  const res = await apiFetch(`/api/audit?${params}`, { signal, cache: "no-store" });
  if (!res.ok) throw new Error(await errorMessage(res, "Falha ao carregar a atividade"));
  return res.json();
}

/** Entra (o backend grava o cookie de sessão). Devolve o nome do usuário. */
export async function login(username: string, password: string): Promise<string> {
  const res = await apiFetch(`/api/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  if (!res.ok) throw new Error(await errorMessage(res, "Falha ao entrar"));
  return username.trim();
}

/** Encerra a sessão (apaga o cookie). */
export async function logout(): Promise<void> {
  await apiFetch(`/api/auth/logout`, { method: "POST", silent: true }).catch(() => {});
}

export async function register(username: string, password: string): Promise<void> {
  const res = await apiFetch(`/api/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    const d = body?.detail;
    throw new Error(
      typeof d === "string" ? d : Array.isArray(d) ? "Usuário ou senha inválidos." : `Falha ao cadastrar (HTTP ${res.status})`,
    );
  }
}

export type Me = { username: string; role: "admin" | "user" };

export async function fetchMe(): Promise<Me | null> {
  const res = await apiFetch(`/api/auth/me`, { cache: "no-store", silent: true }).catch(() => null);
  if (!res || !res.ok) return null;
  const body = await res.json();
  return { username: body.username, role: body.role === "admin" ? "admin" : "user" };
}

export type JobKind = "scan" | "detect";

/** Inicia o job em background. Se já houver um em andamento (409), apenas o acompanha. */
export async function startJob(kind: JobKind): Promise<ScanStatus> {
  const path = kind === "scan" ? "/api/scan" : "/api/duplicates/detect";
  const res = await apiFetch(path, { method: "POST" });
  if (res.status === 409) return fetchScanStatus();
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(body?.detail ?? `Falha ao iniciar (HTTP ${res.status})`);
  }
  return res.json();
}

export async function fetchScanStatus(): Promise<ScanStatus> {
  const res = await apiFetch(`/api/scan/status`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Falha ao consultar o scan (HTTP ${res.status})`);
  return res.json();
}

export async function fetchDuplicates(signal?: AbortSignal): Promise<DuplicateGroup[]> {
  const res = await apiFetch(`/api/duplicates`, { signal, cache: "no-store" });
  if (!res.ok) throw new Error(`Falha ao listar duplicatas (HTTP ${res.status})`);
  return res.json();
}

export async function resolveDuplicate(
  trackId: number,
  action: ResolveAction,
): Promise<void> {
  const res = await apiFetch(`/api/duplicates/${trackId}/resolve`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ action }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(
      typeof body?.detail === "string" ? body.detail : `Falha ao resolver (HTTP ${res.status})`,
    );
  }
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

async function errorMessage(res: Response, fallback: string): Promise<string> {
  const body = await res.json().catch(() => null);
  return typeof body?.detail === "string" ? body.detail : `${fallback} (HTTP ${res.status})`;
}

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

export type OrganizeMove = {
  track_id: number;
  titulo: string;
  de: string;
  para: string;
  status: "move" | "conflict";
  motivo: string | null;
};

export type OrganizeResult = {
  dry_run: boolean;
  template: string;
  plan_hash: string;
  total: number;
  to_move: number;
  unchanged: number;
  conflicts: number;
  external: number;
  moves: OrganizeMove[];
  executed: boolean;
  moved: number;
};

export const DEFAULT_TEMPLATE = "{Artista}/{Álbum}/{Número} - {Título}.{ext}";

/** Sem `planHash` só simula (dry_run). Com `planHash` executa o plano pré-visualizado. */
export async function organize(template: string, planHash?: string): Promise<OrganizeResult> {
  const res = await apiFetch(`/api/organize?dry_run=${planHash ? "false" : "true"}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ template, ...(planHash ? { plan_hash: planHash } : {}) }),
  });
  if (!res.ok) throw new Error(await errorMessage(res, "Falha ao organizar"));
  return res.json();
}

/** O backend devolve datas do SQLite sem fuso (são UTC). */
export function parseServerDate(iso: string): Date {
  return new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : `${iso}Z`);
}

export function streamUrl(trackId: number): string {
  return `${API_URL}/api/stream/${trackId}`;
}

export function formatTime(seconds: number | null | undefined): string {
  if (seconds == null || !Number.isFinite(seconds)) return "–:––";
  const total = Math.max(0, Math.floor(seconds));
  const m = Math.floor(total / 60);
  const s = String(total % 60).padStart(2, "0");
  return `${m}:${s}`;
}

export function formatSize(bytes: number | null | undefined): string {
  if (bytes == null) return "–";
  return bytes >= 1024 * 1024
    ? `${(bytes / 1024 / 1024).toFixed(1)} MB`
    : `${Math.max(1, Math.round(bytes / 1024))} KB`;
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
    caminho: string; nome: string; pasta: string; formato: string | null; bitrate_kbps: number | null;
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
