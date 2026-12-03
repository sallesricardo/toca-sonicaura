"use client";

import { useEffect, useState } from "react";
import { creditsText, fetchCredits, type CreditItem } from "@/lib/credits";
import { safeHref } from "@/lib/licenses";

/** Créditos das músicas com licença (Título, Autor, Fonte, Licença): a atribuição que as licenças CC exigem. */
export default function Credits({ active, version }: { active: boolean; version: number }) {
  const [items, setItems] = useState<CreditItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!active) return;
    const c = new AbortController();
    fetchCredits(c.signal)
      .then((list) => {
        setItems(list);
        setError(null);
      })
      .catch((e) => !c.signal.aborted && setError(e instanceof Error ? e.message : "Falha ao carregar."));
    return () => c.abort();
  }, [active, version]);

  function download() {
    if (!items) return;
    const url = URL.createObjectURL(new Blob([creditsText(items)], { type: "text/plain;charset=utf-8" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = "creditos.txt";
    a.click();
    URL.revokeObjectURL(url);
  }

  const link = "text-emerald-400 underline-offset-2 hover:underline";

  return (
    <section aria-labelledby="credits-title" className="mx-auto max-w-3xl">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 id="credits-title" className="text-lg font-semibold">Créditos</h2>
          <p className="text-sm text-zinc-400">Título, autor, fonte e licença das músicas licenciadas.</p>
        </div>
        <button
          onClick={download}
          disabled={!items?.length}
          className="rounded-full border border-white/15 px-4 py-2 text-sm transition hover:bg-white/10 disabled:opacity-50"
        >
          Baixar créditos (.txt)
        </button>
      </div>

      {error && <p role="alert" className="text-sm text-red-400">{error}</p>}
      {!items && !error && <p className="text-sm text-zinc-400">Carregando…</p>}
      {items?.length === 0 && <p className="text-sm text-zinc-400">Nenhuma música tem licença cadastrada ainda.</p>}

      <ul className="space-y-3">
        {items?.map((c) => {
          const source = safeHref(c.fonte);
          const licenseUrl = safeHref(c.licenca.url);
          return (
            <li key={c.track_id} className="rounded-lg border border-white/10 bg-zinc-900/60 p-4">
              <dl className="grid grid-cols-[5rem_1fr] gap-x-3 gap-y-1 text-sm">
                <dt className="text-zinc-500">Título</dt>
                <dd className="font-medium">{c.titulo}</dd>
                <dt className="text-zinc-500">Autor</dt>
                <dd>{c.autor ?? "Desconhecido"}</dd>
                {c.fonte && (
                  <>
                    <dt className="text-zinc-500">Fonte</dt>
                    <dd className="break-all">
                      {source ? <a href={source} target="_blank" rel="noopener noreferrer" className={link}>{c.fonte}</a> : c.fonte}
                    </dd>
                  </>
                )}
                <dt className="text-zinc-500">Licença</dt>
                <dd>
                  {licenseUrl ? (
                    <a href={licenseUrl} target="_blank" rel="noopener noreferrer" className={link}>{c.licenca.nome}</a>
                  ) : (
                    c.licenca.nome
                  )}{" "}
                  <span className="text-zinc-500">({c.licenca.codigo})</span>
                  {c.licenca.texto_exibicao && <span className="mt-1 block text-zinc-400">{c.licenca.texto_exibicao}</span>}
                </dd>
              </dl>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
