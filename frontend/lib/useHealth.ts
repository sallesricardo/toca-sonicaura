"use client";

import { useEffect, useState } from "react";
import { fetchHealth } from "./api";

export type HealthState = {
  /** null = ainda não sabemos */
  online: boolean | null;
  authRequired: boolean;
  /** a tela de login vem antes de tudo */
  loginRequired: boolean;
  registrationOpen: boolean;
  /** o backend oferece a busca de metadados no MusicBrainz */
  musicbrainzEnabled: boolean;
  /** identificação pelo som (AcoustID) disponível */
  acoustidEnabled: boolean;
  /** letras pelo LRCLIB */
  lyricsEnabled: boolean;
};

/** Verifica o backend periodicamente (mais rápido enquanto está fora do ar). */
export function useHealth(): HealthState {
  const [state, setState] = useState<HealthState>({ online: null, authRequired: false, loginRequired: false, registrationOpen: true, musicbrainzEnabled: false, acoustidEnabled: false, lyricsEnabled: false });

  useEffect(() => {
    let alive = true;
    let timer: ReturnType<typeof setTimeout>;
    async function ping() {
      let ok = false;
      try {
        const h = await fetchHealth();
        ok = true;
        if (alive) setState({ online: true, authRequired: h.auth_required, loginRequired: h.login_required, registrationOpen: h.registration_open, musicbrainzEnabled: !!h.musicbrainz_enabled, acoustidEnabled: !!h.acoustid_enabled, lyricsEnabled: !!h.lyrics_enabled });
      } catch {
        if (alive) setState((s) => ({ ...s, online: false }));
      }
      if (alive) timer = setTimeout(ping, ok ? 15000 : 4000);
    }
    ping();
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, []);

  return state;
}
