#!/usr/bin/env bash
# Builds the fixture site and checks every routing/rendering feature over HTTP. Exits non-zero on failure.
set -u
# The toolchain package.lock pins wins; ~/.blood/bin is the fallback, so another default Blood
# version cannot shadow it.
PINNED=$HOME/.blood/toolchains/v0.0.19
if [ -x "$PINNED/blood" ]; then
  export PATH=$PINNED:$PATH
else
  export PATH=$HOME/.blood/bin:$PATH
fi
# the defaults are under test: a precompress or output mode from the caller's environment would change them
unset BLOODSTRO_PRECOMPRESS BLOODSTRO_OUTPUT
HERE=$(cd "$(dirname "$0")" && pwd)
# scratch dir: $E2E_TMP (kept, reused), else a fresh one removed at exit; two agents running e2e never share paths
if [ -n "${E2E_TMP:-}" ]; then T=$E2E_TMP; mkdir -p "$T"; else mkdir -p "$HOME/.cache/bs-build"; T=$(mktemp -d "$HOME/.cache/bs-build/e2e.XXXXXX"); RM_T=1; fi
BIN=${BLOODSTRO:-$HERE/../out/bloodstro}
# With a seed for this toolchain, every scratch project gets a database of its own (a copy of the seed); keep those in
# the scratch dir instead of the shared store, where each run would leave several behind. Without a seed builds share
# one database, so the shared store stays. E2E_STORE overrides.
SEED=${BLOODSTRO_SEED:-$(dirname "$BIN")/seed}
[ -f "$SEED/toolchain" ] || SEED=$HOME/.cache/bloodstro/seed
if [ -n "${E2E_STORE:-}" ]; then export BLOODSTRO_STORE=$E2E_STORE
elif [ -f "$SEED/toolchain" ] && [ "$(cat "$SEED/toolchain")" = "$(blood --version 2>/dev/null | head -1)" ]; then export BLOODSTRO_STORE=$T/store
fi
# early exits remove a scratch dir we created (cleanup below replaces this trap)
trap '[ -n "${RM_T:-}" ] && rm -rf "$T"' EXIT
# PORT..PORT+9 are used. Unset: a free block chosen at random, so several runs of this suite at once never collide
# (set PORT to pin it, e.g. to a fixed range).
if [ -z "${PORT:-}" ]; then
  PORT=$(python3 -c '
import random, socket
for _ in range(200):
    b = random.randrange(20000, 39990, 10)
    try:
        ss = [socket.socket() for _ in range(10)]
        for i, s in enumerate(ss): s.bind(("127.0.0.1", b + i))
        for s in ss: s.close()
        print(b); break
    except OSError:
        for s in ss: s.close()
')
fi
B=http://127.0.0.1:$PORT
cd "$HERE/site" || exit 2
if curl -s -o /dev/null $B/ ; then echo "FAIL port $PORT already in use"; exit 2; fi
"$BIN" build >$T/e2e-build.log 2>&1 || { cat $T/e2e-build.log; echo "FAIL build"; exit 1; }
"$BIN" preview --port $PORT >$T/e2e-preview.log 2>&1 &
PID=$!
cleanup() { kill $PID 2>/dev/null; [ -n "${RM_T:-}" ] && rm -rf "$T"; pkill -f "bin/site.*--port $PORT" 2>/dev/null; pkill -f "dist/server --client .* --port $PORT" 2>/dev/null; }
trap cleanup EXIT
# readiness polling instead of fixed sleeps (the suite runs on loaded machines): waitfor SECONDS 'shell test'
waitfor() { for i in $(seq $(( $1 * 5 ))); do eval "$2" && return 0; sleep 0.2; done; return 1; }
up() { [ "$(curl -s -o /dev/null --max-time 5 -w '%{http_code}' "$1")" = 200 ]; }
workers() { pgrep -fc -- "--port $1 .*--worker" 2>/dev/null || echo 0; }
waitfor 60 "up $B/about"
FAILS=0; N=0
ok() { N=$((N+1)); if [ "$2" = ok ]; then echo "ok   $1"; else echo "FAIL $1: $3"; FAILS=$((FAILS+1)); fi; }
body() { curl -s "$B$1"; }
hdrs() { curl -sI "$@"; }
status() { curl -s -o /dev/null -w '%{http_code}' "$@"; }
has() { case "$2" in *"$3"*) ok "$1" ok;; *) ok "$1" no "missing '$3' in: ${2:0:300}";; esac; }
lacks() { case "$2" in *"$3"*) ok "$1" no "unexpected '$3'";; *) ok "$1" ok;; esac; }
eq() { if [ "$2" = "$3" ]; then ok "$1" ok; else ok "$1" no "got '$2' want '$3'"; fi; }
# the content store is data the server reads at start (compiler 4fbdb20): it ships next to dist/server
eq "content store next to dist/server" "$([ -s dist/server.content.json ] && echo yes || echo no)" yes

