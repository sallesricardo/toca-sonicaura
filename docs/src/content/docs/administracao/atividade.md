---
title: Atividade e auditoria
description: O log de ações, retenção, exportação e limpeza.
---

**Configurações › Atividade** registra logins (e bloqueios), cadastros, scans, edições, lixeira, duplicatas, organização, exportações de playlist e reproduções.

- Administradores veem a atividade de **todos**; usuários comuns, só a **própria**.
- Filtre por tipo de ação e busque por texto.
- **Exportar** em CSV (UTF-8 com BOM, células neutralizadas contra injeção de fórmula) ou JSON.
- **Retenção**: reproduções são apagadas após `AUDIT_PLAY_RETENTION_DAYS` (90) e as demais ações após `AUDIT_RETENTION_DAYS` (365), ao iniciar e a cada 24 h; `0` guarda para sempre.
- **Limpeza manual** (admin): apaga registros mais antigos que N dias, com uma simulação que só conta antes de confirmar.

As reproduções também ficam na tabela `track_plays`, independente da retenção do log, para as estatísticas e a ordenação por mais tocadas.
