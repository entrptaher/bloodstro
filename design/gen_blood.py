#!/usr/bin/env python3
"""Blood motif generator. Writes
  design/blood.header.svg.html   inline <svg> for the header lockup (goo filter, animated drips; pasted into both Header components)
  design/blood.css               CSS block appended to both global.css files between /* BLOOD:BEGIN */ and /* BLOOD:END */
Palette: deep core #6d0010, body #a3001b, edge #3d0008, specular white at 35-50 %. Brand #dc1f3a stays for type and stamps."""
import pathlib, re, urllib.parse
root = pathlib.Path(__file__).resolve().parent
C1, C2, C3 = "#a3001b", "#6d0010", "#3d0008"

# ---------- header svg (goo, animated)
DR = [  # x, strand width, length, fall, cycle, event time within 10 s
 (14, 7, 38, 150, 6.4, 0.4), (38, 5.6, 22, 130, 7.6, 2.0), (60, 8, 62, 190, 8.8, 3.5),
 (98, 6.2, 28, 140, 7.0, 5.1), (138, 7, 48, 170, 8.0, 6.6), (172, 5.4, 20, 120, 9.2, 8.2)]
def strand(x, w, h):
    t = w * .5; r = w * .26
    return (f"M{x-t:.1f} -2C{x-t*.8:.1f} {h*.4:.1f} {x-r*1.2:.1f} {h*.78:.1f} {x-r:.1f} {h}L{x+r:.1f} {h}"
            f"C{x+r*1.2:.1f} {h*.78:.1f} {x+t*.8:.1f} {h*.4:.1f} {x+t:.1f} -2Z")
goo = hl = ""; vars_css = []
for i, (x, w, h, f, T, ev) in enumerate(DR):
    d = -(0.66 * T - ev)
    st = f"--x:{x}px;--h:{h}px;--f:{f}px;--t:{T}s;--d:{d:.1f}s"; vars_css.append(f".blood .d{i+1}{{{{{st}}}}}".replace("{{","{").replace("}}","}"))
    rb = w * .8 + 1.2
    goo += f'<g class="d{i+1}"><path class="s" d="{strand(x,w,h)}"/><circle class="b" cx="{x}" cy="{h}" r="{rb:.1f}"/></g>'
    hl += (f'<g class="d{i+1}"><path class="hs" d="M{x-w*.22:.1f} 4Q{x-w*.2:.1f} {h*.5:.1f} {x-w*.12:.1f} {h-4}"/>'
           f'<circle class="sp" cx="{x-7}" cy="{h+f+6}" r="1.6"/><circle class="sp" cx="{x+8}" cy="{h+f+3}" r="1.1"/>'
           f'<ellipse class="hb" cx="{x-rb*.38:.1f}" cy="{h-rb*.35:.1f}" rx="{rb*.2:.1f}" ry="{rb*.36:.1f}" transform="rotate(25 {x-rb*.38:.1f} {h-rb*.35:.1f})"/></g>')
band = ("M-4 -3H202V4C196 8 188 11 178 8S160 3 146 7 120 12 106 8 84 3 70 8 44 13 30 8 12 4 -4 8Z")
svg = ('<svg class="blood" width="200" height="90" viewBox="0 0 200 90" aria-hidden="true" focusable="false">'
 '<defs><linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="%s"/><stop offset=".55" stop-color="%s"/><stop offset="1" stop-color="%s"/></linearGradient>'
 '<filter id="goo" x="-20" y="-20" width="260" height="360" filterUnits="userSpaceOnUse" color-interpolation-filters="sRGB"><feGaussianBlur stdDeviation="2.2"/><feColorMatrix values="1 0 0 0 0 0 1 0 0 0 0 0 1 0 0 0 0 0 18 -7"/></filter></defs>'
 '<g filter="url(#goo)" fill="url(#bg)"><path d="%s"/>%s</g>'
 '<g class="hl"><path class="hs hs0" d="M6 2Q60 6 120 4T196 2"/>%s<circle cx="52" cy="40" r="1.6" fill="%s"/><circle cx="122" cy="46" r="1.3" fill="%s"/><circle cx="160" cy="34" r="1.5" fill="%s"/></g></svg>'
 ) % (C1, C2, C3, band, goo, hl, C2, C2, C2)
