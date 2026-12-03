"use client";

import { useEffect, useRef, useState } from "react";
import { bulkUpdateLicense, fetchLicenses, type License } from "@/lib/licenses";

type Result = { updated: number; failed: { id: number; titulo: string | null; error: string }[] };

const CHUNK = 100; // o backend aceita até 200 por chamada
const field = "w-full rounded-md border border-white/10 bg-white/5 px-3 py-2 text-sm outline-none focus:border-emerald-400/60";

/** Atribui a mesma licença (e/ou a permissão de edição) a várias faixas. Só catálogo; só admin. */
export default function BulkLicenseDialog({ ids, onClose, onDone }: { ids: number[]; onClose: () => void; onDone: (r: Result) => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  const [licenses, setLicenses] = useState<License[]>([]);
  // "keep" = não alterar; "none" = remover a licença; senão, o id da licença
  const [licenseId, setLicenseId] = useState("keep");
  const [editable, setEditable] = useState<"keep" | "yes" | "no">("keep");
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const d = ref.current;
    if (d && !d.open) d.showModal();
    const c = new AbortController();
    fetchLicenses(c.signal)
      .then(setLicenses)
      .catch((e) => !c.signal.aborted && setError(e instanceof Error ? e.message : "Falha ao carregar as licenças."));
    return () => c.abort();
  }, []);

  const nothing = licenseId === "keep" && editable === "keep";

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const patch: { licenca_id?: number | null; editavel?: boolean } = {};
    if (licenseId !== "keep") patch.licenca_id = licenseId === "none" ? null : Number(licenseId);
    if (editable !== "keep") patch.editavel = editable === "yes";
    setRunning(true);
    setError(null);
    const total: Result = { updated: 0, failed: [] };
    try {
      for (let i = 0; i < ids.length; i += CHUNK) {
        const r = await bulkUpdateLicense(ids.slice(i, i + CHUNK), patch);
        total.updated += r.updated;
        total.failed.push(...r.failed);
      }
      onDone(total);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Falha ao aplicar.");
      setRunning(false);
      if (total.updated) onDone(total); // parte já foi aplicada: atualiza a lista
    }
  }

  return (
    <dialog
      ref={ref}
      onClose={onClose}
      onClick={(e) => e.target === ref.current && !running && onClose()}
      aria-labelledby="blic-title"
      className="m-auto w-[min(30rem,calc(100vw-2rem))] rounded-xl border border-white/10 bg-zinc-900 p-0 text-zinc-100 backdrop:bg-black/70"
    >
      <form onSubmit={submit} className="p-5">
        <h2 id="blic-title" className="text-base font-semibold">Licença em massa</h2>
        <p className="mb-4 text-xs text-zinc-400">{ids.length} faixa(s) selecionada(s). Só o catálogo muda; nenhum arquivo é alterado.</p>
        <div className="grid gap-3">
          <div>
            <label htmlFor="blic-select" className="mb-1 block text-xs text-zinc-400">Licença</label>
            <select id="blic-select" className={field} value={licenseId} onChange={(e) => setLicenseId(e.target.value)}>
              <option value="keep">Não alterar</option>
              <option value="none">Remover a licença</option>
              {licenses.map((l) => (
                <option key={l.id} value={l.id}>{l.codigo} — {l.nome}</option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="blic-edit" className="mb-1 block text-xs text-zinc-400">Edição dos metadados</label>
            <select id="blic-edit" className={field} value={editable} onChange={(e) => setEditable(e.target.value as typeof editable)}>
              <option value="keep">Não alterar</option>
              <option value="yes">Permitir editar</option>
              <option value="no">Bloquear edição</option>
            </select>
          </div>
        </div>
        {error && <p role="alert" className="mt-3 text-sm text-red-300">{error}</p>}
        <div className="mt-5 flex justify-end gap-2">
          <button type="button" onClick={onClose} disabled={running} className="rounded-full border border-white/15 px-4 py-2 text-sm hover:bg-white/10 disabled:opacity-50">Cancelar</button>
          <button type="submit" disabled={running || nothing}
            className="rounded-full bg-emerald-400 px-4 py-2 text-sm font-medium text-zinc-950 hover:bg-emerald-300 disabled:opacity-50">
            {running ? "Aplicando…" : "Aplicar"}
          </button>
        </div>
      </form>
    </dialog>
  );
}
