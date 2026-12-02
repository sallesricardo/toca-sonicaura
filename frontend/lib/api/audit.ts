import { apiFetch, errorMessage } from "./client";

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
