"use client";

import { useEffect, useRef, useState } from "react";
import { formatBytes } from "@/lib/api";
import {
  cancelExport,
  estimateExport,
  fetchExportInfo,
  fetchExportJob,
  QUALIDADES,
  startExport,
  type ExportInfo,
  type ExportJob,
  type PlaylistDetail,
} from "@/lib/playlists";

const field = "w-full rounded-md border border-white/10 bg-white/5 px-3 py-2 text-sm outline-none focus:border-emerald-400/60";
const btn = "rounded-full border border-white/15 px-3 py-1.5 text-xs transition hover:bg-white/10 disabled:opacity-40";

/** Copia os arquivos de uma playlist para uma subpasta da pasta de exportação do servidor (ex.: um pendrive). */
export default function ExportPlaylistDialog({ playlist, onClose }: { playlist: PlaylistDetail; onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  const [info, setInfo] = useState<ExportInfo | null>(null);
  const [subpasta, setSubpasta] = useState(playlist.nome);
  const [numerar, setNumerar] = useState(true);
  const [m3u, setM3u] = useState(true);
  const [converter, setConverter] = useState(false);
  const [qualidade, setQualidade] = useState("256");
  const [job, setJob] = useState<ExportJob | null>(null);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const d = ref.current;
    if (d && !d.open) d.showModal();
    const c = new AbortController();
    fetchExportInfo(c.signal)
      .then(setInfo)
      .catch((e) => !c.signal.aborted && setError(e instanceof Error ? e.message : "Falha ao carregar."));
    return () => c.abort();
  }, []);

  // acompanha o progresso enquanto a cópia roda no servidor
  const running = job?.state === "running";
  const jobId = job?.id;
  useEffect(() => {
    if (!running || !jobId) return;
    const t = setInterval(() => {
      fetchExportJob(jobId)
        .then(setJob)
        .catch((e) => setError(e instanceof Error ? e.message : "Falha ao consultar a exportação."));
    }, 1000);
    return () => clearInterval(t);
  }, [running, jobId]);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setStarting(true);
    setError(null);
    try {
      setJob(await startExport(playlist.id, { subpasta, numerar, m3u, converter, qualidade }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Falha ao exportar.");
    } finally {
      setStarting(false);
    }
  }

  async function cancel() {
    if (!job) return;
    try {
      await cancelExport(job.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Falha ao cancelar.");
    }
  }

  const est = estimateExport(playlist.itens, converter, qualidade);
  const needed = converter ? est.bytes : playlist.tamanho_total;
  const tooBig = info?.livre_bytes != null && needed > info.livre_bytes;
  const done = job && job.state !== "running";

  return (
    <dialog
      ref={ref}
      onClose={onClose}
      onClick={(e) => e.target === ref.current && !running && onClose()}
      aria-labelledby="expl-title"
      className="m-auto w-[min(34rem,calc(100vw-2rem))] rounded-xl border border-white/10 bg-zinc-900 p-0 text-zinc-100 backdrop:bg-black/70"
    >
      <div className="p-5">
        <h2 id="expl-title" className="text-base font-semibold">Exportar “{playlist.nome}”</h2>

        {!job && (
          <form onSubmit={submit} className="mt-3 grid gap-3">
            <p className="text-xs text-zinc-400">
              Copia os {playlist.total_faixas} arquivo(s) ({formatBytes(playlist.tamanho_total)}) para uma pasta do servidor,
              por exemplo um pendrive. Os originais não são alterados.
            </p>
            {info && (
              <p className="rounded-md bg-white/5 px-3 py-2 text-xs text-zinc-300">
                Pasta de exportação: <code className="break-all">{info.raiz}</code>
                {info.livre_bytes != null && <> · {formatBytes(info.livre_bytes)} livres</>}
                {!info.existe && " · será criada"}
              </p>
            )}
            {tooBig && (
              <p role="alert" className="text-xs text-amber-300">
                A playlist é maior que o espaço livre do destino.
              </p>
            )}
            <div>
              <label htmlFor="expl-sub" className="mb-1 block text-xs text-zinc-400">Subpasta de destino</label>
              <input
                id="expl-sub"
                className={field}
                value={subpasta}
                onChange={(e) => setSubpasta(e.target.value)}
                list="expl-folders"
                maxLength={200}
                autoComplete="off"
              />
              <datalist id="expl-folders">
                {info?.subpastas.map((s) => <option key={s} value={s} />)}
              </datalist>
              <p className="mt-1 text-xs text-zinc-500">Use «/» para subpastas. Arquivos que já estiverem lá (mesmo nome e tamanho) são pulados.</p>
            </div>
            <div className="grid gap-2 rounded-md border border-white/10 p-3">
              <label className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={converter} onChange={(e) => setConverter(e.target.checked)} />
                Converter para MP3 (só o que não é MP3)
              </label>
              {converter && (
                <>
                  <div className="flex items-center gap-2">
                    <label htmlFor="expl-q" className="text-xs text-zinc-400">Qualidade</label>
                    <select id="expl-q" className={`${field} !w-auto`} value={qualidade} onChange={(e) => setQualidade(e.target.value)}>
                      {QUALIDADES.map((q) => <option key={q.valor} value={q.valor}>{q.rotulo}</option>)}
                    </select>
                  </div>
                  <p className="text-xs text-zinc-400" data-testid="export-estimate">
                    {est.convertidas > 0
                      ? `${est.convertidas} faixa(s) serão convertidas; tamanho estimado: ${formatBytes(est.bytes)}.`
                      : "Todas as faixas já são MP3: serão apenas copiadas."}
                    {" "}A conversão é só na cópia: a biblioteca não muda. Demora mais que copiar.
                  </p>
                </>
              )}
            </div>
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={numerar} onChange={(e) => setNumerar(e.target.checked)} />
              Numerar os arquivos na ordem da playlist (01 - Artista - Título)
            </label>
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={m3u} onChange={(e) => setM3u(e.target.checked)} />
              Criar também um arquivo .m3u8 com a ordem
            </label>
            {error && <p role="alert" className="text-sm text-red-400">{error}</p>}
            <div className="flex justify-end gap-2">
              <button type="button" onClick={onClose} className={btn}>Cancelar</button>
              <button type="submit" disabled={starting || !subpasta.trim()} className={`${btn} border-transparent bg-emerald-400 text-zinc-950 hover:bg-emerald-300`}>
                {starting ? "Iniciando…" : "Exportar"}
              </button>
            </div>
          </form>
        )}

        {job && (
          <div className="mt-3 grid gap-3" aria-live="polite">
            <p className="break-all text-xs text-zinc-400">Destino: <code>{job.destino}</code></p>
            <progress
              max={job.total}
              value={job.processed}
              aria-label="Progresso da exportação"
              className="h-2 w-full overflow-hidden rounded [&::-moz-progress-bar]:bg-emerald-400 [&::-webkit-progress-bar]:bg-white/10 [&::-webkit-progress-value]:bg-emerald-400"
            />
            <p className="text-sm" role="status">
              {job.state === "running" && `${job.qualidade ? "Processando" : "Copiando"} ${job.processed}/${job.total}…`}
              {job.state === "completed" && "Exportação concluída."}
              {job.state === "cancelled" && "Exportação cancelada."}
              {job.state === "failed" && "A exportação falhou."}
              {" "}
              <span className="text-zinc-400">
                {job.copiadas} copiada(s) ({formatBytes(job.bytes_copiados)})
                {job.convertidas > 0 && ` · ${job.convertidas} convertida(s) para MP3 ${job.qualidade === "v0" ? "VBR V0" : `${job.qualidade} kbps`}`}
                {job.ignoradas > 0 && ` · ${job.ignoradas} já estava(m) lá`}
                {job.m3u && ` · ${job.m3u}`}
              </span>
            </p>
            {job.state === "running" && job.arquivo_atual && (
              <p className="truncate text-xs text-zinc-500">{job.arquivo_atual}</p>
            )}
            {job.erro_fatal && <p role="alert" className="text-sm text-red-400">{job.erro_fatal}</p>}
            {job.erros.length > 0 && (
              <details className="text-xs text-red-300" open>
                <summary>{job.erros.length} problema(s)</summary>
                <ul className="mt-1 list-disc pl-5">
                  {job.erros.map((m, i) => <li key={i}>{m}</li>)}
                </ul>
              </details>
            )}
            {error && <p role="alert" className="text-sm text-red-400">{error}</p>}
            <div className="flex justify-end gap-2">
              {running && <button onClick={cancel} className={btn}>Cancelar exportação</button>}
              {done && <button onClick={onClose} className={btn}>Fechar</button>}
            </div>
          </div>
        )}
      </div>
    </dialog>
  );
}
