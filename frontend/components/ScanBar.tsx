import type { ScanStatus } from "@/lib/api";

type Props = { scan: ScanStatus | null; error: string | null; show: boolean };

export default function ScanBar({ scan, error, show }: Props) {
  if (!error && !(show && scan && scan.state !== "idle")) return null;

  let body: React.ReactNode = null;
  if (error) {
    body = <p className="text-xs text-red-400">{error}</p>;
  } else if (scan?.state === "running") {
    const pct = scan.total > 0 ? Math.round((scan.processed / scan.total) * 100) : 0;
    const label =
      scan.phase === "licenses"
        ? scan.total
          ? `Lendo licenças ${scan.processed}/${scan.total}`
          : "Lendo licenças…"
        : scan.phase === "duplicates"
        ? scan.total
          ? `Detectando duplicatas ${scan.processed}/${scan.total}`
          : "Analisando duplicatas…"
        : scan.total
          ? `Escaneando ${scan.processed}/${scan.total}`
          : "Procurando arquivos…";
    body = (
      <>
        <div
          className="h-1.5 overflow-hidden rounded-full bg-white/10"
          role="progressbar"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={pct}
          aria-label="Progresso"
        >
          <div
            className="h-full bg-emerald-400 transition-[width] duration-300"
            style={{ width: `${scan.total ? pct : 5}%` }}
          />
        </div>
        <p className="mt-1 truncate text-xs text-zinc-400">
          {label}
          {scan.current_file ? ` · ${scan.current_file}` : ""}
        </p>
      </>
    );
  } else if (scan?.state === "failed") {
    body = (
      <p className="text-xs text-red-400">
        Falhou: {scan.fatal_error ?? "erro desconhecido"}
      </p>
    );
  } else if (scan) {
    const dups = `${scan.duplicate_groups} grupo(s) de duplicatas (${scan.duplicate_tracks} arquivo(s))`;
    body = (
      <p className="text-xs text-zinc-400">
        {scan.kind === "licenses"
          ? `Licenças relidas · ${scan.scanned || scan.processed} arquivos · ${scan.updated} atualizados` +
            (scan.error_count ? ` · ${scan.error_count} erros` : "")
          : scan.kind === "detect"
          ? `Detecção concluída · ${dups}`
          : `Scan concluído · ${scan.scanned} arquivos · ${scan.added} novos · ${scan.updated} atualizados · ${scan.unchanged} inalterados` +
            (scan.missing ? ` · ${scan.missing} ausentes` : "") +
            (scan.error_count ? ` · ${scan.error_count} erros` : "") +
            ` · ${dups}`}
        {scan.kind !== "scan" || scan.fingerprint_enabled
          ? ""
          : " · fingerprint acústico desativado"}
      </p>
    );
  }
  return (
    <div className="mx-auto max-w-5xl px-4 pb-3" role="status">
      {body}
    </div>
  );
}
