# Documentação do Toca SonicAura

Site feito com [Astro](https://astro.build) + [Starlight](https://starlight.astro.build). Aqui estão só o conteúdo (`src/content/docs/`) e o `astro.config.mjs`.

## Instalando o Astro nesta pasta

```bash
cd docs
npm create astro@latest . -- --template starlight --no-install --no-git   # aceite manter os arquivos existentes
npm install
npm run dev      # http://localhost:4321
npm run build    # gera ./dist
```

Se o assistente sobrescrever `astro.config.mjs` ou `src/content.config.ts`, restaure os desta pasta (a barra lateral está toda declarada ali, por `slug`). Para criar uma página nova: arquivo `.md` em `src/content/docs/<seção>/` com `title` e `description` no cabeçalho, e uma linha `{ slug: "<seção>/<nome>" }` na barra lateral.

> A página `referencia/variaveis-de-ambiente` e a `referencia/api` vêm do `README.md` do projeto; se mudarem lá, atualize aqui também.
