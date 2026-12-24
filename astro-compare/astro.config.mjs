// @ts-check
import { defineConfig, envField } from 'astro/config';
import mdx from '@astrojs/mdx';
import node from '@astrojs/node';
import { memoryCache } from 'astro/config';

// ASTRO_OUTPUT=server -> SSR with @astrojs/node standalone (dist-ssr); default is static (dist-static).
const ssr = process.env.ASTRO_OUTPUT === 'server';

export default defineConfig({
  site: 'https://fieldnotes.example',
  output: ssr ? 'server' : 'static',
  adapter: ssr ? node({ mode: 'standalone' }) : undefined,
  outDir: ssr ? './dist-ssr' : './dist-static',
  trailingSlash: 'never',
  build: { format: 'directory', inlineStylesheets: 'never' },
  markdown: { shikiConfig: { theme: 'css-variables' } },
  integrations: [mdx(), ...(ssr ? [{
    // on-demand demo pages exist only in the server build (the static twin has no adapter)
    name: 'demo-ondemand',
    hooks: { 'astro:config:setup': ({ injectRoute }) => {
      injectRoute({ pattern: '/cookies', entrypoint: './src/ondemand/cookies.astro', prerender: false });
      injectRoute({ pattern: '/island', entrypoint: './src/ondemand/island.astro', prerender: false });
      injectRoute({ pattern: '/session', entrypoint: './src/ondemand/session.astro', prerender: false });
      injectRoute({ pattern: '/cache', entrypoint: './src/ondemand/cache.astro', prerender: false });
      injectRoute({ pattern: '/live', entrypoint: './src/ondemand/live.astro', prerender: false });
      injectRoute({ pattern: '/cache/now', entrypoint: './src/ondemand/now.astro', prerender: false });
      injectRoute({ pattern: '/api/time.json', entrypoint: './src/ondemand/time.json.ts', prerender: false });
    } },
  }] : [])],
  // route cache for /cache/now and /api/time.json (server build only)
  ...(ssr ? { cache: { provider: memoryCache() }, routeRules: { '/api/time.json': { maxAge: 5, swr: 30 }, '/cache/now': { maxAge: 5, swr: 30 } } } : {}),
  // CSP for the server build only (Bloodstro's /cookies sets its policy per page): same base directives as Csp.strict()
  security: ssr ? { csp: { directives: ["default-src 'self'", "object-src 'none'", "base-uri 'self'", "form-action 'self'", "img-src 'self' data:"],
    scriptDirective: { resources: ["'self'", "'wasm-unsafe-eval'"] }, styleDirective: { resources: ["'self'"] } } } : {},
  // fallback only in the server build: a static build would write a /fr/* redirect copy of every English page
  i18n: { defaultLocale: 'en', locales: ['en', 'fr'], routing: { prefixDefaultLocale: false }, ...(ssr ? { fallback: { fr: 'en' } } : {}) },
  // typed env: the footer reads PUBLIC_EDITION, validated at build
  env: { schema: { PUBLIC_EDITION: envField.string({ context: 'client', access: 'public', default: 'first edition', max: 40 }) } },
  redirects: { '/posts/[slug]': '/blog/[slug]' },
});
