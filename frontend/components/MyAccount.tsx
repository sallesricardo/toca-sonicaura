"use client";

import { useState } from "react";
import { changeOwnPassword, ROLE_LABEL, type Role } from "@/lib/users";

const field = "w-full rounded-md border border-white/15 bg-zinc-950 px-3 py-2 text-sm outline-none focus:border-emerald-400";

/** Visão do usuário comum: só a própria conta (trocar a senha). */
export default function MyAccount({
  username,
  role,
  onNotice,
}: {
  username: string;
  role: Role;
  onNotice: (kind: "ok" | "error", text: string) => void;
}) {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      await changeOwnPassword(current, next);
      setCurrent("");
      setNext("");
      onNotice("ok", "Senha alterada.");
    } catch (err) {
      onNotice("error", err instanceof Error ? err.message : "Não foi possível trocar a senha.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-5xl px-4 py-4">
      <p className="mb-4 text-xs text-zinc-500">
        Sua conta. Contas e permissões de outros usuários são gerenciadas por um administrador.
      </p>
      <p className="mb-4 text-sm">
        <span className="font-medium">{username}</span>{" "}
        <span className="ml-1 rounded-full bg-white/10 px-2 py-0.5 text-[10px] text-zinc-300">{ROLE_LABEL[role]}</span>
      </p>
      <form onSubmit={submit} aria-label="Trocar senha" className="grid max-w-md gap-3">
        <div>
          <label htmlFor="pw-current" className="mb-1 block text-xs text-zinc-400">Senha atual</label>
          <input id="pw-current" type="password" className={field} value={current} autoComplete="current-password"
            onChange={(e) => setCurrent(e.target.value)} />
        </div>
        <div>
          <label htmlFor="pw-new" className="mb-1 block text-xs text-zinc-400">Nova senha (mín. 8 caracteres)</label>
          <input id="pw-new" type="password" className={field} value={next} autoComplete="new-password"
            onChange={(e) => setNext(e.target.value)} />
        </div>
        <button type="submit" disabled={busy || !current || next.length < 8}
          className="self-start rounded-full bg-emerald-400 px-4 py-2 text-sm font-medium text-zinc-950 transition hover:bg-emerald-300 disabled:opacity-50">
          Trocar senha
        </button>
      </form>
    </div>
  );
}
