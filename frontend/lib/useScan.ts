"use client";

import { useCallback, useEffect, useState } from "react";
import { fetchScanStatus, startJob, type JobKind, type ScanStatus } from "./api";

/** Acompanha o job de scan/detecção em background (com retomada após recarregar). */
export function useScan() {
  const [scan, setScan] = useState<ScanStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  // Só mostra o resumo de um job acompanhado nesta sessão (não um antigo)
  const [showResult, setShowResult] = useState(false);
  // Muda sempre que os dados no backend mudaram: listas devem recarregar
  const [dataVersion, setDataVersion] = useState(0);

  const running = scan?.state === "running";
  const bump = useCallback(() => setDataVersion((v) => v + 1), []);

  useEffect(() => {
    fetchScanStatus()
      .then((st) => {
        if (st.state === "running") {
          setScan(st);
          setShowResult(true);
        }
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (!running) return;
    let ticks = 0;
    const timer = setInterval(async () => {
      try {
        const st = await fetchScanStatus();
        setScan(st);
        ticks += 1;
        if (st.state !== "running" || ticks % 2 === 0) bump();
      } catch {
        setError("Conexão com o backend perdida durante o scan.");
      }
    }, 500);
    return () => clearInterval(timer);
  }, [running, bump]);

  const start = useCallback(async (kind: JobKind) => {
    setError(null);
    setShowResult(true);
    try {
      const st = await startJob(kind);
      setScan(st);
      // Job rápido (biblioteca pequena ou sem mudanças) já pode ter terminado antes da resposta:
      // então nunca estaremos "running" para o polling e as listas não recarregariam.
      if (st.state !== "running") setDataVersion((v) => v + 1);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Falha ao iniciar.");
    }
  }, []);

  return { scan, running, error, showResult, dataVersion, bump, start };
}
