import { apiFetch, errorMessage } from "./client";

export type NameCount = { nome: string; faixas: number };

export type AdminStats = {
  gerado_em: string;
  biblioteca: {
    arquivos: number; ausentes: number; na_lixeira: number; duplicadas: number; bytes: number; duracao_segundos: number;
    bitrate_medio_kbps: number | null; artistas: number; albuns: number; albuns_com_capa: number; generos: number;
    com_licenca: number; sem_licenca: number; bloqueadas_para_edicao: number;
  };
  formatos: { formato: string; faixas: number; bytes: number }[];
  decadas: NameCount[];
  generos: NameCount[];
  artistas: NameCount[];
  armazenamento: {
    pasta_musicas_existe: boolean; lixeira_bytes: number; lixeira_arquivos: number; capas_bytes: number;
    capas_arquivos: number; banco_bytes: number | null; disco_total_bytes: number | null; disco_livre_bytes: number | null;
  };
  banco: { motor: string; total_registros: number; tabelas: { tabela: string; registros: number }[] };
  uso: {
    usuarios: number; usuarios_ativos: number; administradores: number; reproducoes: number; reproducoes_7_dias: number;
    reproducoes_30_dias: number; playlists: number; favoritas: number; letras_guardadas: number; filas_salvas: number;
    registros_de_auditoria: number;
  };
  mais_tocadas: { track_id: number; titulo: string; artista: string | null; reproducoes: number }[];
  ultimo_scan: {
    tipo: string; estado: string; iniciado_em: string | null; terminado_em: string | null;
    novos: number; atualizados: number; ausentes: number; erros: number;
  } | null;
};

export async function fetchAdminStats(signal?: AbortSignal): Promise<AdminStats> {
  const res = await apiFetch("/api/admin/stats", { signal, cache: "no-store" });
  if (!res.ok) throw new Error(await errorMessage(res, "Falha ao carregar as estatísticas"));
  return res.json();
}
