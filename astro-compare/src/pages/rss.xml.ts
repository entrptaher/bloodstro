import rss from '@astrojs/rss';
import type { APIContext } from 'astro';
import { allPosts } from '../lib/posts';
export async function GET(context: APIContext) {
  const posts = await allPosts();
  return rss({
    title: 'Field Notes',
    description: 'Short essays on fast, minimal-JavaScript websites.',
    site: context.site!,
    items: posts.map((p) => ({
      title: p.data.title,
      description: p.data.description,
      pubDate: p.data.pubDate,
      link: `/blog/${p.id}`,
    })),
  });
}
