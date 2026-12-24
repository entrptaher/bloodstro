// Live collections (Astro 7): loaded on every request. Used by src/ondemand/live.astro (server build only).
import { defineLiveCollection } from 'astro:content';
import { z } from 'astro/zod';

const types: [string, string][] = [['A+', 'a-pos'], ['A-', 'a-neg'], ['B+', 'b-pos'], ['O-', 'o-neg']];
const entry = (i: number, t: number) => ({
  id: types[i][1],
  data: { type: types[i][0], units: (t * (i + 3) + i * 7) % 50 },
  cacheHint: { tags: ['bank', types[i][0]] },
});

const bank = defineLiveCollection({
  loader: {
    name: 'bank',
    loadCollection: async ({ filter }: { filter?: { t?: string } }) => {
      const t = filter?.t ?? '1';
      if (t === 'fail') throw new Error('blood bank offline');
      const n = Number.parseInt(t, 10) || 1;
      return { entries: [0, 1, 2, 3].map((i) => entry(i, n)), cacheHint: { tags: ['bank'] } };
    },
    loadEntry: async ({ filter }: { filter: { id: string } }) => [0, 1, 2, 3].map((i) => entry(i, 1)).find((e) => e.id === filter.id),
  },
  schema: z.object({ type: z.string(), units: z.number() }),
});

export const collections = { bank };
