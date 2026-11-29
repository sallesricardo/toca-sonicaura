"use client";

import { useEffect, useRef, useState } from "react";
import { bulkUpdateMetadata, type BulkMetadataPayload, type BulkResult } from "@/lib/api";
import SuggestInput from "./SuggestInput";

type Props = {
  ids: number[];
  onClose: () => void;
  /** Chamado quando termina (mesmo com falhas ou cancelado) com o que foi tentado */
  onDone: (attemptedIds: number[], result: BulkResult) => void;
};

const CHUNK = 25; // faixas por requisição: dá para mostrar progresso e cancelar
type Key = "artista" | "album" | "album_artista" | "genero" | "ano";
const LABEL: Record<Key, string> = {
  artista: "Artista",
  album: "Álbum",
  album_artista: "Artista do álbum",
  genero: "Gênero",
  ano: "Ano",
};
const field =
  "w-full rounded-md border border-white/10 bg-white/5 px-3 py-2 text-sm outline-none placeholder:text-zinc-600 focus:border-emerald-400/60 disabled:opacity-40";

export default function BulkEditDialog({ ids, onClose, onDone }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const cancelRef = useRef(false);
  const [on, setOn] = useState<Record<Key, boolean>>({ artista: false, album: false, album_artista: false, genero: false, ano: false });
  const [val, setVal] = useState<Record<Key, string>>({ artista: "", album: "", album_artista: "", genero: "", ano: "" });
  const [step, setStep] = useState<"form" | "confirm" | "running" | "done">("form");
  const [progress, setProgress] = useState(0);
  const [result, setResult] = useState<BulkResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [stopped, setStopped] = useState(false);

  useEffect(() => {
    const d = ref.current;
    if (d && !d.open) d.showModal();
  }, []);

  const keys = (Object.keys(on) as Key[]).filter((k) => on[k]);
  const yearInvalid = on.ano && val.ano.trim() !== "" && !(Number(val.ano) >= 1000 && Number(val.ano) <= 2200);

  function payload(): BulkMetadataPayload {
    const p: BulkMetadataPayload = {};
    for (const k of keys) {
      const v = val[k].trim();
      if (k === "ano") p.ano = v ? Number(v) : null;
      else p[k] = v || null;
    }
    return p;
  }

  async function run() {
    setStep("running");
    setError(null);
    cancelRef.current = false;
    const changes = payload();
    const total: BulkResult = { updated: 0, failed: [] };
    let attempted = 0;
    try {
      for (let i = 0; i < ids.length && !cancelRef.current; i += CHUNK) {
        const part = ids.slice(i, i + CHUNK);
        const r = await bulkUpdateMetadata(part, changes);
        total.updated += r.updated;
        total.failed.push(...r.failed);
        attempted = i + part.length;
        setProgress(attempted);
      }
    } catch (e) {
      // erro do lote inteiro (ex.: scan em andamento, sem login): mostra o que já foi feito
      setError(e instanceof Error ? e.message : "Falha ao salvar.");
    }
    setStopped(cancelRef.current);
    setResult(total);
    setStep("done");
    onDone(ids.slice(0, attempted), total);
  }

  const busy = step === "running";

  return (
    <dialog
      ref={ref}
      onClose={() => !busy && onClose()}
      onCancel={(e) => busy && e.preventDefault()}
      onClick={(e) => e.target === ref.current && !busy && onClose()}
      aria-labelledby="bulk-title"
      className="m-auto w-[min(32rem,calc(100vw-2rem))] rounded-xl border border-white/10 bg-zinc-900 p-5 text-zinc-100 backdrop:bg-black/70"
    >
      <h2 id="bulk-title" className="text-base font-semibold">
        Editar {ids.length} faixa(s)
      </h2>

      {step === "form" && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            setStep("confirm");
          }}
          className="mt-3 space-y-3"
        >
          <p className="text-xs text-zinc-500">
            Marque só o que quer mudar. O valor é aplicado a todas as faixas selecionadas e gravado em cada arquivo. Título e nº da faixa
            ficam como estão.
          </p>
          {(Object.keys(LABEL) as Key[]).map((k) => (
            <div key={k} className="flex items-end gap-3">
              <label className="flex h-9 shrink-0 items-center gap-2 text-xs text-zinc-300">
                <input
                  type="checkbox"
                  checked={on[k]}
                  onChange={(e) => setOn({ ...on, [k]: e.target.checked })}
                  className="h-4 w-4 accent-emerald-400"
                  aria-label={`Alterar ${LABEL[k]}`}
                />
              </label>
              <div className="min-w-0 flex-1">
                {k === "artista" || k === "album" || k === "album_artista" ? (
                  <fieldset disabled={!on[k]} className={on[k] ? "" : "opacity-40"}>
                    <SuggestInput
                      label={LABEL[k]}
                      value={val[k]}
                      onChange={(v) => setVal({ ...val, [k]: v })}
                      tipo={k === "album" ? "album" : "artista"}
                      placeholder={on[k] ? "Vazio = remover a tag" : "Manter como está"}
                    />
                  </fieldset>
                ) : (
                  <>
                    <label htmlFor={`bulk-${k}`} className="mb-1 block text-xs text-zinc-400">
                      {LABEL[k]}
                    </label>
                    <input
                      id={`bulk-${k}`}
                      className={field}
                      disabled={!on[k]}
                      type={k === "ano" ? "number" : "text"}
                      min={k === "ano" ? 1000 : undefined}
                      max={k === "ano" ? 2200 : undefined}
                      value={val[k]}
                      onChange={(e) => setVal({ ...val, [k]: e.target.value })}
                      placeholder={on[k] ? "Vazio = remover a tag" : "Manter como está"}
                    />
                  </>
                )}
              </div>
            </div>
          ))}
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={onClose} className="rounded-full border border-white/15 px-4 py-2 text-sm hover:bg-white/10">
              Cancelar
            </button>
            <button
              type="submit"
              disabled={keys.length === 0 || !!yearInvalid}
              className="rounded-full bg-emerald-400 px-4 py-2 text-sm font-medium text-zinc-950 hover:bg-emerald-300 disabled:opacity-40"
            >
              Revisar
            </button>
          </div>
        </form>
      )}

      {step === "confirm" && (
        <div className="mt-3 space-y-3">
          <p className="text-sm">Isto vai alterar os arquivos de {ids.length} faixa(s):</p>
          <ul className="space-y-1 rounded-md border border-white/10 bg-white/5 p-3 text-sm">
            {keys.map((k) => (
              <li key={k}>
                <span className="text-zinc-400">{LABEL[k]}:</span>{" "}
                {val[k].trim() ? <strong>{val[k].trim()}</strong> : <em className="text-red-300">remover a tag</em>}
              </li>
            ))}
          </ul>
          <p className="text-xs text-zinc-500">As tags são gravadas nos próprios arquivos de áudio; não há como desfazer pelo app.</p>
          <div className="flex justify-end gap-2">
            <button onClick={() => setStep("form")} className="rounded-full border border-white/15 px-4 py-2 text-sm hover:bg-white/10">
              Voltar
            </button>
            <button onClick={run} className="rounded-full bg-emerald-400 px-4 py-2 text-sm font-medium text-zinc-950 hover:bg-emerald-300">
              Aplicar a {ids.length} faixa(s)
            </button>
          </div>
        </div>
      )}

      {step === "running" && (
        <div className="mt-3 space-y-3" role="status" aria-live="polite">
          <p className="text-sm">
            Gravando {progress}/{ids.length}…
          </p>
          <progress value={progress} max={ids.length} className="h-2 w-full accent-emerald-400" aria-label="Progresso" />
          <div className="flex justify-end">
            <button onClick={() => (cancelRef.current = true)} className="rounded-full border border-white/15 px-4 py-2 text-sm hover:bg-white/10">
              Parar após este grupo
            </button>
          </div>
        </div>
      )}

      {step === "done" && result && (
        <div className="mt-3 space-y-3">
          <p className="text-sm">
            {result.updated} faixa(s) atualizada(s)
            {result.failed.length > 0 && <>, <span className="text-red-300">{result.failed.length} com falha</span></>}.
            {stopped && " (interrompido)"}
          </p>
          {error && (
            <p className="rounded-md border border-red-400/30 bg-red-400/10 p-2 text-sm text-red-300" role="alert">
              {error}
            </p>
          )}
          {result.failed.length > 0 && (
            <ul className="max-h-40 space-y-1 overflow-y-auto rounded-md border border-white/10 bg-white/5 p-2 text-xs">
              {result.failed.map((f) => (
                <li key={f.id}>
                  <span className="text-zinc-300">{f.titulo ?? `#${f.id}`}</span> <span className="text-red-300">{f.error}</span>
                </li>
              ))}
            </ul>
          )}
          <div className="flex justify-end">
            <button onClick={onClose} className="rounded-full bg-emerald-400 px-4 py-2 text-sm font-medium text-zinc-950 hover:bg-emerald-300">
              Fechar
            </button>
          </div>
        </div>
      )}
    </dialog>
  );
}
