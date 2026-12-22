---
title: Player e fila
description: Como a fila funciona, o modo aleatório e a retomada em outros dispositivos.
---

## Player

- Título da aba com música e artista; controles na tela de bloqueio (Media Session).
- O avanço para a próxima faixa acontece no próprio evento de fim da faixa, então funciona com a **tela bloqueada**.
- Mudo e volume persistentes; repetir fila / uma faixa.
- Botão **+ playlist** ao lado do coração adiciona a faixa atual a uma playlist (não aparece em episódios de podcast).
- Se outro dispositivo seu está tocando, uma faixa acima do player mostra o que é e oferece **Continuar aqui**.

## A fila

Tocar uma faixa da biblioteca (ou das favoritas) monta a fila com **ela e as 30 seguintes**, na ordem da lista na tela. Quando restam menos de 30 à frente, o app busca mais 20 no servidor e guarda as últimas 30 já tocadas para você voltar.

- Clicar numa faixa que não é a próxima recomeça a fila a partir dela; clicar na próxima só avança.
- Playlists, álbuns e episódios entram inteiros.
- **Limpar o que vem depois** esvazia o restante e para o reabastecimento.
- Com login, a fila é **sua e fica no servidor** (ordem, faixa atual, posição, aleatório e repetir): abre igual em outro dispositivo. Grava 1,5 s após cada mudança, a cada 15 s tocando e ao fechar a página.

### Aba Fila

Mostra a fila inteira, com a barra de ações fixa ao rolar. Dá para reordenar arrastando ou com ↑ ↓, remover faixas, "ir para a atual" e **salvar como playlist**.

## Modo aleatório

- **Tocando**: ligar o aleatório embaralha a fila, com a faixa atual no topo.
- **Pausado ou parado**: ligar descarta a fila e cria uma nova **toda sorteada**, com 31 itens e a primeira pronta para tocar (é só dar play). O sorteio usa a última lista exibida (busca/filtros) ou a biblioteca toda.
- A fila aleatória segue as mesmas regras da sequencial: o servidor sorteia mais 20 quando restam menos de 30, sem repetir as que já estão na fila.
- **Clicar numa faixa para tocar com o aleatório ligado o desliga**: a fila vira a faixa clicada seguida das próximas da lista.
- Desligar manualmente deixa a fila como está.
