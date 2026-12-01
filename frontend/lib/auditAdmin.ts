import { apiFetch } from "./api";

export type AuditSummary = {
  total: number;
  oldest: string | null;
  newest: string | null;
  by_action: Record<string, number>;
  play_retention_days: number;
  retention_days: number;
};
export type PurgeScope = "plays" | "all";
export type PurgeResult = { plays: number; others: number; deleted: boolean };

async function fail(res: Response, fallback: string): Promise<never> {
  let msg = fallback;
  try {
    const body = await res.json();
    if (typeof body?.detail === "string") msg = body.detail;
  } catch {}
  throw new Error(msg);
}

export async function fetchAuditSummary(signal?: AbortSignal): Promise<AuditSummary> {
  const res = await apiFetch("/api/audit/summary", { signal, cache: "no-store" });
  if (!res.ok) return fail(res, "Falha ao carregar o resumo");
  return res.json();
}

/** Baixa o log (com os filtros atuais) como arquivo; o token vai no cabeçalho, então usamos blob. */
export async function downloadAudit(formato: "csv" | "json", action: string, q: string): Promise<void> {
  const params = new URLSearchParams({ formato });
  if (action) params.set("action", action);
  if (q) params.set("q", q);
  const res = await apiFetch(`/api/audit/export?${params}`, { cache: "no-store" });
  if (!res.ok) return fail(res, "Falha ao exportar");
  const name = /filename="([^"]+)"/.exec(res.headers.get("Content-Disposition") ?? "")?.[1] ?? `atividade.${formato}`;
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export async function purgeAudit(days: number, scope: PurgeScope, dryRun: boolean): Promise<PurgeResult> {
  const res = await apiFetch("/api/audit/purge", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ older_than_days: days, scope, dry_run: dryRun }),
  });
  if (!res.ok) return fail(res, "Falha ao limpar");
  return res.json();
}
