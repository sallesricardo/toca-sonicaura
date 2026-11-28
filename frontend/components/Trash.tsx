"use client";

import { useEffect, useState } from "react";
import {
  fetchTrash,
  formatSize,
  parseServerDate,
  purgeTrashItem,
  restoreTrashItem,
  type TrashItem,
} from "@/lib/api";

type Props = {
  dataVersion: number;
  onChanged: () => void;
  onNotice: (kind: "ok" | "error", text: string) => void;
};

export default function Trash({ dataVersion, onChanged, onNotice }: Props) {
  const [items, setItems] = useState<TrashItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    fetchTrash(controller.signal)
      .then((i) => {
        setItems(i);
        setError(null);
      })
      .catch((e) => {
        if (!controller.signal.aborted)
          setError(e instanceof Error ? e.message : "Falha ao carregar a lixeira.");
      });
    return () => controller.abort();
  }, [dataVersion]);

  async function restore(item: TrashItem) {
    setBusyId(item.id);
    try {
      const r = await restoreTrashItem(item.id);
      onNotice(
        "ok",
        r.renomeado
          ? `“${item.titulo}” restaurada com outro nome, porque o caminho original estava ocupado: ${r.caminho_arquivo}`
          : `“${item.titulo}” restaurada em ${r.caminho_arquivo}`,
      );
      onChanged();
    } catch (e) {
      onNotice("error", e instanceof Error ? e.message : "Falha ao restaurar.");
    } finally {
      setBusyId(null);
    }
  }

  async function purge(item: TrashItem) {
    const ok = window.confirm(
      `Excluir DEFINITIVAMENTE “${item.titulo}”?\n\nO arquivo será apagado do disco e não poderá ser recuperado.`,
    );
    if (!ok) return;
    setBusyId(item.id);
    try {
      await purgeTrashItem(item.id);
      onNotice("ok", `“${item.titulo}” excluída definitivamente.`);
      onChanged();
    } catch (e) {
      onNotice("error", e instanceof Error ? e.message : "Falha ao excluir.");
    } finally {
      setBusyId(null);
    }
  }

  const btn =
    "rounded-full border border-white/15 px-3 py-1 text-xs transition hover:bg-white/10 disabled:opacity-40";

  return (
    <div className="mx-auto max-w-5xl px-4 py-3">
      <p className="mb-3 text-sm text-zinc-400">
        {items
          ? items.length
            ? `${items.length} arquivo(s) na lixeira. Nada aqui foi apagado ainda: restaure ou exclua de vez.`
            : "A lixeira está vazia."
          : "Carregando…"}
      </p>
      {error && (
        <p className="mb-3 rounded-md border border-red-400/30 bg-red-400/10 p-3 text-sm text-red-300" role="alert">
          {error}
        </p>
      )}
      <ul className="space-y-2">
        {items?.map((i) => (
          <li key={i.id} className="rounded-lg border border-white/10 bg-white/[0.03] p-3">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
              <div className="min-w-0 flex-1">
                <p className="flex flex-wrap items-center gap-x-2 text-sm">
                  <span className="truncate font-medium">{i.titulo}</span>
                  <span className="rounded bg-white/10 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-zinc-200">
                    {i.formato ?? "?"}
                  </span>
                  <span className="text-xs text-zinc-500">{formatSize(i.tamanho_bytes)}</span>
                  {!i.arquivo_na_lixeira && (
                    <span className="rounded bg-red-400/15 px-1.5 py-0.5 text-[10px] font-semibold text-red-300">
                      Arquivo ausente da lixeira
                    </span>
                  )}
                </p>
                <p className="truncate text-xs text-zinc-500">
                  {i.artista_nome ?? "Artista Desconhecido"} · {i.album_titulo ?? "Álbum Desconhecido"} · excluída em{" "}
                  {parseServerDate(i.data_exclusao).toLocaleString("pt-BR")}
                </p>
                <p className="truncate font-mono text-[11px] text-zinc-600" title={i.caminho_original}>
                  Origem: {i.caminho_original}
                </p>
              </div>
              <div className="flex gap-2">
                <button
                  className={btn}
                  disabled={busyId === i.id || !i.arquivo_na_lixeira}
                  onClick={() => restore(i)}
                >
                  Restaurar
                </button>
                <button
                  className={`${btn} text-red-300`}
                  disabled={busyId === i.id}
                  onClick={() => purge(i)}
                >
                  Excluir definitivamente
                </button>
              </div>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
