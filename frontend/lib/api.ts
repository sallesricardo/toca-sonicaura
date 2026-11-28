export const API_URL = (
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"
).replace(/\/$/, "");

export type Track = {
  id: number;
  titulo: string;
  artista_nome: string | null;
  album_titulo: string | null;
  numero_faixa: number | null;
  ano: number | null;
  formato: string | null;
  duracao_segundos: number | null;
};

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

/** Inicia o scan em background. Se já houver um em andamento (409), apenas o acompanha. */
export async function startScan(): Promise<ScanStatus> {
  const res = await fetch(`${API_URL}/api/scan`, { method: "POST" });
  if (res.status === 409) return fetchScanStatus();
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(body?.detail ?? `Falha ao escanear (HTTP ${res.status})`);
  }
  return res.json();
}

export async function fetchScanStatus(): Promise<ScanStatus> {
  const res = await fetch(`${API_URL}/api/scan/status`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Falha ao consultar o scan (HTTP ${res.status})`);
  return res.json();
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
