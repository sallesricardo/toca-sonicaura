import { apiFetch, errorMessage } from "./client";

export type Health = { status: string; auth_required: boolean; login_required: boolean; registration_open: boolean; musicbrainz_enabled?: boolean; acoustid_enabled?: boolean; lyrics_enabled?: boolean };

export async function fetchHealth(signal?: AbortSignal): Promise<Health> {
  const res = await apiFetch(`/api/health`, { signal, cache: "no-store" });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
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
  await apiFetch(`/api/auth/logout`, { method: "POST", keepalive: true, silent: true }).catch(() => {});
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
