"use client";

import { useCallback, useEffect, useState } from "react";
import { createLicense, deleteLicense, fetchLicenses, safeHref, updateLicense, type License } from "@/lib/licenses";

const field = "w-full rounded-md border border-white/15 bg-zinc-950 px-3 py-2 text-sm outline-none focus:border-emerald-400";
const btn = "rounded-full border border-white/15 px-3 py-1.5 text-xs transition hover:bg-white/10 disabled:opacity-40";
const EMPTY = { codigo: "", nome: "", url: "", texto_exibicao: "" };

/** Cadastro das licenças (administradores): nome, link da licença e o texto que deve ser exibido. */
export default function Licenses({ active, onNotice }: { active: boolean; onNotice: (kind: "ok" | "error", text: string) => void }) {
  const [items, setItems] = useState<License[] | null>(null);
  const [form, setForm] = useState(EMPTY);
  const [editing, setEditing] = useState<License | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async (signal?: AbortSignal) => {
    try {
      setItems(await fetchLicenses(signal));
    } catch (e) {
      if (!signal?.aborted) onNotice("error", e instanceof Error ? e.message : "Falha ao carregar as licenças.");
    }
  }, [onNotice]);

  useEffect(() => {
    if (!active) return;
    const c = new AbortController();
    void Promise.resolve().then(() => load(c.signal));
    return () => c.abort();
  }, [active, load]);

  /** Executa e avisa o resultado; devolve se deu certo (o formulário só limpa nesse caso). */
  async function run(action: () => Promise<unknown>, okText: string): Promise<boolean> {
    setBusy(true);
    try {
      await action();
      onNotice("ok", okText);
      await load();
      return true;
    } catch (e) {
      onNotice("error", e instanceof Error ? e.message : "Algo deu errado.");
      return false;
    } finally {
      setBusy(false);
    }
  }

  function startEdit(l: License) {
    setEditing(l);
    setForm({ codigo: l.codigo, nome: l.nome, url: l.url ?? "", texto_exibicao: l.texto_exibicao ?? "" });
  }

  function reset() {
    setEditing(null);
    setForm(EMPTY);
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const payload = { nome: form.nome.trim(), url: form.url.trim() || null, texto_exibicao: form.texto_exibicao.trim() || null };
    const ok = editing
      ? await run(() => updateLicense(editing.id, payload), `Licença “${editing.codigo}” salva.`)
      : await run(() => createLicense({ codigo: form.codigo.trim(), ...payload }), `Licença “${form.codigo.trim()}” criada.`);
    if (ok) reset();
  }

  return (
    <div className="mx-auto max-w-5xl px-4 py-4">
      <p className="mb-4 text-xs text-zinc-500">
        Licenças que podem ser atribuídas às faixas. O <strong>texto de exibição</strong> é o que deve aparecer junto da obra
        (por exemplo, “Licenciada sob CC BY 4.0”); o link leva ao texto da licença.
      </p>

      <form onSubmit={submit} aria-label={editing ? "Editar licença" : "Nova licença"} className="mb-5 grid gap-2 sm:grid-cols-2">
        <div>
          <label htmlFor="lc-code" className="mb-1 block text-xs text-zinc-400">Código</label>
          <input id="lc-code" className={field} value={form.codigo} maxLength={50} disabled={!!editing}
            placeholder="CC-BY-4.0" onChange={(e) => setForm({ ...form, codigo: e.target.value })} />
        </div>
        <div>
          <label htmlFor="lc-name" className="mb-1 block text-xs text-zinc-400">Nome</label>
          <input id="lc-name" className={field} value={form.nome} maxLength={200} onChange={(e) => setForm({ ...form, nome: e.target.value })} />
        </div>
        <div>
          <label htmlFor="lc-url" className="mb-1 block text-xs text-zinc-400">Link da licença</label>
          <input id="lc-url" className={field} type="url" inputMode="url" value={form.url} maxLength={1000}
            placeholder="https://…" onChange={(e) => setForm({ ...form, url: e.target.value })} />
        </div>
        <div>
          <label htmlFor="lc-text" className="mb-1 block text-xs text-zinc-400">Texto de exibição</label>
          <input id="lc-text" className={field} value={form.texto_exibicao} maxLength={2000}
            onChange={(e) => setForm({ ...form, texto_exibicao: e.target.value })} />
        </div>
        <div className="flex gap-2 sm:col-span-2">
          <button type="submit" disabled={busy || !form.nome.trim() || (!editing && !form.codigo.trim())}
            className="rounded-full bg-emerald-400 px-4 py-2 text-sm font-medium text-zinc-950 hover:bg-emerald-300 disabled:opacity-50">
            {editing ? "Salvar licença" : "Criar licença"}
          </button>
          {editing && <button type="button" onClick={reset} className={btn}>Cancelar</button>}
        </div>
      </form>

      {items === null ? (
        <p className="py-6 text-center text-sm text-zinc-500">Carregando…</p>
      ) : (
        <ul aria-label="Licenças" className="divide-y divide-white/5">
          {items.map((l) => (
            <li key={l.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 py-3">
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-medium">{l.codigo} <span className="font-normal text-zinc-400">— {l.nome}</span></span>
                <span className="block truncate text-xs text-zinc-500">
                  {l.texto_exibicao ?? "sem texto de exibição"} · {l.em_uso} faixa(s)
                  {safeHref(l.url) && (
                    <>
                      {" · "}
                      <a href={safeHref(l.url)!} target="_blank" rel="noopener noreferrer" className="text-emerald-400 hover:underline">ver licença</a>
                    </>
                  )}
                </span>
              </span>
              <button className={btn} disabled={busy} onClick={() => startEdit(l)} aria-label={`Editar ${l.codigo}`}>Editar</button>
              <button className={`${btn} hover:text-red-300`} disabled={busy || l.em_uso > 0} aria-label={`Excluir ${l.codigo}`}
                title={l.em_uso > 0 ? "Em uso por faixas" : undefined}
                onClick={() => void run(() => deleteLicense(l.id), `Licença “${l.codigo}” excluída.`)}>Excluir</button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
