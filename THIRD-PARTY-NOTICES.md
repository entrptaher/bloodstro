# Third-Party Notices

Bloodstro is built on the Blood language and its standard packages, and reuses code and ideas from the projects below. Each entry lists what is used, where, the upstream copyright and the license. GNU-licensed (GPL, LGPL, AGPL) code is never included.

## Blood (std and pkg/*) — MIT License
Bloodstro depends on Blood's standard library and packages (`std`, `pkg/http`, `pkg/tls`, `pkg/sql`, `pkg/bsqlite`, `pkg/pg`, `pkg/md`, `pkg/image`, `pkg/brotli`, ...).
- Copyright (c) 2026 Anomaly
- License: MIT; see https://github.com/anomalyco/blood/blob/main/LICENSE and Blood's own THIRD-PARTY-NOTICES.md for the works it incorporates.

## Fonts — SIL Open Font License 1.1
Shipped in `bloodstro-demo/public/fonts`, `astro-compare/public/fonts`, `design/fonts` and the `/fonts` demo font in both `src/assets/fonts`. Full license texts: `design/fonts/OFL-*.txt`, `*/src/assets/fonts/OFL.txt`.
- IBM Plex Mono 400/500/600, Copyright 2017 IBM Corp., with Reserved Font Name "Plex". Latin subsets, renamed "Bloodstro Mono" in CSS and in the name tables (design/gen_fonts.py).
- Anton, Copyright 2020 The Anton Project Authors (https://github.com/googlefonts/AntonFont). Latin subset, no Reserved Font Name.
- Liberation Serif Italic 2.1.5, Digitized data copyright (c) 2010 Google Corporation with Reserved Font Arimo, Tinos and Cousine; Copyright (c) 2012 Red Hat, Inc. with Reserved Font Name Liberation. Basic Latin subset renamed "Field Serif" (design/gen_fonts.py); replaces a GNU FreeFont subset.

## Blood website look and drop mark — MIT License
The design system (`design/`, the demo sites' styles and icons) follows blood-lang.org: the drop mark is redrawn after `docs/assets/blood.svg` of the Blood repository, and the palette, stamps and ink-bleed filter follow its pages. Copyright (c) 2026 Anomaly, MIT License (https://github.com/anomalyco/blood/blob/main/LICENSE). No Blood website font is used (their Open Mono files carry no license).

## blood-brotli — MIT License (with the Brotli Authors' MIT and Dropbox's BSD-3-Clause notices)
Vendored in `bloodstro/vendor/brotli_encode` (package `brotli_encode`, version 0.2.0): the Brotli encoder used for build-time precompression (`bloodstro build`, `--compile`).
- Source: https://github.com/arch-fan/blood-brotli
- Copyright (c) 2026 Vortex Dimensión Digital
- License: MIT (text in `bloodstro/vendor/brotli_encode/LICENSE`, repeated below)

The encoder follows the design of the Brotli Authors' encoder, partly through Dropbox's translation of it to Rust (rust-brotli; its BSD-3-Clause notice is part of `LICENSE.brotli` and repeated below), and its static dictionary table comes from the format specification (RFC 7932).
- Copyright (c) 2009, 2010, 2013-2016 by the Brotli Authors (MIT); Copyright (c) 2016 Dropbox, Inc. (BSD-3-Clause)
- License texts: `bloodstro/vendor/brotli_encode/LICENSE.brotli`, repeated below
- Source: https://github.com/google/brotli

```
MIT License

Copyright (c) 2026 Vortex Dimensión Digital

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

```
The encoder in `encoder/` follows the design of the Brotli Authors' encoder, partly through
Dropbox's translation of it to Rust, and `encoder/words.blood` holds the format's dictionary.

Copyright (c) 2009, 2010, 2013-2016 by the Brotli Authors.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.  IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.

----

Copyright (c) 2016 Dropbox, Inc.
All rights reserved.

Redistribution and use in source and binary forms, with or without modification, are permitted provided that the following conditions are met:

1. Redistributions of source code must retain the above copyright notice, this list of conditions and the following disclaimer.

2. Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following disclaimer in the documentation and/or other materials provided with the distribution.

3. Neither the name of the copyright holder nor the names of its contributors may be used to endorse or promote products derived from this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```

## Alpine.js — MIT License
Vendored in `bloodstro/islands/vendor/alpine.min.js` (`dist/cdn.min.js` of `alpinejs@3.17.6`, copied byte for byte): the script the `alpine` integration copies into a build.
- Source: https://github.com/alpinejs/alpine
- Copyright © 2019-2025 Caleb Porzio and contributors
- License: MIT (text in `bloodstro/islands/vendor/alpine.LICENSE`, repeated below)

```
MIT License

Copyright © 2019-2025 Caleb Porzio and contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Partytown — MIT License
Vendored in `bloodstro/islands/vendor/partytown/` (`lib/` of `@qwik.dev/partytown@1.0.6`, copied byte for byte) and `bloodstro/islands/vendor/partytown-snippet.js`: the worker scripts and the page snippet the `partytown` integration writes into a build.
- Source: https://github.com/QwikDev/partytown
- Copyright (c) 2021 Builder.io
- License: MIT (text in `bloodstro/islands/vendor/partytown.LICENSE`, repeated below)

```
MIT License

Copyright (c) 2021 Builder.io

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## libwebp (VP8 encoder techniques) — BSD-3-Clause
`bloodstro/extras/src/imgwebp.blood` is an original Blood implementation that follows the algorithms of libwebp's lossy encoder: the forward and inverse DCT/WHT with their fixed-point constants, the quantizer tables, intra 16x16/4x4/chroma mode decision by rate-distortion cost, the default token probabilities and update flags, the loop-filter level choice, and trellis quantization. No libwebp source file is copied.
- Source: https://chromium.googlesource.com/webm/libwebp
- Copyright (c) 2010, Google Inc. All rights reserved. BSD 3-Clause License (https://github.com/webmproject/libwebp/blob/main/COPYING)

## Tailwind CSS (standalone CLI) — MIT
`bloodstro/cli/src/tailwind.blood` runs the standalone `tailwindcss` binary (v4, the version of the Astro twin's `@tailwindcss/vite`) as an external tool; no Tailwind source is copied or bundled. `cssprune.blood` keeps the output of its `theme`, `base` (preflight) and `properties` layers whole, as Astro ships them.
- Source: https://github.com/tailwindlabs/tailwindcss
- Copyright (c) Tailwind Labs, Inc. MIT License (https://github.com/tailwindlabs/tailwindcss/blob/main/LICENSE)

## Lightning CSS (CLI) — MPL-2.0
`bloodstro/cli/src/tailwind.blood` runs the `lightningcss` command (npm `lightningcss-cli`) as an external tool for the same minify pass Vite applies; no Lightning CSS source is copied or bundled.
- Source: https://github.com/parcel-bundler/lightningcss
- Copyright (c) Parcel contributors. MPL-2.0 (https://github.com/parcel-bundler/lightningcss/blob/master/LICENSE)

## Stillroom example

[Blood Shop](https://github.com/mattstyles333/blood-shop/tree/c9f9943d1bc9dd81601c6c8d0069543282b4f5c7),
MIT, copyright 2026 Blood Shop contributors. Stillroom calls the optional standalone server over
its HTTP API for products, prices, baskets and hosted checkout. No SDK or server code is bundled.

[Travis Jeffery's blood-totp](https://github.com/travisjeffery/blood-totp/tree/78ce4e7b2a63b30a4b05fed2f06346773822a8ad)
provided the truncation, formatting and verification window logic adapted for
[Stillroom](examples/storefront/src/lib/totp.blood). Copyright 2026 Travis Jeffery,
[MIT license and full notice](examples/storefront/LICENSE.blood-totp).

## Field Notes photography

NASA imagery from the International Space Station appears in the Earth gallery and atlas.
The [photo credits](bloodstro-demo/EARTH-AND-HANDBOOK.md) list each source image and its date.
