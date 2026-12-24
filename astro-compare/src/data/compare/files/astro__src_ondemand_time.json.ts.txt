// On-demand only: injected as /api/time.json when ASTRO_OUTPUT=server; cached by routeRules in astro.config.mjs.
export const prerender = false;
export const GET = () => new Response(JSON.stringify({ rendered_ms: Date.now(), render: crypto.randomUUID() }), {
  headers: { 'Content-Type': 'application/json' },
});
