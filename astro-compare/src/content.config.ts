import { defineCollection, reference } from 'astro:content';
import { glob, file } from 'astro/loaders';
import { z } from 'astro/zod';

const blog = defineCollection({
  loader: glob({ pattern: '**/*.{md,mdx}', base: './src/content/blog' }),
  schema: z.object({
    title: z.string(),
    description: z.string(),
    pubDate: z.coerce.date(),
    tags: z.array(z.string()),
  }),
});

const docs = defineCollection({
  loader: glob({ pattern: '**/*.{md,mdx}', base: './src/content/docs' }),
  schema: z.object({
    title: z.string(),
    description: z.string(),
    section: z.string().default(''),
    order: z.number().default(0),
  }),
});

// data collections for /data: JSON glob, YAML file() with reference(), TOML file()
const authors = defineCollection({
  loader: glob({ pattern: '*.json', base: './src/data/authors' }),
  schema: z.object({ name: z.string(), role: z.string(), bio: z.string() }),
});
const tags = defineCollection({
  loader: file('src/data/tags.yaml'),
  schema: z.object({ label: z.string(), author: reference('authors'), blurb: z.string() }),
});
const palette = defineCollection({
  loader: file('src/data/palette.toml'),
  schema: z.object({ name: z.string(), hex: z.string(), use: z.string() }),
});

export const collections = { blog, docs, authors, tags, palette };
