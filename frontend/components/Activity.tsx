"use client";

import { useCallback, useEffect, useState } from "react";
import { fetchAudit, parseServerDate, type AuditEntry } from "@/lib/api";
import { downloadAudit, fetchAuditSummary, purgeAudit, type AuditSummary, type PurgeScope } from "@/lib/auditAdmin";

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
  licenses_reread: "Licenças relidas dos arquivos",
  duplicate_resolved: "Duplicata resolvida",
  track_trashed: "Enviada à lixeira",
  track_restored: "Restaurada",
  trash_purged: "Excluída definitivamente",
  metadata_updated: "Metadados editados",
  metadata_bulk_updated: "Metadados editados em lote",
  organize_executed: "Biblioteca organizada",
  track_played: "Ouviu",
  podcast_added: "Podcast cadastrado",
  podcast_updated: "Podcast alterado",
  podcast_removed: "Podcast removido",
  user_created: "Usuário criado",
  user_updated: "Usuário alterado",
  user_deleted: "Usuário excluído",
  playlist_exported: "Playlist exportada",
  playlist_created: "Playlist criada",
  playlist_updated: "Playlist alterada",
  playlist_deleted: "Playlist apagada",
  playlist_tracks_added: "Faixas adicionadas à playlist",
  cover_updated: "Capa trocada",
  cover_removed: "Capa removida",
  audit_purged: "Registros antigos apagados",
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
function RetentionPanel({ active, action, query, onPurged }: { active: boolean; action: string; query: string; onPurged: () => void }) {
  const [sum, setSum] = useState<AuditSummary | null>(null);
  const [days, setDays] = useState(90);
  const [scope, setScope] = useState<PurgeScope>("plays");
  const [preview, setPreview] = useState<{ n: number; days: number; scope: PurgeScope } | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      setSum(await fetchAuditSummary());
    } catch {}
  }, []);
  useEffect(() => {
    if (active) Promise.resolve().then(load);
  }, [active, load]);

  async function run(fn: () => Promise<void>) {
    setBusy(true);
    setMsg(null);
    try {
      await fn();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Falha na operação.");
    } finally {
      setBusy(false);
    }
  }

  const btn = "rounded-full border border-white/15 px-3 py-1 text-sm hover:bg-white/10 disabled:opacity-50";
  const keep = (d: number) => (d > 0 ? `${d} dias` : "para sempre");
  return (
    <details className="mb-3 rounded-lg border border-white/10 bg-white/[0.03] p-3 text-sm" data-testid="retention">
      <summary className="cursor-pointer select-none font-medium">Retenção e exportação</summary>
      <div className="mt-3 space-y-3">
        {sum && (
          <p className="text-xs text-zinc-400">
            {sum.total} registro(s)
            {sum.oldest ? ` desde ${parseServerDate(sum.oldest).toLocaleDateString("pt-BR")}` : ""}. Apagamento automático:
            “começou a ouvir” após {keep(sum.play_retention_days)}, demais ações após {keep(sum.retention_days)}.
          </p>
        )}
        <div className="flex flex-wrap items-center gap-2">
          <button disabled={busy} className={btn} onClick={() => run(() => downloadAudit("csv", action, query))}>
            Exportar CSV
          </button>
          <button disabled={busy} className={btn} onClick={() => run(() => downloadAudit("json", action, query))}>
            Exportar JSON
          </button>
          <span className="text-xs text-zinc-500">(respeita o filtro e a busca atuais)</span>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <span>Apagar mais antigos que</span>
          <input
            type="number" min={1} max={3650} value={days} aria-label="Dias"
            onChange={(e) => { setDays(Math.max(1, Number(e.target.value) || 1)); setPreview(null); }}
            className="w-20 rounded-full border border-white/10 bg-white/5 px-3 py-1 outline-none"
          />
          <span>dias</span>
          <select
            value={scope} aria-label="O que apagar"
            onChange={(e) => { setScope(e.target.value as PurgeScope); setPreview(null); }}
            className="rounded-full border border-white/10 bg-white/5 px-3 py-1 outline-none"
          >
            <option value="plays">só “começou a ouvir”</option>
            <option value="all">todas as ações</option>
          </select>
          <button
            disabled={busy}
            className={btn}
            onClick={() => run(async () => {
              const r = await purgeAudit(days, scope, true);
              setPreview({ n: r.plays + r.others, days, scope });
            })}
          >
            Verificar
          </button>
        </div>
        {preview && (
          <p className="flex flex-wrap items-center gap-2" role="status">
            <span>{preview.n} registro(s) seriam apagados.</span>
            {preview.n > 0 && (
              <button
                disabled={busy}
                className="rounded-full border border-red-400/40 px-3 py-1 text-red-300 hover:bg-red-400/10 disabled:opacity-50"
                onClick={() => run(async () => {
                  const r = await purgeAudit(preview.days, preview.scope, false);
                  setPreview(null);
                  setMsg(`${r.plays + r.others} registro(s) apagados.`);
                  await load();
                  onPurged();
                })}
              >
                Apagar definitivamente
              </button>
            )}
          </p>
        )}
        {msg && <p className="text-xs text-zinc-300" role="status">{msg}</p>}
      </div>
    </details>
  );
}

export default function Activity({ dataVersion, active, isAdmin = false }: { dataVersion: number; active: boolean; isAdmin?: boolean }) {
  const [reload, setReload] = useState(0);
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
  }, [action, query, dataVersion, active, reload]);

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
      {isAdmin && <RetentionPanel active={active} action={action} query={query} onPurged={() => setReload((n) => n + 1)} />}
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
          placeholder={isAdmin ? "Usuário, alvo ou IP…" : "Alvo ou IP…"}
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
