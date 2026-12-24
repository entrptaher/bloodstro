import { defineMiddleware } from 'astro:middleware';
export const onRequest = defineMiddleware(async (_context, next) => {
  const id = crypto.randomUUID();
  const response = await next();
  response.headers.set('X-Powered-By', 'astro');
  response.headers.set('X-Request-Id', id);
  return response;
});
