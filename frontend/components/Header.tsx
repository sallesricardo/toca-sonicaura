"use client";

export type Tab = "library" | "queue" | "playlists" | "podcasts" | "favorites" | "credits" | "settings";

type Props = {
  tab: Tab;
  onTab: (tab: Tab) => void;
  /** Só com login: a aba Favoritas pertence a quem está logado */
  showFavorites: boolean;
  user: string | null;
  onLogin: () => void;
  onLogout: () => void;
  onHelp: () => void;
};

/** Cabeçalho: título, abas (Biblioteca, Fila, Playlists, Podcasts, Favoritas, Créditos) e, no fim, ajuda, usuário e a engrenagem. */
export default function Header({ tab, onTab, showFavorites, user, onLogin, onLogout, onHelp }: Props) {
  const tabBtn = (id: Tab, label: string) => (
    <button
      onClick={() => onTab(id)}
      aria-current={tab === id ? "page" : undefined}
      className={`shrink-0 rounded-full px-3 py-1.5 text-sm transition ${tab === id ? "bg-white/10 text-white" : "text-zinc-400 hover:text-white"}`}
    >
      {label}
    </button>
  );

  return (
        <div className="mx-auto flex max-w-5xl flex-wrap items-center gap-x-3 gap-y-2 px-4 py-3">
          <h1 className="text-lg font-semibold tracking-tight">
            Toca <span className="text-emerald-400">SonicAura</span>
          </h1>
          <nav className="order-last -mx-1 flex w-full gap-1 overflow-x-auto px-1 sm:order-none sm:mx-0 sm:mr-auto sm:w-auto sm:px-0" aria-label="Seções">
            {tabBtn("library", "Biblioteca")}
            {tabBtn("queue", "Fila")}
            {tabBtn("playlists", "Playlists")}
            {tabBtn("podcasts", "Podcasts")}
            {showFavorites && tabBtn("favorites", "Favoritas")}
            {tabBtn("credits", "Créditos")}
          </nav>
          <div className="ml-auto flex items-center gap-2 sm:ml-0">
            <button
              onClick={onHelp}
              aria-label="Atalhos de teclado"
              title="Atalhos de teclado (?)"
              className="hidden h-8 w-8 rounded-full border border-white/15 text-sm text-zinc-400 transition hover:bg-white/10 hover:text-white sm:block"
            >
              ?
            </button>
            {user ? (
              <button onClick={onLogout} title="Sair" className="rounded-full border border-white/15 px-3 py-1.5 text-xs text-zinc-300 transition hover:bg-white/10">
                {user} · Sair
              </button>
            ) : (
              <button onClick={onLogin} className="rounded-full border border-white/15 px-3 py-1.5 text-xs text-zinc-300 transition hover:bg-white/10">
                Entrar
              </button>
            )}
            <button
              onClick={() => onTab("settings")}
              aria-current={tab === "settings" ? "page" : undefined}
              aria-label="Configurações"
              title="Configurações"
              className={`shrink-0 rounded-full px-2.5 py-1.5 transition ${tab === "settings" ? "bg-white/10 text-white" : "text-zinc-400 hover:text-white"}`}
            >
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
                <circle cx="12" cy="12" r="3" />
                <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33h0a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51h0a1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82v0a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" />
              </svg>
            </button>
          </div>
        </div>
  );
}
