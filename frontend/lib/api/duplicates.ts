import { apiFetch } from "./client";
import { Track } from "./tracks";

export type DuplicateMethod = "filename_size" | "partial_hash" | "hash" | "fingerprint";

export type DuplicateGroup = { original: Track; duplicates: Track[] };
export type ResolveAction = "keep" | "invert" | "ignore";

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
