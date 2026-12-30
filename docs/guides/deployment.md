# Deployment

## Static output on any host

`bloodstro build` with the default `output: .Static` writes a self-contained `dist/`:

```text
dist/
  index.html, about/index.html, ...     one directory per route (Astro's build.format: "directory")
  404.html                              from src/pages/404.bstro
  _bs/<hash>.css, <hash>.js, *.wasm     fingerprinted assets, safe to cache forever
  *.gz, *.br                            precompressed copies (only with precompress: true or --precompress)
  robots.txt, ...                       copied from public/
```

Upload `dist/` to any static host. Try it locally with `bloodstro preview`, which serves `dist/` the way a
static host does.

### nginx

This configuration serves the precompressed files, caches fingerprinted assets for a year, and maps
unknown URLs to the 404 page. `gzip_static` is built into nginx; `brotli_static` needs the
`ngx_brotli` module, so it is left out here.

```nginx
server {
    listen 8080;
    root /srv/site/dist;
    gzip_static on;
    location /_bs/ {
        add_header Cache-Control "public, max-age=31536000, immutable";
        types { application/wasm wasm; text/css css; text/javascript js; }
    }
    location / {
        try_files $uri $uri/index.html $uri.html =404;
    }
    error_page 404 /404.html;
}
```

The same configuration, run against a fresh project:

```sh run in=project prints="nginx ok"
mkdir -p src/pages
printf -- '---\n---\n<h1>gone</h1>\n' > src/pages/404.bstro
printf -- '---\n---\n<p style-page>x</p><style>p { color: navy }</style>\n' > src/pages/style.bstro
cat > bloodstro.config.blood <<'CFG'
namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config { inline_stylesheets: "never" }
}
CFG
bloodstro build --precompress >/dev/null 2>&1
d=$(mktemp -d)
cat > "$d/nginx.conf" <<CONF
pid $d/nginx.pid;
error_log $d/error.log;
events {}
http {
  include /etc/nginx/mime.types;
  access_log off;
  client_body_temp_path $d; proxy_temp_path $d; fastcgi_temp_path $d; uwsgi_temp_path $d; scgi_temp_path $d;
  server {
    listen 127.0.0.1:4432;
    root $PWD/dist;
    gzip_static on;
    location /_bs/ { add_header Cache-Control "public, max-age=31536000, immutable"; }
    location / { try_files \$uri \$uri/index.html \$uri.html =404; }
    error_page 404 /404.html;
  }
}
CONF
nginx -c "$d/nginx.conf" -p "$d"
trap 'kill $(cat "$d/nginx.pid"); rm -rf "$d"' EXIT
sleep 0.3
curl -sf http://127.0.0.1:4432/ | grep -q "Hello Bloodstro"
css=$(curl -s http://127.0.0.1:4432/style | grep -o '/_bs/[^"]*\.css' | head -1)
test -n "$css"
curl -sI "http://127.0.0.1:4432$css" | grep -qi "immutable"
test "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:4432/missing)" = 404
curl -s http://127.0.0.1:4432/missing | grep -q "<h1>gone</h1>"
echo nginx ok
```

Static output has no middleware headers or server redirects: redirects become meta-refresh pages, and
any response headers you need (security headers, CSP) go in the web server config.

## Server output: one binary

With `output: .Server` (or `bloodstro build --output server`) the build writes:

```text
dist/
  server        native executable: pages, endpoints, middleware, redirects, static files
  client/       prerendered pages and assets, served by `server`
```

`dist/server` links only against the system C library (glibc 2.34 or newer on Linux) and needs no other
runtime, no `node_modules`, and no source tree. Copy `dist/` to the target machine and run it:

| Option | Default | |
|---|---|---|
| `--port N` | config `port` (4321) | listen port |
| `--host H` | config `host` (`127.0.0.1`) | listen address, `0.0.0.0` for all interfaces |
| `--client DIR` | `dist/client` | directory of static files |
| `--shards N` | number of CPUs, at most 8 | worker processes sharing the listening socket |
| `--in-process` | off | serve in one process without the shell supervisor. Ignores `--shards`. A trap stops the server. |

```sh run in=project prints="server ok"
mkdir -p src/pages
printf -- '---\n---\n<p>x</p><style>p { color: navy }</style>\n' > src/pages/style.bstro
cat > bloodstro.config.blood <<'CFG'
namespace site.config

pub fn config() -> bloodstro.rt.Config {
    bloodstro.rt.Config { inline_stylesheets: "never" }
}
CFG
bloodstro build --output server >/dev/null 2>&1
target=$(mktemp -d)
cp -r dist "$target/"
cd "$target"
./dist/server --port 4433 --shards 1 >/dev/null 2>&1 &
pid=$!
trap 'kill $pid; rm -rf "$target"' EXIT
for i in $(seq 50); do curl -s -o /dev/null http://127.0.0.1:4433/ && break; sleep 0.1; done
curl -s http://127.0.0.1:4433/ | grep -q "Hello Bloodstro"
css=$(curl -s http://127.0.0.1:4433/style | grep -o '/_bs/[^"]*\.css' | head -1)
test -n "$css"
curl -sI "http://127.0.0.1:4433$css" | grep -qi "cache-control:.*immutable"
curl -sI "http://127.0.0.1:4433$css" | grep -qi "etag"
echo server ok
```

The server stops on `SIGTERM`. Run it under systemd, for example:

```ini
[Unit]
Description=my bloodstro site
After=network.target

[Service]
WorkingDirectory=/srv/site
ExecStart=/srv/site/dist/server --host 0.0.0.0 --port 8080
Restart=on-failure
DynamicUser=yes

[Install]
WantedBy=multi-user.target
```

The server also accepts `PORT` and `HOST` environment variables when no flag overrides them. Put a
reverse proxy (nginx, Caddy) in front for TLS. The server answers plain HTTP.

## Docker

Because the binary needs only glibc, a slim Debian image is enough. Build on the host, then copy
`dist/` into the image. `--chmod=a+rX` matters: `bloodstro new` currently creates files readable only by
their owner, those modes are copied into `dist/`, and the server exits with `I/O error` when it cannot read
a file as `nobody` (see [Troubleshooting](troubleshooting.md)).

```dockerfile
FROM debian:bookworm-slim
WORKDIR /srv
COPY --chmod=a+rX dist/ /srv/dist/
EXPOSE 8080
USER nobody
CMD ["/srv/dist/server", "--host", "0.0.0.0", "--port", "8080"]
```

Built and run:

```sh run in=project prints="docker ok"
bloodstro build --output server >/dev/null 2>&1
cat > Dockerfile <<'DOCKER'
FROM debian:bookworm-slim
WORKDIR /srv
COPY --chmod=a+rX dist/ /srv/dist/
EXPOSE 8080
USER nobody
CMD ["/srv/dist/server", "--host", "0.0.0.0", "--port", "8080"]
DOCKER
docker build -q -t bloodstro-docs-example . >/dev/null
cid=$(docker run -d --rm -p 127.0.0.1:4434:8080 bloodstro-docs-example)
trap 'docker rm -f $cid >/dev/null' EXIT
for i in $(seq 50); do curl -s -o /dev/null http://127.0.0.1:4434/ && break; sleep 0.2; done
curl -s http://127.0.0.1:4434/ | grep -q "Hello Bloodstro"
echo docker ok
```

The image is the Debian base (about 75 MB) plus your `dist/` (the server binary of the starter project is
about 1 MB). Building inside Docker needs the Blood toolchain in the build stage; the toolchain installer
supports Linux x86-64 and arm64.
