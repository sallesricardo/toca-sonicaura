"use client";

import { useCallback, useEffect, useState, type ReactNode } from "react";
import { fetchAdminStats, formatBytes, formatLongDuration, parseServerDate, type AdminStats, type NameCount } from "@/lib/api";

const nf = new Intl.NumberFormat("pt-BR");
const n = (v: number) => nf.format(v);
const when = (iso: string | null) => (iso ? parseServerDate(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" }) : "–");

function Card({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section aria-label={title} className="rounded-lg border border-white/10 bg-zinc-900/60 p-4">
      <h3 className="mb-3 text-sm font-semibold text-zinc-200">{title}</h3>
      {children}
    </section>
  );
}

function Facts({ rows }: { rows: [string, ReactNode][] }) {
  return (
    <dl className="grid grid-cols-[1fr_auto] gap-x-4 gap-y-1.5 text-sm">
      {rows.map(([label, value]) => (
        <div key={label} className="contents">
          <dt className="text-zinc-400">{label}</dt>
          <dd className="text-right tabular-nums">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

/** Lista com barras proporcionais ao maior valor; o número sempre aparece em texto. */
function Bars({ items, empty = "Nada para mostrar ainda." }: { items: { label: string; value: number; text?: string }[]; empty?: string }) {
  if (items.length === 0) return <p className="text-sm text-zinc-500">{empty}</p>;
  const max = Math.max(...items.map((i) => i.value), 1);
  return (
    <ul className="space-y-1.5">
      {items.map((i) => (
        <li key={i.label} className="text-sm">
          <div className="flex justify-between gap-3">
            <span className="min-w-0 truncate">{i.label}</span>
            <span className="shrink-0 tabular-nums text-zinc-400">{i.text ?? n(i.value)}</span>
          </div>
          <div aria-hidden className="mt-0.5 h-1 rounded-full bg-white/5">
            <div className="h-1 rounded-full bg-emerald-400/70" style={{ width: `${Math.max(2, (i.value / max) * 100)}%` }} />
          </div>
        </li>
      ))}
    </ul>
  );
}

const fromCounts = (list: NameCount[]) => list.map((c) => ({ label: c.nome, value: c.faixas }));

/** Estatísticas da biblioteca, do disco e do banco (só administradores). */
export default function Stats({ active, version }: { active: boolean; version: number }) {
  const [data, setData] = useState<AdminStats | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    if (!active) return;
    const c = new AbortController();
    fetchAdminStats(c.signal)
      .then((d) => {
        setData(d);
        setError(null);
      })
      .catch((e) => !c.signal.aborted && setError(e instanceof Error ? e.message : "Falha ao carregar."));
    return () => c.abort();
  }, [active, version, reload]);

  const refresh = useCallback(() => setReload((v) => v + 1), []);

  return (
    <div className="mx-auto max-w-5xl px-4 py-4">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs text-zinc-500">
          Números da biblioteca, do disco e do banco de dados.{data && ` Gerado em ${when(data.gerado_em)}.`}
        </p>
        <button onClick={refresh} className="rounded-full border border-white/15 px-4 py-1.5 text-sm transition hover:bg-white/10">
          Atualizar
        </button>
      </div>
      {error && <p role="alert" className="mb-3 text-sm text-red-400">{error}</p>}
      {!data && !error && <p className="text-sm text-zinc-400">Carregando…</p>}
      {data && <StatsBody d={data} />}
    </div>
  );
}

function StatsBody({ d }: { d: AdminStats }) {
  const b = d.biblioteca;
  const s = d.armazenamento;
  const u = d.uso;
  const diskUsed = s.disco_total_bytes != null && s.disco_livre_bytes != null ? s.disco_total_bytes - s.disco_livre_bytes : null;

  return (
    <div className="grid gap-4 md:grid-cols-2">
      <Card title="Biblioteca">
        <Facts
          rows={[
            ["Arquivos de música", n(b.arquivos)],
            ["Espaço ocupado", formatBytes(b.bytes)],
            ["Duração total", formatLongDuration(b.duracao_segundos)],
            ["Bitrate médio", b.bitrate_medio_kbps ? `${b.bitrate_medio_kbps} kbps` : "–"],
            ["Artistas", n(b.artistas)],
            ["Álbuns", `${n(b.albuns)} (${n(b.albuns_com_capa)} com capa)`],
            ["Gêneros", n(b.generos)],
          ]}
        />
      </Card>

      <Card title="Situação dos arquivos">
        <Facts
          rows={[
            ["Ausentes do disco", n(b.ausentes)],
            ["Na lixeira", n(b.na_lixeira)],
            ["Duplicatas pendentes", n(b.duplicadas)],
            ["Com licença", n(b.com_licenca)],
            ["Sem licença", n(b.sem_licenca)],
            ["Com edição bloqueada", n(b.bloqueadas_para_edicao)],
          ]}
        />
      </Card>

      <Card title="Armazenamento">
        <Facts
          rows={[
            ["Pasta de músicas", s.pasta_musicas_existe ? "encontrada" : "não encontrada"],
            ["Lixeira", `${formatBytes(s.lixeira_bytes)} (${n(s.lixeira_arquivos)} arquivo(s))`],
            ["Capas em cache", `${formatBytes(s.capas_bytes)} (${n(s.capas_arquivos)} arquivo(s))`],
            ["Banco de dados", formatBytes(s.banco_bytes)],
            ["Disco (livre / total)", `${formatBytes(s.disco_livre_bytes)} / ${formatBytes(s.disco_total_bytes)}`],
          ]}
        />
        {diskUsed != null && s.disco_total_bytes ? (
          <div className="mt-3">
            <div
              role="progressbar"
              aria-label="Uso do disco"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={Math.round((diskUsed / s.disco_total_bytes) * 100)}
              className="h-1.5 rounded-full bg-white/5"
            >
              <div className="h-1.5 rounded-full bg-emerald-400/70" style={{ width: `${(diskUsed / s.disco_total_bytes) * 100}%` }} />
            </div>
            <p className="mt-1 text-xs text-zinc-500">{Math.round((diskUsed / s.disco_total_bytes) * 100)}% do disco em uso</p>
          </div>
        ) : null}
      </Card>

      <Card title="Uso">
        <Facts
          rows={[
            ["Usuários (ativos / total)", `${n(u.usuarios_ativos)} / ${n(u.usuarios)}`],
            ["Administradores", n(u.administradores)],
            ["Reproduções (total)", n(u.reproducoes)],
            ["Últimos 7 dias", n(u.reproducoes_7_dias)],
            ["Últimos 30 dias", n(u.reproducoes_30_dias)],
            ["Playlists", n(u.playlists)],
            ["Favoritas", n(u.favoritas)],
            ["Letras guardadas", n(u.letras_guardadas)],
            ["Filas salvas", n(u.filas_salvas)],
            ["Registros de atividade", n(u.registros_de_auditoria)],
          ]}
        />
      </Card>

      <Card title="Formatos de arquivo">
        <Bars items={d.formatos.map((f) => ({ label: f.formato.toUpperCase(), value: f.faixas, text: `${n(f.faixas)} · ${formatBytes(f.bytes)}` }))} />
      </Card>

      <Card title="Faixas por década">
        <Bars items={fromCounts(d.decadas)} />
      </Card>

      <Card title="Gêneros mais comuns">
        <Bars items={fromCounts(d.generos)} empty="Nenhuma faixa tem gênero." />
      </Card>

      <Card title="Artistas com mais faixas">
        <Bars items={fromCounts(d.artistas)} />
      </Card>

      <Card title="Mais tocadas">
        <Bars
          items={d.mais_tocadas.map((t) => ({ label: t.artista ? `${t.titulo} — ${t.artista}` : t.titulo, value: t.reproducoes }))}
          empty="Nenhuma reprodução registrada."
        />
      </Card>

      <Card title="Último scan">
        {d.ultimo_scan ? (
          <Facts
            rows={[
              ["Estado", d.ultimo_scan.estado],
              ["Início", when(d.ultimo_scan.iniciado_em)],
              ["Fim", when(d.ultimo_scan.terminado_em)],
              ["Novos / atualizados", `${n(d.ultimo_scan.novos)} / ${n(d.ultimo_scan.atualizados)}`],
              ["Ausentes / erros", `${n(d.ultimo_scan.ausentes)} / ${n(d.ultimo_scan.erros)}`],
            ]}
          />
        ) : (
          <p className="text-sm text-zinc-500">Nenhum scan foi feito ainda.</p>
        )}
      </Card>

      <div className="md:col-span-2">
        <Card title={`Banco de dados (${d.banco.motor}) — ${n(d.banco.total_registros)} registros`}>
          <Bars items={d.banco.tabelas.map((t) => ({ label: t.tabela, value: t.registros }))} />
        </Card>
      </div>
    </div>
  );
}
