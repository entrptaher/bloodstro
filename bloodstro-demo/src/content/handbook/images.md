---
title: "Responsive images"
description: "Compare build-time conversion with two sizes already supplied by an archive."
order: 4
---

## Generate formats during the build

The [original gallery](/gallery) starts with PNG files under `src/assets/gallery`. Its Picture component asks for two output widths and a WebP source.

```html
<Picture src="src/assets/gallery/drip.png" alt="Red drips"
  widths={[480, 960]} formats="webp" fallback="png" />
```

Inspect the resulting picture element. The source lists WebP candidates. The image provides PNG candidates and intrinsic dimensions. Open [the Markdown version](/gallery/notes) to see how relative image paths work inside a document.

## Read the srcset

Open [Earth from orbit](/gallery/earth) and select Great Exuma. NASA supplies a small and a medium JPEG. The shared EarthFrame component declares both widths in `srcset` and uses `sizes` to describe the space the image occupies. It reserves space with the larger file’s width and height.

Use the browser network panel, disable its cache and reload at a narrow width with a pixel ratio of one. Repeat on a wide screen. The browser can choose a different candidate for each viewport. On a high-density screen it may request the larger file even for a small tile.

## Add a photograph

Put both files under `public/earth`, one in each size directory, with the same archive code as the file name. Copy a frame entry in `src/data/earth/water.json`. Supply the actual dimensions, unique code, date, credit, English and French names and alt text. Check the source’s reuse terms before publishing.

Rebuild and follow the new frame from the contact sheet. Its detail page should link to the original archive record and the correct [atlas chapter](/atlas/water).