H=$(body /)
has "index: escape" "$H" "<li>a&lt;b</li><li>c&amp;d</li>"
has "index: expr cond true" "$H" '<p id="shown">shown</p>'
lacks "index: expr cond false" "$H" 'hidden'
has "index: named slot" "$H" "<nav>nav</nav></header>"
has "index: default slot" "$H" "<h1>Hello 3</h1>"
has "index: slot fallback" "$H" "default footer"
has "class:list" "$H" 'class="card active'
has "set:html" "$H" "<div><em>trusted</em></div>"
has "set:html Fragment" "$H" "<i>frag</i>"
has "is:inline script kept" "$H" "<script>window.x = 1</script>"
# CSS output (compiler, cli/src/gen.blood + cssout.blood): modules most pages use are one core file `/_bs/c.<hash>.css`, a page's own
# small CSS is inlined (Astro inlineStylesheets "auto"), a page links at most the core and one bundle
has "small css inlined (inlineStylesheets auto)" "$H" '<style>.card:'
lacks "css pass removes its inline marker" "$H" 'data-bs-css'
has "scoped css" "$H" ".card:hover:where(.bs-"
CSSF=$(echo "$H" | grep -o '/_bs/[cb]\.[0-9a-f]*\.css' | head -1)
has "global css import (core file)" "$(body "$CSSF")" "body{margin:0}"
eq "page links at most core + one bundle" "$([ "$(echo "$H" | grep -o '<link rel="stylesheet"' | wc -l)" -le 2 ] && echo ok)" ok
JS=$(echo "$H" | grep -o '/_bs/[0-9a-f]*\.js' | head -1)
has "hoisted script linked" "$H" 'src="/_bs/'
has "hashed asset immutable" "$(hdrs $B$JS)" "immutable"
eq "hoisted script body" "$(body "$JS")" 'console.log("base script")'
has "slug route one" "$(body /blog/one)" "Post one"
has "slug route two" "$(body /blog/two)" "Post two"
eq "slug not in getStaticPaths 404" "$(status $B/blog/three)" 404
has "rest route" "$(body /files/a/b/c)" "file a/b/c"
has "ssr query" "$(body '/docs?q=hi')" "q=hi"
has "ssr default" "$(body /docs)" "q=none"
eq "endpoint GET" "$(body /api/posts.json)" '["one","two"]'
eq "endpoint POST" "$(curl -s -X POST $B/api/posts.json)" "created x"
eq "redirect pattern status" "$(status $B/posts/x/y)" 301
has "redirect pattern location" "$(hdrs $B/posts/x/y)" "Location: /blog/x/y"
eq "redirect 302" "$(status $B/old)" 302
has "redirect 302 location" "$(hdrs $B/old)" "Location: /about"
eq "404 status" "$(status $B/nope)" 404
has "404 custom page" "$(body /nope)" "Custom 404"
eq "middleware early 403" "$(status $B/blocked)" 403
has "middleware after on early" "$(hdrs $B/blocked)" "X-Powered-By: bloodstro"
has "middleware after on ssr page" "$(hdrs $B/docs)" "X-Powered-By: bloodstro"
has "ctx path+locals" "$(body /about)" "/about r0"
has "static file public/" "$(body /hello.txt)" "hi"
has "trailing slash ignore" "$(hdrs $B/about/)" "200 OK"
has "define:vars script value" "$(body /vars)" '<script>const n = 5;console.log(n)</script>'
has "define:vars style" "$(body /vars)" 'style="--color: tomato;--n: 5;"'
has "scoped rule on element" "$(body /vars)" '<p class="v bs-'
lacks "no scope class on head" "$(body /vars)" '<head class='
# on-demand by default under output: .Server (#4), endpoint opt-out (#8)
has "server default: page renders on demand" "$(body '/dyn?q=hi')" "dyn q=hi"
has "server default: prerender=true is a file" "$(body '/stat?q=hi')" "stat q=none"
eq "server default: no file for on-demand page" "$([ -e dist/client/dyn/index.html ] && echo file || echo none)" none
eq "prerender=true page written" "$([ -e dist/client/stat/index.html ] && echo file || echo none)" file
eq "endpoint prerender=false runs per request" "$(body '/api/live.json?q=z')" "live z"
eq "endpoint prerender=false: no file" "$([ -e dist/client/api/live.json ] && echo file || echo none)" none
eq "endpoint prerender=true written" "$([ -e dist/client/api/posts.json ] && echo file || echo none)" file
# build-time content store (#9): on-demand page answers from the binary while src/content is gone
has "live collection page" "$(body /live/first)" '<h1>First note</h1>'
mv src/content $T/e2e-content-hidden
has "content store: no disk read per request" "$(body /live/second)" 'second</em> note'
has "content store: frontmatter decoded" "$(body /live/first)" '<h1>First note</h1>'
mv $T/e2e-content-hidden src/content
# MDX: JS closures and lowercase HTML (#1, #2)
J=$(body /jsx)
has "mdx js closure (x) =>" "$J" '<li>alpha</li><li>beta</li>'
has "mdx html block passes through" "$J" '<ul class="js">'
has "mdx html block closes" "$J" '</ul>'
has "mdx inline html" "$J" '<div id="raw"><span>inline html</span></div>'
has "mdx js closure x =>" "$J" '<b>alpha</b><b>beta</b>'
lacks "mdx html not escaped" "$J" '&lt;ul'
eq "redirect dynamic status" "$(status $B/legacy/one)" 301
has "redirect dynamic location" "$(hdrs $B/legacy/one)" "Location: /blog/one"
# props that borrow need no .clone() (#5)
PR=$(body /props)
has "borrowed prop auto-clone 1" "$PR" 'data-id="p1"'
has "borrowed prop auto-clone 1b" "$PR" '1:<i>x</i><i>y</i></p>'
has "borrowed prop auto-clone 2" "$PR" '2:<i>z</i></p>'
# pagination
has "paginate page 1" "$(body /list)" '<h1>Page 1 of 3</h1><ul><li>a</li><li>b</li><li>c</li></ul><a href="/list/page/2">next</a>'
has "paginate page 3" "$(body /list/page/3)" '<h1>Page 3 of 3</h1><ul><li>g</li></ul><a href="/list/page/2">prev</a>'
eq "paginate out of range 404" "$(status $B/list/page/4)" 404
# markdown, MDX, content collections
has "md page" "$(body /readme)" '<h1 id="readme">Readme</h1>'
has "md code highlight" "$(body /readme)" 'class="astro-code github-dark"'
has "mdx component+expr" "$(body /post)" '<span class="badge">new</span>'
has "mdx frontmatter binding" "$(body /post)" 'MDX with a Callout.'
has "mdx slot markdown" "$(body /post)" '<div class="callout-body"><p>This is <strong>markdown</strong> inside.</p></div>'
has "mdx export expr" "$(body /post)" 'The answer is 42.'
has "collection page 1" "$(body /notes/first)" '<h1>First note</h1>'
has "collection page 2" "$(body /notes/second)" 'second</em> note'
eq "collection unknown slug 404" "$(status $B/notes/third)" 404
# islands
C=$(body /counter)
has "island element" "$C" '<bloodstro-island component="Counter" client="visible"'
has "island ssr html" "$C" 'data-bs="count" aria-live="polite">3</output>'
has "island loader on island page" "$C" 'bloodstro-islands.'
lacks "no loader on plain page" "$(body /about)" 'bloodstro-island'
WASM=$(echo "$C" | grep -o '/_bs/Counter\.[0-9a-f]*\.wasm' | head -1)
has "wasm content-type" "$(hdrs $B$WASM)" 'Content-Type: application/wasm'
has "wasm immutable" "$(hdrs $B$WASM)" 'immutable'
has "wasm br" "$(hdrs -H 'Accept-Encoding: br' $B$WASM)" 'Content-Encoding: br'
eq "wasm magic" "$(curl -s $B$WASM | head -c4 | od -An -tx1 | tr -d ' \n')" 0061736d
# browser checks run only in the visual phase (BS_VISUAL=1); the rest of the suite is HTTP + HTML
CHROME=""
if [ "${BS_VISUAL:-}" = 1 ]; then
CHROME=$(command -v chromium chromium-browser google-chrome 2>/dev/null | head -1)
[ -z "$CHROME" ] && CHROME=$(ls "$HOME"/.cache/ms-playwright/chromium-*/chrome-linux*/chrome 2>/dev/null | head -1)
fi
if [ -n "$CHROME" ]; then
  PW=${PLAYWRIGHT_PY:-$HERE/../../islands/.venv/bin/python}
  if [ -x "$PW" ] && "$PW" -c 'import playwright' 2>/dev/null; then
    # wait for the DOM condition itself (30 s), not for a time budget
    DOM=$("$PW" - "$B/counter" <<'PY' 2>&1
import sys
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"]); pg = b.new_page(); pg.goto(sys.argv[1])
    try:
        pg.wait_for_selector("bloodstro-island[hydrated]", state="attached", timeout=30000)
    except Exception as e:
        print("timeout", e)
    print(pg.content()); b.close()
PY
)
  else
    for try in 1 2 3; do
      DOM=$("$CHROME" --headless=new --no-sandbox --disable-gpu --virtual-time-budget=10000 --dump-dom $B/counter 2>/dev/null)
      case "$DOM" in *hydrated*) break;; esac
    done
  fi
  has "island hydrates in chromium" "$DOM" 'hydrated'
