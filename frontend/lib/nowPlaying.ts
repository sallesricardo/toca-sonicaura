import { API_URL, getToken } from "./api";

const DEVICE_KEY = "sonicaura:device";

/** Id aleatório (Math.random: crypto.randomUUID não existe em páginas HTTP fora de localhost). */
export function uid(): string {
  return Math.random().toString(36).slice(2, 10) + Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
}

/** Identifica este navegador: gerado uma vez e guardado. */
export function deviceId(): string {
  try {
    let id = localStorage.getItem(DEVICE_KEY);
    if (!id) {
      id = uid();
      localStorage.setItem(DEVICE_KEY, id);
    }
    return id;
  } catch {
    return "sem-armazenamento-" + uid();
  }
}

/** "Firefox · Android": só para a pessoa reconhecer o aparelho. */
export function deviceName(): string {
  const ua = navigator.userAgent;
  const browser = /Firefox|FxiOS/.test(ua) ? "Firefox" : /Edg\//.test(ua) ? "Edge" : /OPR\/|Opera/.test(ua) ? "Opera"
    : /Chrome|CriOS/.test(ua) ? "Chrome" : /Safari/.test(ua) ? "Safari" : "Navegador";
  const os = /Android/.test(ua) ? "Android" : /iPhone|iPad|iPod/.test(ua) ? "iOS" : /Windows/.test(ua) ? "Windows"
    : /Mac OS X|Macintosh/.test(ua) ? "macOS" : /Linux/.test(ua) ? "Linux" : "";
  return os ? `${browser} · ${os}` : browser;
}

export type NowPlayingBeat = {
  track_id: number | null;
  play_id: string | null;
  playing: boolean;
  position: number;
  duration: number | null;
};

export type OtherDevice = {
  device_id: string;
  device_name: string;
  playing: boolean;
  position: number;
  duration: number | null;
  track: {
    id: number;
    titulo: string;
    artista_nome: string | null;
    album_titulo: string | null;
    album_id: number | null;
    has_cover: boolean;
  };
};

function headers(): Headers {
  const h = new Headers({ "Content-Type": "application/json" });
  const token = getToken();
  if (token) h.set("Authorization", `Bearer ${token}`);
  return h;
}

/** Avisa o servidor do que está tocando. Silencioso: não pede login nem mostra erro. */
export async function sendNowPlaying(beat: NowPlayingBeat): Promise<void> {
  try {
    await fetch(`${API_URL}/api/now-playing`, {
      method: "PUT",
      headers: headers(),
      keepalive: true,
      body: JSON.stringify({ device_id: deviceId(), device_name: deviceName(), ...beat }),
    });
  } catch {}
}

/** O que os outros dispositivos estão tocando (lista vazia em qualquer falha). */
export async function fetchOtherDevices(signal?: AbortSignal): Promise<OtherDevice[]> {
  try {
    const res = await fetch(`${API_URL}/api/now-playing?exclude=${encodeURIComponent(deviceId())}`, {
      headers: headers(),
      cache: "no-store",
      signal,
    });
    return res.ok ? await res.json() : [];
  } catch {
    return [];
  }
}
