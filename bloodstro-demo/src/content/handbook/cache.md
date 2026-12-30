---
title: "Sessions and caching"
description: "Inspect visitor-specific state and the lifetime of a shared response."
order: 11
---

Use [the server edition](/docs/handbook/server) for both steps. Keep the server process running between requests.

## Follow a session

Visit `/session` twice in the same browser. The request count increases. A separate private browser session starts with its own count. The page reads the `visits` value from `ctx.session` and saves the updated number on the server.

Choose **New session id, same data**. The count continues even though the identifier changes. Choose **End the session**, then visit `/session` again. The first request of the fresh session should show one.

## Read the cache header

Open `/cache?run=handbook` and click Fetch twice within five seconds. The page sends that query to `/cache/now` and prints the `X-Astro-Cache` response header. For a fresh query key, expect a MISS followed by a HIT with the same render identifier.

Wait more than five seconds and fetch again within the following thirty seconds. A STALE response can reuse the previous render while the server refreshes it. Fetch once more to see the new identifier. A different `run` value starts a separate experiment.

## Locate the rules

In `bloodstro.config.blood`, inspect the cache rules for `/cache/now` and `/api/time.json`. Both use `max_age: 5` and `swr: 30`. The session counter stays outside those shared rules so one visitor’s count does not become another visitor’s response.
