"use client";

import { useState } from "react";
import { login, register } from "@/lib/api";

type Props = {
  registrationOpen: boolean;
  /** Aviso acima do formulário (ex.: sessão expirada) */
  notice: string | null;
  onLoggedIn: (username: string) => void;
};

const field =
  "w-full rounded-md border border-white/10 bg-white/5 px-3 py-2 text-sm outline-none placeholder:text-zinc-600 focus:border-emerald-400/60";

/** Tela inicial: sem entrar, nada do app aparece. */
export default function LoginScreen({ registrationOpen, notice, onLoggedIn }: Props) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      if (mode === "register") await register(username.trim(), password);
      onLoggedIn(await login(username.trim(), password));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Falha ao entrar.");
      setBusy(false);
    }
  }

  const registering = mode === "register";

  return (
    <main className="flex min-h-dvh items-center justify-center bg-zinc-950 px-4 text-zinc-100">
      <form onSubmit={submit} className="w-full max-w-sm space-y-4 rounded-xl border border-white/10 bg-zinc-900 p-6">
        <div>
          <h1 className="text-xl font-semibold">Toca SonicAura</h1>
          <h2 className="mt-1 text-sm text-zinc-400">{registering ? "Criar conta" : "Entrar"}</h2>
        </div>

        {notice && (
          <p role="status" className="rounded-md border border-amber-400/30 bg-amber-400/10 p-2 text-xs text-amber-200">
            {notice}
          </p>
        )}
        {registrationOpen && (
          <p className="text-xs text-zinc-500">
            {registering
              ? "Primeiro acesso: esta conta será a do administrador. As demais são criadas por ele."
              : "Ainda não existe conta? Use “Criar conta” para cadastrar o administrador."}
          </p>
        )}

        <label className="block text-xs text-zinc-400">
          Usuário
          <input
            className={`${field} mt-1`}
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            autoComplete="username"
            autoFocus
            required
          />
        </label>
        <label className="block text-xs text-zinc-400">
          Senha
          <input
            className={`${field} mt-1`}
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete={registering ? "new-password" : "current-password"}
            required
          />
        </label>
        {error && (
          <p className="text-xs text-red-300" role="alert">
            {error}
          </p>
        )}
        <div className="flex items-center gap-2">
          <button
            type="submit"
            disabled={busy}
            className="rounded-full bg-emerald-400 px-5 py-2 text-sm font-medium text-zinc-950 transition hover:bg-emerald-300 disabled:opacity-50"
          >
            {busy ? "Aguarde…" : registering ? "Cadastrar e entrar" : "Entrar"}
          </button>
          {registrationOpen && (
            <button
              type="button"
              onClick={() => {
                setMode(registering ? "login" : "register");
                setError(null);
              }}
              className="ml-auto text-xs text-zinc-400 underline hover:text-white"
            >
              {registering ? "Já tenho conta" : "Criar conta"}
            </button>
          )}
        </div>
      </form>
    </main>
  );
}
