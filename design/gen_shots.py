#!/usr/bin/env python3
"""Vector showcase screenshots: Bloodstro next to Astro at 1280 and 390 px (home, post, search).

Same pages, wording and composition as the .webp captures these replace, redrawn as outlines so they
stay sharp at any size. Writes design/shots/{home,post,search}-{1280,390}.svg. Run from design/."""
import os
from fontTools.pens.boundsPen import BoundsPen
from svgkit import *

OUT = os.path.join(HERE, "shots")
BADGE_H, GAP = 34, 16
# (label, box, ink, box width, left ink edge of each glyph): the capture drew the labels in a
# proportional fallback font, so the glyphs are placed where they sat rather than on a mono grid.
BADGES = (("BLOODSTRO", RED, GROUND, 104, (11, 20, 28, 38, 49, 57, 67, 74, 84)),
          ("ASTRO 7.5.3", "#3c3c3c", "#e6e6e6", 105, (10, 19, 29, 36, 45, 60, 70, 74, 83, 87)))
BADGE_BASE = 24.7
# Astro's highlighter recolours the code spans Bloodstro leaves as plain ink.
CODE = {"BLOODSTRO": {}, "ASTRO 7.5.3": {"c1": "#8a8a8a", "c2": "#ff5a72", "c3": "#ffa2ad", "c4": "#a0a0a0"}}
STAMP = ((0, .10), (.02, 0), (.98, .06), (1, 0), (.99, .92), (1, 1), (.03, .95), (0, 1))
DROP = "M10.9 2.3a1.3 1.3 0 0 1 2.2 0l5.2 8.9a7.4 7.4 0 1 1-12.6 0z"
CHEVRON = "M3 3l5 5-5 5"
HATCH = (f'<pattern id="hatch" width="4" height="4" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
         f'<rect width="4" height="4" fill="{GROUND}"/><rect width="2" height="4" fill="{RED}"/></pattern>')

