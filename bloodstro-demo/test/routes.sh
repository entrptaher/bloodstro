#!/usr/bin/env bash
# usage: test/routes.sh BASE_URL [static|server]   checks status and a content marker per route
B=${1:-http://127.0.0.1:4411}; MODE=${2:-server}
fails=0
chk() { # path status marker
  local body status
  body=$(curl -s -m 5 -w '\n%{http_code}' "$B$1"); status=${body##*$'\n'}; body=${body%$'\n'*}
  if [ "$status" = "$2" ] && { [ -z "$3" ] || [[ "$body" == *"$3"* ]]; }; then echo "ok   $2 $1"; else echo "FAIL $1: status $status (want $2), marker '$3'"; fails=$((fails+1)); fi
}
chk / 200 "Latest posts"
chk /dispatch 200 'href="/examples"'
for path in dispatch gallery/earth atlas fr/atlas docs/handbook; do
  chk /examples 200 "href=\"/$path\""
  chk "/$path" 200 '<h1'
done
if [ "$MODE" = server ]; then
  chk /examples 200 'href="/dashboard"'
  chk /examples 200 'href="/playground"'
  chk /dashboard 200 'Guestbook dashboard'
  chk /playground 200 'Component playground'
else
  chk /examples 200 'Use the server build'
  if curl -fsS "$B/examples" | grep -Eq 'href="/(dashboard|playground)"'; then
    echo "FAIL static examples link to unavailable server routes"
    fails=$((fails+1))
  fi
fi
chk /about 200 "Try an island"
chk /blog 200 "Page 1 of 3"
chk /blog/page/2 200 "Page 2 of 3"
chk /blog/page/3 200 "Page 3 of 3"
chk /blog/why-static-first 200 "Why Static First Still Wins"
chk /blog/islands-explained 200 'aria-label="Table of contents"'
chk /blog/syntax-highlighting 200 'class="astro-code github-dark"'
chk /blog/callouts-in-mdx 200 'class="callout info'
chk /blog/mixing-components-and-data 200 "Verify the output"
chk /dispatch 200 "Stories from three content management systems"
chk /dispatch/colour-is-a-budget 200 "Colour is a budget"
# server output: the slug route is prerendered, so an unknown slug never reaches the page and the router answers its own short 404
if [ "$MODE" = server ]; then chk /dispatch/nope 404 "Not found"; else chk /dispatch/nope 404 "404: Page not found"; fi
chk /tags/css 200 "Tag: css"
chk /search 200 'type="search"'
chk /rss.xml 200 "<rss"
chk /sitemap.xml 200 "<urlset"
chk /api/posts.json 200 '"slug":"why-static-first"'
if [ "$MODE" = server ]; then chk /404 404 "404: Page not found"; else chk /404 200 "404: Page not found"; fi
chk /nope 404 "404: Page not found"
chk /blog/nope 404 "404: Page not found"
chk /tags/nope 404 "404: Page not found"
chk /blog/page/9 404 "404: Page not found"
if [ "$MODE" = server ]; then
  loc=$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' "$B/posts/why-static-first")
  case "$loc" in "301 "*"/blog/why-static-first") echo "ok   redirect $loc";; *) echo "FAIL redirect: $loc"; fails=$((fails+1));; esac
  h=$(curl -sI "$B/blog")
  [[ "$h" == *"X-Powered-By: bloodstro"* && "$h" == *"X-Request-Id:"* ]] && echo "ok   middleware headers" || { echo "FAIL middleware headers: $h"; fails=$((fails+1)); }
fi
echo "$fails failed"; [ "$fails" = 0 ]
