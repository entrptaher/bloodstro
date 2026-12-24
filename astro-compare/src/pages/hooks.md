---
layout: ../layouts/Md.astro
title: "Markdown hooks"
description: "Source, HTML and heading-id hooks over Markdown, the remark and rehype plugins of Astro."
---

Markdown on this page goes through three hooks. Each one acts only where its marker appears, so the rest of the site is untouched. The source hook turns the word BLEED into a drop of red ink before parsing.

## § Wounds

A heading that starts with § gets an id from the heading hook: `wound-` plus the slug, numbered when it repeats.

| Group | Units |
|---|---|
| A+ | 3 |
| O- | 27 |

The HTML hook wrapped the table above in a scroll box because its first column is Group.

## § Wounds

## Plain heading

This heading keeps the default id.