SHOTS = {
    "home-1280": (1100, [
        ('d', 228.0, 28.0, 24.0),
        ('r', 713.97, 53.0, 39.38, 3.0, '#dc1f3a'),
        ('r', 773.34, 54.0, 39.38, 2.0, '#3a3a3a'),
        ('r', 832.72, 54.0, 59.06, 2.0, '#3a3a3a'),
        ('r', 911.78, 54.0, 49.22, 2.0, '#3a3a3a'),
        ('r', 985.0, 28.11, 1.0, 27.89, '#3a3a3a'),
        ('r', 985.0, 28.11, 67.0, 1.0, '#3a3a3a'),
        ('r', 985.0, 55.0, 67.0, 1.0, '#3a3a3a'),
        ('r', 1051.0, 28.11, 1.0, 27.89, '#3a3a3a'),
        ('s', 503.09, 219.75, 168.59, 30.03),
        ('s', 228.0, 254.94, 252.22, 30.03),
        ('r', 228.0, 397.58, 824.0, 1.0, '#3a3a3a'),
        ('r', 228.0, 604.16, 824.0, 1.0, '#3a3a3a'),
        ('h', 440.19, 499.28, 11.19, 9.59),
        ('s', 228.0, 560.84, 38.0, 19.98),
        ('s', 274.0, 560.84, 91.56, 19.98),
        ('r', 228.0, 788.28, 824.0, 1.0, '#3a3a3a'),
        ('h', 432.17, 657.06, 11.19, 9.59),
        ('s', 228.0, 744.97, 38.0, 19.98),
        ('s', 274.0, 744.97, 68.61, 19.98),
        ('r', 228.0, 946.06, 824.0, 1.0, '#3a3a3a'),
        ('h', 456.19, 841.19, 11.19, 9.59),
        ('s', 228.0, 902.75, 106.88, 19.98),
        ('s', 342.88, 902.75, 38.0, 19.98),
        ('r', 228.0, 995.06, 824.0, 1.0, '#3a3a3a'),
        ('h', 420.0, 1056.44, 176.0, 11.19),
        ('h', 420.0, 1089.97, 140.8, 11.19),
        ('h', 420.0, 1123.5, 140.8, 11.19),
        ('t', 260.0, 53.0, 32.0, 'anton-400', 0.03, '#dc1f3a', 'FIELD NOTES'),
        ('t', 713.97, 44.86, 12.8, 'bsmono-600', 0.169, '#f2f2f2', 'HOME'),
        ('t', 773.34, 44.86, 12.8, 'bsmono-600', 0.169, '#a8a8a8', 'BLOG'),
        ('t', 832.72, 44.86, 12.8, 'bsmono-600', 0.169, '#a8a8a8', 'SEARCH'),
        ('t', 911.78, 44.86, 12.8, 'bsmono-600', 0.169, '#a8a8a8', 'ABOUT'),
        ('t', 997.19, 46.3, 11.52, 'bsmono-600', 0.14, '#a8a8a8', 'THEME'),
        ('t', 228.0, 198.0, 57.6, 'anton-400', 0.025, '#f2f2f2', 'FIELD NOTES'),
        ('t', 228.0, 241.27, 17.6, 'bsmono-400', 0.0254, '#f2f2f2', 'Short essays on building '),
        ('t', 509.73, 241.27, 17.6, 'bsmono-600', 0.079, '#0a0a0a', 'FAST WEBSITES'),
        ('t', 671.69, 241.27, 17.6, 'bsmono-400', 0.0254, '#f2f2f2', ' that ship '),
        ('t', 234.64, 276.45, 17.6, 'bsmono-600', 0.079, '#0a0a0a', 'ALMOST NO JAVASCRIPT'),
        ('t', 480.22, 276.45, 17.6, 'bsmono-400', 0.0254, '#f2f2f2', '.'),
        ('t', 228.0, 320.94, 15.5, 'bsmono-400', 0.045, '#f4475f', 'Read the blog'),
        ('t', 357.97, 320.94, 15.5, 'bsmono-400', 0.045, '#f4475f', ' ↗'),
        ('t', 377.97, 320.94, 15.5, 'bsmono-400', 0.045, '#f2f2f2', ' · '),
        ('t', 407.97, 320.94, 15.5, 'bsmono-400', 0.045, '#f4475f', 'About'),
        ('t', 457.97, 320.94, 15.5, 'bsmono-400', 0.045, '#f4475f', ' ↗'),
        ('t', 228.0, 431.38, 14.6, 'bsmono-600', 0.3, '#f2f2f2', 'LATEST POSTS'),
        ('t', 228.0, 481.97, 16.8, 'bsmono-600', 0.02, '#f2f2f2', 'Mixing Components and Data in MDX'),
        ('t', 228.0, 507.59, 13.6, 'bsmono-400', -0.011, '#a8a8a8', 'May 20, 2025'),
        ('t', 324.09, 507.59, 13.6, 'bsmono-400', -0.011, '#a8a8a8', ' · 1 min read'),
        ('t', 228.0, 538.5, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'Using exported values and components together in a single MDX post.'),
        ('t', 231.69, 574.44, 11.2, 'bsmono-600', 0.084, '#0a0a0a', '#MDX'),
        ('t', 277.69, 574.44, 11.2, 'bsmono-600', 0.084, '#0a0a0a', '#JAVASCRIPT'),
        ('t', 228.0, 639.75, 16.8, 'bsmono-600', 0.02, '#f2f2f2', 'Callouts in MDX: Components Inside Prose'),
        ('t', 228.0, 665.38, 13.6, 'bsmono-400', -0.011, '#a8a8a8', 'May 6, 2025'),
        ('t', 316.08, 665.38, 13.6, 'bsmono-400', -0.011, '#a8a8a8', ' · 1 min read'),
        ('t', 228.0, 696.28, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'MDX lets a post import a component and use it between paragraphs, which is useful '),
        ('t', 228.0, 722.62, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'for notes and warnings.'),
        ('t', 231.69, 758.56, 11.2, 'bsmono-600', 0.084, '#0a0a0a', '#MDX'),
        ('t', 277.69, 758.56, 11.2, 'bsmono-600', 0.084, '#0a0a0a', '#CONTENT'),
        ('t', 228.0, 823.88, 16.8, 'bsmono-600', 0.02, '#f2f2f2', 'Shipping a Content Site: A Checklist'),
        ('t', 228.0, 849.5, 13.6, 'bsmono-400', -0.011, '#a8a8a8', 'April 28, 2025'),
        ('t', 340.09, 849.5, 13.6, 'bsmono-400', -0.011, '#a8a8a8', ' · 1 min read'),
        ('t', 228.0, 880.41, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'A short list of things to verify before pointing a domain at a new site.'),
        ('t', 231.69, 916.34, 11.2, 'bsmono-600', 0.084, '#0a0a0a', '#ARCHITECTURE'),
        ('t', 346.56, 916.34, 11.2, 'bsmono-600', 0.084, '#0a0a0a', '#SEO'),
        ('t', 228.0, 1028.86, 14.6, 'bsmono-600', 0.3, '#f2f2f2', 'TAGS'),
        ('t', 228.0, 1067.86, 15.5, 'bsmono-400', 0.0516, '#f2f2f2', 'architecture (5)'),
        ('t', 228.0, 1101.39, 15.5, 'bsmono-400', 0.0516, '#f2f2f2', 'content (4)'),
        ('t', 228.0, 1134.92, 15.5, 'bsmono-400', 0.0516, '#f2f2f2', 'javascript (4)'),
    ], [
    ]),
    "post-1280": (1100, [
        ('d', 228.0, 28.0, 24.0),
        ('r', 713.97, 54.0, 39.38, 2.0, '#3a3a3a'),
        ('r', 773.34, 53.0, 39.38, 3.0, '#dc1f3a'),
        ('r', 832.72, 54.0, 59.06, 2.0, '#3a3a3a'),
        ('r', 911.78, 54.0, 49.22, 2.0, '#3a3a3a'),
        ('r', 985.0, 28.11, 1.0, 27.89, '#3a3a3a'),
        ('r', 985.0, 28.11, 67.0, 1.0, '#3a3a3a'),
        ('r', 985.0, 55.0, 67.0, 1.0, '#3a3a3a'),
        ('r', 1051.0, 28.11, 1.0, 27.89, '#3a3a3a'),
        ('h', 464.2, 184.95, 22.39, 9.59),
        ('s', 228.0, 218.58, 99.22, 19.98),
        ('s', 335.22, 218.58, 106.88, 19.98),
        ('r', 228.0, 263.52, 824.0, 163.97, '#141414'),
        ('r', 228.0, 263.52, 3.0, 163.97, '#dc1f3a'),
        ('r', 228.0, 570.52, 824.0, 1.0, '#3a3a3a'),
        ('r', 228.0, 834.67, 824.0, 1.0, '#3a3a3a'),
        ('r', 228.0, 983.48, 824.0, 75.5, '#141414'),
        ('r', 228.0, 983.48, 3.0, 75.5, '#dc1f3a'),
        ('t', 260.0, 53.0, 32.0, 'anton-400', 0.03, '#dc1f3a', 'FIELD NOTES'),
        ('t', 713.97, 44.86, 12.8, 'bsmono-600', 0.169, '#a8a8a8', 'HOME'),
        ('t', 773.34, 44.86, 12.8, 'bsmono-600', 0.169, '#f2f2f2', 'BLOG'),
        ('t', 832.72, 44.86, 12.8, 'bsmono-600', 0.169, '#a8a8a8', 'SEARCH'),
        ('t', 911.78, 44.86, 12.8, 'bsmono-600', 0.169, '#a8a8a8', 'ABOUT'),
        ('t', 997.19, 46.3, 11.52, 'bsmono-600', 0.14, '#a8a8a8', 'THEME'),
        ('t', 228.0, 158.0, 57.6, 'anton-400', 0.025, '#f2f2f2', 'WHY STATIC FIRST STILL WINS'),
        ('t', 228.0, 193.27, 13.6, 'bsmono-400', -0.011, '#a8a8a8', 'January 6, 2025'),
        ('t', 348.11, 193.27, 13.6, 'bsmono-400', -0.011, '#a8a8a8', ' · 2 min read'),
        ('t', 231.69, 232.17, 11.2, 'bsmono-600', 0.084, '#0a0a0a', '#PERFORMANCE'),
        ('t', 338.91, 232.17, 11.2, 'bsmono-600', 0.084, '#0a0a0a', '#ARCHITECTURE'),
        ('t', 248.59, 293.31, 12.0, 'bsmono-600', 0.135, '#f2f2f2', 'CONTENTS'),
        ('t', 248.59, 324.19, 14.4, 'bsmono-400', -0.042, '#f4475f', 'What static buys you'),
        ('t', 248.59, 351.06, 14.4, 'bsmono-400', -0.042, '#f4475f', 'Where it stops working'),
        ('t', 266.19, 377.94, 14.4, 'bsmono-400', -0.042, '#f4475f', 'A rule of thumb'),
        ('t', 248.59, 404.81, 14.4, 'bsmono-400', -0.042, '#f4475f', 'Build time is the new budget'),
        ('t', 228.0, 470.48, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'Every request that reaches an application server costs CPU, memory, and a chance '),
        ('t', 228.0, 496.83, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'to fail. A page rendered once at build time costs none of those after deploy. That '),
        ('t', 228.0, 523.17, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'is the whole argument for static first, and it has held up for a decade.'),
        ('t', 228.0, 604.31, 14.6, 'bsmono-600', 0.289, '#f2f2f2', 'WHAT STATIC BUYS YOU'),
        ('t', 228.0, 640.11, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'A static file can be served by any web server, cached by any CDN, and verified '),
        ('t', 228.0, 666.45, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'before it ships. There is no cold start, no database connection pool, and no '),
        ('t', 228.0, 692.8, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'runtime that can run out of memory under load.'),
        ('b', 235.51, 730.53, 2.52),
        ('t', 250.39, 734.64, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'Time to first byte is bounded by disk and network, not by rendering.'),
        ('b', 235.51, 756.87, 2.52),
        ('t', 250.39, 760.98, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'Rollbacks are a directory swap.'),
        ('b', 235.51, 783.22, 2.52),
        ('t', 250.39, 787.33, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'Security surface shrinks to the file server.'),
        ('t', 228.0, 868.47, 14.6, 'bsmono-600', 0.289, '#f2f2f2', 'WHERE IT STOPS WORKING'),
        ('t', 228.0, 904.27, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'Pages that depend on the current user, live inventory, or a request header cannot '),
        ('t', 228.0, 930.61, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'be fully pre-rendered. The practical answer is a hybrid: render most routes at '),
        ('t', 228.0, 956.95, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'build time and opt individual routes into server rendering.'),
        ('t', 228.0, 1103.78, 16.8, 'bsmono-600', 0.02, '#f2f2f2', 'A rule of thumb'),
        ('t', 228.0, 1141.41, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'If two visitors should see the same bytes, render once. If they should not, render '),
    ], [
        ('c', 248.59, 1014.48, 13.6, 'bsmono-400', -0.0085, 'c1', '// Opt a single route out of pre-rendering'),
        ('c', 248.59, 1036.23, 13.6, 'bsmono-400', -0.0085, 'c2', 'export const'),
        ('c', 353.14, 1036.23, 13.6, 'bsmono-400', -0.0085, 'c3', 'prerender'),
        ('c', 433.56, 1036.23, 13.6, 'bsmono-400', -0.0085, 'c2', '='),
        ('c', 449.66, 1036.23, 13.6, 'bsmono-400', -0.0085, 'c3', 'false'),
        ('c', 489.86, 1036.23, 13.6, 'bsmono-400', -0.0085, 'c4', ';'),
    ]),
    "search-1280": (900, [
        ('d', 228.0, 28.0, 24.0),
        ('r', 713.97, 54.0, 39.38, 2.0, '#3a3a3a'),
        ('r', 773.34, 54.0, 39.38, 2.0, '#3a3a3a'),
        ('r', 832.72, 53.0, 59.06, 3.0, '#dc1f3a'),
        ('r', 911.78, 54.0, 49.22, 2.0, '#3a3a3a'),
        ('r', 985.0, 28.11, 1.0, 27.89, '#3a3a3a'),
        ('r', 985.0, 28.11, 67.0, 1.0, '#3a3a3a'),
        ('r', 985.0, 55.0, 67.0, 1.0, '#3a3a3a'),
        ('r', 1051.0, 28.11, 1.0, 27.89, '#3a3a3a'),
        ('r', 228.0, 219.61, 824.0, 49.58, '#141414'),
        ('r', 228.0, 219.61, 3.0, 49.58, '#dc1f3a'),
        ('i', 245.4, 236.4),
        ('p', 269.4, 250.41, 16.0, 0.022, '#a8a8a8', 'Search posts...'),
        ('r', 208.0, 349.19, 864.0, 1.0, '#3a3a3a'),
        ('t', 260.0, 53.0, 32.0, 'anton-400', 0.03, '#dc1f3a', 'FIELD NOTES'),
        ('t', 713.97, 44.86, 12.8, 'bsmono-600', 0.169, '#a8a8a8', 'HOME'),
        ('t', 773.34, 44.86, 12.8, 'bsmono-600', 0.169, '#a8a8a8', 'BLOG'),
        ('t', 832.72, 44.86, 12.8, 'bsmono-600', 0.169, '#f2f2f2', 'SEARCH'),
        ('t', 911.78, 44.86, 12.8, 'bsmono-600', 0.169, '#a8a8a8', 'ABOUT'),
        ('t', 997.19, 46.3, 11.52, 'bsmono-600', 0.14, '#a8a8a8', 'THEME'),
        ('t', 228.0, 158.0, 57.6, 'anton-400', 0.025, '#f2f2f2', 'SEARCH'),
        ('t', 228.0, 196.27, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'Type to filter posts by title, description, or tag.'),
        ('t', 228.0, 385.19, 12.8, 'bsmono-400', 0.028, '#a8a8a8', '© 2025 field notes. '),
        ('t', 388.73, 385.19, 12.8, 'bsmono-400', 0.028, '#f4475f', 'rss'),
        ('t', 412.86, 385.19, 12.8, 'bsmono-400', 0.028, '#f4475f', ' ↗'),
        ('t', 428.94, 385.19, 12.8, 'bsmono-400', 0.028, '#a8a8a8', ' · '),
        ('t', 453.06, 385.19, 12.8, 'bsmono-400', 0.028, '#f4475f', 'sitemap'),
        ('t', 509.33, 385.19, 12.8, 'bsmono-400', 0.028, '#f4475f', ' ↗'),
    ], [
    ]),
    "home-390": (1000, [
        ('d', 20.0, 25.59, 24.0),
        ('r', 20.0, 88.94, 39.38, 3.0, '#dc1f3a'),
        ('r', 79.38, 89.94, 39.38, 2.0, '#3a3a3a'),
        ('r', 138.75, 89.94, 59.06, 2.0, '#3a3a3a'),
        ('r', 217.81, 89.94, 49.22, 2.0, '#3a3a3a'),
        ('r', 291.03, 64.05, 1.0, 27.89, '#3a3a3a'),
        ('r', 291.03, 64.05, 67.0, 1.0, '#3a3a3a'),
        ('r', 291.03, 90.94, 67.0, 1.0, '#3a3a3a'),
        ('r', 357.03, 64.05, 1.0, 27.89, '#3a3a3a'),
        ('s', 20.0, 270.72, 168.59, 30.03),
        ('s', 20.0, 305.91, 252.22, 30.03),
        ('r', 20.0, 448.55, 350.0, 1.0, '#3a3a3a'),
        ('r', 20.0, 707.81, 350.0, 1.0, '#3a3a3a'),
        ('h', 232.19, 550.25, 11.19, 9.59),
        ('s', 20.0, 664.5, 38.0, 19.98),
        ('s', 66.0, 664.5, 91.56, 19.98),
        ('r', 20.0, 966.45, 350.0, 1.0, '#3a3a3a'),
        ('h', 224.17, 782.55, 11.19, 9.59),
        ('s', 20.0, 923.14, 38.0, 19.98),
        ('s', 66.0, 923.14, 68.61, 19.98),
        ('r', 20.0, 1198.75, 350.0, 1.0, '#3a3a3a'),
        ('t', 52.0, 49.0, 27.2, 'anton-400', 0.03, '#dc1f3a', 'FIELD NOTES'),
        ('t', 20.0, 80.8, 12.8, 'bsmono-600', 0.169, '#f2f2f2', 'HOME'),
        ('t', 79.38, 80.8, 12.8, 'bsmono-600', 0.169, '#a8a8a8', 'BLOG'),
        ('t', 138.75, 80.8, 12.8, 'bsmono-600', 0.169, '#a8a8a8', 'SEARCH'),
        ('t', 217.81, 80.8, 12.8, 'bsmono-600', 0.169, '#a8a8a8', 'ABOUT'),
        ('t', 303.22, 82.23, 11.52, 'bsmono-600', 0.14, '#a8a8a8', 'THEME'),
        ('t', 20.0, 215.94, 38.4, 'anton-400', 0.02, '#f2f2f2', 'FIELD NOTES'),
        ('t', 20.0, 257.05, 17.6, 'bsmono-400', 0.0254, '#f2f2f2', 'Short essays on building '),
        ('t', 26.64, 292.23, 17.6, 'bsmono-600', 0.079, '#0a0a0a', 'FAST WEBSITES'),
        ('t', 188.59, 292.23, 17.6, 'bsmono-400', 0.0254, '#f2f2f2', ' that ship '),
        ('t', 26.64, 327.42, 17.6, 'bsmono-600', 0.079, '#0a0a0a', 'ALMOST NO JAVASCRIPT'),
        ('t', 272.22, 327.42, 17.6, 'bsmono-400', 0.0254, '#f2f2f2', '.'),
        ('t', 20.0, 371.91, 15.5, 'bsmono-400', 0.045, '#f4475f', 'Read the blog'),
        ('t', 149.97, 371.91, 15.5, 'bsmono-400', 0.045, '#f4475f', ' ↗'),
        ('t', 169.97, 371.91, 15.5, 'bsmono-400', 0.045, '#f2f2f2', ' · '),
        ('t', 199.97, 371.91, 15.5, 'bsmono-400', 0.045, '#f4475f', 'About'),
        ('t', 249.97, 371.91, 15.5, 'bsmono-400', 0.045, '#f4475f', ' ↗'),
        ('t', 20.0, 482.34, 14.6, 'bsmono-600', 0.3, '#f2f2f2', 'LATEST POSTS'),
        ('t', 20.0, 532.94, 16.8, 'bsmono-600', 0.02, '#f2f2f2', 'Mixing Components and Data in MDX'),
        ('t', 20.0, 558.56, 13.6, 'bsmono-400', -0.011, '#a8a8a8', 'May 20, 2025'),
        ('t', 116.09, 558.56, 13.6, 'bsmono-400', -0.011, '#a8a8a8', ' · 1 min read'),
        ('t', 20.0, 589.47, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'Using exported values and '),
        ('t', 20.0, 615.81, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'components together in a single MDX '),
        ('t', 20.0, 642.16, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'post.'),
        ('t', 23.69, 678.09, 11.2, 'bsmono-600', 0.084, '#0a0a0a', '#MDX'),
        ('t', 69.69, 678.09, 11.2, 'bsmono-600', 0.084, '#0a0a0a', '#JAVASCRIPT'),
        ('t', 20.0, 743.41, 16.8, 'bsmono-600', 0.02, '#f2f2f2', 'Callouts in MDX: Components '),
        ('t', 20.0, 765.23, 16.8, 'bsmono-600', 0.02, '#f2f2f2', 'Inside Prose'),
        ('t', 20.0, 790.86, 13.6, 'bsmono-400', -0.011, '#a8a8a8', 'May 6, 2025'),
        ('t', 108.08, 790.86, 13.6, 'bsmono-400', -0.011, '#a8a8a8', ' · 1 min read'),
        ('t', 20.0, 821.77, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'MDX lets a post import a component '),
        ('t', 20.0, 848.11, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'and use it between paragraphs, '),
        ('t', 20.0, 874.45, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'which is useful for notes and '),
        ('t', 20.0, 900.8, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'warnings.'),
        ('t', 23.69, 936.73, 11.2, 'bsmono-600', 0.084, '#0a0a0a', '#MDX'),
        ('t', 69.69, 936.73, 11.2, 'bsmono-600', 0.084, '#0a0a0a', '#CONTENT'),
        ('t', 20.0, 1002.05, 16.8, 'bsmono-600', 0.02, '#f2f2f2', 'Shipping a Content Site: A '),
        ('t', 20.0, 1023.88, 16.8, 'bsmono-600', 0.02, '#f2f2f2', 'Checklist'),
        ('t', 20.0, 1049.5, 13.6, 'bsmono-400', -0.011, '#a8a8a8', 'April 28, 2025'),
        ('t', 132.09, 1049.5, 13.6, 'bsmono-400', -0.011, '#a8a8a8', ' · 1 min read'),
    ], [
    ]),
    "post-390": (1000, [
        ('d', 20.0, 25.59, 24.0),
        ('r', 20.0, 89.94, 39.38, 2.0, '#3a3a3a'),
        ('r', 79.38, 88.94, 39.38, 3.0, '#dc1f3a'),
        ('r', 138.75, 89.94, 59.06, 2.0, '#3a3a3a'),
        ('r', 217.81, 89.94, 49.22, 2.0, '#3a3a3a'),
        ('r', 291.03, 64.05, 1.0, 27.89, '#3a3a3a'),
        ('r', 291.03, 64.05, 67.0, 1.0, '#3a3a3a'),
        ('r', 291.03, 90.94, 67.0, 1.0, '#3a3a3a'),
        ('r', 357.03, 64.05, 1.0, 27.89, '#3a3a3a'),
        ('h', 256.2, 241.05, 22.39, 9.59),
        ('s', 20.0, 274.67, 99.22, 19.98),
        ('s', 127.22, 274.67, 106.88, 19.98),
        ('r', 20.0, 319.61, 350.0, 163.97, '#141414'),
        ('r', 20.0, 319.61, 3.0, 163.97, '#dc1f3a'),
        ('r', 20.0, 758.33, 350.0, 1.0, '#3a3a3a'),
        ('t', 52.0, 49.0, 27.2, 'anton-400', 0.03, '#dc1f3a', 'FIELD NOTES'),
        ('t', 20.0, 80.8, 12.8, 'bsmono-600', 0.169, '#a8a8a8', 'HOME'),
        ('t', 79.38, 80.8, 12.8, 'bsmono-600', 0.169, '#f2f2f2', 'BLOG'),
        ('t', 138.75, 80.8, 12.8, 'bsmono-600', 0.169, '#a8a8a8', 'SEARCH'),
        ('t', 217.81, 80.8, 12.8, 'bsmono-600', 0.169, '#a8a8a8', 'ABOUT'),
        ('t', 303.22, 82.23, 11.52, 'bsmono-600', 0.14, '#a8a8a8', 'THEME'),
        ('t', 20.0, 175.94, 38.4, 'anton-400', 0.02, '#f2f2f2', 'WHY STATIC FIRST STILL '),
        ('t', 20.0, 216.25, 38.4, 'anton-400', 0.02, '#f2f2f2', 'WINS'),
        ('t', 20.0, 249.36, 13.6, 'bsmono-400', -0.011, '#a8a8a8', 'January 6, 2025'),
        ('t', 140.11, 249.36, 13.6, 'bsmono-400', -0.011, '#a8a8a8', ' · 2 min read'),
        ('t', 23.69, 288.27, 11.2, 'bsmono-600', 0.084, '#0a0a0a', '#PERFORMANCE'),
        ('t', 130.91, 288.27, 11.2, 'bsmono-600', 0.084, '#0a0a0a', '#ARCHITECTURE'),
        ('t', 40.59, 349.41, 12.0, 'bsmono-600', 0.135, '#f2f2f2', 'CONTENTS'),
        ('t', 40.59, 380.28, 14.4, 'bsmono-400', -0.042, '#f4475f', 'What static buys you'),
        ('t', 40.59, 407.16, 14.4, 'bsmono-400', -0.042, '#f4475f', 'Where it stops working'),
        ('t', 58.19, 434.03, 14.4, 'bsmono-400', -0.042, '#f4475f', 'A rule of thumb'),
        ('t', 40.59, 460.91, 14.4, 'bsmono-400', -0.042, '#f4475f', 'Build time is the new budget'),
        ('t', 20.0, 526.58, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'Every request that reaches an '),
        ('t', 20.0, 552.92, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'application server costs CPU, '),
        ('t', 20.0, 579.27, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'memory, and a chance to fail. A '),
        ('t', 20.0, 605.61, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'page rendered once at build time '),
        ('t', 20.0, 631.95, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'costs none of those after deploy. '),
        ('t', 20.0, 658.3, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'That is the whole argument for '),
        ('t', 20.0, 684.64, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'static first, and it has held up '),
        ('t', 20.0, 710.98, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'for a decade.'),
        ('t', 20.0, 792.12, 14.6, 'bsmono-600', 0.289, '#f2f2f2', 'WHAT STATIC BUYS YOU'),
        ('t', 20.0, 827.92, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'A static file can be served by any '),
        ('t', 20.0, 854.27, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'web server, cached by any CDN, and '),
        ('t', 20.0, 880.61, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'verified before it ships. There is '),
        ('t', 20.0, 906.95, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'no cold start, no database '),
        ('t', 20.0, 933.3, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'connection pool, and no runtime '),
        ('t', 20.0, 959.64, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'that can run out of memory under '),
        ('t', 20.0, 985.98, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'load.'),
        ('b', 27.51, 1023.72, 2.52),
        ('t', 42.39, 1027.83, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'Time to first byte is bounded by '),
        ('t', 42.39, 1054.17, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'disk and network, not by '),
    ], [
    ]),
    "search-390": (800, [
        ('d', 20.0, 25.59, 24.0),
        ('r', 20.0, 89.94, 39.38, 2.0, '#3a3a3a'),
        ('r', 79.38, 89.94, 39.38, 2.0, '#3a3a3a'),
        ('r', 138.75, 88.94, 59.06, 3.0, '#dc1f3a'),
        ('r', 217.81, 89.94, 49.22, 2.0, '#3a3a3a'),
        ('r', 291.03, 64.05, 1.0, 27.89, '#3a3a3a'),
        ('r', 291.03, 64.05, 67.0, 1.0, '#3a3a3a'),
        ('r', 291.03, 90.94, 67.0, 1.0, '#3a3a3a'),
        ('r', 357.03, 64.05, 1.0, 27.89, '#3a3a3a'),
        ('r', 20.0, 261.73, 350.0, 49.58, '#141414'),
        ('r', 20.0, 261.73, 3.0, 49.58, '#dc1f3a'),
        ('i', 37.4, 278.52),
        ('p', 61.4, 292.53, 16.0, 0.022, '#a8a8a8', 'Search posts...'),
        ('r', 0.0, 391.31, 390.0, 1.0, '#3a3a3a'),
        ('t', 52.0, 49.0, 27.2, 'anton-400', 0.03, '#dc1f3a', 'FIELD NOTES'),
        ('t', 20.0, 80.8, 12.8, 'bsmono-600', 0.169, '#a8a8a8', 'HOME'),
        ('t', 79.38, 80.8, 12.8, 'bsmono-600', 0.169, '#a8a8a8', 'BLOG'),
        ('t', 138.75, 80.8, 12.8, 'bsmono-600', 0.169, '#f2f2f2', 'SEARCH'),
        ('t', 217.81, 80.8, 12.8, 'bsmono-600', 0.169, '#a8a8a8', 'ABOUT'),
        ('t', 303.22, 82.23, 11.52, 'bsmono-600', 0.14, '#a8a8a8', 'THEME'),
        ('t', 20.0, 175.94, 38.4, 'anton-400', 0.02, '#f2f2f2', 'SEARCH'),
        ('t', 20.0, 212.05, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'Type to filter posts by title, '),
        ('t', 20.0, 238.39, 15.5, 'bsmono-400', 0.045, '#f2f2f2', 'description, or tag.'),
        ('t', 20.0, 427.31, 12.8, 'bsmono-400', 0.028, '#a8a8a8', '© 2025 field notes. '),
        ('t', 180.73, 427.31, 12.8, 'bsmono-400', 0.028, '#f4475f', 'rss'),
        ('t', 204.86, 427.31, 12.8, 'bsmono-400', 0.028, '#f4475f', ' ↗'),
        ('t', 220.94, 427.31, 12.8, 'bsmono-400', 0.028, '#a8a8a8', ' · '),
        ('t', 245.06, 427.31, 12.8, 'bsmono-400', 0.028, '#f4475f', 'sitemap'),
        ('t', 301.33, 427.31, 12.8, 'bsmono-400', 0.028, '#f4475f', ' ↗'),
    ], [
    ]),
}

