---
title: Duplicatas
description: Como são detectadas e como resolver.
---

## Detecção em quatro camadas

1. **Nome + tamanho**.
2. **Hash parcial** (início e fim do arquivo).
3. **Hash completo**.
4. **Fingerprint acústico** (Chromaprint): acha a mesma música mesmo em formatos ou tags diferentes. Usa CPU (`FINGERPRINT_WORKERS`) e precisa de `libchromaprint` e `ffmpeg`; se faltarem, é pulada. A primeira análise de ~5000 faixas leva alguns minutos; as seguintes usam cache.

A detecção roda ao final de cada scan e pode ser refeita em **Configurações › Duplicatas** sem reescanear o disco.

## Sugestão de original

Cada grupo traz uma recomendação, nesta ordem de preferência: **sem perdas**, maior **bitrate**, mais **metadados**, maior **tamanho** e a mais **antiga**.

## Resolvendo

Para cada duplicata:

- **Manter**: fica a recomendada e a outra vai para a lixeira.
- **Inverter**: fica a outra.
- **Ignorar**: marca como falso positivo; ela **não volta** nas próximas análises.
