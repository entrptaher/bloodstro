// @ts-check
import { defineConfig, envField, fontProviders } from 'astro/config';
import mdx from '@astrojs/mdx';
import node from '@astrojs/node';
import sitemap from '@astrojs/sitemap';
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';

// Astro's CSP does not hash `is:inline` scripts: hash the layout's theme script here so it runs under the policy
const themeScript = readFileSync(new URL('./src/layouts/Base.astro', import.meta.url), 'utf8').match(/<script is:inline>([\s\S]*?)<\/script>/)[1];
const themeHash = 'sha256-' + createHash('sha256').update(themeScript).digest('base64');
import { memoryCache } from 'astro/config';
import { satteri } from '@astrojs/markdown-satteri';

// Markdown hooks for /hooks (they act only on its markers): BLEED in text, tables whose first column is Group, headings starting with §
const bleed = { name: 'bleed', text(node, ctx) { if (node.value.includes('BLEED')) ctx.replaceNode(node, { type: 'text', value: node.value.replaceAll('BLEED', 'bleed \u{1FA78}') }); } };
const textOf = (n) => n.type === 'text' ? n.value : (n.children || []).map(textOf).join('');
const wounds = () => {
  const seen = {};
  return {
    name: 'wounds',
    element: { filter: [], visit(node, ctx) {
      if (/^h[1-6]$/.test(node.tagName) && textOf(node).startsWith('\u00a7 ')) {
        const base = 'wound-' + textOf(node).slice(2).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
        const k = seen[base] = (seen[base] ?? -1) + 1;
        ctx.setProperty(node, 'id', k ? base + '-' + k : base);
      } else if (node.tagName === 'table') {
        const th = (((node.children || []).find((c) => c.tagName === 'thead') || {}).children || []).find((c) => c.tagName === 'tr');
        const first = th && (th.children || []).find((c) => c.tagName === 'th');
        if (first && textOf(first) === 'Group') ctx.wrapNode(node, { type: 'element', tagName: 'div', properties: { className: ['bank-table'] }, children: [] });
      }
    } },
  };
};

// ASTRO_OUTPUT=server -> SSR with @astrojs/node standalone (dist-ssr); default is static (dist-static).
const ssr = process.env.ASTRO_OUTPUT === 'server';

export default defineConfig({
  site: 'https://fieldnotes.example',
  output: ssr ? 'server' : 'static',
  adapter: ssr ? node({ mode: 'standalone' }) : undefined,
  outDir: ssr ? './dist-ssr' : './dist-static',
  trailingSlash: 'never',
  build: { format: 'directory', inlineStylesheets: 'never' },
  // Shiki's default theme (github-dark), as Bloodstro's default highlighting
  markdown: { processor: satteri({ mdastPlugins: [bleed], hastPlugins: [wounds] }) },
  integrations: [mdx(), sitemap({ i18n: { defaultLocale: 'en', locales: { en: 'en-US', fr: 'fr-FR' } } }), ...(ssr ? [{
    // on-demand demo pages exist only in the server build (the static twin has no adapter)
    name: 'demo-ondemand',
    hooks: { 'astro:config:setup': ({ injectRoute }) => {
      injectRoute({ pattern: '/cookies', entrypoint: './src/ondemand/cookies.astro', prerender: false });
      injectRoute({ pattern: '/island', entrypoint: './src/ondemand/island.astro', prerender: false });
      injectRoute({ pattern: '/session', entrypoint: './src/ondemand/session.astro', prerender: false });
      injectRoute({ pattern: '/cache', entrypoint: './src/ondemand/cache.astro', prerender: false });
      injectRoute({ pattern: '/middleware', entrypoint: './src/ondemand/middleware.astro', prerender: false });
      injectRoute({ pattern: '/admin', entrypoint: './src/ondemand/admin.astro', prerender: false });
      injectRoute({ pattern: '/contact', entrypoint: './src/ondemand/contact.astro', prerender: false });
      injectRoute({ pattern: '/live', entrypoint: './src/ondemand/live.astro', prerender: false });
      injectRoute({ pattern: '/cache/now', entrypoint: './src/ondemand/now.astro', prerender: false });
      injectRoute({ pattern: '/api/time.json', entrypoint: './src/ondemand/time.json.ts', prerender: false });
    } },
  }] : [])],
  // route cache for /cache/now and /api/time.json (server build only)
  ...(ssr ? { cache: { provider: memoryCache() }, routeRules: { '/api/time.json': { maxAge: 5, swr: 30 }, '/cache/now': { maxAge: 5, swr: 30 } } } : {}),
  // CSP for the server build only (Bloodstro's /cookies sets its policy per page): same base directives as Csp.strict()
  security: ssr ? { csp: { directives: ["default-src 'self'", "object-src 'none'", "base-uri 'self'", "form-action 'self'", "img-src 'self' data:"],
    scriptDirective: { resources: ["'self'", "'wasm-unsafe-eval'"], hashes: [themeHash] }, styleDirective: { resources: ["'self'"] } } } : {},
  // fallback only in the server build: a static build would write a /fr/* redirect copy of every English page
  i18n: { defaultLocale: 'en', locales: ['en', 'fr'], routing: { prefixDefaultLocale: false }, ...(ssr ? { fallback: { fr: 'en' } } : {}) },
  // Fonts API, local provider: the /fonts page
  fonts: [{ provider: fontProviders.local(), name: 'Field Serif', cssVariable: '--font-quote', fallbacks: ['serif'],
    options: { variants: [{ weight: 400, style: 'italic', src: ['./src/assets/fonts/FieldSerifItalic.ttf'] }] } }],
  // typed env: the footer reads PUBLIC_EDITION, validated at build
  env: { schema: { PUBLIC_EDITION: envField.string({ context: 'client', access: 'public', default: 'first edition', max: 40 }) } },
  redirects: { '/posts/[slug]': '/blog/[slug]' },
});
