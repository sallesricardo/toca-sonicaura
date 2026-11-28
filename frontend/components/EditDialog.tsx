"use client";

import { useEffect, useRef, useState } from "react";
import { updateMetadata, type MetadataPayload, type Track } from "@/lib/api";
import Cover from "./Cover";
import SuggestInput from "./SuggestInput";

type Props = {
  track: Track;
  onClose: () => void;
  onSaved: (track: Track) => void;
};

const UNKNOWN_ARTIST = "Artista Desconhecido";
const UNKNOWN_ALBUM = "Álbum Desconhecido";

const field =
  "w-full rounded-md border border-white/10 bg-white/5 px-3 py-2 text-sm outline-none placeholder:text-zinc-600 focus:border-emerald-400/60";

export default function EditDialog({ track, onClose, onSaved }: Props) {
  const ref = useRef<HTMLDialogElement>(null);

  // Valores iniciais: "Desconhecido" é só um fallback de exibição, não uma tag real
  const [init] = useState(() => ({
    titulo: track.titulo,
    artista: track.artista_nome && track.artista_nome !== UNKNOWN_ARTIST ? track.artista_nome : "",
    album: track.album_titulo && track.album_titulo !== UNKNOWN_ALBUM ? track.album_titulo : "",
    album_artista:
      track.album_artista_nome && track.album_artista_nome !== track.artista_nome
        ? track.album_artista_nome
        : "",
    numero_faixa: track.numero_faixa != null ? String(track.numero_faixa) : "",
    genero: track.genero ?? "",
    ano: track.ano != null ? String(track.ano) : "",
  }));
  const [form, setForm] = useState(init);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const dialog = ref.current;
    if (dialog && !dialog.open) dialog.showModal();
  }, []);

  const set = (k: keyof typeof form) => (v: string) => setForm((f) => ({ ...f, [k]: v }));

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const payload: MetadataPayload = {};
    const text = ["titulo", "artista", "album", "album_artista", "genero"] as const;
    for (const k of text) {
      if (form[k].trim() !== init[k].trim()) payload[k] = form[k].trim() || null;
    }
    for (const k of ["numero_faixa", "ano"] as const) {
      if (form[k].trim() !== init[k].trim()) payload[k] = form[k].trim() ? Number(form[k]) : null;
    }
    if (Object.keys(payload).length === 0) {
      onClose();
      return;
    }
    setSaving(true);
    setError(null);
    try {
      onSaved(await updateMetadata(track.id, payload));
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
      aria-labelledby="edit-title"
      className="m-auto w-[min(34rem,calc(100vw-2rem))] rounded-xl border border-white/10 bg-zinc-900 p-0 text-zinc-100 backdrop:bg-black/70"
    >
      <form onSubmit={submit} className="p-5">
        <div className="mb-4 flex items-center gap-3">
          <Cover albumId={track.album_id} hasCover={track.has_cover} size={56} />
          <div className="min-w-0">
            <h2 id="edit-title" className="text-base font-semibold">
              Editar metadados
            </h2>
            <p className="truncate font-mono text-[11px] text-zinc-500" title={track.caminho_arquivo}>
              {track.caminho_arquivo}
            </p>
          </div>
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <label htmlFor="ed-titulo" className="mb-1 block text-xs text-zinc-400">
              Título
            </label>
            <input
              id="ed-titulo"
              className={field}
              value={form.titulo}
              onChange={(e) => set("titulo")(e.target.value)}
              placeholder="Vazio = nome do arquivo"
              maxLength={255}
            />
          </div>
          <SuggestInput label="Artista" value={form.artista} onChange={set("artista")} tipo="artista" placeholder="Artista Desconhecido" />
          <SuggestInput label="Álbum" value={form.album} onChange={set("album")} tipo="album" placeholder="Álbum Desconhecido" />
          <SuggestInput label="Artista do álbum" value={form.album_artista} onChange={set("album_artista")} tipo="artista" placeholder="Igual ao artista" />
          <div>
            <label htmlFor="ed-genero" className="mb-1 block text-xs text-zinc-400">
              Gênero
            </label>
            <input id="ed-genero" className={field} value={form.genero} onChange={(e) => set("genero")(e.target.value)} maxLength={100} />
          </div>
          <div>
            <label htmlFor="ed-faixa" className="mb-1 block text-xs text-zinc-400">
              Nº da faixa
            </label>
            <input id="ed-faixa" type="number" min={1} max={9999} className={field} value={form.numero_faixa} onChange={(e) => set("numero_faixa")(e.target.value)} />
          </div>
          <div>
            <label htmlFor="ed-ano" className="mb-1 block text-xs text-zinc-400">
              Ano
            </label>
            <input id="ed-ano" type="number" min={1000} max={2200} className={field} value={form.ano} onChange={(e) => set("ano")(e.target.value)} />
          </div>
        </div>

        <p className="mt-3 text-xs text-zinc-500">
          As alterações são gravadas no próprio arquivo de áudio. Campos vazios removem a tag.
        </p>
        {error && (
          <p className="mt-3 rounded-md border border-red-400/30 bg-red-400/10 p-2 text-sm text-red-300" role="alert">
            {error}
          </p>
        )}

        <div className="mt-4 flex justify-end gap-2">
          <button type="button" onClick={onClose} className="rounded-full border border-white/15 px-4 py-2 text-sm transition hover:bg-white/10">
            Cancelar
          </button>
          <button type="submit" disabled={saving} className="rounded-full bg-emerald-400 px-4 py-2 text-sm font-medium text-zinc-950 transition hover:bg-emerald-300 disabled:opacity-50">
            {saving ? "Salvando…" : "Salvar"}
          </button>
        </div>
      </form>
    </dialog>
  );
}
