export type LrcLine = { time: number; text: string };

/** Letra sincronizada (.lrc) -> linhas com o tempo em segundos, em ordem. Linha com várias marcas vira várias linhas. */
export function parseLrc(lrc: string | null | undefined): LrcLine[] {
  const out: LrcLine[] = [];
  for (const raw of (lrc ?? "").split(/\r?\n/)) {
    const tags = [...raw.matchAll(/\[(\d+):(\d+(?:\.\d+)?)\]/g)];
    if (tags.length === 0) continue; // metadados ([ar:...], [ti:...]) e linhas soltas
    const text = raw.replace(/\[[^\]]*\]/g, "").trim();
    for (const t of tags) out.push({ time: Number(t[1]) * 60 + Number(t[2]), text });
  }
  return out.sort((a, b) => a.time - b.time);
}

/** Índice da linha em andamento na posição dada (-1 antes da primeira). */
export function activeLine(lines: LrcLine[], position: number): number {
  let lo = 0;
  let hi = lines.length - 1;
  let ans = -1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (lines[mid].time <= position) {
      ans = mid;
      lo = mid + 1;
    } else hi = mid - 1;
  }
  return ans;
}
