// Directives twin (demo_directives): the same page as the demo's /directives, with a Preact counter behind Astro's real
// client:* directives. Separate project so the shared astro-compare/node_modules stays unchanged.
import { defineConfig, envField } from 'astro/config';
import preact from '@astrojs/preact';

export default defineConfig({
  site: 'https://fieldnotes.example',
  trailingSlash: 'never',
  build: { format: 'directory', inlineStylesheets: 'never' },
  devToolbar: { enabled: false },
  env: { schema: { PUBLIC_EDITION: envField.string({ context: 'client', access: 'public', default: 'first edition', max: 40 }) } },
  integrations: [preact(), {
    name: 'hover-directive',
    hooks: { 'astro:config:setup': ({ addClientDirective }) => addClientDirective({ name: 'hover', entrypoint: './src/directives/hover.js' }) },
  }],
});