def ink_left(name, ch, size):
    """Offset from a glyph's origin to its left ink edge."""
    f, gs, cmap, upm, _ = font(name)
    pen = BoundsPen(gs)
    gs[cmap[ord(ch)]].draw(pen)
    return pen.bounds[0] * size / upm

def badge_text(label, x0, fill, inks):
    out = []
    for ch, ink in zip(label.replace(" ", ""), inks):
        frag, _ = text_uses("bsmono-600", ch, 15, x0 + ink - ink_left("bsmono-600", ch, 15), BADGE_BASE)
        out.append(frag)
    return f'<g fill="{fill}">{"".join(out)}</g>'

def ink(font_name, size, x, y, spacing, fill, text):
    frag, _ = text_uses(font_name, text, size, x, y, spacing)
    return f'<g fill="{fill}">{frag}</g>'

def hatch_bar(x, y, w, h):
    # The CSS gradient starts at the box corner; shift the shared pattern to the same phase.
    a = (-(x + y) / 2) % 2.828427
    return (f'<g transform="translate({f2(a)} {f2(a)})">'
            f'<rect x="{f2(x - a)}" y="{f2(y - a)}" width="{f2(w)}" height="{f2(h)}" fill="url(#hatch)"/>'
            f'<rect x="{f2(x - a + .5)}" y="{f2(y - a + .5)}" width="{f2(w - 1)}" height="{f2(h - 1)}" '
            f'fill="none" stroke="{RED}"/></g>')

