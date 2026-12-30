The server build overlays these sources on the static Field Notes site. `scripts/build.sh server` copies
`ondemand/pages` into `src/pages`, `ondemand/src` into `src` and `ondemand/db` into `db` in a staging directory.
The Astro twin injects its matching routes from `astro.config.mjs` when `ASTRO_OUTPUT=server`.

## Guestbook dashboard and component playground

Both sections are exclusive to the Field Notes server build. The static site and its Astro comparison stay unchanged.
From `bloodstro-demo` with the Blood toolchain and Bloodstro CLI on `PATH`, run

```sh
scripts/build.sh server
./dist/server --host 127.0.0.1 --port 4411
```

Open [the dashboard](http://127.0.0.1:4411/dashboard) and follow the guestbook link in a second tab. Sign the
book and the new entry appears on the next five-second refresh. The HTML and [JSON feed](http://127.0.0.1:4411/api/dashboard.json)
read the same SQLite table with a single statement per request. Counts cover every entry, distinct author strings
and message characters. The list shows the latest six messages with author names shortened to 36 characters.
Pause stops automatic reads. Refresh still works while paused, and a failed read leaves the last snapshot on screen.
Without browser scripting, reload the page to read the latest snapshot. Rebuilding the demo resets the guestbook.

Open [the playground](http://127.0.0.1:4411/playground) to load a preset, edit the source and run it. The URL
stores the source in a GET parameter, so use public examples only. Each line selects one precompiled component
with the literal syntax below. Keep the attribute order and spacing shown, with at most six components and
1,600 UTF-8 bytes per run.

```html
<Counter client:load start={7} />
<Counter client:idle start={-3} />
<Swatch color="#dc1f3a" label="Arterial" />
<Callout type="tip" title="Field note">Text for the default slot.</Callout>
```

Counters accept integers from −999 to 999 and hydrate independently in Wasm. Swatches take a six-digit hex
color. Callouts support `info`, `tip` and `warning`. Titles and labels use double quotes. The server escapes slot
text and never evaluates user-provided Blood, scripts or HTML.

After the server build, run `python3 test/dashboard_playground.py` with Python Playwright and its Chromium
browser installed. The test starts its own loopback server and signs an isolated copy of the guestbook.