else echo "skip chromium hydration (set BS_VISUAL=1 to run browser checks)"; fi
H=$(hdrs $B/about)
ET=$(echo "$H" | grep -i '^etag' | cut -d' ' -f2 | tr -d '\r')
has "ETag present" "$H" "ETag:"
eq "304 on If-None-Match" "$(status -H "If-None-Match: $ET" $B/about)" 304
has "HEAD ok" "$H" "200 OK"
has "br negotiation" "$(hdrs -H 'Accept-Encoding: br' $B/about)" "Content-Encoding: br"
has "gzip negotiation" "$(hdrs -H 'Accept-Encoding: gzip' $B/about)" "Content-Encoding: gzip"
eq "gzip roundtrip" "$(curl -s --compressed -H 'Accept-Encoding: gzip' $B/about | md5sum)" "$(curl -s $B/about | md5sum)"
has "immutable /_bs/" "$(hdrs $B$JS)" "immutable"
# Astro (@astrojs/node) sends HTML with `Cache-Control: public, max-age=0` (rt 8c417fa matches it), no must-revalidate
has "html cache-control like Astro" "$H" "Cache-Control: public, max-age=0"
lacks "html has no must-revalidate (Astro)" "$H" "must-revalidate"
for f in index.html about/index.html index.html.br index.html.gz; do
  if [ -f dist/client/$f ]; then ok "dist/client/$f" ok; else ok "dist/client/$f" no missing; fi
done
# template whitespace like Astro 7.5.3 compressHTML "jsx" (default; conformance build_compress): runs with a newline go,
# runs without one stay, comments and <pre> stay
WSF=$(curl -s $B/ws)
has "minify: comment kept (Astro keeps comments)" "$WSF" 'build comment'
has "minify: whitespace trimmed" "$WSF" '<title>  ws   test </title></head><body><!-- build comment --><p>two    spaces   inside</p><pre>'
has "minify: text kept" "$WSF" 'two    spaces   inside'
has "minify: pre untouched" "$WSF" '  keep   this
     as is'
lacks "no router unless enabled" "$H" 'bs-router'
# on-demand (SSR) html gets the same template compression (Astro keeps `ssr    spaces`)
has "ssr html minified" "$(curl -s $B/ssrws)" '<p>ssr    spaces</p>'
# built-in components and security headers (config security_headers, hsts_max_age)
X=$(curl -s $B/ext)
has "<Code> block markup" "$X" '<pre class="bs-ln astro-code github-dark"'
has "<Code> line mark" "$X" '<span class="line highlighted">'
has "<Code> title" "$X" '<figcaption>main.rs</figcaption>'
has "<Code> inline" "$X" '<code class="bs-code-inline"'
has "<Image> srcset" "$X" 'srcset="/_bs/img/grad-'
has "<Image> alt and size" "$X" 'alt="gradient" width="64" height="48"'
has "<Picture> webp source" "$X" '<source type="image/webp"'
IMG=$(echo "$X" | grep -o '/_bs/img/grad-[0-9a-f]*-64x48\.png' | head -1)
eq "image variant is a png" "$(curl -s $B$IMG | head -c4 | od -An -tx1 | tr -d ' \n')" 89504e47
has "image variant immutable" "$(hdrs $B$IMG)" 'immutable'
for U in /about /ext /nope-404 $IMG /dyn; do
  SH=$(hdrs $B$U)
  has "security headers on $U: nosniff" "$SH" 'X-Content-Type-Options: nosniff'
  has "security headers on $U: HSTS" "$SH" 'Strict-Transport-Security: max-age=3600'
  has "security headers on $U: COOP" "$SH" 'Cross-Origin-Opener-Policy: same-origin'