def draw(ops, code_ink=None):
    out = []
    for o in ops:
        k = o[0]
        if k == "r":
            out.append(f'<rect x="{f2(o[1])}" y="{f2(o[2])}" width="{f2(o[3])}" height="{f2(o[4])}" fill="{o[5]}"/>')
        elif k == "s":
            pts = "L".join(f"{f2(o[1] + px * o[3])} {f2(o[2] + py * o[4])}" for px, py in STAMP)
            out.append(f'<path d="M{pts}Z" fill="{RED}"/>')
        elif k == "h":
            out.append(hatch_bar(*o[1:]))
        elif k == "d":
            out.append(f'<path transform="translate({f2(o[1])} {f2(o[2])})" d="{DROP}" fill="{RED}"/>')
        elif k == "i":
            out.append(f'<path transform="translate({f2(o[1])} {f2(o[2])})" d="{CHEVRON}" fill="none" '
                       f'stroke="{RED}" stroke-width="2"/>')
        elif k == "b":
            out.append(f'<circle cx="{f2(o[1])}" cy="{f2(o[2])}" r="{f2(o[3])}" fill="{RED}"/>')
        elif k == "p":
            out.append(ink("bsmono-400", o[3], o[1], o[2], o[4], o[5], o[6]))
        elif k == "t":
            out.append(ink(o[4], o[3], o[1], o[2], o[5], o[6], o[7]))
        elif k == "c":
            out.append(ink(o[4], o[3], o[1], o[2], o[5], (code_ink or {}).get(o[6], INK), o[7]))
    return "".join(out)

