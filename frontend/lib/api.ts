export const API_URL = (
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"
).replace(/\/$/, "");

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

export async function fetchTracks(
  q: string,
  signal?: AbortSignal,
): Promise<Track[]> {
  const params = new URLSearchParams({ limit: "1000" });
  if (q.trim()) params.set("q", q.trim());
  const res = await fetch(`${API_URL}/api/tracks?${params}`, { signal });
  if (!res.ok) throw new Error(`Falha ao listar faixas (HTTP ${res.status})`);
  return res.json();
}

export type JobKind = "scan" | "detect";

/** Inicia o job em background. Se já houver um em andamento (409), apenas o acompanha. */
export async function startJob(kind: JobKind): Promise<ScanStatus> {
  const path = kind === "scan" ? "/api/scan" : "/api/duplicates/detect";
  const res = await fetch(`${API_URL}${path}`, { method: "POST" });
  if (res.status === 409) return fetchScanStatus();
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(body?.detail ?? `Falha ao iniciar (HTTP ${res.status})`);
  }
  return res.json();
}

export async function fetchScanStatus(): Promise<ScanStatus> {
  const res = await fetch(`${API_URL}/api/scan/status`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Falha ao consultar o scan (HTTP ${res.status})`);
  return res.json();
}

export async function fetchDuplicates(signal?: AbortSignal): Promise<DuplicateGroup[]> {
  const res = await fetch(`${API_URL}/api/duplicates`, { signal, cache: "no-store" });
  if (!res.ok) throw new Error(`Falha ao listar duplicatas (HTTP ${res.status})`);
  return res.json();
}

export async function resolveDuplicate(
  trackId: number,
  action: ResolveAction,
): Promise<void> {
  const res = await fetch(`${API_URL}/api/duplicates/${trackId}/resolve`, {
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
  const res = await fetch(`${API_URL}/api/tracks/${trackId}/metadata`, {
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
  const res = await fetch(`${API_URL}/api/suggestions?${params}`, { signal });
  if (!res.ok) throw new Error(`Falha ao buscar sugestões (HTTP ${res.status})`);
  return res.json();
}

export function coverUrl(albumId: number): string {
  return `${API_URL}/api/albums/${albumId}/cover`;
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
