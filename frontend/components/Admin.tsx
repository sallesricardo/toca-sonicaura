"use client";

import { useState } from "react";
import Activity from "./Activity";
import Organize from "./Organize";
import TrashView from "./Trash";

type Section = "trash" | "organize" | "activity";

const SECTIONS: { id: Section; label: string; hint: string }[] = [
  { id: "trash", label: "Lixeira", hint: "Restaurar ou excluir de vez" },
  { id: "organize", label: "Organizar", hint: "Mover arquivos conforme o modelo de pastas" },
  { id: "activity", label: "Atividade", hint: "Logins, scans, edições e músicas tocadas" },
];

type Props = {
  /** A aba Admin está visível */
  active: boolean;
  dataVersion: number;
  busy: boolean;
  onChanged: () => void;
  onNotice: (kind: "ok" | "error", text: string) => void;
};

/** Tela de administração: lixeira, organização dos arquivos e registro de atividade. */
export default function Admin({ active, dataVersion, busy, onChanged, onNotice }: Props) {
  const [section, setSection] = useState<Section>("trash");

  return (
    <div>
      <nav aria-label="Administração" className="border-b border-white/10">
        <div className="mx-auto flex max-w-5xl gap-1 overflow-x-auto px-4 pt-3">
          {SECTIONS.map((s) => (
            <button
              key={s.id}
              onClick={() => setSection(s.id)}
              aria-current={section === s.id ? "page" : undefined}
              title={s.hint}
              className={`shrink-0 border-b-2 px-3 py-2 text-sm transition ${
                section === s.id
                  ? "border-emerald-400 text-white"
                  : "border-transparent text-zinc-400 hover:text-white"
              }`}
            >
              {s.label}
            </button>
          ))}
        </div>
      </nav>

      {/* As seções ficam montadas para preservar filtros e prévias */}
      <div hidden={section !== "trash"}>
        <TrashView dataVersion={dataVersion} onChanged={onChanged} onNotice={onNotice} />
      </div>
      <div hidden={section !== "organize"}>
        <Organize busy={busy} onChanged={onChanged} onNotice={onNotice} />
      </div>
      <div hidden={section !== "activity"}>
        <Activity dataVersion={dataVersion} active={active && section === "activity"} />
      </div>
    </div>
  );
}
