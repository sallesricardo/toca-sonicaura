import type { Tab } from "@/components/Header";
import type { TrackQuery } from "@/lib/api";

/**
 * Estado da tela na URL (`?aba=…&secao=…&q=…`): recarregar a página, o botão "voltar" e links
 * mantêm a aba, a seção de configurações e a busca/filtros da biblioteca. Usa a History API direto:
 * o app continua uma página só, sem rotas do Next.
 */
const TABS: Tab[] = ["library", "queue", "playlists", "podcasts", "favorites", "credits", "settings"];
const SLUG: Record<Tab, string> = {
  library: "biblioteca", queue: "fila", playlists: "playlists", podcasts: "podcasts", favorites: "favoritas", credits: "creditos", settings: "configuracoes",
};
const VIEWS = ["tracks", "artists", "albums"] as const;
const SORTS = ["artista", "titulo", "album", "ano", "duracao", "adicionada", "tocadas", "recentes"] as const;

export type LibraryUrlState = {
  view: (typeof VIEWS)[number];
  query: string;
  artist: { id: number; nome: string } | null;
  album: { id: number; titulo: string } | null;
  genero: string;
  ano: string;
  formato: string;
  sort: NonNullable<TrackQuery["sort"]>;
  order: "asc" | "desc";
};

export const DEFAULT_LIBRARY: LibraryUrlState = {
  view: "tracks", query: "", artist: null, album: null, genero: "", ano: "", formato: "", sort: "artista", order: "asc",
};

function current(): URLSearchParams {
  return new URLSearchParams(typeof window === "undefined" ? "" : window.location.search);
}

/** Altera só os parâmetros do app, preservando o resto; "push" cria uma entrada no histórico. */
export function updateUrl(mutate: (p: URLSearchParams) => void, mode: "push" | "replace" = "replace") {
  if (typeof window === "undefined") return;
  const params = current();
  mutate(params);
  const qs = params.toString();
  const url = `${window.location.pathname}${qs ? `?${qs}` : ""}${window.location.hash}`;
  if (url === `${window.location.pathname}${window.location.search}${window.location.hash}`) return;
  if (mode === "push") window.history.pushState(null, "", url);
  else window.history.replaceState(null, "", url);
}

function put(p: URLSearchParams, key: string, value: string | null | undefined) {
  if (value) p.set(key, value);
  else p.delete(key);
}

export function readTab(): Tab {
  const slug = current().get("aba");
  return TABS.find((t) => SLUG[t] === slug) ?? "library";
}

export function writeTab(p: URLSearchParams, tab: Tab) {
  put(p, "aba", tab === "library" ? null : SLUG[tab]);
  if (tab !== "settings") p.delete("secao");
}

export function readSection(): string | null {
  return current().get("secao");
}

export function writeSection(p: URLSearchParams, section: string) {
  put(p, "secao", section);
}

function positive(v: string | null): number | null {
  const n = Number(v);
  return v && Number.isInteger(n) && n > 0 ? n : null;
}

export function readLibrary(): LibraryUrlState {
  const p = current();
  const view = VIEWS.find((v) => v === p.get("vista")) ?? DEFAULT_LIBRARY.view;
  const sort = SORTS.find((s) => s === p.get("ordem")) ?? DEFAULT_LIBRARY.sort;
  const artistId = positive(p.get("artista"));
  const albumId = positive(p.get("album"));
  return {
    view,
    query: p.get("q") ?? "",
    artist: artistId ? { id: artistId, nome: p.get("artista_nome") ?? "" } : null,
    album: albumId ? { id: albumId, titulo: p.get("album_titulo") ?? "" } : null,
    genero: p.get("genero") ?? "",
    ano: p.get("ano") && positive(p.get("ano")) ? p.get("ano")! : "",
    formato: p.get("formato") ?? "",
    sort,
    order: p.get("sentido") === "desc" ? "desc" : "asc",
  };
}

export function writeLibrary(p: URLSearchParams, s: LibraryUrlState) {
  put(p, "vista", s.view === DEFAULT_LIBRARY.view ? null : s.view);
  put(p, "q", s.query);
  put(p, "artista", s.artist ? String(s.artist.id) : null);
  put(p, "artista_nome", s.artist?.nome);
  put(p, "album", s.album ? String(s.album.id) : null);
  put(p, "album_titulo", s.album?.titulo);
  put(p, "genero", s.genero);
  put(p, "ano", s.ano);
  put(p, "formato", s.formato);
  put(p, "ordem", s.sort === DEFAULT_LIBRARY.sort ? null : s.sort);
  put(p, "sentido", s.order === "desc" ? "desc" : null);
}

/** Ao sair da conta, a próxima pessoa começa do zero (a URL não leva a tela de quem saiu). */
export function resetUrl() {
  updateUrl((p) => {
    for (const k of ["aba", "secao", "vista", "q", "artista", "artista_nome", "album", "album_titulo", "genero", "ano", "formato", "ordem", "sentido"]) p.delete(k);
  });
}
