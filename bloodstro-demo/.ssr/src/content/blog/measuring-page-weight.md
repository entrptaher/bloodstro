---
title: "Measuring Page Weight Honestly"
description: "What to count, what to compress, and why the transfer size is not the whole story."
pubDate: 2025-04-15
tags: ["performance", "tooling"]
---
Page weight is easy to measure badly. A single number hides which resource types dominate and whether compression was applied.

## Break it down

Report HTML, CSS, JavaScript, images, fonts, and any WebAssembly separately. Then report the total, both raw and compressed.

| Type | Raw | Brotli |
| --- | --- | --- |
| HTML | 6.2 KB | 1.9 KB |
| CSS | 4.8 KB | 1.3 KB |
| JS | 3.1 KB | 1.2 KB |

The figures above are an illustration of the format, not a measurement.

## Compression

Text compresses well. Brotli at a high quality level typically beats gzip by 15 to 20 percent on HTML and CSS. Precompress static files at build time so the server does no work per request.

## Beyond bytes

Weight predicts download time but not rendering cost. Parse and execute time for JavaScript scales with bytes of code, so a small bundle is doubly valuable on slow phones.

### Reproducibility

Measure the same page, on the same machine, several times, and report the median. Record the tool versions.