done
# multi-process serving: workers share the port (SO_REUSEPORT)
eq "server runs several processes" "$([ $(pgrep -fc "dist/server --client .* --port $PORT") -gt 1 ] && echo many || echo one)" many
# a shard that dies (trap, kill) is restarted while the primary runs
W=$(pgrep -f "dist/server --client .* --port $PORT .*--worker" | head -1)
if [ -n "$W" ]; then
  kill -9 $W
  waitfor 30 "! kill -0 $W 2>/dev/null && [ \$(pgrep -fc \"dist/server --client .* --port $PORT\") -gt 1 ] && up $B/about"
  eq "dead shard replaced" "$(kill -0 $W 2>/dev/null && echo alive || echo gone)" gone
  eq "shard count restored" "$([ $(pgrep -fc "dist/server --client .* --port $PORT") -gt 1 ] && echo many || echo one)" many
  eq "still serving after shard death" "$(for i in 1 2 3 4 5 6; do curl -s -o /dev/null -w '%{http_code}' $B/about; done)" 200200200200200200
else ok "worker present" no "no --worker process found"; fi
# redirects: 308 stays 308, slash form; Astro 7.5.3 (core/redirects/render.js computeRedirectStatus): a configured status
# to a route of the site applies to every method, otherwise GET gets 301 and any other method (HEAD too) 308
eq "redirect 308 status" "$(status $B/perm)" 308
has "redirect 308 location" "$(hdrs $B/perm)" "Location: /about"
eq "redirect slash form" "$(status $B/old/)" 302
eq "redirect POST keeps the configured status of a route destination" "$(curl -s -o /dev/null -w '%{http_code}' -X POST $B/old)" 302
eq "redirect POST without a status is 308" "$(curl -s -o /dev/null -w '%{http_code}' -X POST $B/legacy/one)" 308
# ctx.rewrite: URL unchanged, target route renders
has "middleware rewrite serves target" "$(body /mw-rewrite)" "Post two"
eq "middleware rewrite status" "$(status $B/mw-rewrite)" 200
has "page rewrite serves target" "$(body /rw)" "<h1>About</h1>"
lacks "page rewrite hides source" "$(body /rw)" "never shown"
# static params with a space and non-ASCII
has "param with space prerendered" "$(body /sp/hello%20world)" "S:hello world"
has "param non-ASCII prerendered" "$(body /sp/caf%C3%A9)" "S:café"
# 500 page for a failed render
eq "failed render status 500" "$(status $B/fail)" 500
has "failed render uses 500 page" "$(body /fail)" "Custom 500"
# OPTIONS and Accept-Encoding weights
eq "OPTIONS static file 204" "$(curl -s -o /dev/null -w '%{http_code}' -X OPTIONS $B/hello.txt)" 204
has "OPTIONS Allow header" "$(curl -si -X OPTIONS $B/hello.txt)" "Allow: GET, HEAD, OPTIONS"
has "q-values prefer gzip" "$(hdrs -H 'Accept-Encoding: gzip;q=1, br;q=0.5' $B/about)" "Content-Encoding: gzip"
# a trap in a page (out-of-bounds index) ends one worker, never the process that owns the socket
SUP=$(pgrep -af "dist/server --client .* --port $PORT( |$)" | grep -v -- "--worker" | head -1 | cut -d" " -f1)
curl -s -o /dev/null --max-time 5 $B/trap
curl -s -o /dev/null --max-time 5 $B/trap
waitfor 30 "up $B/about && up $B/about && up $B/about && up $B/about"
eq "trap: supervisor still alive" "$(kill -0 $SUP 2>/dev/null && echo alive || echo dead)" alive
eq "trap: server still answers" "$(for i in 1 2 3 4; do curl -s -o /dev/null -w '%{http_code}' $B/about; done)" 200200200200
# single worker: the port never refuses while the worker traps and is replaced
P3=$((PORT + 7))
(cd dist/client/.. && ./server --client client --port $P3 --shards 1 >$T/e2e-trap1.log 2>&1 &)
waitfor 60 "up http://127.0.0.1:$P3/about"
SUP3=$(pgrep -f "^[^ ]*server --client client --port $P3 --shards 1$" | head -1)
REFUSED=0; OK=0
for k in $(seq 6); do
  curl -s -o /dev/null --max-time 5 http://127.0.0.1:$P3/trap
  for j in $(seq 15); do
    c=$(curl -s -o /dev/null --max-time 5 -w '%{http_code}' http://127.0.0.1:$P3/about; echo -n "/$?")
    case "$c" in 200/0) OK=$((OK+1));; *7) REFUSED=$((REFUSED+1));; esac
    sleep 0.05
  done
done
eq "trap --shards 1: no refused connection" "$REFUSED" 0
eq "trap --shards 1: supervisor survived 6 traps" "$(kill -0 $SUP3 2>/dev/null && echo alive || echo dead)" alive
eq "trap --shards 1: answers after traps" "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:$P3/about)" 200
kill $SUP3 2>/dev/null
# rebuild replaces dist/server while preview runs: a restarted worker is still the supervisor's build
mv dist/server dist/server.moved
W=$(pgrep -f "dist/server --client .* --port $PORT .*--worker" | head -1)
kill -9 $W
waitfor 30 "! kill -0 $W 2>/dev/null && [ \$(workers $PORT) -gt 1 ] && up $B/about"
eq "worker restarted although the binary file was replaced" "$([ $(pgrep -fc -- "--port $PORT .*--worker") -gt 1 ] && echo many || echo few)" many
eq "serving after binary replaced" "$(curl -s -o /dev/null -w '%{http_code}' $B/about)" 200
mv dist/server.moved dist/server
# signals: killing the CLI stops its server child (#7)
for SIG in TERM INT; do
  P2=$((PORT + 1 + $(echo $SIG | wc -c) % 5))
  # a second preview of the same project: untracked by the lock file (Astro --ignore-lock)
  "$BIN" preview --ignore-lock --port $P2 >$T/e2e-sig.log 2>&1 &
  CP=$!
  waitfor 60 "up http://127.0.0.1:$P2/about"
  eq "preview up before SIG$SIG" "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:$P2/about)" 200
  kill -$SIG $CP
  waitfor 30 "! kill -0 $CP 2>/dev/null"
  wait $CP 2>/dev/null
  waitfor 30 "! pgrep -f \"dist/server --client .* --port $P2\" >/dev/null && [ \"\$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:$P2/about)\" = 000 ]"
  eq "SIG$SIG: CLI exited" "$(kill -0 $CP 2>/dev/null && echo alive || echo gone)" gone
  eq "SIG$SIG: server child stopped" "$(pgrep -f "dist/server --client .* --port $P2" >/dev/null && echo alive || echo gone)" gone
  eq "SIG$SIG: port released" "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:$P2/about)" 000
