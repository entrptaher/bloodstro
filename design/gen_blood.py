#!/usr/bin/env python3
"""Blood motif generator. Writes
  design/blood.header.svg.html   inline markup for both Header components: the shared <defs> (blood gradient, grunge
                                 filter) the 404 scene and the stamps use, plus the loader for the liquid layer
  design/blood.css               CSS block appended to both global.css files between /* BLOOD:BEGIN */ and /* BLOOD:END */

The liquid itself is design/blood: a raw WebGL2 layer (src/blood.js, bundled by build.sh into dist/blood.js) that draws the
band under the header and the rule above every h2, with pendant drops, runs and drying wall rivulets. The bundle (dist/blood.js) and
loader.js are served from each site's public/ as /blood.js and /blood-loader.js; after replacing the BLOOD block in
design/site/global.src.css with design/blood.css, run design/split_css.py to refresh the sites' src/styles/*.css.
Until the layer has drawn a frame, a static CSS band stands in.

Palette: body #a3001b, core #6d0010, edge #3d0008. Brand #dc1f3a stays for type and stamps."""
import pathlib

root = pathlib.Path(__file__).resolve().parent
TOKENS = (("@C1@", "#a3001b"), ("@C2@", "#6d0010"), ("@C3@", "#3d0008"))

DEFS = ('<svg class="defs" width="0" height="0" aria-hidden="true" focusable="false"><defs>'
        '<radialGradient id="bloodg" cx=".4" cy=".35" r=".8"><stop offset="0" stop-color="@C1@"/><stop offset=".6" stop-color="@C2@"/><stop offset="1" stop-color="@C3@"/></radialGradient>'
        '<filter id="grunge" x="-10%" y="-30%" width="120%" height="160%" color-interpolation-filters="sRGB"><feTurbulence type="fractalNoise" baseFrequency=".7 .14" numOctaves="2" seed="5" result="n"/>'
        '<feDisplacementMap in="SourceGraphic" in2="n" scale="3.5" xChannelSelector="R" yChannelSelector="G"/></filter></defs></svg>')
LOADER = '<script type="module" src="/blood-loader.js" is:inline></script>'

