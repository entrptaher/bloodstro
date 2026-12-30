---
title: "CMS fixtures"
description: "Turn four recorded response formats into one list of stories."
order: 6
---

## Inspect a provider response

Open [Dispatch](/dispatch). Choose Payload and note the first story. Look in `src/data/cms/payload-posts.json` for the same slug under `docs`. Compare it with the entries under `items` in the Contentful file.

The parsers in `src/lib/cms.blood` account for the response shape. Contentful nests the story in `fields`. Strapi v4 wraps fields in `attributes`, while v5 places them directly on the entry. The shared `Fields` struct defines what the page needs from each one.

## Add an offline story

Duplicate a Payload object inside the `docs` array. Give it a new numeric ID, a unique URL slug, a title and an ISO publication date. Keep the remaining fields, including `readingMinutes` and `body`. Rebuild the static edition.

Check the All and Payload totals. Each should increase by one. Open the new link, confirm the byline and then return to the list. With scripts disabled every story remains available.

## Separate parsing from fetching

These files contain sample responses. Editing the provider’s dashboard alone will leave the built page unchanged. For a live source, the Dispatch table lists the corresponding `loaders.net` functions. Keep the credential in the build environment and pass the returned entries through the same normalization step. Verify the provider response and error handling before replacing a fixture.