done
# --output flag and BLOODSTRO_OUTPUT (#3): the fixture config says .Server
SD=$T/e2e-static-site
rm -rf $SD; mkdir -p $SD; rsync -a --exclude dist --exclude .bloodstro "$HERE/site/" $SD/
(cd $SD && "$BIN" build --output static >$T/e2e-static-build.log 2>&1)
eq "--output static: exit ok" "$?" 0
# what cannot be static is left out with a warning (a config with output .Static fails instead, like Astro: conformance redirects)
has "--output static: dynamic redirect without a destination route is left out" "$(cat $T/e2e-static-build.log)" 'redirect /posts/[...rest] -> /blog/[rest]: the target is not a route with `get_static_paths`'
has "--output static: dynamic route without get_static_paths is left out" "$(cat $T/e2e-static-build.log)" 'skipping dynamic route /live/[slug]'
eq "--output static: no server binary" "$([ -e $SD/dist/server ] && echo yes || echo no)" no
eq "--output static: files in dist/" "$([ -e $SD/dist/index.html ] && echo yes || echo no)" yes
eq "--output static: pages prerendered by default" "$([ -e $SD/dist/dyn/index.html ] && echo yes || echo no)" yes
has "static redirect page for each target path" "$(cat $SD/dist/legacy/one/index.html $SD/dist/legacy/two/index.html 2>&1)" 'url=/blog/two'
# Astro writes the canonical absolute from `site` (https://fixture.test/blog/one); ours becomes absolute with
# redirect page paths (checked in absolute form below)
eq "static redirect page canonical" "$(grep -oE '<link rel="canonical" href="(https://fixture\.test)?/blog/one">' $SD/dist/legacy/one/index.html | head -1 | grep -c canonical)" 1
has "static build compresses too" "$(cat $SD/dist/ws/index.html)" '<p>two    spaces   inside</p>'
# files copied from public/ stay byte for byte (Astro compressHTML only touches rendered pages)
eq "public html copied unminified" "$(cmp -s $SD/public/raw.html $SD/dist/raw.html && echo same || echo differ)" same
rm -rf $SD/dist
(cd $SD && BLOODSTRO_OUTPUT=static "$BIN" build >$T/e2e-static-build2.log 2>&1)
eq "BLOODSTRO_OUTPUT=static: no server binary" "$([ -e $SD/dist/server ] && echo yes || echo no)" no
eq "BLOODSTRO_OUTPUT=static: files in dist/" "$([ -e $SD/dist/index.html ] && echo yes || echo no)" yes
"$BIN" build --output bogus >/dev/null 2>&1
eq "--output rejects unknown mode" "$?" 2
# the config becomes static below: on-demand pages would fail that build (Astro NoAdapterInstalled), so drop them
rm -rf $SD/src/pages/ssrws.bstro $SD/src/pages/fail.bstro $SD/src/pages/docs.bstro $SD/src/pages/trap.bstro $SD/src/pages/rw.bstro "$SD/src/pages/files" $SD/src/pages/api/live.json.blood
# compress_html: false keeps the markup as rendered
sed -i 's/output: .Server,\?/output: .Static,\n        compress_html: false,/;s/output: .Server$/output: .Static\n        compress_html: false/' $SD/bloodstro.config.blood
rm -rf $SD/dist
# a static config fails like Astro on a prerendered dynamic route without get_static_paths (GetStaticPathsRequired) and on
# a dynamic redirect without a destination route (InvalidRedirectDestination); then both are removed
(cd $SD && "$BIN" build >$T/e2e-static-build3.log 2>&1)
eq "static config: invalid dynamic redirect fails the build" "$?" 1
has "static config: InvalidRedirectDestination" "$(cat $T/e2e-static-build3.log)" 'InvalidRedirectDestination: The redirect from "/posts/[...rest]" to "/blog/[rest]" is invalid. The destination "/blog/[rest]" does not match any existing route in your project.'
sed -i 's|bloodstro.rt.Redirect { from: "/posts/\[...rest\]", to: "/blog/\[rest\]" }, ||' $SD/bloodstro.config.blood
(cd $SD && "$BIN" build >$T/e2e-static-build3.log 2>&1)
eq "static config: dynamic route without get_static_paths fails the build" "$?" 1
has "static config: GetStaticPathsRequired" "$(cat $T/e2e-static-build3.log)" 'src/pages/live/[slug].bstro:1:1: error: GetStaticPathsRequired'
rm -rf "$SD/src/pages/live"
(cd $SD && "$BIN" build >$T/e2e-static-build3.log 2>&1)
eq "static config: builds once both are removed" "$?" 0
has "compress_html false: comment kept" "$(cat $SD/dist/ws/index.html)" 'build comment'
# view transitions + prefetch (config): fingerprinted /_bs/ scripts only when enabled
sed -i 's/compress_html: false/view_transitions: true\n        prefetch: "hover"/' $SD/bloodstro.config.blood
rm -rf $SD/dist
(cd $SD && "$BIN" build >$T/e2e-static-build4.log 2>&1)
AB=$(cat $SD/dist/about/index.html)
# the router ships inside a linked /_bs/ file (bs-page.<hash>.js: router + the page's script or loader, or the shared
# bs-router.<hash>.js), guarded by globalThis.__bsRouter, and exactly once per page: a page with two copies or none fails
GUARD='if(!globalThis.__bsRouter){globalThis.__bsRouter=1;'
{ printf '%s' "$GUARD"; cat "$HERE/../../extras/assets/dist/bs-router.min.js"; printf '\n}\n'; } > $T/e2e-router-expected.js
router_count() { # page html -> number of router copies over the page's distinct linked /_bs/ scripts
  local n=0 f
  for f in $(echo "$1" | grep -oE '<script[^>]*src="/_bs/[^"]+\.js"' | grep -oE '/_bs/[^"]+\.js' | sort -u); do
    [ -f "$SD/dist$f" ] && n=$((n + $(grep -oF "$GUARD" "$SD/dist$f" | wc -l)))
  done
  echo $n
}
RJ=$(echo "$AB" | grep -oE '/_bs/bs-(page|router)\.[0-9a-f]+\.js' | head -1)
PJ=$(echo "$AB" | grep -o '/_bs/bs-prefetch\.[0-9a-f]*\.js' | head -1)
has "router script in head" "$AB" '<script type="module" src="/_bs/bs-'
eq "router linked from a bs-page or bs-router file" "$([ -n "$RJ" ] && echo yes || echo no)" yes
has "view-transition meta" "$AB" '<meta name="view-transition" content="same-origin">'
has "prefetch meta" "$AB" '<meta name="bs-prefetch" content="hover">'
has "prefetch script in head" "$AB" '<script type="module" src="/_bs/bs-prefetch.'
eq "router asset written" "$([ -s $SD/dist$RJ ] && echo yes || echo no)" yes
eq "prefetch asset written" "$([ -s $SD/dist$PJ ] && echo yes || echo no)" yes
eq "router present exactly once on the page" "$(router_count "$AB")" 1
eq "router once on every page with view transitions" "$(find $SD/dist -name index.html | while IFS= read -r h; do grep -q 'name="view-transition"' "$h" || continue; c=$(router_count "$(cat "$h")"); [ "$c" = 1 ] || echo "$h=$c"; done | head -3 | tr '\n' ' ')" ""
# the router bytes inside the file are exactly the extras bs-router.min.js in the once-only guard (gen.blood router_bytes)
eq "router asset holds extras bs-router.min.js in the once-only guard" "$(python3 -c 'import sys;f=open(sys.argv[1],"rb").read();r=open(sys.argv[2],"rb").read();print("same" if f.count(r)==1 else "differ")' "$SD/dist$RJ" $T/e2e-router-expected.js)" same
# the checker itself must be strong: none and two copies are rejected
printf '<script src="/_bs/nope.js"></script>' > $T/e2e-r0.html
eq "router check: page without router fails" "$(router_count "$(cat $T/e2e-r0.html)")" 0
mkdir -p $SD/dist/_bs; cat $T/e2e-router-expected.js $T/e2e-router-expected.js > $SD/dist/_bs/e2e-twice.js
eq "router check: page with two copies counts 2" "$(router_count '<script type="module" src="/_bs/e2e-twice.js"></script>')" 2
rm -f $SD/dist/_bs/e2e-twice.js
lacks "endpoint json untouched" "$(cat $SD/dist/api/posts.json)" 'bs-router'
# dist files are world-readable (nginx as another user)
eq "dist files not mode 0600" "$(find $SD/dist -type f ! -perm -o=r | head -1)" ""
# two fresh projects in one store: build and check both
E2E_MAIN_STORE=${BLOODSTRO_STORE:-}
export BLOODSTRO_STORE=$T/two-store/store
for P in one two; do
  rm -rf $T/e2e-new-$P; "$BIN" new $T/e2e-new-$P >/dev/null 2>&1
  (cd $T/e2e-new-$P && "$BIN" build >$T/e2e-new-$P.log 2>&1); eq "second project builds ($P)" "$?" 0
  (cd $T/e2e-new-$P && "$BIN" check >$T/e2e-new-$P.chk 2>&1); eq "second project checks ($P)" "$?" 0
  eq "new project dist readable ($P)" "$(find $T/e2e-new-$P/dist $T/e2e-new-$P/src -type f ! -perm -o=r | head -1)" ""
done
if [ -n "$E2E_MAIN_STORE" ]; then export BLOODSTRO_STORE=$E2E_MAIN_STORE; else unset BLOODSTRO_STORE; fi
rm -rf $T/e2e-new-one $T/e2e-new-two $T/two-store
# build_format: file and preserve
sed -i 's/trailing_slash: .Ignore/trailing_slash: .Ignore\n        build_format: .File/' $SD/bloodstro.config.blood
rm -rf $SD/dist
(cd $SD && "$BIN" build >$T/e2e-static-build6.log 2>&1)
eq "build_format file: about.html" "$([ -e $SD/dist/about.html ] && [ ! -e $SD/dist/about/index.html ] && echo ok)" ok
eq "build_format file: dynamic page" "$([ -e $SD/dist/blog/one.html ] && echo ok)" ok
eq "build_format file: root stays index.html" "$([ -e $SD/dist/index.html ] && echo ok)" ok
sed -i 's/build_format: .File/build_format: .Preserve/' $SD/bloodstro.config.blood
rm -rf $SD/dist
(cd $SD && "$BIN" build >$T/e2e-static-build7.log 2>&1)
eq "build_format preserve: about.bstro is about.html" "$([ -e $SD/dist/about.html ] && echo ok)" ok
eq "build_format preserve: list/index.bstro stays a directory page" "$([ -e $SD/dist/list/index.html ] && echo ok)" ok
sed -i 's/build_format: .Preserve/build_format: .Directory/' $SD/bloodstro.config.blood
rm -rf $SD/dist
(cd $SD && "$BIN" build >$T/e2e-static-build8.log 2>&1)
eq "build_format directory (default layout)" "$([ -e $SD/dist/about/index.html ] && [ ! -e $SD/dist/about.html ] && echo ok)" ok
# no brotli executable: the extras encoder writes .br files that `brotli -d` accepts
mkdir -p $T/e2e-nobrotli && printf '#!/bin/sh\nexit 127\n' > $T/e2e-nobrotli/brotli && chmod +x $T/e2e-nobrotli/brotli
rm -rf $SD/dist
# a static build writes no .br/.gz copies by default (as Astro); --precompress adds them
(cd $SD && "$BIN" build >$T/e2e-static-build5.log 2>&1)
eq "static build has no precompressed copies (Astro)" "$(find $SD/dist -name '*.br' -o -name '*.gz' | head -1)" ""
(cd $SD && PATH=$T/e2e-nobrotli:$PATH "$BIN" build --precompress >$T/e2e-static-build5.log 2>&1)
has "extras brotli fallback: .br written" "$(ls $SD/dist/about 2>&1)" 'index.html.br'
eq "extras brotli fallback: decodes" "$(/usr/bin/brotli -dc $SD/dist/index.html.br 2>&1 | cmp - $SD/dist/index.html && echo same)" same
# config `precompress: true` does what --precompress does (rt Config field)
if grep -q "pub precompress: bool" "$HERE/../../rt/src/config.blood"; then
  rm -rf $SD/dist
  sed -i 's/build_format: .Directory/build_format: .Directory\n        precompress: true/' $SD/bloodstro.config.blood
  (cd $SD && "$BIN" build >$T/e2e-static-build9.log 2>&1)
  has "config precompress: true writes .br/.gz" "$(ls $SD/dist 2>&1)" 'index.html.gz'
else
  echo "skip config precompress (rt Config has no precompress field yet: rt-precompress.py)"
fi
rm -rf $SD $T/e2e-nobrotli
# starter template uses the Bloodstro design system
rm -rf $T/e2e-starter; "$BIN" new $T/e2e-starter >/dev/null 2>&1
eq "starter ships design css and fonts" "$([ -s $T/e2e-starter/public/design/components.css ] && [ -s $T/e2e-starter/public/design/fonts/bsmono-400.woff2 ] && echo ok)" ok
has "starter page uses stamp and display heading" "$(cat $T/e2e-starter/src/pages/index.bstro)" 'class="bs-display"'
has "starter layout links components.css" "$(cat $T/e2e-starter/src/layouts/Base.bstro)" '/design/components.css'
# bloodstro dev: rebuilds swap workers on one socket, compile errors show as an overlay
DD=$T/e2e-dev-site; PD=$((PORT + 8))
rm -rf $DD $T/e2e-poll.txt; "$BIN" new $DD >/dev/null 2>&1
(cd $DD && exec "$BIN" dev --port $PD >$T/e2e-dev.log 2>&1) &
DEVCLI=$!
waitfor 180 "[ \"\$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:$PD/)\" = 200 ]"
eq "dev: first build serves 200" "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:$PD/)" 200
has "dev: starter page rendered" "$(curl -s http://127.0.0.1:$PD/)" 'Hello Bloodstro'
# poller: every request must connect (no refused, reset or timeout) through all rebuilds
( while [ ! -e $T/e2e-poll.stop ]; do curl -s -o /dev/null --max-time 3 -w '%{http_code}' http://127.0.0.1:$PD/; echo " $?" ; sleep 0.02; done ) > $T/e2e-poll.txt 2>&1 &
POLL=$!
rm -f $T/e2e-poll.stop
sed -i 's/Hello Bloodstro<\/h1>/Hello Rebuilt<\/h1>/' $DD/src/pages/index.bstro
# "rebuilt" is printed once the old generation has exited; before that a request may still reach it
waitfor 180 "grep -q '^rebuilt' $T/e2e-dev.log && curl -s http://127.0.0.1:$PD/ | grep -q 'Hello Rebuilt'"
has "dev: edit served after swap" "$(curl -s http://127.0.0.1:$PD/)" 'Hello Rebuilt'
# compile error in a template: overlay names file:line, server stays up
cp $DD/src/pages/index.bstro $T/e2e-index.good
sed -i 's/<h2 class="bs-h">items<\/h2>/<h2 class="bs-h">items<\/h2><Nope \/>/' $DD/src/pages/index.bstro
waitfor 180 "[ \"\$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:$PD/)\" = 500 ]"
OV=$(curl -s http://127.0.0.1:$PD/)
eq "dev: compile error answers 500" "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:$PD/)" 500
has "dev: overlay names file and line" "$OV" 'src/pages/index.bstro:'
has "dev: overlay shows the compiler message" "$OV" "unknown component"
has "dev: overlay uses the Blood look (stamp, red token)" "$OV" 'class="bs-stamp">build failed'
has "dev: overlay inlines the design tokens" "$OV" '--bs-red:    #dc1f3a'
has "dev: overlay reloads itself" "$OV" 'EventSource'
# a Blood type error maps back to the .bstro line
cp $T/e2e-index.good $DD/src/pages/index.bstro
sed -i 's/let items = \["one", "two", "three"\]/let items = ["one", "two", "three"]\nlet bad: u64 = "text"/' $DD/src/pages/index.bstro
waitfor 180 "curl -s http://127.0.0.1:$PD/ | grep -q 'build failed'"
has "dev: blood error mapped to the .bstro line" "$(curl -s http://127.0.0.1:$PD/)" 'src/pages/index.bstro:'
# fix: normal page again
cp $T/e2e-index.good $DD/src/pages/index.bstro
waitfor 180 "[ \"\$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:$PD/)\" = 200 ]"
has "dev: fixed build serves the page again" "$(curl -s http://127.0.0.1:$PD/)" 'Hello Rebuilt'
lacks "dev: overlay gone after the fix" "$(curl -s http://127.0.0.1:$PD/)" 'build failed'
# an edit that generates the same sources (here: only the file time changes) restarts without `blood build`
N0=$(grep -c '^rebuilt' $T/e2e-dev.log)
touch $DD/src/pages/index.bstro
waitfor 60 "[ \$(grep -c '^rebuilt' $T/e2e-dev.log) -gt $N0 ]"
has "dev: unchanged generated sources skip blood build" "$(cat $T/e2e-dev.log)" 'blood build skipped'
touch $T/e2e-poll.stop; sleep 0.3; kill $POLL 2>/dev/null; wait $POLL 2>/dev/null
POLLS=$(grep -c . $T/e2e-poll.txt)
eq "dev: poller made requests" "$([ $POLLS -gt 20 ] && echo many || echo "few:$POLLS")" many
eq "dev: no refused or dropped connection across two swaps and two failed builds" "$(grep -vc ' 0$' $T/e2e-poll.txt)" 0
# the first step of a swap makes the old worker stop accepting (`<stop file>.quiet`: quiet -> off);
# pkg/http's drain would drop a connection it accepted but had not read. A connection made while the only worker
# is quiet must not be answered by it; it waits in the socket queue and the next generation answers it.
# (a swap still retiring its old generation has two pid files for a moment)
waitfor 30 "[ \$(ls $DD/.bloodstro/gen-*.pid 2>/dev/null | grep -c .) = 1 ]"
GP=$(ls $DD/.bloodstro/gen-*.pid 2>/dev/null)
eq "dev swap: one generation running" "$(echo "$GP" | grep -c .)" 1
OLDW=$(cat $GP); QF=${GP%.pid}.stop.quiet
LFD=$(tr '\0' '\n' < /proc/$OLDW/cmdline | grep -A1 -x -- --listen-fd | tail -1)
echo quiet > $QF
waitfor 10 "grep -q off $QF"
eq "dev swap: the worker answers the quiet request" "$(cat $QF 2>/dev/null)" off
eq "dev swap: the quiet worker's listener is no longer the shared socket" "$([ "$(readlink /proc/$OLDW/fd/$LFD)" != "$(readlink /proc/$DEVCLI/fd/$LFD)" ] && [ -n "$(readlink /proc/$DEVCLI/fd/$LFD)" ] && echo moved)" moved
rm -f $T/e2e-quiet.out
python3 - $PD $T/e2e-quiet.out <<'PY' &
import socket, sys
s = socket.create_connection(("127.0.0.1", int(sys.argv[1])))
s.sendall(b"GET / HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n\r\n")
out = open(sys.argv[2], "w")
s.settimeout(1.5)
buf = b""
try:
    buf = s.recv(65536)
    out.write("answered before the swap\n")
except socket.timeout:
    out.write("waiting\n")
out.flush()
s.settimeout(180)
try:
    while True:
        d = s.recv(65536)
        if not d:
            break
        buf += d
except Exception as e:
    out.write("error %s\n" % e)
out.write("status %s\n" % buf.split(b"\r\n", 1)[0].decode(errors="replace"))
out.write("new page %s\n" % (b"Hello Quiet" in buf))
out.close()
PY
QPY=$!
waitfor 10 "[ -s $T/e2e-quiet.out ]"
eq "dev swap: a quiet worker accepts no new connection" "$(head -1 $T/e2e-quiet.out)" waiting
sed -i 's/Hello Rebuilt<\/h1>/Hello Quiet<\/h1>/' $DD/src/pages/index.bstro
wait $QPY
eq "dev swap: the queued connection is answered by the next generation" "$(sed -n 2p $T/e2e-quiet.out)" "status HTTP/1.1 200 OK"
eq "dev swap: with the new page" "$(sed -n 3p $T/e2e-quiet.out)" "new page True"
waitfor 15 "[ ! -e /proc/$OLDW ]"
eq "dev swap: the quiet worker is retired" "$([ -e /proc/$OLDW ] && echo running || echo gone)" gone
rm -f $T/e2e-quiet.out
kill -TERM $DEVCLI
waitfor 30 "[ \"\$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:$PD/)\" = 000 ]"
eq "dev: port released on SIGTERM" "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:$PD/)" 000
# cold `bloodstro dev` (bench/SCOREBOARD.md row 15, dev.blood quick_generation + gen's dev-subset): `/` is compiled and served
# first, other URLs answer 503 "building", every route follows in a second generation on the same socket
DQ=$T/e2e-devquick-site; PQ=$((PORT + 9))
rm -rf $DQ; "$BIN" new $DQ >/dev/null 2>&1
for n in 1 2 3 4; do printf -- '---\n---\n<html><head><title>q%s</title></head><body><p>page q%s</p></body></html>\n' $n $n > $DQ/src/pages/q$n.bstro; done
(cd $DQ && exec "$BIN" dev --port $PQ >$T/e2e-devquick.log 2>&1) &
DQCLI=$!
waitfor 240 "grep -q 'serving / in\|started in' $T/e2e-devquick.log"
has "dev cold start: / served from the quick build first" "$(cat $T/e2e-devquick.log)" 'serving / in'
eq "dev quick build: / answers" "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:$PQ/)" 200
QS=$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:$PQ/q1)
# only while the full generation is not up yet (looked at after the request)
grep -q 'started in' $T/e2e-devquick.log || eq "dev quick build: other routes answer 503 building until the swap" "$QS" 503
waitfor 240 "grep -q 'started in' $T/e2e-devquick.log"
has "dev quick build: every route after the swap" "$(curl -s http://127.0.0.1:$PQ/q3)" 'page q3'
eq "dev quick build: / still served after the swap" "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:$PQ/)" 200
eq "dev quick build: marker removed for the full generation" "$([ -e $DQ/.bloodstro/dev-subset ] && echo left || echo gone)" gone
kill -TERM $DQCLI; wait $DQCLI 2>/dev/null
rm -rf $DQ
rm -rf $DD $T/e2e-starter $T/e2e-poll.stop $T/e2e-index.good
echo "$N checks, $FAILS failed"
[ $FAILS -eq 0 ]
