// Actions for the server build only: astro-compare/src/ondemand/actions is copied to src/actions for ASTRO_OUTPUT=server
// (a static build with src/actions fails: ActionsWithoutServerOutputError). The rules use .refine with
// a message, so every issue has Zod code "custom", like the demo's `ActionError.input` issues.
import { defineAction } from 'astro:actions';
import { z } from 'astro/zod';

export const server = {
  contact: defineAction({
    accept: 'form',
    input: z.object({
      name: z.string().refine((v) => v.trim().length >= 2, { message: 'Write at least 2 characters.' }),
      email: z.string().refine((v) => /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v), { message: 'This is not an email address.' }),
      message: z.string().refine((v) => v.trim().length >= 10, { message: 'Write at least 10 characters.' }),
    }),
    handler: async ({ name }) => ({ name: name.trim() }),
  }),
};
