// Frameworks twin (demo_frameworks): the demo's /react (a React counter with client:only="react") and /tailwind
// (a page styled with Tailwind CSS 4) on Astro with @astrojs/react and @tailwindcss/vite. Separate project so the shared
// astro-compare/node_modules stays unchanged.
import { defineConfig, envField } from 'astro/config';
import react from '@astrojs/react';
import tailwindcss from '@tailwindcss/vite';

export default defineConfig({
  site: 'https://fieldnotes.example',
  trailingSlash: 'never',
  build: { format: 'directory', inlineStylesheets: 'never' },
  devToolbar: { enabled: false },
  env: { schema: { PUBLIC_EDITION: envField.string({ context: 'client', access: 'public', default: 'first edition', max: 40 }) } },
  integrations: [react()],
  vite: { plugins: [tailwindcss()] },
});
