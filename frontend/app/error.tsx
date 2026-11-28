"use client";

export default function Error({ error, reset }: { error: Error; reset: () => void }) {
  return (
    <div className="flex min-h-dvh flex-col items-center justify-center gap-3 bg-zinc-950 p-6 text-center text-zinc-100">
      <h1 className="text-lg font-semibold">Algo deu errado na interface</h1>
      <p className="max-w-md text-sm text-zinc-400">{error.message || "Erro inesperado."}</p>
      <p className="text-xs text-zinc-500">Sua biblioteca não foi afetada. Tente recarregar a tela.</p>
      <button onClick={reset} className="rounded-full bg-emerald-400 px-4 py-2 text-sm font-medium text-zinc-950 hover:bg-emerald-300">
        Tentar de novo
      </button>
    </div>
  );
}
