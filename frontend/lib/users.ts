import { apiFetch } from "./api";

export type Role = "admin" | "user";
export type AdminUser = { id: number; username: string; role: Role; is_active: boolean; created_at: string; last_activity: string | null };

export const ROLE_LABEL: Record<Role, string> = { admin: "Administrador", user: "Usuário" };

async function fail(res: Response, fallback: string): Promise<never> {
  let msg = fallback;
  try {
    const body = await res.json();
    if (typeof body?.detail === "string") msg = body.detail;
    else if (Array.isArray(body?.detail) && body.detail[0]?.msg) {
      const loc = String(body.detail[0].loc?.at(-1) ?? "");
      msg = loc === "password" ? "A senha precisa ter pelo menos 8 caracteres." : body.detail[0].msg;
    }
  } catch {}
  throw new Error(msg);
}

const json = { "Content-Type": "application/json" };

export async function fetchUsers(signal?: AbortSignal): Promise<AdminUser[]> {
  const res = await apiFetch("/api/users", { signal, cache: "no-store" });
  if (!res.ok) return fail(res, "Falha ao listar os usuários");
  return res.json();
}

export async function createUser(username: string, password: string, role: Role): Promise<AdminUser> {
  const res = await apiFetch("/api/users", { method: "POST", headers: json, body: JSON.stringify({ username, password, role }) });
  if (!res.ok) return fail(res, "Falha ao criar o usuário");
  return res.json();
}

export async function updateUser(id: number, changes: { role?: Role; is_active?: boolean; password?: string }): Promise<AdminUser> {
  const res = await apiFetch(`/api/users/${id}`, { method: "PATCH", headers: json, body: JSON.stringify(changes) });
  if (!res.ok) return fail(res, "Falha ao salvar o usuário");
  return res.json();
}

export async function deleteUser(id: number): Promise<void> {
  const res = await apiFetch(`/api/users/${id}`, { method: "DELETE" });
  if (!res.ok) return fail(res, "Falha ao excluir o usuário");
}

/** O próprio usuário troca a senha (precisa informar a atual). */
export async function changeOwnPassword(currentPassword: string, newPassword: string): Promise<void> {
  const res = await apiFetch("/api/users/me/password", {
    method: "POST",
    headers: json,
    body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
  });
  if (!res.ok) return fail(res, "Falha ao trocar a senha");
}
