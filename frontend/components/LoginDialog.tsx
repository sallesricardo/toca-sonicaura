"use client";

import { useEffect, useRef, useState } from "react";
import { login, register } from "@/lib/api";

type Props = {
  registrationOpen: boolean;
  authRequired: boolean;
  onClose: () => void;
  onLoggedIn: (username: string) => void;
};

const field =
  "w-full rounded-md border border-white/10 bg-white/5 px-3 py-2 text-sm outline-none placeholder:text-zinc-600 focus:border-emerald-400/60";

export default function LoginDialog({ registrationOpen, authRequired, onClose, onLoggedIn }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const [mode, setMode] = useState<"login" | "register">("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const d = ref.current;
    if (d && !d.open) d.showModal();
  }, []);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      if (mode === "register") await register(username.trim(), password);
      onLoggedIn(await login(username.trim(), password));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Falha ao entrar.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <dialog
      ref={ref}
      onClose={onClose}
      onClick={(e) => e.target === ref.current && onClose()}
      aria-labelledby="login-title"
      className="m-auto w-[min(24rem,calc(100vw-2rem))] rounded-xl border border-white/10 bg-zinc-900 p-0 text-zinc-100 backdrop:bg-black/70"
    >
      <form onSubmit={submit} className="space-y-3 p-5">
        <h2 id="login-title" className="text-base font-semibold">
          {mode === "login" ? "Entrar" : "Criar conta"}
        </h2>
        <p className="text-xs text-zinc-500">
          {authRequired
            ? "Para alterar a biblioteca é preciso entrar."
            : "Opcional: ao entrar, suas ações aparecem com o seu nome no log de atividade."}
        </p>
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
            autoComplete={mode === "login" ? "current-password" : "new-password"}
            required
          />
        </label>
        {error && (
          <p className="text-xs text-red-300" role="alert">
            {error}
          </p>
        )}
        <div className="flex items-center gap-2 pt-1">
          <button
            type="submit"
            disabled={busy}
            className="rounded-full bg-emerald-400 px-4 py-1.5 text-sm font-medium text-zinc-950 transition hover:bg-emerald-300 disabled:opacity-50"
          >
            {busy ? "Aguarde…" : mode === "login" ? "Entrar" : "Cadastrar e entrar"}
          </button>
          <button type="button" onClick={onClose} className="rounded-full px-3 py-1.5 text-sm text-zinc-400 hover:text-white">
            Cancelar
          </button>
          {registrationOpen && (
            <button
              type="button"
              onClick={() => {
                setMode(mode === "login" ? "register" : "login");
                setError(null);
              }}
              className="ml-auto text-xs text-zinc-400 underline hover:text-white"
            >
              {mode === "login" ? "Criar conta" : "Já tenho conta"}
            </button>
          )}
        </div>
      </form>
    </dialog>
  );
}