def shot(name, crop, ops, code):
    page, vw = name.rsplit("-", 1)
    vw = int(vw)
    pw = 640 if vw > 390 else 300
    sc = pw / vw
    w, h = 2 * pw + GAP, int(crop * sc) + BADGE_H
    defs = (HATCH + f'<clipPath id="crop"><rect width="{vw}" height="{crop}"/></clipPath>'
            f'<g id="page">{draw(ops)}</g>')
    body = [f'<rect width="{w}" height="{h}" fill="{GROUND}"/>']
    for k, (badge, bg, fg, bw, inks) in enumerate(BADGES):
        body.append(f'<rect x="{k * (pw + GAP)}" y="8" width="{bw}" height="21" fill="{bg}"/>')
        body.append(badge_text(badge, k * (pw + GAP), fg, inks))
    for k, (badge, bg, fg, bw, inks) in enumerate(BADGES):
        body.append(f'<g transform="translate({k * (pw + GAP)} {BADGE_H}) scale({round(sc, 6)})" '
                    f'clip-path="url(#crop)"><use href="#page"/>{draw(code, CODE[badge])}</g>')
    return svg(w, h, "".join(body), defs, f"{page} at {vw} px: Bloodstro next to Astro")

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name, (crop, ops, code) in SHOTS.items():
        path = os.path.join(OUT, name + ".svg")
        with open(path, "w") as f:
            f.write(shot(name, crop, ops, code))
        print("%s  %d bytes" % (os.path.relpath(path, HERE), os.path.getsize(path)))
