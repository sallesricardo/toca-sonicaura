"use client";

import { useEffect, useState } from "react";
import { readSection, updateUrl, writeSection } from "@/lib/urlState";
import type { Track } from "@/lib/api";
import Activity from "./Activity";
import Duplicates from "./Duplicates";
import Licenses from "./Licenses";
import MyAccount from "./MyAccount";
import Organize from "./Organize";
import Stats from "./Stats";
import TrashView from "./Trash";
import Users from "./Users";

type Section = "scan" | "trash" | "organize" | "duplicates" | "licenses" | "stats" | "activity" | "users";

const SECTIONS: { id: Section; label: string; hint: string; adminOnly: boolean }[] = [
  { id: "scan", label: "Escanear", hint: "Indexar a pasta de músicas", adminOnly: true },
  { id: "trash", label: "Lixeira", hint: "Restaurar ou excluir de vez", adminOnly: true },
  { id: "organize", label: "Organizar", hint: "Mover arquivos conforme o modelo de pastas", adminOnly: true },
  { id: "duplicates", label: "Duplicatas", hint: "Encontrar e resolver faixas repetidas", adminOnly: true },
  { id: "licenses", label: "Licenças", hint: "Licenças das faixas e o texto que deve ser exibido", adminOnly: true },
  { id: "stats", label: "Estatísticas", hint: "Arquivos, espaço, registros do banco e uso", adminOnly: true },
  { id: "activity", label: "Atividade", hint: "Logins, scans, edições e músicas tocadas", adminOnly: false },
  { id: "users", label: "Usuários", hint: "Contas e permissões", adminOnly: false },
];

type Props = {
  /** A aba Configurações está visível */
  active: boolean;
  dataVersion: number;
  busy: boolean;
  /** Administra a biblioteca e os usuários (papel admin, ou app sem login obrigatório) */
  canManage: boolean;
  /** Papel admin de fato (usuários e retenção do log) */
  isAdmin: boolean;
  username: string | null;
  role: "admin" | "user" | null;
  currentId: number | null;
  playing: boolean;
  onPlay: (track: Track, queue: Track[]) => void;
  onDetect: () => void;
  onScan: () => void;
  onRereadLicenses: () => void;
  onChanged: () => void;
  onNotice: (kind: "ok" | "error", text: string) => void;
  onSelfChanged: () => void;
};

/** Configurações: administração da biblioteca (lixeira, organizar, duplicatas), atividade e usuários.
 *  Usuário comum vê só a própria atividade e a própria conta. */
export default function Settings(p: Props) {
  const visible = SECTIONS.filter((s) => (!s.adminOnly || p.canManage) && (s.id !== "users" || p.isAdmin || p.username));
  const [picked, setPicked] = useState<Section | null>(() => readSection() as Section | null); // a seção vem da URL
  const setSection = (id: Section) => {
    setPicked(id);
    updateUrl((u) => writeSection(u, id), "push");
  };
  useEffect(() => {
    const onPop = () => setPicked(readSection() as Section | null);
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);
  // a seção escolhida some quando a permissão muda (ex.: troca de conta): volta à primeira disponível
  const section: Section = visible.find((s) => s.id === picked)?.id ?? visible[0].id;

  // ao voltar para a aba, a URL passa a refletir a seção que está na tela
  useEffect(() => {
    if (p.active) updateUrl((u) => writeSection(u, section));
  }, [p.active, section]);

  return (
    <div>
      <nav aria-label="Seções de configurações" className="border-b border-white/10">
        <div className="mx-auto flex max-w-5xl gap-1 overflow-x-auto px-4 pt-3">
          {visible.map((s) => (
            <button
              key={s.id}
              onClick={() => setSection(s.id)}
              aria-current={section === s.id ? "page" : undefined}
              title={s.hint}
              className={`shrink-0 border-b-2 px-3 py-2 text-sm transition ${
                section === s.id ? "border-emerald-400 text-white" : "border-transparent text-zinc-400 hover:text-white"
              }`}
            >
              {s.label}
            </button>
          ))}
        </div>
      </nav>

      <div hidden={section !== "scan"}>
        <div className="mx-auto max-w-5xl px-4 py-4">
          <p className="mb-4 text-xs text-zinc-500">
            Procura músicas novas, alteradas ou removidas na pasta configurada em MUSIC_DIR e atualiza a biblioteca. O andamento aparece no topo da tela.
          </p>
          <button
            onClick={p.onScan}
            disabled={p.busy}
            className="rounded-full border border-white/15 px-4 py-2 text-sm transition hover:bg-white/10 disabled:opacity-50"
          >
            {p.busy ? "Trabalhando…" : "Escanear biblioteca"}
          </button>
          <p className="mb-2 mt-6 text-xs text-zinc-500">
            O scan lê a licença e o link de origem gravados nas tags só dos arquivos novos ou alterados. Para ler os das faixas já indexadas, sem reescanear tudo (não troca licenças que você já definiu):
          </p>
          <button
            onClick={p.onRereadLicenses}
            disabled={p.busy}
            className="rounded-full border border-white/15 px-4 py-2 text-sm transition hover:bg-white/10 disabled:opacity-50"
          >
            {p.busy ? "Trabalhando…" : "Reler licenças dos arquivos"}
          </button>
        </div>
      </div>

      {/* As seções ficam montadas para preservar filtros e prévias */}
      {p.canManage && (
        <>
          <div hidden={section !== "trash"}>
            <TrashView dataVersion={p.dataVersion} onChanged={p.onChanged} onNotice={p.onNotice} />
          </div>
          <div hidden={section !== "organize"}>
            <Organize busy={p.busy} onChanged={p.onChanged} onNotice={p.onNotice} />
          </div>
          <div hidden={section !== "duplicates"}>
            <Duplicates
              dataVersion={p.dataVersion}
              scanning={p.busy}
              currentId={p.currentId}
              playing={p.playing}
              onPlay={p.onPlay}
              onDetect={p.onDetect}
              onChanged={p.onChanged}
            />
          </div>
          <div hidden={section !== "licenses"}>
            <Licenses active={p.active && section === "licenses"} onNotice={p.onNotice} />
          </div>
          <div hidden={section !== "stats"}>
            <Stats active={p.active && section === "stats"} version={p.dataVersion} />
          </div>
        </>
      )}
      <div hidden={section !== "activity"}>
        <Activity dataVersion={p.dataVersion} active={p.active && section === "activity"} isAdmin={p.isAdmin} />
      </div>
      <div hidden={section !== "users"}>
        {p.isAdmin ? (
          <Users active={p.active && section === "users"} currentUsername={p.username} onNotice={p.onNotice} onSelfChanged={p.onSelfChanged} />
        ) : (
          p.username && <MyAccount username={p.username} role={p.role ?? "user"} onNotice={p.onNotice} />
        )}
      </div>
    </div>
  );
}
