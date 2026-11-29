"use client";

import { useEffect, useRef, useState } from "react";
import { addToPlaylist, createPlaylist, fetchPlaylists, type PlaylistSummary } from "@/lib/playlists";
import type { Track } from "@/lib/api";

type Props = {
  tracks: Track[];
  onClose: () => void;
  /** Chamado depois de gravar, com a frase para o aviso */
  onDone: (text: string) => void;
};

/** Escolhe uma playlist existente (ou cria uma nova) e acrescenta as faixas. */
export default function AddToPlaylistDialog({ tracks, onClose, onDone }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const [lists, setLists] = useState<PlaylistSummary[] | null>(null);
  const [nome, setNome] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const d = ref.current;
    if (d && !d.open) d.showModal();
    const controller = new AbortController();
    fetchPlaylists(controller.signal)
      .then(setLists)
      .catch((e) => {
        if (!controller.signal.aborted) {
          setLists([]);
          setError(e instanceof Error ? e.message : "Falha ao listar as playlists");
        }
      });
    return () => controller.abort();
  }, []);

  async function run(target: () => Promise<{ id: number; nome: string }>) {
    setBusy(true);
    setError(null);
    try {
      const pl = await target();
      const r = await addToPlaylist(pl.id, tracks.map((t) => t.id));
      const dup = r.skipped ? ` (${r.skipped} já estava${r.skipped > 1 ? "m" : ""} lá)` : "";
      onDone(`${r.added} faixa(s) adicionada(s) a “${pl.nome}”${dup}.`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Falha ao adicionar à playlist");
      setBusy(false);
    }
  }

  const label = tracks.length === 1 ? `“${tracks[0].titulo}”` : `${tracks.length} faixas`;

  return (
    <dialog
      ref={ref}
      onClose={onClose}
      onClick={(e) => e.target === ref.current && onClose()}
      aria-labelledby="addpl-title"
      className="m-auto w-[min(26rem,calc(100vw-2rem))] rounded-xl border border-white/10 bg-zinc-900 p-5 text-zinc-100 backdrop:bg-black/70"
    >
      <h2 id="addpl-title" className="text-base font-semibold">
        Adicionar à playlist
      </h2>
      <p className="mt-1 truncate text-xs text-zinc-400">{label}</p>

      <ul className="mt-3 max-h-56 overflow-y-auto" aria-label="Playlists">
        {lists === null && <li className="py-2 text-sm text-zinc-500">Carregando…</li>}
        {lists?.length === 0 && <li className="py-2 text-sm text-zinc-500">Nenhuma playlist ainda. Crie a primeira abaixo.</li>}
        {lists?.map((p) => (
          <li key={p.id}>
            <button
              disabled={busy}
              onClick={() => run(async () => p)}
              className="flex w-full items-center justify-between gap-3 rounded px-2 py-2 text-left text-sm transition hover:bg-white/10 disabled:opacity-50"
            >
              <span className="truncate">{p.nome}</span>
              <span className="shrink-0 text-xs text-zinc-500">{p.total_faixas} faixa(s)</span>
            </button>
          </li>
        ))}
      </ul>

      <form
        className="mt-3 flex gap-2 border-t border-white/10 pt-3"
        onSubmit={(e) => {
          e.preventDefault();
          if (nome.trim()) void run(() => createPlaylist(nome));
        }}
      >
        <label htmlFor="addpl-nova" className="sr-only">
          Nome da nova playlist
        </label>
        <input
          id="addpl-nova"
          value={nome}
          onChange={(e) => setNome(e.target.value)}
          maxLength={200}
          placeholder="Nova playlist…"
          className="min-w-0 flex-1 rounded-md border border-white/15 bg-zinc-950 px-3 py-2 text-sm outline-none focus:border-emerald-400"
        />
        <button
          type="submit"
          disabled={busy || !nome.trim()}
          className="rounded-full bg-emerald-400 px-4 py-2 text-sm font-medium text-zinc-950 transition hover:bg-emerald-300 disabled:opacity-50"
        >
          Criar e adicionar
        </button>
      </form>

      {error && (
        <p className="mt-3 rounded-md border border-red-400/30 bg-red-400/10 p-2 text-sm text-red-300" role="alert">
          {error}
        </p>
      )}
      <div className="mt-4 flex justify-end">
        <button type="button" onClick={onClose} className="rounded-full border border-white/15 px-4 py-2 text-sm transition hover:bg-white/10">
          Cancelar
        </button>
      </div>
    </dialog>
  );
}
