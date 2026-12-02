"use client";

import { useCallback, useEffect, useId, useRef, useState } from "react";
import { createPortal } from "react-dom";

export type RowMenuItem = {
  label: string;
  icon: React.ReactNode;
  onSelect: () => void;
  danger?: boolean;
  /** Mostra o item, mas sem permitir a ação (explique o motivo em `hint`) */
  disabled?: boolean;
  hint?: string;
};

const MENU_W = 224; // 14rem
const ITEM_H = 40;

/** Botão de três pontinhos (vertical) que abre um menu de ações da linha. */
export default function RowMenu({ label, items, className = "" }: { label: string; items: RowMenuItem[]; className?: string }) {
  const [pos, setPos] = useState<{ left: number; top: number } | null>(null);
  const btn = useRef<HTMLButtonElement>(null);
  const menu = useRef<HTMLDivElement>(null);
  const id = useId();
  const open = pos !== null;

  const close = useCallback((refocus = true) => {
    setPos(null);
    if (refocus) btn.current?.focus();
  }, []);

  function toggle() {
    if (open) return close();
    const r = btn.current!.getBoundingClientRect();
    const h = items.length * ITEM_H + 8;
    const top = r.bottom + h > window.innerHeight - 8 ? Math.max(8, r.top - h) : r.bottom; // abre para cima se faltar espaço
    const left = Math.min(Math.max(8, r.right - MENU_W), window.innerWidth - MENU_W - 8);
    setPos({ left, top });
  }

  // foca o primeiro item ao abrir; fecha com clique fora, Esc, rolagem ou redimensionamento
  useEffect(() => {
    if (!open) return;
    menu.current?.querySelector<HTMLElement>('[role="menuitem"]')?.focus();
    const onDown = (e: MouseEvent) => {
      const t = e.target as Node;
      if (!menu.current?.contains(t) && !btn.current?.contains(t)) close(false);
    };
    const onScroll = () => close(false);
    document.addEventListener("mousedown", onDown);
    window.addEventListener("resize", onScroll);
    window.addEventListener("scroll", onScroll, true);
    return () => {
      document.removeEventListener("mousedown", onDown);
      window.removeEventListener("resize", onScroll);
      window.removeEventListener("scroll", onScroll, true);
    };
  }, [open, close]);

  function onKey(e: React.KeyboardEvent) {
    const els = Array.from(menu.current?.querySelectorAll<HTMLElement>('[role="menuitem"]') ?? []);
    const i = els.indexOf(document.activeElement as HTMLElement);
    if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation();
      close();
    } else if (e.key === "ArrowDown") {
      e.preventDefault();
      els[(i + 1) % els.length]?.focus();
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      els[(i - 1 + els.length) % els.length]?.focus();
    } else if (e.key === "Home") {
      e.preventDefault();
      els[0]?.focus();
    } else if (e.key === "End") {
      e.preventDefault();
      els[els.length - 1]?.focus();
    } else if (e.key === "Tab") {
      close(false);
    }
  }

  return (
    <>
      <button
        ref={btn}
        type="button"
        onClick={toggle}
        aria-label={label}
        title="Mais ações"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? id : undefined}
        className={`rounded-full p-2 text-zinc-500 transition hover:bg-white/10 hover:text-white ${open ? "bg-white/10 text-white" : ""} ${className}`}
      >
        <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden>
          <circle cx="12" cy="5" r="2" />
          <circle cx="12" cy="12" r="2" />
          <circle cx="12" cy="19" r="2" />
        </svg>
      </button>
      {open &&
        createPortal(
          <div
            ref={menu}
            id={id}
            role="menu"
            aria-label={label}
            onKeyDown={onKey}
            style={{ position: "fixed", left: pos.left, top: pos.top, width: MENU_W }}
            className="z-50 rounded-lg border border-white/10 bg-zinc-900 py-1 text-sm shadow-xl shadow-black/50"
          >
            {items.map((it) => (
              <button
                key={it.label}
                role="menuitem"
                type="button"
                tabIndex={-1}
                aria-disabled={it.disabled || undefined}
                title={it.hint}
                onClick={() => {
                  if (it.disabled) return;
                  close(false);
                  it.onSelect();
                }}
                className={`flex h-10 w-full items-center gap-3 px-3 text-left outline-none transition ${
                  it.disabled
                    ? "cursor-not-allowed text-zinc-600"
                    : `hover:bg-white/10 focus:bg-white/10 ${it.danger ? "text-red-300" : "text-zinc-200"}`
                }`}
              >
                <span className="shrink-0 text-zinc-400" aria-hidden>{it.icon}</span>
                {it.label}
              </button>
            ))}
          </div>,
          document.body,
        )}
    </>
  );
}
