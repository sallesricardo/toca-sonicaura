// @ts-check
import { defineConfig } from "astro/config";
import starlight from "@astrojs/starlight";

// https://starlight.astro.build/reference/configuration/
export default defineConfig({
  // Se for publicar (GitHub Pages, por exemplo), ajuste `site` e `base`:
  // site: "https://SEU-USUARIO.github.io",
  // base: "/toca-sonicaura",
  integrations: [
    starlight({
      title: "Toca SonicAura",
      description: "Documentação do Toca SonicAura: gerenciador e player de músicas locais, com podcasts, playlists e organização automática.",
      defaultLocale: "root",
      locales: {
        root: { label: "Português (Brasil)", lang: "pt-BR" },
      },
      // social: [{ icon: "github", label: "GitHub", href: "https://github.com/SEU-USUARIO/toca-sonicaura" }],
      // editLink: { baseUrl: "https://github.com/SEU-USUARIO/toca-sonicaura/edit/main/docs/" },
      lastUpdated: true,
      tableOfContents: { minHeadingLevel: 2, maxHeadingLevel: 3 },
      sidebar: [
        {
          label: "Primeiros passos",
          items: [
            { slug: "primeiros-passos/visao-geral" },
            { slug: "primeiros-passos/instalacao" },
            { slug: "primeiros-passos/docker" },
            { slug: "primeiros-passos/primeiro-acesso" },
          ],
        },
        {
          label: "Guia de uso",
          items: [
            { slug: "guia/biblioteca" },
            { slug: "guia/player-e-fila" },
            { slug: "guia/playlists" },
            { slug: "guia/exportar-playlist" },
            { slug: "guia/podcasts" },
            { slug: "guia/favoritas-e-historico" },
            { slug: "guia/metadados-e-capas" },
            { slug: "guia/duplicatas" },
            { slug: "guia/organizar-e-lixeira" },
            { slug: "guia/licencas-e-creditos" },
            { slug: "guia/letras-e-musicbrainz" },
            { slug: "guia/atalhos" },
          ],
        },
        {
          label: "Administração",
          items: [
            { slug: "administracao/usuarios-e-permissoes" },
            { slug: "administracao/atividade" },
            { slug: "administracao/estatisticas" },
            { slug: "administracao/seguranca" },
            { slug: "administracao/backup-e-manutencao" },
          ],
        },
        {
          label: "Referência",
          items: [
            { slug: "referencia/variaveis-de-ambiente" },
            { slug: "referencia/api" },
            { slug: "referencia/arquitetura" },
            { slug: "referencia/testes-e-ci" },
          ],
        },
        {
          label: "Projeto",
          items: [{ slug: "projeto/roadmap-e-pendencias" }],
        },
      ],
    }),
  ],
});
