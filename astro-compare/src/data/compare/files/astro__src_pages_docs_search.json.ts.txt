import { render } from 'astro:content';
import { allDocs, urlOf } from '../../lib/docs';

// the docs search index, written at build time (one record per page with its h2/h3 headings)
export async function GET() {
  const index = await Promise.all(
    (await allDocs()).map(async (d) => ({
      url: urlOf(d.id),
      title: d.data.title,
      description: d.data.description,
      headings: (await render(d)).headings.filter((h) => h.depth === 2 || h.depth === 3).map((h) => ({ text: h.text, id: h.slug })),
    })),
  );
  return new Response(JSON.stringify(index), { headers: { 'Content-Type': 'application/json' } });
}
