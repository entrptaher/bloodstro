import { getCollection, type CollectionEntry } from 'astro:content';

export type Doc = CollectionEntry<'docs'>;
export const sections = ['Start here', 'Guides', 'Reference'];

// every docs page in sidebar order (section, then `order`, then id)
export async function allDocs(): Promise<Doc[]> {
  const rank = (s: string) => sections.indexOf(s) + 1;
  return (await getCollection('docs')).sort(
    (a, b) => rank(a.data.section) - rank(b.data.section) || a.data.order - b.data.order || a.id.localeCompare(b.id),
  );
}

// URL of a docs entry (`index` is the docs home)
export const urlOf = (id: string) => (id === 'index' ? '/docs' : `/docs/${id}`);

export function sidebar(docs: Doc[]): [string, [string, string][]][] {
  return sections
    .map((s): [string, [string, string][]] => [s, docs.filter((d) => d.data.section === s).map((d) => [urlOf(d.id), d.data.title])])
    .filter(([, items]) => items.length > 0);
}

// previous and next pages in sidebar order (['', ''] when none)
export function neighbors(docs: Doc[], id: string): { prev: [string, string]; next: [string, string] } {
  const listed = docs.filter((d) => d.data.section).map((d): [string, string] => [urlOf(d.id), d.data.title]);
  const i = listed.findIndex(([url]) => url === urlOf(id));
  let next: [string, string] = i >= 0 && i + 1 < listed.length ? listed[i + 1] : ['', ''];
  if (id === 'index' && listed.length) next = listed[0];
  return { prev: i > 0 ? listed[i - 1] : ['', ''], next };
}
