"use client";

import { useEffect, useState } from "react";
import { fetchAudit, parseServerDate, type AuditEntry } from "@/lib/api";

const PAGE = 50;

const LABELS: Record<string, string> = {
  login_success: "Login",
  login_failed: "Login falhou",
  login_blocked: "Login bloqueado (muitas tentativas)",
  register: "Cadastro",
  scan_started: "Scan iniciado",
  scan_finished: "Scan concluído",
  scan_failed: "Scan falhou",
  duplicates_detected: "Duplicatas detectadas",
  duplicate_resolved: "Duplicata resolvida",
  track_trashed: "Enviada à lixeira",
  track_restored: "Restaurada",
  trash_purged: "Excluída definitivamente",
  metadata_updated: "Metadados editados",
  metadata_bulk_updated: "Metadados editados em lote",
  organize_executed: "Biblioteca organizada",
  track_played: "Começou a ouvir",
  user_created: "Usuário criado",
  user_updated: "Usuário alterado",
  user_deleted: "Usuário excluído",
  playlist_created: "Playlist criada",
  playlist_updated: "Playlist alterada",
  playlist_deleted: "Playlist apagada",
  playlist_tracks_added: "Faixas adicionadas à playlist",
};

const DANGER = new Set(["login_failed", "login_blocked", "scan_failed", "trash_purged"]);

function detailText(d: AuditEntry["detail"]): string {
  if (!d) return "";
  return Object.entries(d)
    .map(([k, v]) => `${k.replaceAll("_", " ")}: ${Array.isArray(v) ? v.join(", ") : String(v)}`)
    .join(" · ");
}

/** `active` = a aba está visível: só então carregamos, e sempre que ela é aberta (logins falhos
 *  e outras ações não mudam a biblioteca, então `dataVersion` sozinho não basta). */
export default function Activity({ dataVersion, active }: { dataVersion: number; active: boolean }) {
  const [action, setAction] = useState("");
  const [query, setQuery] = useState("");
  const [items, setItems] = useState<AuditEntry[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!active) return;
    const controller = new AbortController();
    const timer = setTimeout(
      async () => {
        setLoading(true);
        try {
          const r = await fetchAudit({ action, q: query, limit: PAGE }, controller.signal);
          setItems(r.items);
          setTotal(r.total);
          setError(null);
        } catch (e) {
          if (!controller.signal.aborted) setError(e instanceof Error ? e.message : "Falha ao carregar.");
        } finally {
          if (!controller.signal.aborted) setLoading(false);
        }
      },
      query ? 250 : 0,
    );
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [action, query, dataVersion, active]);

  async function more() {
    setLoading(true);
    try {
      const r = await fetchAudit({ action, q: query, skip: items.length, limit: PAGE });
      setItems((cur) => [...cur, ...r.items]);
      setTotal(r.total);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Falha ao carregar.");
    } finally {
      setLoading(false);
    }
  }

  const control =
    "rounded-full border border-white/10 bg-white/5 px-3 py-1.5 text-sm outline-none focus:border-emerald-400/60";

  return (
    <div className="mx-auto max-w-5xl px-4 py-3">
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <select value={action} onChange={(e) => setAction(e.target.value)} aria-label="Filtrar por ação" className={control}>
          <option value="">Todas as ações</option>
          {Object.entries(LABELS).map(([k, v]) => (
            <option key={k} value={k}>{v}</option>
          ))}
        </select>
        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Usuário, alvo ou IP…"
          aria-label="Buscar na atividade"
          className={`${control} min-w-40 flex-1`}
        />
        <span className="text-xs text-zinc-500">{total} registro(s)</span>
      </div>

      {error && (
        <p className="mb-3 rounded-md border border-red-400/30 bg-red-400/10 p-3 text-sm text-red-300" role="alert">
          {error}
        </p>
      )}
      {!error && !loading && items.length === 0 && (
        <p className="p-6 text-center text-sm text-zinc-500">Nenhuma atividade registrada ainda.</p>
      )}
      <ul className={`divide-y divide-white/5 ${loading ? "opacity-60" : ""}`}>
        {items.map((i) => (
          <li key={i.id} className="py-2">
            <p className="flex flex-wrap items-baseline gap-x-2 text-sm">
              <span className={`font-medium ${DANGER.has(i.action) ? "text-red-300" : ""}`}>
                {LABELS[i.action] ?? i.action}
              </span>
              <span className="text-xs text-zinc-400">por {i.username ?? "anônimo"}</span>
              <span className="ml-auto text-xs tabular-nums text-zinc-500">
                {i.created_at ? parseServerDate(i.created_at).toLocaleString("pt-BR") : ""}
              </span>
            </p>
            {(i.target || i.detail) && (
              <p className="truncate text-xs text-zinc-500" title={`${i.target ?? ""} ${detailText(i.detail)}`}>
                {[i.target, detailText(i.detail)].filter(Boolean).join(" — ")}
              </p>
            )}
            {i.ip && <p className="font-mono text-[11px] text-zinc-600">{i.ip}</p>}
          </li>
        ))}
      </ul>
      {items.length < total && (
        <button
          onClick={more}
          disabled={loading}
          className="mx-auto mt-3 block rounded-full border border-white/15 px-4 py-1.5 text-sm hover:bg-white/10 disabled:opacity-50"
        >
          Carregar mais
        </button>
      )}
    </div>
  );
}
