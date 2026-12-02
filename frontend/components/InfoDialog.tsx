"use client";

import { useEffect, useRef, useState } from "react";
import { fetchTrackInfo, formatSize, formatTime, parseServerDate, type Track, type TrackInfo } from "@/lib/api";
import { safeHref } from "@/lib/licenses";
import Cover from "./Cover";

const dt = (iso: string | null) => (iso ? parseServerDate(iso).toLocaleString("pt-BR") : null);
const yesNo = (v: boolean) => (v ? "sim" : "não");

type Row = [label: string, value: React.ReactNode];

function Section({ title, rows }: { title: string; rows: Row[] }) {
  const shown = rows.filter(([, v]) => v !== null && v !== undefined && v !== "");
  if (shown.length === 0) return null;
  return (
    <section className="mb-4">
      <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-zinc-500">{title}</h3>
      <dl className="grid grid-cols-[minmax(7rem,10rem)_1fr] gap-x-3 gap-y-1 text-sm">
        {shown.map(([k, v]) => (
          <div key={k} className="contents">
            <dt className="text-zinc-400">{k}</dt>
            <dd className="min-w-0 break-words text-zinc-100">{v}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

const mono = (s: string | null) => (s ? <span className="font-mono text-xs">{s}</span> : null);

/** Tudo o que o app sabe sobre o arquivo: etiquetas, arquivo, disco, identificação, duplicata, capa e uso. */
export default function InfoDialog({ track, onClose }: { track: Track; onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  const [info, setInfo] = useState<TrackInfo | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    const dialog = ref.current;
    if (dialog && !dialog.open) dialog.showModal();
    const c = new AbortController();
    fetchTrackInfo(track.id, c.signal)
      .then(setInfo)
      .catch((e) => !c.signal.aborted && setError(e instanceof Error ? e.message : "Falha ao carregar."));
    return () => c.abort();
  }, [track.id]);

  async function copyPath() {
    if (!info) return;
    try {
      await navigator.clipboard.writeText(info.arquivo.caminho);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {}
  }

  const i = info;
  return (
    <dialog
      ref={ref}
      onClose={onClose}
      onClick={(e) => e.target === ref.current && onClose()}
      aria-labelledby="info-title"
      className="m-auto max-h-[90dvh] w-[min(36rem,calc(100vw-2rem))] rounded-xl border border-white/10 bg-zinc-900 p-0 text-zinc-100 backdrop:bg-black/70"
    >
      <div className="p-5">
        <div className="mb-4 flex items-center gap-3">
          <Cover albumId={track.album_id} hasCover={track.has_cover} size={56} />
          <div className="min-w-0 flex-1">
            <h2 id="info-title" className="truncate text-base font-semibold">Informações do arquivo</h2>
            <p className="truncate text-xs text-zinc-400">{track.titulo}</p>
          </div>
          <button onClick={onClose} aria-label="Fechar" className="rounded-full px-2 py-1 text-zinc-400 hover:bg-white/10 hover:text-white">✕</button>
        </div>

        {error && <p role="alert" className="text-sm text-red-300">{error}</p>}
        {!i && !error && <p className="py-6 text-center text-sm text-zinc-500">Carregando…</p>}
        {i && (
          <>
            {i.estado.arquivo_ausente || !i.disco.existe ? (
              <p role="status" className="mb-4 rounded-md border border-amber-400/30 bg-amber-400/10 p-2 text-xs text-amber-200">
                O arquivo não está mais no disco no caminho indexado.
              </p>
            ) : i.disco.mudou_desde_o_scan ? (
              <p role="status" className="mb-4 rounded-md border border-amber-400/30 bg-amber-400/10 p-2 text-xs text-amber-200">
                O arquivo mudou no disco desde o último scan; escaneie de novo para atualizar.
              </p>
            ) : null}

            <Section title="Etiquetas" rows={[
              ["Título", i.etiquetas.titulo], ["Artista", i.etiquetas.artista], ["Álbum", i.etiquetas.album],
              ["Artista do álbum", i.etiquetas.artista_do_album], ["Faixa nº", i.etiquetas.numero_faixa],
              ["Gênero", i.etiquetas.genero], ["Ano", i.etiquetas.ano],
            ]} />
            <Section title="Arquivo" rows={[
              ["Nome", i.arquivo.nome],
              ["Pasta", i.arquivo.pasta],
              ["Caminho", (
                <span key="p" className="flex items-start gap-2">
                  <span className="min-w-0 flex-1 font-mono text-xs">{i.arquivo.caminho}</span>
                  <button onClick={copyPath} className="shrink-0 rounded-full border border-white/15 px-2 py-0.5 text-xs hover:bg-white/10">
                    {copied ? "Copiado" : "Copiar"}
                  </button>
                </span>
              )],
              ["Caminho completo", i.arquivo.caminho_completo !== i.arquivo.caminho ? mono(i.arquivo.caminho_completo) : null],
              ["Formato", i.arquivo.formato?.toUpperCase() ?? null],
              ["Duração", i.arquivo.duracao_segundos != null ? formatTime(i.arquivo.duracao_segundos) : null],
              ["Bitrate", i.arquivo.bitrate_kbps != null ? `${i.arquivo.bitrate_kbps} kbps` : null],
              ["Tamanho", i.arquivo.tamanho_bytes != null ? `${formatSize(i.arquivo.tamanho_bytes)} (${i.arquivo.tamanho_bytes.toLocaleString("pt-BR")} bytes)` : null],
              ["Modificado (no scan)", dt(i.arquivo.modificado_em)],
            ]} />
            <Section title="No disco agora" rows={[
              ["Existe", yesNo(i.disco.existe)],
              ["Tamanho", i.disco.tamanho_bytes != null ? formatSize(i.disco.tamanho_bytes) : null],
              ["Modificado", dt(i.disco.modificado_em)],
              ["Taxa de amostragem", i.disco.taxa_amostragem_hz ? `${(i.disco.taxa_amostragem_hz / 1000).toLocaleString("pt-BR")} kHz` : null],
              ["Canais", i.disco.canais],
              ["Bits por amostra", i.disco.bits_por_amostra],
              ["Bitrate lido", i.disco.bitrate_kbps ? `${i.disco.bitrate_kbps} kbps` : null],
            ]} />
            <Section title="Identificação" rows={[
              ["Hash completo", mono(i.identificacao.hash_completo)],
              ["Hash parcial", mono(i.identificacao.hash_parcial)],
              ["Impressão acústica", yesNo(i.identificacao.tem_impressao_acustica)],
            ]} />
            <Section title="Duplicata" rows={i.duplicata.original_id ? [
              ["Duplicata de", i.duplicata.original],
              ["Método", i.duplicata.metodo],
              ["Confiança", i.duplicata.confianca != null ? `${Math.round(i.duplicata.confianca * 100)}%` : null],
              ["Resolvida", yesNo(i.duplicata.resolvida)],
            ] : [["Duplicata", "não é duplicata de outra faixa"]]} />
            <Section title="Capa" rows={[
              ["Tem capa", yesNo(i.capa.tem_capa)], ["Origem", i.capa.origem], ["Arquivo", mono(i.capa.arquivo)],
            ]} />
            <Section title="Licença e origem" rows={[
              ["Editável", yesNo(i.licenca.editavel)],
              ["Licença", i.licenca.codigo ? (
                safeHref(i.licenca.url)
                  ? <a key="l" href={safeHref(i.licenca.url)!} target="_blank" rel="noopener noreferrer" className="text-emerald-400 hover:underline">{i.licenca.nome ?? i.licenca.codigo}</a>
                  : (i.licenca.nome ?? i.licenca.codigo)
              ) : "não informada"],
              ["Texto de exibição", i.licenca.texto_exibicao],
              ["Baixada de", i.licenca.url_origem ? (
                safeHref(i.licenca.url_origem)
                  ? <a key="o" href={safeHref(i.licenca.url_origem)!} target="_blank" rel="noopener noreferrer" className="break-all text-emerald-400 hover:underline">{i.licenca.url_origem}</a>
                  : i.licenca.url_origem
              ) : null],
              ["Declarado no arquivo", i.licenca.arquivo ? (
                <span key="a" className="break-words">
                  {i.licenca.arquivo.texto}
                  {i.licenca.arquivo.situacao === "diferente" && (
                    <span className="mt-1 block text-amber-300">
                      Atenção: o arquivo cita outra licença
                      {i.licenca.arquivo.licenca_codigo ? ` (${i.licenca.arquivo.licenca_codigo})` : ""}
                      ; a licença cadastrada acima foi mantida.
                    </span>
                  )}
                  {i.licenca.arquivo.situacao === "igual" && <span className="mt-1 block text-zinc-500">Confere com a licença cadastrada.</span>}
                </span>
              ) : null],
            ]} />
            <Section title="Uso" rows={[
              ["Favorita", i.uso.favorita === null ? null : yesNo(i.uso.favorita)],
              ["Playlists", i.uso.playlists.length ? i.uso.playlists.map((p) => p.nome).join(", ") : "nenhuma"],
              ["Vezes que começou a tocar", i.uso.reproducoes.total],
              ["Última vez", dt(i.uso.reproducoes.ultima)],
            ]} />
            <Section title="Registro" rows={[
              ["Adicionada em", dt(i.registro.adicionada_em)], ["Atualizada em", dt(i.registro.atualizada_em)],
              ["ID", i.id],
            ]} />
          </>
        )}
      </div>
    </dialog>
  );
}
