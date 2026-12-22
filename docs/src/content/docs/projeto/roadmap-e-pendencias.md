---
title: Roadmap e pendências
description: Fases concluídas, o que está pendente e os limites assumidos.
---

## Fases

1. Fundação, scan básico, streaming com `Range` e player web.
2. Scan incremental e processamento em segundo plano.
3. Detecção e resolução de duplicatas.
4. Edição de metadados, capas e sugestões.
5. Lixeira segura e organização automática.
6. Interface completa, fila, atalhos, auditoria e polimento.
7. Depois das fases: favoritas, playlists, licenças e créditos, MusicBrainz e letras, estatísticas, fila no servidor, aleatório como fila real, podcasts, exportação de playlist (com conversão para MP3) e botão de playlist no player.

## Pendente

- [ ] Passar um leitor de tela e checar contraste (acessibilidade): requer teste manual.
- [ ] Modo demonstração somente leitura (`DEMO_MODE`): adiado.

## Limites assumidos

- **Exportação**: quem copia é o servidor (no Docker, monte o pendrive como volume); sem download em ZIP; o estado dos jobs é em memória; a estimativa com conversão é aproximada.
- **Podcasts**: sem posição/velocidade por episódio; episódios não entram em playlists.
- **Playlists**: sem arrastar para reordenar, sem playlists inteligentes e sem importar M3U.
- **Um worker**: progresso do scan e "tocando agora" ficam em memória.

O planejamento completo, com decisões e histórico, está em `PLANEJAMENTO.md` na raiz do repositório.
