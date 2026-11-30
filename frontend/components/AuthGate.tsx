"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { UNAUTHORIZED_EVENT, fetchMe, refreshMediaToken, setMediaToken, setToken, type Me } from "@/lib/api";
import { useHealth } from "@/lib/useHealth";
import LoginScreen from "./LoginScreen";
import Shell from "./Shell";

type Phase = "checking" | "login" | "ready";

const MEDIA_REFRESH_MS = 60 * 60 * 1000; // o token de mídia vale 24 h; renova a cada hora

/** Porta de entrada: com login obrigatório, nada do app é montado antes de entrar. */
export default function AuthGate() {
  const health = useHealth();
  const [phase, setPhase] = useState<Phase>("checking");
  const [me, setMe] = useState<Me | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const booted = useRef(false);

  const enter = useCallback(async () => {
    const profile = await fetchMe();
    if (profile && (await refreshMediaToken())) {
      setMe(profile);
      setNotice(null);
      setPhase("ready");
      return true;
    }
    setToken(null);
    setMediaToken(null);
    setMe(null);
    setPhase("login");
    return false;
  }, []);

  // Primeira verificação, assim que o backend responde
  const online = health.online;
  const loginRequired = health.loginRequired;
  useEffect(() => {
    if (!online || booted.current) return;
    booted.current = true;
    void (async () => {
      if (!loginRequired) setPhase("ready"); // modo antigo: login opcional, dentro do app
      else await enter();
    })();
  }, [online, loginRequired, enter]);

  // Sessão expirada, conta desativada ou token recusado: volta para a tela de login
  useEffect(() => {
    if (!loginRequired) return;
    const onUnauthorized = () => {
      setMediaToken(null);
      setMe(null);
      setNotice("Sua sessão terminou. Entre novamente.");
      setPhase("login");
    };
    window.addEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
  }, [loginRequired]);

  useEffect(() => {
    if (phase !== "ready" || !loginRequired) return;
    const t = setInterval(() => void refreshMediaToken(), MEDIA_REFRESH_MS);
    return () => clearInterval(t);
  }, [phase, loginRequired]);

  if (phase === "ready")
    return (
      <Shell
        initialMe={me}
        loginRequired={loginRequired}
        onLogout={() => {
          setMediaToken(null);
          setMe(null);
          setNotice(null);
          setPhase("login");
        }}
      />
    );

  if (phase === "login")
    return (
      <LoginScreen
        registrationOpen={health.registrationOpen}
        notice={notice}
        onLoggedIn={async () => {
          if (!(await enter())) throw new Error("Não foi possível iniciar a sessão.");
        }}
      />
    );

  return (
    <main className="flex min-h-dvh items-center justify-center bg-zinc-950 px-4 text-sm text-zinc-500">
      {online === false ? "Não foi possível falar com o backend. Tentando de novo…" : "Carregando…"}
    </main>
  );
}
