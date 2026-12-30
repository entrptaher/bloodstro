---
title: "Publishing posts"
description: "Follow a Markdown file into the blog, tag archive and feed."
order: 1
---

## Write a post

Open the [blog](/blog) and find an existing article. Within `src/content/blog`, copy a Markdown file to `fog-at-dawn.md`. Keep its frontmatter keys, change the title and description, and choose a new publication date. Give it a distinctive tag such as `weather`.

Replace the body with two paragraphs and a level-two heading. Run `scripts/build.sh static` again. The file name supplies the URL segment, so the new page lives at `/blog/fog-at-dawn`.

## Verify the collection

Open [the post index](/api/posts.json). Find the new slug and check the title and tag. Then visit `/tags/weather`. A post can move off the first page when sorted by date and still appear under its tag.

The shared loader is in `src/lib/posts.blood`. The detail route calls `all_posts()` when it builds the list of paths and again when it looks up the selected post. The [RSS feed](/rss.xml) uses the collection too.

## Use components in MDX

For a page like [Callouts in MDX](/blog/callouts-in-mdx), edit the source under `src/content/blog`. The build script copies MDX into `src/pages/blog` and adds the post layout. Editing the generated copy loses the change on the next sync. The dynamic route skips MDX entries when it declares its own paths.
