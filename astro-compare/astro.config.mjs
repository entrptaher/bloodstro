// @ts-check
import { defineConfig } from 'astro/config';
import mdx from '@astrojs/mdx';
import node from '@astrojs/node';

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
  integrations: [mdx()],
  redirects: { '/posts/[slug]': '/blog/[slug]' },
});
