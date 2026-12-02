"use client";

import { useEffect, useRef, useState } from "react";
import type { Track } from "@/lib/api";
import { fetchLicenses, safeHref, updateTrackLicense, type License } from "@/lib/licenses";

const field = "w-full rounded-md border border-white/10 bg-white/5 px-3 py-2 text-sm outline-none placeholder:text-zinc-600 focus:border-emerald-400/60";

/** Licença, origem e "editável" de uma faixa (dados do catálogo; nada é gravado no arquivo de áudio). */
export default function LicenseDialog({ track, onClose, onSaved }: { track: Track; onClose: () => void; onSaved: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  const [licenses, setLicenses] = useState<License[]>([]);
  const [licenseId, setLicenseId] = useState<string>(track.licenca_id != null ? String(track.licenca_id) : "");
  const [source, setSource] = useState(track.url_origem ?? "");
  const [editable, setEditable] = useState(track.editavel);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const dialog = ref.current;
    if (dialog && !dialog.open) dialog.showModal();
    const c = new AbortController();
    fetchLicenses(c.signal)
      .then(setLicenses)
      .catch((e) => !c.signal.aborted && setError(e instanceof Error ? e.message : "Falha ao carregar as licenças."));
    return () => c.abort();
  }, []);

  const chosen = licenses.find((l) => String(l.id) === licenseId);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      await updateTrackLicense(track.id, {
        licenca_id: licenseId ? Number(licenseId) : null,
        url_origem: source.trim() || null,
        editavel: editable,
      });
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Falha ao salvar.");
      setSaving(false);
    }
  }

  return (
    <dialog
      ref={ref}
      onClose={onClose}
      onClick={(e) => e.target === ref.current && onClose()}
      aria-labelledby="lic-title"
      className="m-auto w-[min(32rem,calc(100vw-2rem))] rounded-xl border border-white/10 bg-zinc-900 p-0 text-zinc-100 backdrop:bg-black/70"
    >
      <form onSubmit={submit} className="p-5">
        <h2 id="lic-title" className="text-base font-semibold">Licença e origem</h2>
        <p className="mb-4 truncate text-xs text-zinc-400">{track.titulo}</p>

        <div className="grid gap-3">
          <div>
            <label htmlFor="lic-select" className="mb-1 block text-xs text-zinc-400">Licença</label>
            <select id="lic-select" className={field} value={licenseId} onChange={(e) => setLicenseId(e.target.value)}>
              <option value="">Sem licença informada</option>
              {licenses.map((l) => (
                <option key={l.id} value={l.id}>{l.codigo} — {l.nome}</option>
              ))}
            </select>
            {chosen?.texto_exibicao && <p className="mt-1 text-xs text-zinc-500">Texto exibido: “{chosen.texto_exibicao}”</p>}
            {safeHref(chosen?.url) && (
              <a href={safeHref(chosen?.url)!} target="_blank" rel="noopener noreferrer" className="text-xs text-emerald-400 hover:underline">
                Ver a licença
              </a>
            )}
          </div>
          <div>
            <label htmlFor="lic-source" className="mb-1 block text-xs text-zinc-400">Link de onde foi baixada</label>
            <input id="lic-source" className={field} type="url" inputMode="url" value={source} maxLength={1000}
              placeholder="https://…" onChange={(e) => setSource(e.target.value)} />
          </div>
          <label className="flex items-start gap-2 text-sm">
            <input type="checkbox" checked={editable} onChange={(e) => setEditable(e.target.checked)} className="mt-0.5 h-4 w-4 accent-emerald-400" />
            <span>
              Permitir editar os metadados deste arquivo
              <span className="block text-xs text-zinc-500">
                Desmarque para obras de terceiros que não admitem alterações (o app não grava mais as tags dele).
              </span>
            </span>
          </label>
        </div>

        {error && <p role="alert" className="mt-3 text-sm text-red-300">{error}</p>}
        <div className="mt-5 flex justify-end gap-2">
          <button type="button" onClick={onClose} className="rounded-full border border-white/15 px-4 py-2 text-sm hover:bg-white/10">Cancelar</button>
          <button type="submit" disabled={saving}
            className="rounded-full bg-emerald-400 px-4 py-2 text-sm font-medium text-zinc-950 hover:bg-emerald-300 disabled:opacity-50">
            {saving ? "Salvando…" : "Salvar"}
          </button>
        </div>
      </form>
    </dialog>
  );
}
