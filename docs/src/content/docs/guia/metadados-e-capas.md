---
title: Metadados e capas
description: Editar tags, sugestões de autocompletar e capas de álbum.
---

## Editar metadados

Pelo menu da faixa ou em massa. As alterações são gravadas **no arquivo de áudio**: o app escreve as tags numa cópia temporária e só então substitui o original (se algo falhar, o arquivo fica intacto). Depois relê o arquivo para preencher o banco, então um novo scan não encontra diferença.

Campos: título, artista, artista do álbum, álbum, número da faixa, gênero e ano. Enviar vazio apaga a tag.

Ao digitar artista ou álbum, o app sugere os que já existem (sem acentos e tolerando erros de digitação), evitando duplicar "Beatles" e "The Beatles".

:::note[Faixas não editáveis]
Uma faixa com `editavel = false` (definido em Licença e origem) recusa a edição: o menu mostra "Editar metadados" desabilitado.
:::

## Capas

- A capa vem da imagem embutida (copiada para `COVERS_DIR`) ou de `cover`, `folder` ou `front` (`.jpg`/`.png`/`.webp`) na pasta.
- O "Álbum Desconhecido" não recebe capa.
- Dá para **trocar** a capa (JPEG, PNG ou WebP até 5 MB) ou **removê-la**. A troca vale só para o cache do app; um novo scan não a sobrescreve. Removida, o próximo scan volta a procurar.
