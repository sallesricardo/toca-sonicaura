"use client";

import { useState } from "react";
import { coverUrl } from "@/lib/api";

type Props = {
  albumId: number | null;
  hasCover: boolean;
  size: number;
  className?: string;
};

/** Capa do álbum com um espaço reservado quando não há capa (ou ela falha ao carregar). */
export default function Cover({ albumId, hasCover, size, className = "" }: Props) {
  const [failedId, setFailedId] = useState<number | null>(null);
  const show = hasCover && albumId != null && failedId !== albumId;
  const box = { width: size, height: size };

  return show ? (
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src={coverUrl(albumId)}
      alt=""
      loading="lazy"
      style={box}
      onError={() => setFailedId(albumId)}
      className={`shrink-0 rounded object-cover ${className}`}
    />
  ) : (
    <span
      aria-hidden
      style={box}
      className={`flex shrink-0 items-center justify-center rounded bg-white/5 text-zinc-600 ${className}`}
    >
      <svg width={size * 0.45} height={size * 0.45} viewBox="0 0 24 24" fill="currentColor">
        <path d="M12 3v10.55A4 4 0 1 0 14 17V7h4V3z" />
      </svg>
    </span>
  );
}
