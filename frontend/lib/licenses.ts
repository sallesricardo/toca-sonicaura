import { apiFetch, type Track } from "./api";

export type License = {
  id: number;
  codigo: string;
  nome: string;
  url: string | null;
  texto_exibicao: string | null;
  em_uso: number;
};
export type LicenseInput = { codigo: string; nome: string; url: string | null; texto_exibicao: string | null };

async function fail(res: Response, fallback: string): Promise<never> {
  let msg = fallback;
  try {
    const body = await res.json();
    if (typeof body?.detail === "string") msg = body.detail;
    else if (Array.isArray(body?.detail) && body.detail[0]?.msg) msg = String(body.detail[0].msg).replace(/^Value error, /, "");
  } catch {}
  throw new Error(msg);
}

const json = { "Content-Type": "application/json" };

/** Só links http(s) viram <a href>: protege contra javascript: e afins. */
export function safeHref(url: string | null | undefined): string | null {
  return url && /^https?:\/\//i.test(url) ? url : null;
}

export async function fetchLicenses(signal?: AbortSignal): Promise<License[]> {
  const res = await apiFetch("/api/licenses", { signal, cache: "no-store" });
  if (!res.ok) return fail(res, "Falha ao carregar as licenças");
  return res.json();
}

export async function createLicense(input: LicenseInput): Promise<License> {
  const res = await apiFetch("/api/licenses", { method: "POST", headers: json, body: JSON.stringify(input) });
  if (!res.ok) return fail(res, "Falha ao criar a licença");
  return res.json();
}

export async function updateLicense(id: number, input: Omit<LicenseInput, "codigo">): Promise<License> {
  const res = await apiFetch(`/api/licenses/${id}`, { method: "PATCH", headers: json, body: JSON.stringify(input) });
  if (!res.ok) return fail(res, "Falha ao salvar a licença");
  return res.json();
}

export async function deleteLicense(id: number): Promise<void> {
  const res = await apiFetch(`/api/licenses/${id}`, { method: "DELETE" });
  if (!res.ok) return fail(res, "Falha ao excluir a licença");
}

export type TrackLicensePatch = { editavel?: boolean; licenca_id?: number | null; url_origem?: string | null };

export async function updateTrackLicense(trackId: number, patch: TrackLicensePatch): Promise<Track> {
  const res = await apiFetch(`/api/tracks/${trackId}/license`, { method: "PATCH", headers: json, body: JSON.stringify(patch) });
  if (!res.ok) return fail(res, "Falha ao salvar a licença da faixa");
  return res.json();
}

/** Mesma licença (e/ou permissão de edição) para até 200 faixas. Só catálogo; só admin. */
export async function bulkUpdateLicense(
  ids: number[],
  patch: { licenca_id?: number | null; editavel?: boolean },
): Promise<{ updated: number; failed: { id: number; titulo: string | null; error: string }[] }> {
  const res = await apiFetch(`/api/tracks/bulk-license`, { method: "POST", headers: json, body: JSON.stringify({ ids, ...patch }) });
  if (!res.ok) return fail(res, "Falha ao aplicar a licença");
  return res.json();
}
