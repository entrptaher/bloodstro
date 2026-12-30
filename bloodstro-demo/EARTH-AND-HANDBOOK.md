# Earth from orbit and the Field Notes handbook

The static and server builds both prerender these sections. They extend Field Notes independently of the six-page Astro comparison. Shared navigation can point to the following entry points.

| Route | Contents |
| --- | --- |
| `/gallery/earth` | Contact sheet with a keyboard-accessible radio filter and links to individual frames |
| `/atlas`, `/fr/atlas` | Four chapters with translated text, image descriptions, language links and alternate URLs |
| `/docs/handbook` | Twelve chapters with a section index and a Blood WebAssembly search island |
| `/docs/handbook/search.json` | Search records for the handbook and the original docs, with links to heading IDs |

The handbook uses `src/content/handbook` so adding a chapter leaves the original collection and its search index unchanged. Give each new Markdown document a unique `order`, a title and a description. Use level-two or level-three ATX headings for searchable sections and triple backticks for code blocks. The build indexes the Markdown source, including code. Keep unpublished or sensitive material out of these files.

## Photographs and reuse

Images courtesy of the Earth Science and Remote Sensing Unit, NASA Johnson Space Center. These photographs from the International Space Station were retrieved from the [NASA Image and Video Library](https://images.nasa.gov/). The Tibetan Plateau image credits NASA astronaut Jessica Meir. The remaining records credit NASA/JSC. No third-party credited content, logos or portraits were selected. NASA does not endorse this project.

The photographs are US government material, generally in the public domain in the United States. The repository code license does not apply to them. See the [NASA media guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/) and [Johnson Space Center photography FAQ](https://eol.jsc.nasa.gov/FAQ/).

The two unmodified JPEG exports of each frame are committed under `public/earth/{small,medium}`. For each code below the source URL is `https://images-assets.nasa.gov/image/CODE/CODE~SIZE.jpg`, where SIZE is `small` or `medium`. The catalog under `src/data/earth` stores the dimensions, English and French copy, date and source credit. The build makes no requests to NASA.

| Subject | Date | NASA library record |
| --- | --- | --- |
| Great Exuma | 2023-07-17 | [iss069e033721](https://images.nasa.gov/details/iss069e033721) |
| The Bahamas | 2024-07-24 | [iss071e449837](https://images.nasa.gov/details/iss071e449837) |
| Bear Lake and Great Salt Lake | 2025-10-07 | [iss073e0865636](https://images.nasa.gov/details/iss073e0865636) |
| Okavango Delta | 2025-08-30 | [iss073e0604445](https://images.nasa.gov/details/iss073e0604445) |
| Namib Desert | 2025-08-20 | [iss073e0511487](https://images.nasa.gov/details/iss073e0511487) |
| Eye of the Sahara | 2023-04-26 | [iss069e005526](https://images.nasa.gov/details/iss069e005526) |
| Mount Everest | 2023-04-13 | [iss069e003192](https://images.nasa.gov/details/iss069e003192) |
| Tibetan Plateau | 2026-05-20 | [iss074e0603582](https://images.nasa.gov/details/iss074e0603582) |
| Pacific sunrise | 2024-08-06 | [iss071e439624](https://images.nasa.gov/details/iss071e439624) |
| Hurricane Genevieve | 2020-08-19 | [iss063e074380](https://images.nasa.gov/details/iss063e074380) |
| Hurricane Milton | 2024-10-07 | [iss072e029017](https://images.nasa.gov/details/iss072e029017) |
| Indian Ocean | 2025-03-10 | [iss072e769023](https://images.nasa.gov/details/iss072e769023) |
| New York Harbor | 2025-12-20 | [iss074e0003055](https://images.nasa.gov/details/iss074e0003055) |
| Dubai | 2025-01-02 | [iss072e447465](https://images.nasa.gov/details/iss072e447465) |
| Miami | 2024-12-19 | [iss072e399013](https://images.nasa.gov/details/iss072e399013) |
| Nile Valley | 2025-07-18 | [iss073e0422279](https://images.nasa.gov/details/iss073e0422279) |

## Verification

With either build running on port 4440, the following check uses Pillow and Playwright with Chromium. Set the optional `CHROMIUM` environment variable to use a system browser.

```sh
python3 test/earth_handbook.py http://127.0.0.1:4440
```

It verifies both sizes of every photograph, checks the search fragments and original index size, follows the language switch with scripts disabled, filters the contact sheet and exercises ranked matches, clearing a query and navigating to a result in the Wasm search.
