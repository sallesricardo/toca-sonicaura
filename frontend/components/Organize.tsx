"use client";

import { useState } from "react";
import { DEFAULT_TEMPLATE, organize, type OrganizeResult } from "@/lib/api";

type Props = {
  busy: boolean; // um scan está rodando
  onChanged: () => void;
  onNotice: (kind: "ok" | "error", text: string) => void;
};

const SHOW_LIMIT = 300;

export default function Organize({ busy, onChanged, onNotice }: Props) {
  const [template, setTemplate] = useState(DEFAULT_TEMPLATE);
  const [preview, setPreview] = useState<OrganizeResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // A execução só vale para exatamente o que foi pré-visualizado
  const fresh = preview != null && preview.template === template;
  const canRun = fresh && preview.to_move > 0 && !busy && !loading;

  async function runPreview() {
    setLoading(true);
    setError(null);
    try {
      setPreview(await organize(template));
    } catch (e) {
      setPreview(null);
      setError(e instanceof Error ? e.message : "Falha ao pré-visualizar.");
    } finally {
      setLoading(false);
    }
  }

  async function run() {
    if (!preview) return;
    const ok = window.confirm(
      `Mover ${preview.to_move} arquivo(s) de lugar?\n\n` +
        (preview.conflicts ? `${preview.conflicts} em conflito serão mantidos onde estão.\n` : "") +
        "Nenhum arquivo é sobrescrito. Se algo falhar, tudo é desfeito.",
    );
    if (!ok) return;
    setLoading(true);
    setError(null);
    try {
      const r = await organize(template, preview.plan_hash);
      onNotice("ok", `Organização concluída: ${r.moved} arquivo(s) movido(s).`);
      setPreview(null);
      onChanged();
    } catch (e) {
      const msg = e instanceof Error ? e.message : "Falha ao organizar.";
      setError(msg);
      setPreview(null); // o plano pode ter ficado inválido: exige nova pré-visualização
    } finally {
      setLoading(false);
    }
  }

  const btn =
    "rounded-full border border-white/15 px-4 py-2 text-sm transition hover:bg-white/10 disabled:opacity-40";

  return (
    <div className="mx-auto max-w-5xl px-4 py-3">
      <label htmlFor="org-template" className="mb-1 block text-xs text-zinc-400">
        Regra de pastas e nomes
      </label>
      <input
        id="org-template"
        value={template}
        onChange={(e) => setTemplate(e.target.value)}
        spellCheck={false}
        className="w-full rounded-md border border-white/10 bg-white/5 px-3 py-2 font-mono text-sm outline-none focus:border-emerald-400/60"
      />
      <p className="mt-1 text-xs text-zinc-500">
        Campos: {"{Artista}"} (do álbum) {"{ArtistaFaixa}"} {"{Álbum}"} {"{Número}"} {"{Título}"} {"{Ano}"} {"{Gênero}"}{" "}
        {"{ext}"}. Use “/” para separar pastas; termine com “.{"{ext}"}”.
      </p>

      <div className="mt-3 flex flex-wrap gap-2">
        <button className={btn} onClick={runPreview} disabled={loading || busy}>
          {loading && !preview ? "Calculando…" : "Pré-visualizar"}
        </button>
        <button
          className="rounded-full bg-emerald-400 px-4 py-2 text-sm font-medium text-zinc-950 transition hover:bg-emerald-300 disabled:opacity-40"
          onClick={run}
          disabled={!canRun}
          title={fresh ? "" : "Pré-visualize antes de executar"}
        >
          Executar organização
        </button>
      </div>
      {busy && <p className="mt-2 text-xs text-amber-300">Aguarde o scan terminar para organizar.</p>}

      {error && (
        <p className="mt-3 rounded-md border border-red-400/30 bg-red-400/10 p-3 text-sm text-red-300" role="alert">
          {error}
        </p>
      )}

      {preview && (
        <section className="mt-4" aria-label="Pré-visualização">
          {!fresh && (
            <p className="mb-2 text-xs text-amber-300">
              A regra mudou desde a pré-visualização: gere uma nova para poder executar.
            </p>
          )}
          <p className="mb-2 text-sm text-zinc-300">
            {preview.to_move} a mover · {preview.unchanged} já no lugar · {preview.conflicts} em conflito
            {preview.external ? ` · ${preview.external} fora da biblioteca (ignoradas)` : ""} · {preview.total} no total
          </p>
          {preview.moves.length === 0 ? (
            <p className="p-4 text-center text-sm text-zinc-500">Nada a fazer: tudo já está organizado.</p>
          ) : (
            <ul className="max-h-[50vh] space-y-1 overflow-y-auto rounded-lg border border-white/10 p-2">
              {preview.moves.slice(0, SHOW_LIMIT).map((m) => (
                <li
                  key={m.track_id}
                  className={`rounded px-2 py-1.5 text-xs ${m.status === "conflict" ? "bg-amber-400/10" : "hover:bg-white/5"}`}
                >
                  <p className="truncate font-mono text-zinc-500" title={m.de}>
                    {m.de}
                  </p>
                  <p className={`truncate font-mono ${m.status === "conflict" ? "text-amber-300" : "text-emerald-300"}`} title={m.para}>
                    → {m.para}
                  </p>
                  {m.motivo && <p className="text-amber-300">⚠ {m.motivo}</p>}
                </li>
              ))}
              {preview.moves.length > SHOW_LIMIT && (
                <li className="px-2 py-1 text-xs text-zinc-500">
                  … e mais {preview.moves.length - SHOW_LIMIT} (todas serão processadas).
                </li>
              )}
            </ul>
          )}
        </section>
      )}
    </div>
  );
}
