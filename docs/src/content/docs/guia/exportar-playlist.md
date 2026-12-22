---
title: Exportar playlist
description: Copiar uma playlist para uma pasta ou pendrive, com conversão opcional para MP3.
---

Na playlist, **Exportar…** (para administradores) copia os arquivos para uma **subpasta de `EXPORT_DIR`** no servidor.

## Passo a passo

1. Abra a playlist e clique em **Exportar…**.
2. Escolha a **subpasta de destino** (use `/` para subpastas; as que já existem aparecem como sugestão).
3. Marque as opções e clique **Exportar**. Acompanhe o progresso e cancele se precisar.

## Opções

| Opção | O que faz |
|---|---|
| Numerar os arquivos | Nomes `01 - Artista - Título.ext`, para aparelhos que listam por nome seguirem a ordem da playlist. |
| Criar `.m3u8` | Arquivo com a ordem, para players que o leem. |
| Converter para MP3 | Só o que **não** é MP3 (FLAC, WAV, M4A…). Veja abaixo. |

Caracteres proibidos no FAT são trocados nos nomes.

## Conversão para MP3

- Acontece **só na cópia exportada**: a biblioteca e os originais não mudam.
- Qualidades: 128, 192, **256 kbps (padrão)**, 320 ou VBR V0.
- Tags e capa são mantidas (ID3v2.3, que os aparelhos antigos leem melhor). Arquivos MP3 são copiados como estão, sem recodificar.
- O diálogo mostra o **tamanho estimado**, e a verificação de espaço usa essa estimativa (é aproximada).
- Exige `ffmpeg` no servidor; sem ele, pedir conversão devolve erro 503. É bem mais lenta que copiar.

## Garantias

- **Espaço livre** é conferido antes de começar; o job também para se o disco encher.
- **Repetir a exportação só copia o que falta**: mesmo nome e tamanho é pulado (arquivo convertido é pulado se for mais novo que o original). Nada é apagado do destino.
- Cada arquivo é gravado como `.part` e renomeado ao terminar, então cancelar não deixa arquivo pela metade.
- **Uma exportação por vez.** A pessoa só escolhe a subpasta, nunca um caminho livre do servidor (`..` e caminhos absolutos são recusados).

:::note[Limites]
Quem copia é o **servidor**: no Docker o pendrive precisa estar montado como volume. Não existe download em ZIP pelo navegador. O andamento fica em memória: se o servidor reiniciar, inicie de novo e só o que faltou será copiado.
:::
