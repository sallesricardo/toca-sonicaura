import * as fs from "node:fs";
import * as os from "node:os";
import * as path from "node:path";

export const BACKEND_PORT = 8123;
export const FRONTEND_PORT = 3123;
export const MB_STUB_PORT = 8124;
export const API = `http://localhost:${BACKEND_PORT}`;
export const WEB = `http://localhost:${FRONTEND_PORT}`;

export const backendDir = path.resolve(__dirname, "../backend");
/** `E2E_FRONTEND_DIR` permite apontar para outra cópia do frontend (ex.: sem as fontes do Google, offline). */
export const frontendDir = process.env.E2E_FRONTEND_DIR ?? path.resolve(__dirname, "../frontend");

const venvPython = path.join(backendDir, ".venv", "bin", "python");
export const python = process.env.E2E_PYTHON ?? (fs.existsSync(venvPython) ? venvPython : "python3");

const work = path.join(os.tmpdir(), "sonicaura-e2e");
/** Ambiente do backend de teste: banco, músicas, lixeira e capas descartáveis. */
export const backendEnv: Record<string, string> = {
  DATABASE_URL: process.env.E2E_DATABASE_URL ?? `sqlite:///${path.join(work, "e2e.db")}`,
  MUSIC_DIR: path.join(work, "musicas"),
  TRASH_DIR: path.join(work, "trash"),
  COVERS_DIR: path.join(work, "covers"),
  PODCASTS_DIR: path.join(work, "podcasts"),
  EXPORT_DIR: path.join(work, "export"),
  // feeds de teste vêm de um servidor local (127.0.0.1), que o backend recusa por padrão; sem checagem em segundo plano
  PODCASTS_ALLOW_PRIVATE_HOSTS: "true",
  PODCASTS_ENABLED: "false",
  ENABLE_FINGERPRINT: "false",
  SECRET_KEY_FILE: path.join(work, "secret_key"),
  CORS_ORIGINS: WEB,
  PORT: String(BACKEND_PORT),
  // MusicBrainz de mentira (e2e/mb-stub.js): nenhum teste fala com a internet
  MUSICBRAINZ_ENABLED: "true",
  MUSICBRAINZ_CONTACT: "e2e@example.org",
  MUSICBRAINZ_URL: `http://127.0.0.1:${MB_STUB_PORT}/ws/2`,
  LRCLIB_ENABLED: "true",
  LRCLIB_URL: `http://127.0.0.1:${MB_STUB_PORT}/lrclib`,
  COVERART_URL: `http://127.0.0.1:${MB_STUB_PORT}/cover`,
};
export const workDir = work;