filters = ('<svg class="defs" width="0" height="0" aria-hidden="true" focusable="false"><defs>'
 '<radialGradient id="bloodg" cx=".4" cy=".35" r=".8"><stop offset="0" stop-color="%s"/><stop offset=".6" stop-color="%s"/><stop offset="1" stop-color="%s"/></radialGradient>'
 '<filter id="grunge" x="-6%%" y="-12%%" width="112%%" height="124%%"><feTurbulence type="fractalNoise" baseFrequency=".9 .12" numOctaves="2" seed="5" result="n"/>'
 '<feDisplacementMap in="SourceGraphic" in2="n" scale="3" xChannelSelector="R" yChannelSelector="G" result="d"/>'
 '<feTurbulence type="fractalNoise" baseFrequency="1.3" numOctaves="1" seed="11" result="s"/>'
 '<feColorMatrix in="s" type="matrix" values="0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 24 0 0 0 -5.4" result="holes"/><feComposite in="d" in2="holes" operator="in"/></filter></defs></svg>') % (C1, C2, C3)
(root / "blood.header.svg.html").write_text(filters + svg + "\n")

# ---------- section rule tile (static art, animated by transform in CSS)
def rule_tile():
    W, H = 360, 46
    parts = []
    drips = [(30, 11, 4.2), (97, 22, 5), (150, 8, 3.6), (214, 16, 4.6), (283, 27, 5.2), (325, 9, 3.8)]
    d = ""
    for x, ln, w in drips:
        cy = 5 + ln; rb = w * 1.05
        d += (f"M{x-w:.1f} 3C{x-w*.4:.1f} {5+ln*.4:.1f} {x-w*.35:.1f} {5+ln*.7:.1f} {x-rb*.6:.1f} {cy-rb*.55:.1f}"
              f"A{rb:.1f} {rb:.1f} 0 1 0 {x+rb*.6:.1f} {cy-rb*.55:.1f}C{x+w*.35:.1f} {5+ln*.7:.1f} {x+w*.4:.1f} {5+ln*.4:.1f} {x+w:.1f} 3Z")
    band = "M0 0H360V6C340 9 322 10 300 7S262 4 240 8 196 11 176 7 128 3 108 7 70 11 48 7 14 4 0 6Z"
    hi = "".join(f'<ellipse cx="{x-rb*.34:.1f}" cy="{5+ln-rb*.2:.1f}" rx="{rb*.2:.1f}" ry="{rb*.34:.1f}" transform="rotate(22 {x-rb*.34:.1f} {5+ln-rb*.2:.1f})" fill="#fff" opacity=".45"/>'
                 for x, ln, w in drips for rb in [w*1.05])
    s = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}"><defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1">'
         f'<stop offset="0" stop-color="{C1}"/><stop offset=".6" stop-color="{C2}"/><stop offset="1" stop-color="{C3}"/></linearGradient></defs>'
         f'<g fill="url(#g)" stroke="{C3}" stroke-width=".6"><path d="{band}"/><path d="{d}"/></g>'
         f'<path d="M4 2.2C60 4 120 3 180 3.4S300 4.4 356 2.4" fill="none" stroke="#fff" stroke-opacity=".3" stroke-width="1"/>{hi}</svg>')
    return s