TAIL = '''/* distressed ink for the lockup and stamps (see design/ref/screenshot.png) */
.brand,mark::before,.tags a::before,.callout .title::before,.vd::before,button[aria-label=Increment]::before,button[aria-label=Decrement]::before{filter:url(#grunge)}
/* hover: a drop forms and falls */
.show li:hover::after,.card:hover::after{content:"";position:absolute;right:1.4rem;bottom:-.2rem;width:.55rem;height:.8rem;border-radius:40% 40% 50% 50%/25% 25% 75% 75%;background:var(--bulb);animation:h-drop 1s cubic-bezier(.55,0,.9,.55) both;pointer-events:none}
.card{position:relative}
@keyframes h-drop{0%{opacity:0;transform:scale(.3)}25%{opacity:1;transform:scale(1)}100%{opacity:0;transform:translateY(2.4rem) scale(1,1.3)}}
@media (prefers-reduced-motion:reduce){.show li:hover::after,.card:hover::after{animation:none;opacity:0}}
html[data-shot] *,html[data-shot] *::before,html[data-shot] *::after{animation:none!important;transition:none!important}
/* bars: deep blood fill with a wet top edge, bulb tip that oozes, drop that falls on arrival */
.bar.bs .trk i{background:linear-gradient(#fff6 0 1px,#0000 1px),linear-gradient(#b3001f,#8a0018 48%,#4a000b)!important;box-shadow:none}
.bar.bs:not(.sh) .trk i::before,.bar.bs:not(.sh) .trk i::after{background:var(--bulb);border-radius:40% 40% 50% 50%/25% 25% 75% 75%}
.bar.bs .trk i::after{width:.5rem;height:.8rem;right:.35rem;margin-top:-.2rem;transform-origin:50% 0}
.bar.bs .trk i::before{width:.6rem;height:.85rem;right:.4rem;margin-top:-.2rem;opacity:.9}
@media (prefers-reduced-motion:no-preference){@supports (animation-timeline:view()){
  html:not([data-shot]) .bar.bs .trk i::after{animation:hang linear both,b-ooze 5s ease-in-out 1s infinite;animation-timeline:--row,auto;animation-range:cover 8% cover 20%,normal}
  @keyframes hang{from{scale:1 0}}
  @keyframes b-ooze{0%,100%{transform:scaleY(1)}50%{transform:scaleY(1.5) translateY(1px)}}
  @keyframes fall{0%{transform:translateY(-.4rem);opacity:0}40%{opacity:.9}100%{transform:translateY(2.4rem) scale(1,1.3);opacity:0}}
}}
.bar.bs{position:relative;z-index:2}
.bar.bs:not(.sh) .trk i::after{width:.7rem;height:1.3rem;right:.3rem;top:100%;margin-top:-.3rem;border-radius:0;
  background:radial-gradient(circle at 40% calc(100% - .42rem),#fff9 0 1px,#0000 1.8px),radial-gradient(circle at 50% calc(100% - .34rem),@C1@ 0 .2rem,@C2@ .25rem,@C3@ .33rem,#0000 .35rem),linear-gradient(#8a0018,@C2@) 50% 0/.26rem calc(100% - .5rem) no-repeat;transform-origin:50% 0;transform:scaleY(.55)}
.bar.bs:not(.sh) .trk i::before{width:.55rem;height:.75rem;right:.33rem;top:100%;margin-top:.55rem;opacity:0}
@media (prefers-reduced-motion:no-preference){
  html:not([data-shot]) .row .bar.bs:not(.sh) .trk i::after{animation:bb-hang 4.2s ease-in 1s infinite both;animation-timeline:auto}
  html:not([data-shot]) .row .bar.bs:not(.sh) .trk i::before{animation:bb-fall 4.2s linear 1s infinite both;animation-timeline:auto}
  html:not([data-shot]) .row:nth-child(2) .bar.bs .trk i::before,html:not([data-shot]) .row:nth-child(2) .bar.bs .trk i::after{animation-delay:2.4s}
  html:not([data-shot]) .row:nth-child(3) .bar.bs .trk i::before,html:not([data-shot]) .row:nth-child(3) .bar.bs .trk i::after{animation-delay:3.6s}
  @keyframes bb-hang{0%{transform:scaleY(.3)}60%{transform:scaleY(1.25)}66%{transform:scaleY(1.35)}72%{transform:scaleY(.4)}100%{transform:scaleY(.3)}}
  @keyframes bb-fall{0%,64%{opacity:0;transform:translateY(0)}66%{opacity:1;transform:translateY(0) scale(1,1.2);animation-timing-function:cubic-bezier(.55,0,.9,.55)}
    90%{opacity:.95;transform:translateY(5rem) scale(1,1.3)}95%,100%{opacity:0;transform:translateY(5.3rem) scale(1.7,.35)}}
}
/* 404 */
.scene svg{fill:url(#bloodg)}
.scene::after,.scene::before{background:var(--bulb)!important}
@media (prefers-reduced-motion:no-preference){
  html:not([data-shot]) .scene::before{content:"";position:absolute;left:calc(50% - 4.6rem);top:calc(50% + 5.2rem);width:.7rem;height:1rem;border-radius:40% 40% 50% 50%/25% 25% 75% 75%;opacity:0;animation:sdrop 3.2s ease-in 2.2s infinite both}
  html:not([data-shot]) .scene svg .run{animation:run 5s ease-in-out .3s infinite alternate both}
}
'''

CSS = """/* BLOOD:BEGIN (generated by design/gen_blood.py, do not edit by hand) */
:root{--b1:@C1@;--b2:@C2@;--b3:@C3@;
  --bulb:radial-gradient(circle at 36% 30%,#fff7 0 1.1px,#0000 2.4px),linear-gradient(@C1@,@C2@ 60%,@C3@)}
/* the liquid layer (design/blood) draws the band under the header and the rule above every h2; until it has drawn a
   frame a static band stands in */
header{position:relative}
.blood-canvas{position:fixed;inset:0;width:100%;height:100%;pointer-events:none;z-index:50}
/* the layer is a moving picture: it has no place on paper, and high-contrast forced-colors modes turn it off */
.blood-toggle{transition:none}
@media print{.blood-canvas,.blood-toggle{display:none!important}html:not(.blood-on) header::after,html:not(.blood-on) main h2::before{display:none}}
@media (forced-colors: active){.blood-canvas,.blood-toggle{display:none!important}html:not(.blood-on) header::after,html:not(.blood-on) main h2::before{display:none}}
.docs-toc h2::before,.docs-toc h2::after{display:none!important}
html:not(.blood-on) header::after{content:"";position:absolute;left:0;right:0;top:100%;height:30px;border-radius:0 0 11px 11px;background:linear-gradient(var(--b1),var(--b2) 60%,var(--b3))}
html:not(.blood-on) main h2::before{position:absolute;left:0;right:0;top:-32px;height:5px;border-radius:0 0 4px 4px;background:linear-gradient(var(--b1),var(--b2) 60%,var(--b3))}
TAIL/* BLOOD:END */
"""


def fill(text):
    for token, value in TOKENS:
        text = text.replace(token, value)
    return text


markup = fill(DEFS + LOADER) + "\n"
css = fill(CSS.replace("TAIL", TAIL))
(root / "blood.header.svg.html").write_text(markup)
(root / "blood.css").write_text(css)
print(f"blood.header.svg.html {len(markup)} bytes, blood.css {len(css)} bytes")
