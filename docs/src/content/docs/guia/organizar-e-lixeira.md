---
title: Organizar e lixeira
description: Reorganizar a pasta com segurança e recuperar arquivos.
---

## Organizar

Em **Configurações › Organizar**, defina o modelo de caminho (padrão `{Artista}/{Álbum}/{Número} - {Título}.{ext}`). Campos: `{Artista}` (do álbum), `{ArtistaFaixa}`, `{Álbum}`, `{Número}`, `{Título}`, `{Ano}`, `{Gênero}`, `{ext}`.

1. **Pré-visualização obrigatória**: mostra o que seria movido e gera um `plan_hash`.
2. **Executar**: só funciona com esse `plan_hash`; se algo mudou desde a prévia, o app recusa (409) e você refaz a prévia.

Regras de segurança:

- Nomes são sanitizados (`/ \ : * ? " < > |` viram `_`; nomes reservados do Windows e pontos/espaços finais são tratados).
- Faixas em conflito (mesmo destino ou destino ocupado) **ficam onde estão**.
- A execução é **tudo ou nada**: se um movimento falhar, os anteriores são desfeitos.
- Faixas fora de `MUSIC_DIR` não são movidas; imagens soltas (`folder.jpg`) não acompanham as faixas.

## Lixeira

Excluir uma faixa **move** o arquivo para `TRASH_DIR/<data>_<nome>`; nunca apaga na hora (funciona entre discos diferentes).

- **Restaurar** recria as pastas e, se o caminho original estiver ocupado, devolve como `nome (restaurada).ext`: nunca sobrescreve.
- **Excluir definitivamente** apaga o arquivo; a faixa fica como registro invisível, sem hashes, e a auditoria marca `purged`.
