| | Bloodstro | Astro 7.5.3 | |
|---|---:|---:|---|
| build: cold build, empty caches | 13.1 s | 2.89 s | Astro 4.53× faster |
| build: rebuild, one post edited | 0.87 s | 2.28 s | **2.61× faster** |
| build: rebuild, nothing changed | 0.88 s | 2.03 s | **2.31× faster** |
| ssr: ttfb, median | 1.18 ms | 2.28 ms | **1.93× faster** |
| ssr: latency p50 under load | 36.7 ms | 48.7 ms | **1.33× faster** |
| ssr: latency p99 under load | 45.9 ms | 161 ms | **3.52× faster** |
| memory: ssr server, idle | 6.4 MB | 142 MB | **22.26× leaner** |
| memory: ssr server, under load | 6.9 MB | 343 MB | **49.43× leaner** |
| memory: cold build, peak | 939 MB | 450 MB | Astro 2.09× leaner |
| deploy: ssr deploy, all files | 2.5 MB | 133.4 MB | **53.79× smaller** |
| deploy: ssr dist only | 267.5 KB | 703.3 KB | **2.63× smaller** |
| deploy: static dist | 564.6 KB | 175.2 KB | Astro 3.22× smaller |
| weight: html + css + js + wasm | 13.2 KB | 2.2 KB | Astro 5.98× smaller |
| weight: html alone | 1.8 KB | 1.2 KB | Astro 1.45× smaller |
| weight: requests per page load | 3 | 5 | **1.67× fewer** |
| ssr: requests/s on `/` (higher is better) | 1,721 | 1,231 | **1.40× more** |
