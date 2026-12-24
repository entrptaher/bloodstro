// Harness-only endpoint, copied into src/pages/api/ for the SSR build and removed afterwards.
import type { APIRoute } from 'astro';
export const prerender = false;
let counter = 0;
export const GET: APIRoute = ({ url }) =>
  new Response(JSON.stringify({ token: url.searchParams.get('t'), counter: ++counter, now_ns: String(process.hrtime.bigint()) }),
    { headers: { 'content-type': 'application/json' } });
