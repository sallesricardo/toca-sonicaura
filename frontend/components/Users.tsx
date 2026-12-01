"use client";

import { useCallback, useEffect, useState } from "react";
import { parseServerDate } from "@/lib/api";
import { ROLE_LABEL, createUser, deleteUser, fetchUsers, updateUser, type AdminUser, type Role } from "@/lib/users";

type Props = {
  /** A seção está visível: carrega ao abrir */
  active: boolean;
  /** Usuário logado, para marcar "você" e saber quando a própria conta mudou */
  currentUsername: string | null;
  onNotice: (kind: "ok" | "error", text: string) => void;
  /** A própria conta foi alterada (papel, senha…): o app deve reler o perfil */
  onSelfChanged: () => void;
};

const field = "rounded-md border border-white/15 bg-zinc-950 px-3 py-2 text-sm outline-none focus:border-emerald-400";
const btn = "rounded-full border border-white/15 px-3 py-1.5 text-xs transition hover:bg-white/10 disabled:opacity-40";

export default function Users({ active, currentUsername, onNotice, onSelfChanged }: Props) {
  const [users, setUsers] = useState<AdminUser[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState({ username: "", password: "", role: "user" as Role });
  const [resetting, setResetting] = useState<number | null>(null);
  const [newPassword, setNewPassword] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async (signal?: AbortSignal) => {
    try {
      setUsers(await fetchUsers(signal));
      setError(null);
    } catch (e) {
      if (!signal?.aborted) setError(e instanceof Error ? e.message : "Falha ao listar os usuários");
    }
  }, []);

  useEffect(() => {
    if (!active) return;
    const controller = new AbortController();
    void Promise.resolve().then(() => load(controller.signal));
    return () => controller.abort();
  }, [active, load]);

  /** Executa uma alteração, avisa o resultado e recarrega a lista. */
  async function run(user: AdminUser | null, action: () => Promise<unknown>, okText: string) {
    setBusy(true);
    try {
      await action();
      onNotice("ok", okText);
      if (user && user.username === currentUsername) onSelfChanged();
      await load();
    } catch (e) {
      onNotice("error", e instanceof Error ? e.message : "Algo deu errado.");
      await load(); // a tela volta ao que o servidor tem
    } finally {
      setBusy(false);
    }
  }

  async function create(e: React.FormEvent) {
    e.preventDefault();
    await run(null, async () => {
      await createUser(form.username, form.password, form.role);
      setForm({ username: "", password: "", role: "user" });
    }, `Usuário “${form.username.trim()}” criado.`);
  }

  return (
    <div className="mx-auto max-w-5xl px-4 py-4">
      <p className="mb-4 text-xs text-zinc-500">
        Administradores podem gerenciar usuários. Um usuário comum usa o app normalmente, mas não vê esta seção.
        Sempre precisa existir ao menos um administrador ativo.
      </p>

      <form onSubmit={create} className="mb-5 grid gap-2 sm:grid-cols-[1fr_1fr_auto_auto]" aria-label="Novo usuário">
        <div>
          <label htmlFor="nu-name" className="mb-1 block text-xs text-zinc-400">Nome de usuário</label>
          <input id="nu-name" className={`${field} w-full`} value={form.username} maxLength={100} autoComplete="off"
            onChange={(e) => setForm({ ...form, username: e.target.value })} />
        </div>
        <div>
          <label htmlFor="nu-pass" className="mb-1 block text-xs text-zinc-400">Senha (mín. 8 caracteres)</label>
          <input id="nu-pass" type="password" className={`${field} w-full`} value={form.password} autoComplete="new-password"
            onChange={(e) => setForm({ ...form, password: e.target.value })} />
        </div>
        <div>
          <label htmlFor="nu-role" className="mb-1 block text-xs text-zinc-400">Papel</label>
          <select id="nu-role" className={`${field} w-full`} value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value as Role })}>
            <option value="user">{ROLE_LABEL.user}</option>
            <option value="admin">{ROLE_LABEL.admin}</option>
          </select>
        </div>
        <button type="submit" disabled={busy || !form.username.trim() || form.password.length < 8}
          className="self-end rounded-full bg-emerald-400 px-4 py-2 text-sm font-medium text-zinc-950 transition hover:bg-emerald-300 disabled:opacity-50">
          Criar usuário
        </button>
      </form>

      {error && <p role="alert" className="mb-3 text-sm text-red-300">{error}</p>}
      {users === null ? (
        <p className="py-6 text-center text-sm text-zinc-500">Carregando…</p>
      ) : (
        <ul aria-label="Usuários" className="divide-y divide-white/5">
          {users.map((u) => {
            const me = u.username === currentUsername;
            return (
              <li key={u.id} className="py-3">
                <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
                  <span className="min-w-0 flex-1">
                    <span className={`block truncate text-sm font-medium ${u.is_active ? "" : "text-zinc-500 line-through"}`}>
                      {u.username}
                      {me && <span className="ml-2 rounded-full bg-white/10 px-2 py-0.5 text-[10px] font-normal text-zinc-300">você</span>}
                      {!u.is_active && <span className="ml-2 text-[10px] font-normal no-underline text-amber-300">inativo</span>}
                    </span>
                    <span className="block text-xs text-zinc-500">criado em {parseServerDate(u.created_at).toLocaleDateString("pt-BR")}</span>
                    <span className="block text-xs text-zinc-500" title="Última ação registrada na Atividade (login, música tocada, edição…); só ler a biblioteca não conta">
                      {u.last_activity ? `última atividade em ${parseServerDate(u.last_activity).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })}` : "sem atividade registrada"}
                    </span>
                  </span>
                  <label className="text-xs text-zinc-400">
                    <span className="sr-only">Papel de {u.username}</span>
                    <select
                      value={u.role}
                      disabled={busy}
                      onChange={(e) => void run(u, () => updateUser(u.id, { role: e.target.value as Role }), `Papel de “${u.username}” alterado.`)}
                      className={`${field} py-1.5 text-xs`}
                    >
                      <option value="user">{ROLE_LABEL.user}</option>
                      <option value="admin">{ROLE_LABEL.admin}</option>
                    </select>
                  </label>
                  <span className="flex flex-wrap gap-2">
                    <button disabled={busy || (me && u.is_active)} title={me ? "Você não pode desativar a própria conta" : undefined}
                      onClick={() => void run(u, () => updateUser(u.id, { is_active: !u.is_active }), u.is_active ? `“${u.username}” desativado.` : `“${u.username}” reativado.`)}
                      className={btn}>
                      {u.is_active ? "Desativar" : "Reativar"}
                    </button>
                    <button disabled={busy} onClick={() => { setResetting(resetting === u.id ? null : u.id); setNewPassword(""); }} className={btn}>
                      Redefinir senha
                    </button>
                    <button disabled={busy || me} title={me ? "Você não pode excluir a própria conta" : undefined}
                      onClick={() => {
                        if (window.confirm(`Excluir o usuário “${u.username}”? Essa ação não pode ser desfeita.`))
                          void run(u, () => deleteUser(u.id), `“${u.username}” excluído.`);
                      }}
                      className={`${btn} text-red-300`}>
                      Excluir
                    </button>
                  </span>
                </div>
                {resetting === u.id && (
                  <form
                    className="mt-2 flex flex-wrap items-end gap-2"
                    onSubmit={(e) => {
                      e.preventDefault();
                      void run(u, async () => { await updateUser(u.id, { password: newPassword }); setResetting(null); setNewPassword(""); }, `Senha de “${u.username}” redefinida.`);
                    }}
                  >
                    <div>
                      <label htmlFor={`rp-${u.id}`} className="mb-1 block text-xs text-zinc-400">Nova senha de {u.username}</label>
                      <input id={`rp-${u.id}`} type="password" autoComplete="new-password" autoFocus value={newPassword} onChange={(e) => setNewPassword(e.target.value)} className={field} />
                    </div>
                    <button type="submit" disabled={busy || newPassword.length < 8} className={btn}>Salvar senha</button>
                    <button type="button" onClick={() => setResetting(null)} className={btn}>Cancelar</button>
                  </form>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
