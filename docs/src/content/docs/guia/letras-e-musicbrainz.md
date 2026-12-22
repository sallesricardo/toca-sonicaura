---
title: Letras e MusicBrainz
description: Serviços opcionais que consultam a internet (desligados por padrão).
---

:::caution[Privacidade]
Os dois serviços vêm **desligados** porque enviam dados da faixa a terceiros. Ligue apenas se concordar.
:::

## Letras (LRCLIB)

`LRCLIB_ENABLED=true` habilita **Letra** no menu da faixa (qualquer usuário). A busca é exata por título/artista/álbum/duração e, se falhar, aproximada (conferindo a duração, ±3 s). A letra fica guardada no banco; letras sincronizadas acompanham a faixa e permitem ir para uma linha. Envia título, artista, álbum e duração ao [LRCLIB](https://lrclib.net).

## MusicBrainz (admin)

`MUSICBRAINZ_ENABLED=true` e `MUSICBRAINZ_CONTACT` (e-mail ou site, exigido pelo MusicBrainz) habilitam **Buscar no MusicBrainz**. O diálogo lista candidatos, mostra **campo a campo o que mudaria** e só grava o que você escolher: artista, álbum, ano, número, gênero e capa (via Cover Art Archive). As consultas respeitam 1 por segundo e ficam em cache por 24 h.

## Identificar pelo som (AcoustID)

Com `ACOUSTID_API_KEY` (gratuita) o diálogo ganha **Identificar pelo som**, útil para arquivos sem tags. Envia a impressão sonora, não o áudio. Precisa de `libchromaprint`/`fpcalc` e `ffmpeg`.
