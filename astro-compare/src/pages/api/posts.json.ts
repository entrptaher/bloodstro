import { allPosts } from '../../lib/posts';
export async function GET() {
  const posts = await allPosts();
  const body = posts.map((p) => ({
    slug: p.id, title: p.data.title, description: p.data.description,
    tags: p.data.tags, date: p.data.pubDate.toISOString().slice(0, 10),
  }));
  return new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json' } });
}
