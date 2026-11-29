"use client";

import { useEffect, useState } from "react";
import { formatTime } from "@/lib/api";
import { fetchOtherDevices, type OtherDevice } from "@/lib/nowPlaying";

const POLL_MS = 5000;

/** Aviso do que outros dispositivos (ex.: o celular) estão tocando, com "continuar aqui". */
export default function OtherDevices({ onContinue }: { onContinue: (d: OtherDevice) => void }) {
  const [devices, setDevices] = useState<OtherDevice[]>([]);

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout> | undefined;
    let controller = new AbortController();
    let stopped = false;

    const tick = async () => {
      if (document.visibilityState === "visible") {
        controller = new AbortController();
        const list = await fetchOtherDevices(controller.signal);
        if (!stopped) setDevices(list);
      }
      if (!stopped) timer = setTimeout(tick, POLL_MS);
    };
    void tick();
    const onVisible = () => {
      if (document.visibilityState === "visible") {
        clearTimeout(timer);
        void tick();
      }
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      stopped = true;
      clearTimeout(timer);
      controller.abort();
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, []);

  if (devices.length === 0) return null;

  return (
    <section
      aria-label="Tocando em outros dispositivos"
      className="border-t border-white/10 bg-zinc-900/80 px-4 py-2 text-xs"
    >
      <ul className="mx-auto flex max-w-5xl flex-col gap-1">
        {devices.map((d) => (
          <li key={d.device_id} className="flex items-center gap-3">
            <span
              aria-hidden
              className={`h-2 w-2 shrink-0 rounded-full ${d.playing ? "animate-pulse bg-emerald-400" : "bg-zinc-500"}`}
            />
            <span className="min-w-0 flex-1 truncate text-zinc-300">
              <span className="text-zinc-500">
                {d.device_name} {d.playing ? "está tocando" : "pausou"}:{" "}
              </span>
              <span className="font-medium text-white">{d.track.titulo}</span>
              <span className="text-zinc-400"> — {d.track.artista_nome ?? "Artista Desconhecido"}</span>
            </span>
            <span className="tabular-nums text-zinc-500">{formatTime(d.position)}</span>
            <button
              onClick={() => onContinue(d)}
              className="rounded-full border border-white/15 px-2.5 py-1 text-zinc-200 transition hover:bg-white/10"
              title="Carrega esta faixa aqui, pausada, na mesma posição"
            >
              Continuar aqui
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
