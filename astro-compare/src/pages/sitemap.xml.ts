import type { APIContext } from 'astro';
import { allPosts, PER_PAGE, tagCounts } from '../lib/posts';
export async function GET(context: APIContext) {
  const posts = await allPosts();
  const pages = Math.ceil(posts.length / PER_PAGE);
  const paths = [
    '/', '/about', '/blog', '/search',
    ...Array.from({ length: pages - 1 }, (_, i) => `/blog/page/${i + 2}`),
    ...tagCounts(posts).map(([t]) => `/tags/${t}`),
  ].map((p) => ({ p }));
  const urls = [
    ...paths.map(({ p }) => `<url><loc>${new URL(p, context.site)}</loc></url>`),
    ...posts.map((x) => `<url><loc>${new URL(`/blog/${x.id}`, context.site)}</loc><lastmod>${x.data.pubDate.toISOString().slice(0, 10)}</lastmod></url>`),
  ];
  const body = `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${urls.join('\n')}\n</urlset>\n`;
  return new Response(body, { headers: { 'Content-Type': 'application/xml' } });
}
