import { apiFetch, errorMessage } from "./client";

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
