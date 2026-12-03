"use client";

import { useEffect, useRef, useState } from "react";
import {
  applyMusicBrainzCover,
  formatTime,
  identifyByAcoustId,
  searchMusicBrainz,
  updateMetadata,
  type MetadataPayload,
  type MusicBrainzCandidate,
  type Track,
} from "@/lib/api";

type FieldKey = "titulo" | "artista" | "album" | "numero_faixa" | "genero" | "ano";

const FIELDS: { key: FieldKey; label: string }[] = [
  { key: "titulo", label: "Título" },
  { key: "artista", label: "Artista" },
  { key: "album", label: "Álbum" },
  { key: "numero_faixa", label: "Nº da faixa" },
  { key: "genero", label: "Gênero" },
  { key: "ano", label: "Ano" },
];

function currentValue(t: Track, key: FieldKey): string | number | null {
  switch (key) {
    case "titulo": return t.titulo;
    case "artista": return t.artista_nome;
    case "album": return t.album_titulo;
    case "numero_faixa": return t.numero_faixa;
    case "genero": return t.genero;
    case "ano": return t.ano;
  }
}

/** Só os campos em que a sugestão traz um valor diferente do atual. */
function differences(t: Track, c: MusicBrainzCandidate): FieldKey[] {
  return FIELDS.map((f) => f.key).filter((k) => {
    const suggested = c[k];
    return suggested != null && String(suggested) !== String(currentValue(t, k) ?? "");
  });
}

