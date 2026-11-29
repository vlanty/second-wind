// The project site: articles from ../kb and documentation from ../docs (copied by
// scripts/sync-content.mjs before each build). Not for search engines: no `site`, so no
// sitemap, plus a robots meta tag here and an X-Robots-Tag header in public/_headers.
import { defineConfig } from "astro/config";
import starlight from "@astrojs/starlight";

const REPO = "https://github.com/vlanty/second-wind";

export default defineConfig({
  integrations: [
    starlight({
      title: "Second Wind",
      logo: { src: "./src/assets/avatar.png", alt: "Vita" },
      favicon: "/favicon.png",
      defaultLocale: "root",
      locales: {
        root: { label: "English", lang: "en" },
        ru: { label: "Русский", lang: "ru" },
      },
      social: [{ icon: "github", label: "GitHub", href: REPO }],
      head: [
        { tag: "meta", attrs: { name: "robots", content: "noindex, nofollow" } },
        { tag: "link", attrs: { rel: "apple-touch-icon", href: "/apple-touch-icon.png" } },
      ],
      customCss: [
        "@fontsource/onest/400.css",
        "@fontsource/onest/500.css",
        "@fontsource/onest/700.css",
        "@fontsource/onest/800.css",
        "./src/styles/theme.css",
      ],
      components: { Footer: "./src/components/Footer.astro", Header: "./src/components/Header.astro" },
      sidebar: [
        { label: "Articles", translations: { ru: "Статьи" }, items: [{ autogenerate: { directory: "articles" } }] },
        { label: "Methods", translations: { ru: "Методики" }, items: [{ autogenerate: { directory: "methods" } }] },
        { label: "Documentation", translations: { ru: "Документация" }, items: [{ autogenerate: { directory: "docs" } }] },
      ],
      pagination: false,
    }),
  ],
});
