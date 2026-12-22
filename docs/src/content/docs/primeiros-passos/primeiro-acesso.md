---
title: Primeiro acesso
description: Criando a conta de administrador e escaneando a biblioteca.
---

1. Abra o app. Como o login é obrigatório por padrão, você verá só a tela de entrada.
2. **Cadastre a primeira conta**: ela vira **administradora**. Depois disso o cadastro fecha; as demais contas são criadas por um admin em **Configurações › Usuários**.
3. Abra a engrenagem (**Configurações**) › **Escanear** › **Escanear biblioteca**. A barra de progresso aparece no cabeçalho.
4. Volte à **Biblioteca** e toque uma faixa.

## O que o scan faz

- Percorre `MUSIC_DIR` recursivamente (`.mp3`, `.flac`, `.m4a`, `.ogg`, `.wav`).
- É **incremental**: compara data de modificação e tamanho, então só reprocessa o que mudou.
- Marca como ausentes os arquivos que sumiram do disco (nada é apagado do banco).
- Extrai capas embutidas ou externas (`cover.jpg`, `folder.jpg`…).
- Ao terminar, roda a detecção de duplicatas. As decisões que você já tomou são preservadas.

:::note
Sem login (`AUTH_REQUIRED=false`) o app abre direto, mas favoritas, filas e histórico por usuário não existem. Veja [Segurança](/administracao/seguranca/).
:::
