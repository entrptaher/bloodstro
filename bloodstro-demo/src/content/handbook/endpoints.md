---
title: "JSON and feeds"
description: "Publish one collection as a JSON response and an RSS feed."
order: 8
---

## Inspect the response

Open [posts.json](/api/posts.json) and [rss.xml](/rss.xml). Find the same title in both. The JSON item has a slug, date and tags. The RSS item supplies an absolute link and a publication date formatted for feed readers.

In `src/pages/api/posts.json.blood`, the endpoint builds a vector of `ApiPost` records. The struct derives `std.Json` so the final line can return `http.Response.json(200, out)`. The RSS endpoint uses `bloodstro.content.rss` and sets the content type to `application/xml`.

## Add reading time

Add a `minutes: u64` field to the JSON record. In the constructor inside the posts loop, add this field alongside the date.

```blood
minutes: site.lib.posts.reading_time(p.raw)
```

Rebuild and compare the number for one entry against its card on [the blog](/blog). The helper leaves out fenced code and rounds up to whole minutes. Keep the existing tags and description because the post search reads them.

## Check the origin

Inspect a link in [the feed](/rss.xml). The demo uses `https://fieldnotes.example` as its configured site. For your own deployment, set `site` in `bloodstro.config.blood` to the public origin and rebuild. Verify a feed link and an atlas canonical link together.
