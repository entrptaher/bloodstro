// tiny twin for `bench/final.sh --quick` (node_modules: the repo's astro-compare install)
import { defineConfig } from 'astro/config';
import node from '@astrojs/node';
const ssr = process.env.ASTRO_OUTPUT === 'server';
export default defineConfig({
  site: 'https://tiny.example', output: ssr ? 'server' : 'static', adapter: ssr ? node({ mode: 'standalone' }) : undefined,
  outDir: ssr ? './dist-ssr' : './dist-static', trailingSlash: 'never', build: { format: 'directory' },
});
