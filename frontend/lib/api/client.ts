/** Vazio = mesma origem: o Next repassa /api/* ao backend (ver next.config.ts). */
export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "").replace(/\/$/, "");

export const UNAUTHORIZED_EVENT = "sonicaura:unauthorized";

// A sessão vive num cookie httpOnly que o backend grava no login; o JavaScript não vê o token.
// Métodos que alteram dados mandam este cabeçalho (proteção CSRF do backend).
const CSRF_HEADERS = { "X-Requested-With": "sonicaura" };

// Versões antigas guardavam o token no localStorage: apaga o resto, se houver.
try {
  if (typeof localStorage !== "undefined") localStorage.removeItem("sonicaura:token");
} catch {}

type ApiInit = RequestInit & { silent?: boolean };

/** fetch com o cookie de sessão. Um 401 avisa a UI para pedir login (a menos que `silent`). */
export async function apiFetch(path: string, init: ApiInit = {}): Promise<Response> {
  const { silent, ...rest } = init;
  const headers = new Headers(rest.headers);
  for (const [k, v] of Object.entries(CSRF_HEADERS)) headers.set(k, v);
  const res = await fetch(`${API_URL}${path}`, { ...rest, headers, credentials: "include" });
  if (res.status === 401 && !silent && typeof window !== "undefined" && !path.startsWith("/api/auth/login")) {
    window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
  }
  return res;
}

export async function errorMessage(res: Response, fallback: string): Promise<string> {
  const body = await res.json().catch(() => null);
  return typeof body?.detail === "string" ? body.detail : `${fallback} (HTTP ${res.status})`;
}