def drops_tile():
    W, H = 360, 56
    d = ""
    for x, y in ((99, 0), (216, 0), (283, 0)):
        d += (f'<path d="M{x} {y}C{x+1} {y+3} {x+5} {y+6} {x+5} {y+10}A5 5 0 1 1 {x-5} {y+10}C{x-5} {y+6} {x-1} {y+3} {x} {y}Z" fill="url(#g)" stroke="{C3}" stroke-width=".5"/>'
              f'<ellipse cx="{x-2}" cy="{y+11}" rx="1" ry="1.8" fill="#fff" opacity=".5"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}"><defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0" stop-color="{C1}"/><stop offset=".6" stop-color="{C2}"/><stop offset="1" stop-color="{C3}"/></linearGradient></defs>{d}</svg>')
def uri(s): return 'url("data:image/svg+xml,' + urllib.parse.quote(s, safe="/:=\"' ,.-()").replace('"', "'") + '")'
rt, dt = uri(rule_tile()), uri(drops_tile())

css = f"""/* BLOOD:BEGIN (generated by design/gen_blood.py, do not edit by hand) */
:root{{--b1:{C1};--b2:{C2};--b3:{C3};--rule-tile:{rt};--drops-tile:{dt};
  --bulb:radial-gradient(circle at 36% 30%,#fff7 0 1.1px,#0000 2.4px),linear-gradient(#a3001b,#6d0010 60%,#3d0008)}}
{{DRIPVARS}}
.blood .hs0{{animation:none!important;transform:none!important}}
/* header blood: svg with goo filter, drips elongate, bulb swells, detaches, falls, regrows */
header::before,header::after{{display:none!important}}
header{{position:relative}}
.blood{{position:absolute;left:1.1rem;top:calc(100% - 3px);overflow:visible;pointer-events:none;z-index:3}}
.blood .s{{transform-box:view-box;transform-origin:var(--x) 0;transform:scaleY(.78)}}
.blood .b{{transform-box:fill-box;transform-origin:50% 50%;transform:translateY(calc(var(--h)*-.2))}}
.blood .hs{{fill:none;stroke:#fff;stroke-opacity:.28;stroke-width:1.1;stroke-linecap:round;transform-box:view-box;transform-origin:var(--x) 0;transform:scaleY(.78)}}
.blood .sp{{fill:var(--b2);opacity:0;transform-box:fill-box;transform-origin:50% 50%}}
.blood .hb{{fill:#fff;fill-opacity:.5;transform-box:fill-box;transform-origin:50% 50%;transform:translateY(calc(var(--h)*-.2))}}
@media (prefers-reduced-motion:no-preference){{
  html:not([data-shot]) .blood .s,html:not([data-shot]) .blood .hs{{animation:b-st var(--t) linear var(--d) infinite both}}
  html:not([data-shot]) .blood .b,html:not([data-shot]) .blood .hb{{animation:b-bulb var(--t) linear var(--d) infinite both}}
  html:not([data-shot]) .blood .sp{{animation:b-sp var(--t) linear var(--d) infinite both}}
  @keyframes b-sp{{0%,91%{{opacity:0;transform:scale(.2)}}93%{{opacity:.95;transform:scale(1)}}98%{{opacity:.6;transform:scale(1)}}100%{{opacity:0;transform:scale(1)}}}}
  @keyframes b-st{{0%{{transform:scaleY(.12)}}62%{{transform:scaleY(1)}}68%{{transform:scaleY(1);animation-timing-function:ease-out}}82%,100%{{transform:scaleY(.12)}}}}
  @keyframes b-bulb{{0%{{opacity:0;transform:translateY(calc(var(--h)*-.88)) scale(.5)}}6%{{opacity:1;transform:translateY(calc(var(--h)*-.82)) scale(.8)}}
    62%{{opacity:1;transform:translateY(0) scale(1.3)}}68%{{opacity:1;transform:translateY(3px) scale(1.5,1.9);animation-timing-function:cubic-bezier(.55,0,.9,.55)}}
    90%{{opacity:.95;transform:translateY(var(--f)) scale(1,1.3)}}96%{{opacity:0;transform:translateY(calc(var(--f) + 8px)) scale(1.7,.35)}}100%{{opacity:0;transform:translateY(calc(var(--f) + 8px)) scale(1.7,.35)}}}}
}}
@media (max-width:40rem){{.blood{{top:calc(100% - 2px);left:.9rem}}}}
/* section rules: pooled band, tapered drips with bulbs, wet highlights; a droplet layer falls from the long drips */
h2::before{{height:46px;margin:0 0 .35rem;background:var(--rule-tile) repeat-x 0 0/360px 46px;-webkit-mask:none;mask:none;transform-origin:50% 0}}
h2::after{{display:block!important;left:0!important;top:30px!important;width:100%;height:56px;background:var(--drops-tile) repeat-x 0 0/360px 56px;box-shadow:none!important;border-radius:0!important;opacity:0;animation:none}}
.docs-toc h2::after{{display:none!important}}
@media (prefers-reduced-motion:no-preference){{
  html:not([data-shot]) h2::before{{animation:r-ooze 7s ease-in-out infinite both}}
  html:not([data-shot]) h2::after{{animation:r-drop 7s linear infinite both}}
  html:not([data-shot]) h2:nth-of-type(2n)::before,html:not([data-shot]) h2:nth-of-type(2n)::after{{animation-delay:-2.4s}}
  html:not([data-shot]) h2:nth-of-type(3n)::before,html:not([data-shot]) h2:nth-of-type(3n)::after{{animation-delay:-4.7s}}
  @keyframes r-ooze{{0%,100%{{transform:scaleY(.9)}}55%{{transform:scaleY(1.1)}}}}
  @keyframes r-drop{{0%,52%{{opacity:0;transform:translateY(0) scale(.3)}}60%{{opacity:1;transform:translateY(0) scale(1)}}64%{{opacity:1;transform:translateY(2px) scale(1,1.2);animation-timing-function:cubic-bezier(.55,0,.9,.55)}}
    88%{{opacity:.9;transform:translateY(34px) scale(1,1.3)}}93%,100%{{opacity:0;transform:translateY(38px) scale(1.5,.4)}}}}
}}
/* distressed ink for the lockup and stamps (see design/ref/screenshot.png) */
.brand,mark::before,.tags a::before,.callout .title::before,.vd::before,button[aria-label=Increment]::before,button[aria-label=Decrement]::before{{filter:url(#grunge)}}
/* hover: a drop forms and falls */
.show li:hover::after,.card:hover::after{{content:"";position:absolute;right:1.4rem;bottom:-.2rem;width:.55rem;height:.8rem;border-radius:40% 40% 50% 50%/25% 25% 75% 75%;background:var(--bulb);animation:h-drop 1s cubic-bezier(.55,0,.9,.55) both;pointer-events:none}}
.card{{position:relative}}
@keyframes h-drop{{0%{{opacity:0;transform:scale(.3)}}25%{{opacity:1;transform:scale(1)}}100%{{opacity:0;transform:translateY(2.4rem) scale(1,1.3)}}}}
@media (prefers-reduced-motion:reduce){{.show li:hover::after,.card:hover::after{{animation:none;opacity:0}}}}
html[data-shot] *,html[data-shot] *::before,html[data-shot] *::after{{animation:none!important;transition:none!important}}
/* bars: deep blood fill with a wet top edge, bulb tip that oozes, drop that falls on arrival */
.bar.bs .trk i{{background:linear-gradient(#fff6 0 1px,#0000 1px),linear-gradient(#b3001f,#8a0018 48%,#4a000b)!important;box-shadow:none}}
.bar.bs:not(.sh) .trk i::before,.bar.bs:not(.sh) .trk i::after{{background:var(--bulb);border-radius:40% 40% 50% 50%/25% 25% 75% 75%}}
.bar.bs .trk i::after{{width:.5rem;height:.8rem;right:.35rem;margin-top:-.2rem;transform-origin:50% 0}}
.bar.bs .trk i::before{{width:.6rem;height:.85rem;right:.4rem;margin-top:-.2rem;opacity:.9}}
@media (prefers-reduced-motion:no-preference){{@supports (animation-timeline:view()){{
  html:not([data-shot]) .bar.bs .trk i::after{{animation:hang linear both,b-ooze 5s ease-in-out 1s infinite;animation-timeline:--row,auto;animation-range:cover 8% cover 20%,normal}}
  @keyframes hang{{from{{scale:1 0}}}}
  @keyframes b-ooze{{0%,100%{{transform:scaleY(1)}}50%{{transform:scaleY(1.5) translateY(1px)}}}}
  @keyframes fall{{0%{{transform:translateY(-.4rem);opacity:0}}40%{{opacity:.9}}100%{{transform:translateY(2.4rem) scale(1,1.3);opacity:0}}}}
}}}}
.bar.bs{{position:relative;z-index:2}}
.bar.bs:not(.sh) .trk i::after{{width:.7rem;height:1.3rem;right:.3rem;top:100%;margin-top:-.3rem;border-radius:0;
  background:radial-gradient(circle at 40% calc(100% - .42rem),#fff9 0 1px,#0000 1.8px),radial-gradient(circle at 50% calc(100% - .34rem),#a3001b 0 .2rem,#6d0010 .25rem,#3d0008 .33rem,#0000 .35rem),linear-gradient(#8a0018,#6d0010) 50% 0/.26rem calc(100% - .5rem) no-repeat;transform-origin:50% 0;transform:scaleY(.55)}}
.bar.bs:not(.sh) .trk i::before{{width:.55rem;height:.75rem;right:.33rem;top:100%;margin-top:.55rem;opacity:0}}
@media (prefers-reduced-motion:no-preference){{
  html:not([data-shot]) .row .bar.bs:not(.sh) .trk i::after{{animation:bb-hang 4.2s ease-in 1s infinite both;animation-timeline:auto}}
  html:not([data-shot]) .row .bar.bs:not(.sh) .trk i::before{{animation:bb-fall 4.2s linear 1s infinite both;animation-timeline:auto}}
  html:not([data-shot]) .row:nth-child(2) .bar.bs .trk i::before,html:not([data-shot]) .row:nth-child(2) .bar.bs .trk i::after{{animation-delay:2.4s}}
  html:not([data-shot]) .row:nth-child(3) .bar.bs .trk i::before,html:not([data-shot]) .row:nth-child(3) .bar.bs .trk i::after{{animation-delay:3.6s}}
  @keyframes bb-hang{{0%{{transform:scaleY(.3)}}60%{{transform:scaleY(1.25)}}66%{{transform:scaleY(1.35)}}72%{{transform:scaleY(.4)}}100%{{transform:scaleY(.3)}}}}
  @keyframes bb-fall{{0%,64%{{opacity:0;transform:translateY(0)}}66%{{opacity:1;transform:translateY(0) scale(1,1.2);animation-timing-function:cubic-bezier(.55,0,.9,.55)}}
    90%{{opacity:.95;transform:translateY(5rem) scale(1,1.3)}}95%,100%{{opacity:0;transform:translateY(5.3rem) scale(1.7,.35)}}}}
}}
/* 404 */
.scene svg{{fill:url(#bloodg)}}
.scene::after,.scene::before{{background:var(--bulb)!important}}
@media (prefers-reduced-motion:no-preference){{
  html:not([data-shot]) .scene::before{{content:"";position:absolute;left:calc(50% - 4.6rem);top:calc(50% + 5.2rem);width:.7rem;height:1rem;border-radius:40% 40% 50% 50%/25% 25% 75% 75%;opacity:0;animation:sdrop 3.2s ease-in 2.2s infinite both}}
  html:not([data-shot]) .scene svg .run{{animation:run 5s ease-in-out .3s infinite alternate both}}
}}
/* BLOOD:END */
"""
css = css.replace("{DRIPVARS}", "".join(vars_css))
(root / "blood.css").write_text(css)
print(len(svg), len(css))
