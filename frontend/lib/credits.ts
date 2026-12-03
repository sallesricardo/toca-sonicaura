import { apiFetch, errorMessage } from "./api";

export type CreditItem = {
  track_id: number;
  titulo: string;
  autor: string | null;
  album: string | null;
  fonte: string | null;
  licenca: { codigo: string; nome: string; url: string | null; texto_exibicao: string | null };
};

export async function fetchCredits(signal?: AbortSignal): Promise<CreditItem[]> {
  const res = await apiFetch("/api/credits", { signal, cache: "no-store" });
  if (!res.ok) throw new Error(await errorMessage(res, "Falha ao carregar os créditos"));
  return (await res.json()).itens;
}

/** Créditos em texto (TASL: Título, Autor, Fonte, Licença), para guardar ou colar em outro lugar. */
export function creditsText(items: CreditItem[]): string {
  return items
    .map((c) =>
      [
        `Título: ${c.titulo}`,
        `Autor: ${c.autor ?? "desconhecido"}`,
        c.fonte ? `Fonte: ${c.fonte}` : null,
        `Licença: ${c.licenca.nome} (${c.licenca.codigo})${c.licenca.url ? ` - ${c.licenca.url}` : ""}`,
        c.licenca.texto_exibicao ? c.licenca.texto_exibicao : null,
      ]
        .filter(Boolean)
        .join("\n"),
    )
    .join("\n\n");
}
