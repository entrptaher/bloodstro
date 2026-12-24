// Three middleware steps chained with sequence (the demo: src/middleware.blood, bloodstro.rt.sequence3).
// Each step records itself in locals.chain; the /middleware and /admin pages (server build) show the result.
import { defineMiddleware, sequence } from 'astro:middleware';

let n = 0;
const requestId = defineMiddleware(async (ctx, next) => {
  const id = `r${++n}`;
  ctx.locals.requestId = id;
  ctx.locals.chain = 'request-id';
  const r = await next();
  r.headers.append('X-Request-Id', id);
  r.headers.append('X-Powered-By', 'astro');
  return r;
});

const authGate = defineMiddleware(async (ctx, next) => {
  ctx.locals.chain += ' > auth';
  const user = ctx.cookies.get('bs_user')?.value ?? '';
  if (ctx.url.pathname.startsWith('/admin') && !user) {
    return new Response('Sign in first: this page needs the bs_user cookie.', { status: 401, headers: { 'Content-Type': 'text/plain' } });
  }
  ctx.locals.user = user || 'guest';
  return next();
});

const timing = defineMiddleware(async (ctx, next) => {
  ctx.locals.chain += ' > timing';
  const t0 = performance.now();
  const r = await next();
  r.headers.append('Server-Timing', `total;dur=${Math.round(performance.now() - t0)}`);
  return r;
});

export const onRequest = sequence(requestId, authGate, timing);
