# Conformance failures

1 failing of 110. Each entry: repro, expected, actual, suspected file.

## [security] directory listing of /_bs/ is not offered

- Astro behavior: production server must not expose dev tooling or listings
- Repro: fixture security (/tmp/bs-conformance/security), port 4440
- Expected: 404
- Actual: `status 200 alive True leaked [] head b'HTTP/1.1 200 OK\r\nDate: Thu, 24 Dec 2026 00:35:15 GMT\r\nContent-Type: text/html; charset=utf-8\r\nConnection: close\r\nContent-Length: 15\r\n\r\n<p>SL'`
- Suspected: rt/src/server.blood and the http server package limits (pkg/http h1), rt/src/assets.blood (path handling)
