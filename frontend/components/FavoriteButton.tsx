"use client";

type Props = {
  active: boolean;
  title: string; // título da faixa, para o rótulo de acessibilidade
  onToggle: () => void;
  size?: number;
  className?: string;
};

/** Coração de favoritar/desfavoritar. */
export default function FavoriteButton({ active, title, onToggle, size = 16, className = "" }: Props) {
  return (
    <button
      onClick={(e) => {
        e.stopPropagation();
        onToggle();
      }}
      aria-pressed={active}
      aria-label={active ? `Remover ${title} das favoritas` : `Favoritar ${title}`}
      title={active ? "Remover das favoritas (F)" : "Favoritar (F)"}
      className={`rounded-full p-2 transition hover:bg-white/10 ${active ? "text-rose-400" : "text-zinc-500 hover:text-white"} ${className}`}
    >
      <svg width={size} height={size} viewBox="0 0 24 24" fill={active ? "currentColor" : "none"} stroke="currentColor" strokeWidth="2" strokeLinejoin="round">
        <path d="M12 21s-7.5-4.6-9.5-9.2C1.2 8.7 3 5.5 6.2 5.5c1.9 0 3.2 1 3.8 2.1h4c.6-1.1 1.9-2.1 3.8-2.1 3.2 0 5 3.2 3.7 6.3C19.5 16.4 12 21 12 21z" />
      </svg>
    </button>
  );
}
