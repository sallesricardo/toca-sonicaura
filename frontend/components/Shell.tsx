"use client";

import { useCallback, useState } from "react";
import { useScan } from "@/lib/useScan";
import { deleteTrack, type Track } from "@/lib/api";
import Duplicates from "./Duplicates";
import EditDialog from "./EditDialog";
import Library from "./Library";
import Organize from "./Organize";
import Player from "./Player";
import ScanBar from "./ScanBar";
import TrashView from "./Trash";

type Tab = "library" | "duplicates" | "trash" | "organize";
type Notice = { kind: "ok" | "error"; text: string };

export default function Shell() {
  const [tab, setTab] = useState<Tab>("library");
  const { scan, running, error, showResult, dataVersion, bump, start } = useScan();

  // Fila de reprodução: um "retrato" da lista no momento em que se deu play.
  // Assim a faixa continua tocando mesmo que a busca ou a aba mudem.
  const [queue, setQueue] = useState<Track[]>([]);
  const [current, setCurrent] = useState<Track | null>(null);
  const [playing, setPlaying] = useState(false);
  const [editing, setEditing] = useState<Track | null>(null);
  const [notice, setNotice] = useState<Notice | null>(null);
  const notify = useCallback((kind: Notice["kind"], text: string) => setNotice({ kind, text }), []);

  async function trashTrack(t: Track) {
    const ok = window.confirm(
      `Mover “${t.titulo}” para a lixeira?\n\nO arquivo não é apagado: dá para restaurar na aba Lixeira.`,
    );
    if (!ok) return;
    try {
      await deleteTrack(t.id);
      notify("ok", `“${t.titulo}” foi para a lixeira.`);
      bump();
    } catch (e) {
      notify("error", e instanceof Error ? e.message : "Falha ao mover para a lixeira.");
    }
  }

  // Faixa salva: atualiza o que está na fila/tocando (sem reiniciar) e recarrega as listas
  const saved = useCallback(
    (t: Track) => {
      setEditing(null);
      setCurrent((c) => (c && c.id === t.id ? t : c));
      setQueue((q) => q.map((x) => (x.id === t.id ? t : x)));
      bump();
    },
    [bump],
  );

  const play = useCallback((t: Track, q: Track[]) => {
    setCurrent(t);
    setQueue(q);
  }, []);

  const index = current ? queue.findIndex((t) => t.id === current.id) : -1;
  const step = (delta: number) => {
    const next = queue[index + delta];
    if (next) setCurrent(next);
  };

  const tabBtn = (id: Tab, label: string) => (
    <button
      onClick={() => setTab(id)}
      aria-current={tab === id ? "page" : undefined}
      className={`rounded-full px-3 py-1.5 text-sm transition ${tab === id ? "bg-white/10 text-white" : "text-zinc-400 hover:text-white"}`}
    >
      {label}
    </button>
  );

  return (
    <div className="flex h-dvh flex-col bg-zinc-950 text-zinc-100">
      <header className="border-b border-white/10">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center gap-3 px-4 py-3">
          <h1 className="text-lg font-semibold tracking-tight">
            Toca <span className="text-emerald-400">SonicAura</span>
          </h1>
          <nav className="mr-auto flex gap-1" aria-label="Seções">
            {tabBtn("library", "Biblioteca")}
            {tabBtn("duplicates", "Duplicatas")}
            {tabBtn("trash", "Lixeira")}
            {tabBtn("organize", "Organizar")}
          </nav>
          <button
            onClick={() => start("scan")}
            disabled={running}
            className="rounded-full border border-white/15 px-4 py-2 text-sm transition hover:bg-white/10 disabled:opacity-50"
          >
            {running ? "Trabalhando…" : "Escanear biblioteca"}
          </button>
        </div>
        <ScanBar scan={scan} error={error} show={showResult} />
        {notice && (
          <div className="mx-auto flex max-w-5xl items-start gap-3 px-4 pb-3" role="status">
            <p className={`flex-1 text-xs ${notice.kind === "ok" ? "text-emerald-300" : "text-red-300"}`}>{notice.text}</p>
            <button onClick={() => setNotice(null)} aria-label="Dispensar aviso" className="text-xs text-zinc-500 hover:text-white">
              ✕
            </button>
          </div>
        )}
      </header>

      <main className="flex-1 overflow-y-auto">
        {/* Ambas as abas ficam montadas para preservar busca e rolagem */}
        <div hidden={tab !== "library"}>
          <Library
            dataVersion={dataVersion}
            scanning={running}
            currentId={current?.id ?? null}
            playing={playing}
            onPlay={play}
            onEdit={setEditing}
            onDelete={trashTrack}
          />
        </div>
        <div hidden={tab !== "duplicates"}>
          <Duplicates
            dataVersion={dataVersion}
            scanning={running}
            currentId={current?.id ?? null}
            playing={playing}
            onPlay={play}
            onDetect={() => start("detect")}
            onChanged={bump}
          />
        </div>
        <div hidden={tab !== "trash"}>
          <TrashView dataVersion={dataVersion} onChanged={bump} onNotice={notify} />
        </div>
        <div hidden={tab !== "organize"}>
          <Organize busy={running} onChanged={bump} onNotice={notify} />
        </div>
      </main>

      {editing && (
        <EditDialog key={editing.id} track={editing} onClose={() => setEditing(null)} onSaved={saved} />
      )}

      <Player
        track={current}
        hasPrev={index > 0}
        hasNext={index >= 0 && index < queue.length - 1}
        onPrev={() => step(-1)}
        onNext={() => step(1)}
        onPlayingChange={setPlaying}
      />
    </div>
  );
}
