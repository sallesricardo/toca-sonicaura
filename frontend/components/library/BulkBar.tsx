"use client";

import { control } from "./styles";

type Props = {
  chosen: unknown[];
  /** Progresso de uma ação em andamento (mover para a lixeira) */
  progress: { done: number; total: number } | null;
  /** Faixas carregadas na tela e total do filtro atual */
  loadedCount: number;
  total: number;
  selectingAll: boolean;
  onSelectLoaded: () => void;
  onSelectAll: () => void;
  onPlayNext: () => void;
  onEnqueue: () => void;
  onAddToPlaylist: () => void;
  onEdit: () => void;
  /** Só administradores atribuem licença */
  canManage: boolean;
  onLicense: () => void;
  onTrash: () => void;
  onCancel: () => void;
};

/** Barra de ações em massa do modo "Selecionar". */
export default function BulkBar(p: Props) {
  return (
      <div className="sticky top-0 z-10 mb-2 flex flex-wrap items-center gap-2 rounded-lg border border-white/10 bg-zinc-900/95 px-3 py-2 text-sm backdrop-blur" role="toolbar" aria-label="Ações em massa">
        <span className="mr-auto" aria-live="polite">
          {p.progress
            ? `Movendo ${p.progress.done}/${p.progress.total}…`
            : `${p.chosen.length} selecionada(s)`}
        </span>
        {p.progress && (
          <progress value={p.progress.done} max={p.progress.total} className="h-1.5 w-32 accent-emerald-400" aria-label="Progresso" />
        )}
        <button
          disabled={!!p.progress}
          onClick={p.onSelectLoaded}
          className="text-xs underline text-zinc-300 disabled:opacity-40"
        >
          Selecionar carregadas
        </button>
        {p.total > p.loadedCount && (
          <button
            disabled={!!p.progress || p.selectingAll}
            onClick={p.onSelectAll}
            className="text-xs underline text-zinc-300 disabled:opacity-40"
          >
            {p.selectingAll ? "Selecionando…" : `Selecionar todas (${p.total})`}
          </button>
        )}
        <button disabled={!p.chosen.length || !!p.progress} onClick={p.onPlayNext} className={`${control} disabled:opacity-40`}>
          Tocar a seguir
        </button>
        <button disabled={!p.chosen.length || !!p.progress} onClick={p.onEnqueue} className={`${control} disabled:opacity-40`}>
          Adicionar à fila
        </button>
        <button disabled={!p.chosen.length || !!p.progress} onClick={p.onAddToPlaylist} className={`${control} disabled:opacity-40`}>
          Adicionar à playlist
        </button>
        <button disabled={!p.chosen.length || !!p.progress} onClick={p.onEdit} className={`${control} disabled:opacity-40`}>
          Editar metadados
        </button>
        {p.canManage && (
          <button disabled={!p.chosen.length || !!p.progress} onClick={p.onLicense} className={`${control} disabled:opacity-40`}>
            Licença…
          </button>
        )}
        <button disabled={!p.chosen.length || !!p.progress} onClick={p.onTrash} className={`${control} text-red-300 disabled:opacity-40`}>
          Mover para a lixeira
        </button>
        <button disabled={!!p.progress} onClick={p.onCancel} className="text-xs text-zinc-400 hover:text-white disabled:opacity-40">
          Cancelar
        </button>
      </div>
  );
}
