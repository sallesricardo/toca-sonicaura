"use client";

import { useId, useRef, useState } from "react";
import { fetchSuggestions } from "@/lib/api";

type Props = {
  label: string;
  value: string;
  onChange: (value: string) => void;
  tipo: "artista" | "album";
  placeholder?: string;
};

/** Campo de texto com sugestões de artistas/álbuns já existentes na biblioteca. */
export default function SuggestInput({ label, value, onChange, tipo, placeholder }: Props) {
  const id = useId();
  const [options, setOptions] = useState<string[]>([]);
  const [open, setOpen] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const controller = useRef<AbortController | null>(null);

  function handleChange(v: string) {
    onChange(v);
    if (timer.current) clearTimeout(timer.current);
    controller.current?.abort();
    if (!v.trim()) {
      setOptions([]);
      return;
    }
    timer.current = setTimeout(async () => {
      const c = new AbortController();
      controller.current = c;
      try {
        const r = await fetchSuggestions(v.trim(), tipo, c.signal);
        const names = tipo === "artista" ? r.artistas.map((a) => a.nome) : r.albuns.map((a) => a.titulo);
        setOptions([...new Set(names)].filter((n) => n !== v));
        setOpen(true);
      } catch {
        /* sugestões são opcionais: ignora falhas e requisições canceladas */
      }
    }, 200);
  }

  return (
    <div className="relative">
      <label htmlFor={id} className="mb-1 block text-xs text-zinc-400">
        {label}
      </label>
      <input
        id={id}
        value={value}
        autoComplete="off"
        placeholder={placeholder}
        onChange={(e) => handleChange(e.target.value)}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        className="w-full rounded-md border border-white/10 bg-white/5 px-3 py-2 text-sm outline-none placeholder:text-zinc-600 focus:border-emerald-400/60"
      />
      {open && options.length > 0 && (
        <ul
          role="listbox"
          aria-label={`Sugestões de ${label.toLowerCase()}`}
          className="absolute z-10 mt-1 max-h-44 w-full overflow-auto rounded-md border border-white/10 bg-zinc-800 py-1 shadow-lg"
        >
          {options.map((o) => (
            <li key={o} role="option" aria-selected={false}>
              <button
                type="button"
                // onMouseDown: dispara antes do blur do input, que fecharia a lista
                onMouseDown={(e) => {
                  e.preventDefault();
                  onChange(o);
                  setOptions([]);
                  setOpen(false);
                }}
                className="block w-full truncate px-3 py-1.5 text-left text-sm hover:bg-white/10"
              >
                {o}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
