import { apiFetch } from "./client";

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
