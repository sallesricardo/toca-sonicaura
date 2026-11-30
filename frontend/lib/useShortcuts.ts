"use client";

import { useEffect, useRef } from "react";

export type ShortcutHandlers = {
  toggle: () => void;
  seekBy: (seconds: number) => void;
  volumeBy: (delta: number) => void;
  mute: () => void;
  next: () => void;
  prev: () => void;
  shuffle: () => void;
  repeat: () => void;
  queue: () => void;
  favorite: () => void;
  focusSearch: () => void;
  help: () => void;
};

function isTyping(el: EventTarget | null): boolean {
  if (!(el instanceof HTMLElement)) return false;
  return el.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(el.tagName);
}

/** Atalhos globais do player. Ignorados ao digitar, com modal aberto ou com ctrl/meta/alt. */
export function useShortcuts(handlers: ShortcutHandlers) {
  const ref = useRef(handlers);
  useEffect(() => {
    ref.current = handlers;
  });

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (e.ctrlKey || e.metaKey || e.altKey || e.defaultPrevented) return;
      if (isTyping(e.target) || document.querySelector("dialog[open]")) return;
      const h = ref.current;
      const t = e.target as HTMLElement | null;
      const key = e.key;

      // Em botões o espaço/enter ativam o botão, exceto os que pedem o atalho global
      if (key === " ") {
        if (t && (t.tagName === "BUTTON" || t.tagName === "A") && !t.hasAttribute("data-global-keys")) return;
        e.preventDefault();
        h.toggle();
        return;
      }
      switch (key) {
        case "ArrowRight":
          e.preventDefault();
          h.seekBy(e.shiftKey ? 30 : 5);
          return;
        case "ArrowLeft":
          e.preventDefault();
          h.seekBy(e.shiftKey ? -30 : -5);
          return;
        case "ArrowUp":
          if (!e.shiftKey) return;
          e.preventDefault();
          h.volumeBy(0.05);
          return;
        case "ArrowDown":
          if (!e.shiftKey) return;
          e.preventDefault();
          h.volumeBy(-0.05);
          return;
      }
      if (e.shiftKey && key !== "?") return;
      switch (key.toLowerCase()) {
        case "m": h.mute(); break;
        case "n": h.next(); break;
        case "p": h.prev(); break;
        case "s": h.shuffle(); break;
        case "r": h.repeat(); break;
        case "q": h.queue(); break;
        case "f": h.favorite(); break;
        case "/": e.preventDefault(); h.focusSearch(); break;
        case "?": h.help(); break;
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);
}