/** Sugestões do MusicBrainz para uma faixa: o admin escolhe o candidato e quais campos aplicar. */
export default function MusicBrainzDialog({
  track,
  acoustid,
  onClose,
  onChanged,
}: {
  track: Track;
  /** Oferece "Identificar pelo som" (AcoustID) */
  acoustid: boolean;
  onClose: () => void;
  /** Chamado depois de gravar tags (com a faixa atualizada) ou de trocar a capa (sem argumento) */
  onChanged: (track?: Track) => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const [cur, setCur] = useState(track);
  const [candidates, setCandidates] = useState<MusicBrainzCandidate[] | null>(null);
  const [picked, setPicked] = useState<number | null>(null);
  const [chosen, setChosen] = useState<Set<FieldKey>>(new Set());
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [bySound, setBySound] = useState(false);

  useEffect(() => {
    const dialog = ref.current;
    if (dialog && !dialog.open) dialog.showModal();
    const c = new AbortController();
    searchMusicBrainz(track.id, c.signal)
      .then((list) => {
        setCandidates(list);
        if (list.length) pick(0, list, track);
      })
      .catch((e) => !c.signal.aborted && (setError(e instanceof Error ? e.message : "Falha na busca."), setCandidates([])));
    return () => c.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [track.id]);

  function pick(i: number, list: MusicBrainzCandidate[], t: Track) {
    setPicked(i);
    setChosen(new Set(differences(t, list[i])));
    setNotice(null);
    setError(null);
  }

  async function identify() {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const list = await identifyByAcoustId(cur.id);
      setBySound(true);
      setCandidates(list);
      setPicked(null);
      setChosen(new Set());
      if (list.length) pick(0, list, cur);
      else setNotice("O AcoustID não reconheceu essa gravação.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Falha na identificação.");
    } finally {
      setBusy(false);
    }
  }

  const candidate = candidates && picked != null ? candidates[picked] : null;
  const diffs = candidate ? differences(cur, candidate) : [];

  function toggle(k: FieldKey) {
    setChosen((s) => {
      const n = new Set(s);
      if (n.has(k)) n.delete(k);
      else n.add(k);
      return n;
    });
  }

  async function applyFields() {
    if (!candidate || chosen.size === 0) return;
    setBusy(true);
    setError(null);
    try {
      const payload: MetadataPayload = {};
      for (const k of chosen) (payload as Record<string, unknown>)[k] = candidate[k];
      const updated = await updateMetadata(cur.id, payload);
      setCur(updated);
      setChosen(new Set());
      setNotice("Tags gravadas no arquivo.");
      onChanged(updated);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Falha ao gravar.");
    } finally {
      setBusy(false);
    }
  }

  async function applyCover() {
    if (!candidate?.release_id) return;
    setBusy(true);
    setError(null);
    try {
      await applyMusicBrainzCover(cur.id, candidate.release_id);
      setNotice("Capa do álbum atualizada.");
      onChanged();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Falha ao baixar a capa.");
    } finally {
      setBusy(false);
    }
  }

  const btn = "rounded-full px-4 py-2 text-sm transition disabled:opacity-50";

  return (
    <dialog
      ref={ref}
      onClose={onClose}
      onClick={(e) => e.target === ref.current && onClose()}
      aria-labelledby="mb-title"
      className="m-auto max-h-[90dvh] w-[min(42rem,calc(100vw-2rem))] rounded-xl border border-white/10 bg-zinc-900 p-0 text-zinc-100 backdrop:bg-black/70"
    >
      <div className="p-5">
        <h2 id="mb-title" className="text-base font-semibold">Buscar no MusicBrainz</h2>
        <p className="mb-1 truncate text-xs text-zinc-400">
          {cur.titulo} · {cur.artista_nome ?? "Artista Desconhecido"} · {cur.album_titulo ?? "Álbum Desconhecido"}
          {cur.duracao_segundos ? ` · ${formatTime(cur.duracao_segundos)}` : ""}
        </p>
        <p className="mb-4 text-xs text-zinc-500">
          {bySound ? "Resultado da identificação pelo som (AcoustID)." : "Busca por título, artista e álbum."} São sugestões da base aberta
          MusicBrainz: nada é gravado sem você escolher.
        </p>

        {candidates === null && !error && <p className="text-sm text-zinc-400">Buscando…</p>}
        {candidates?.length === 0 && !error && <p className="text-sm text-zinc-400">Nenhum resultado para essa faixa.</p>}

        {candidates && candidates.length > 0 && (
          <ul aria-label="Resultados" className="mb-4 max-h-56 divide-y divide-white/5 overflow-y-auto rounded-lg border border-white/10">
            {candidates.map((c, i) => (
              <li key={c.recording_id}>
                <button
                  onClick={() => pick(i, candidates, cur)}
                  aria-pressed={picked === i}
                  className={`block w-full px-3 py-2 text-left text-sm transition hover:bg-white/5 ${picked === i ? "bg-emerald-400/10" : ""}`}
                >
                  <span className="flex items-baseline justify-between gap-3">
                    <span className="truncate">{c.titulo}</span>
                    <span className="shrink-0 text-xs text-zinc-500">{c.score}%</span>
                  </span>
                  <span className="block truncate text-xs text-zinc-400">
                    {[c.artista, c.album, c.ano].filter(Boolean).join(" · ")}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}

        {candidate && (
          <div className="mb-4">
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-zinc-500">O que mudaria</h3>
            {diffs.length === 0 ? (
              <p className="text-sm text-zinc-400">As tags da faixa já estão iguais a essa sugestão.</p>
            ) : (
              <ul className="space-y-1">
                {diffs.map((k) => (
                  <li key={k}>
                    <label className="flex cursor-pointer items-start gap-2 text-sm">
                      <input type="checkbox" className="mt-1" checked={chosen.has(k)} onChange={() => toggle(k)} />
                      <span>
                        <span className="text-zinc-400">{FIELDS.find((f) => f.key === k)?.label}: </span>
                        <span className="text-zinc-500 line-through">{String(currentValue(cur, k) ?? "vazio")}</span>
                        <span aria-hidden="true"> → </span>
                        <span>{String(candidate[k])}</span>
                      </span>
                    </label>
                  </li>
                ))}
              </ul>
            )}
            {!cur.editavel && diffs.length > 0 && (
              <p className="mt-2 text-xs text-amber-300">Arquivo marcado como não editável: as tags não podem ser gravadas.</p>
            )}
          </div>
        )}

        {error && <p role="alert" className="mb-3 text-sm text-red-400">{error}</p>}
        {notice && <p role="status" className="mb-3 text-sm text-emerald-400">{notice}</p>}

        <div className="flex flex-wrap justify-end gap-2">
          <button onClick={onClose} className={`${btn} border border-white/15 hover:bg-white/10`}>Fechar</button>
          {acoustid && (
            <button onClick={identify} disabled={busy} className={`${btn} border border-white/15 hover:bg-white/10`}>
              Identificar pelo som
            </button>
          )}
          {candidate?.release_id && cur.album_id != null && (
            <button onClick={applyCover} disabled={busy} className={`${btn} border border-white/15 hover:bg-white/10`}>
              Usar a capa deste lançamento
            </button>
          )}
          <button
            onClick={applyFields}
            disabled={busy || chosen.size === 0 || !cur.editavel}
            className={`${btn} bg-emerald-500 font-medium text-zinc-950 hover:bg-emerald-400`}
          >
            Aplicar campos selecionados
          </button>
        </div>
      </div>
    </dialog>
  );
}
