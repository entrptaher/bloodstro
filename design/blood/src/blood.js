// Blood: a physically shaded liquid layer for the page.
//
// The page is treated as a wall. Blood is a height field on it: every shape is a
// spherical cap (bead, strand, splat) unioned with a smooth max, so shapes bridge
// with a meniscus when they touch. Shading is thickness based: Beer-Lambert
// absorption (thin film = vivid red, thick = near black), Fresnel reflection of a
// procedural studio (key softbox, fill strip, sky gradient) and a caustic crescent
// on the side away from the light. The simulation runs on the CPU: pendant drops
// fill, neck, pinch off, wobble, fall, splat and throw satellites.
//
// Usage: startBlood({ canvas }) after the layout exists; it measures `header` and
// `main h2` itself. Everything stops under prefers-reduced-motion (one static frame).

// WebGL2 guarantees only 224 fragment uniform vectors. uA/uB/uC (3 per prim) + uBand/uBandX (2 per band) + 13
// scalars/vectors must fit in 224 on every device, not just on ones reporting 256.
const MAXP = 56; // cap/strand primitives
const MAXB = 4; // horizontal films (header + section rules)
const SLICE = 460; // px, width of one shaded slice of a pass
const G = 2400; // px/s^2
const ROOM_MIN = 12; // px of clear wall from the lowest lip to the first text line an emitter needs for a small bead
const ROOM_RUN = 52; // clear wall a long run needs before an emitter chooses one
const ROOM_DROP = 34; // clear wall below a bead's bottom before the bead may let go and fall
const REACH = 20; // px the page is shaded around the liquid: its shadow on a bright page, its glow on a dark one
const HALO = 20; // px of clear wall text keeps around every shape: HALO >= REACH so the halo never tints a glyph box

// The look, in one place. The pool under the header is the hero; the rules above headings are its echo, so they stay
// small. Radii and lengths are page px at a 1440 px viewport.
const LOOK = {
  header: { h: 22, lip: 11, hz: 12, amp: 6.5, rc: [8, 16], len: [70, 250], tr: [2.8, 4.8], rs: 14, run: 0.36 },
  rule: { h: 5, lip: 4.5, hz: 6, amp: 1.4 },
};

// one full-viewport triangle and one fragment program; `gl_FragColor` is kept as a name so the body below reads the
// same as the shading it came from
const VERT = /* glsl */ `#version 300 es
in vec2 position;
void main() { gl_Position = vec4(position, 0.0, 1.0); }`;

const FRAG = /* glsl */ `#version 300 es
precision highp float;
out vec4 fragColor;
#define gl_FragColor fragColor
#define MAXP ${MAXP}
#define MAXB ${MAXB}
#define REACH ${REACH.toFixed(1)}
uniform vec2 uRes;
uniform float uDpr;
uniform vec2 uScroll;
uniform float uTime;
uniform int uCount;
uniform int uBandCount;
uniform vec4 uA[MAXP];      // segment a.xy -> b.xy (page px)
uniform vec4 uB[MAXP];      // radius a, radius b, height, y stretch
uniform vec4 uC[MAXP];      // alpha
uniform vec4 uBand[MAXB];   // yTop, yEdge, lip radius, height
uniform vec4 uBandX[MAXB];  // x0, x1, wave amplitude, alpha
uniform vec3 uPage;
uniform vec3 uKey;
uniform float uK;
uniform float uAA;
uniform float uShadow;
uniform float uGlow;
uniform float uVivid;

float wave(float x, float t, float ph) {
  return 0.55 * sin(x * 0.019 + t * 0.55 + ph)
       + 0.30 * sin(x * 0.043 - t * 0.37 + ph * 1.7 + 1.3)
       + 0.15 * sin(x * 0.097 + t * 0.71 + ph * 0.6 + 0.4);
}
// discrete bellies along the film: a pure sine reads as a ribbon, liquid pools into rounded lobes. Mirrored on the CPU
// (lipWave below) so emitters and drops hang from the lip that is actually drawn.
float lipWave(float x, float t, float ph) {
  float s = 0.5 + 0.5 * sin(x * 0.029 + ph * 1.7 + t * 0.21);
  return 0.6 * wave(x, t, ph) + 0.95 * s * s * s;
}

// studio environment, y down (screen), z towards the viewer. smoothstep edges are always given low-then-high:
// GLSL ES 3.00 leaves edge0 > edge1 undefined.
vec3 env(vec3 r) {
  vec3 c = vec3(0.0);
  vec3 L1 = normalize(vec3(-0.42, -0.60, 0.68));
  vec3 T1 = normalize(cross(vec3(0.0, 0.0, 1.0), L1));
  vec3 B1 = cross(L1, T1);
  float d1 = dot(r, L1);
  if (d1 > 0.05) {
    vec2 uv = vec2(dot(r, T1), dot(r, B1)) / d1;
    // a large softbox with a soft edge: gradation inside the highlight is what separates a wet bead from a sticker
    float box = (1.0 - smoothstep(0.40, 0.70, abs(uv.x))) * (1.0 - smoothstep(0.24, 0.50, abs(uv.y)));
    c += vec3(1.0, 0.96, 0.90) * box * 11.0;
    c += vec3(1.0, 0.90, 0.86) * 3.2 * exp(-dot(uv, uv) * 2.2);
  }
  vec3 L2 = normalize(vec3(0.78, -0.10, 0.62));
  vec3 T2 = normalize(cross(vec3(0.0, 1.0, 0.0), L2));
  vec3 B2 = cross(L2, T2);
  float d2 = dot(r, L2);
  if (d2 > 0.05) {
    vec2 uv2 = vec2(dot(r, T2), dot(r, B2)) / d2;
    float strip = (1.0 - smoothstep(0.06, 0.16, abs(uv2.x))) * (1.0 - smoothstep(0.50, 0.70, abs(uv2.y)));
    c += vec3(0.72, 0.80, 1.0) * strip * 5.0;
  }
  float up = 1.0 - smoothstep(-0.95, 0.30, r.y);
  c += mix(vec3(0.010, 0.006, 0.008), vec3(0.30, 0.33, 0.42), up);
  return c;
}

void main() {
  vec2 ps = vec2(gl_FragCoord.x, uRes.y * uDpr - gl_FragCoord.y) / uDpr;
  vec2 p = ps + uScroll;
  float pg = clamp(dot(uPage, vec3(0.3, 0.6, 0.1)) * 1.2, 0.0, 1.0);

  float D = -1e4;      // signed depth, positive inside the liquid
  vec2 G = vec2(0.0);  // direction of increasing depth
  float R = 1.0;       // local radius
  float HZ = 1.0;      // local height
  float AL = 1.0;      // local alpha

  for (int i = 0; i < MAXB; i++) {
    if (i >= uBandCount) break;
    vec4 b = uBand[i];
    vec4 bx = uBandX[i];
    if (p.x < bx.x - 8.0 || p.x > bx.y + 8.0) continue;
    float ph = bx.x * 0.013;
    float ye = b.y + bx.z * lipWave(p.x, uTime, ph);
    // the film is never even: it pools and thins along its length
    float thick = b.w * (1.0 + 0.30 * sin(p.x * 0.021 + ph * 2.3 + uTime * 0.21)
                             + 0.17 * sin(p.x * 0.057 - uTime * 0.17 + ph)
                             + 0.09 * sin(p.x * 0.151 + uTime * 0.11 + ph * 3.1));
    // hard contact line along the top edge, round bead where it sags at the bottom
    float up = (p.y - b.x) * 6.0;
    float dn = ye - p.y;
    float hs = clamp(0.5 + 0.5 * (dn - up) / 5.0, 0.0, 1.0);
    float d = mix(dn, up, hs) - 5.0 * hs * (1.0 - hs);
    if (d < -REACH) continue;
    float slope = (lipWave(p.x + 1.0, uTime, ph) - lipWave(p.x - 1.0, uTime, ph)) * 0.5;
    vec2 lipG = normalize(vec2(bx.z * slope, -1.0));
    vec2 g = normalize(mix(lipG, vec2(0.0, 1.0), hs));
    float al = bx.w * smoothstep(bx.x, bx.x + 26.0, p.x) * (1.0 - smoothstep(bx.y - 26.0, bx.y, p.x))
             * smoothstep(b.x - uAA, b.x + 0.5, p.y);
    // the liquid gathers into a bead at the lip and leaves a thin film above it
    float hz = thick * mix(1.0, 0.3, smoothstep(b.z, b.z * 1.8, dn));
    float wt = clamp(0.5 + 0.5 * (d - D) / uK, 0.0, 1.0);
    D = mix(D, d, wt) + uK * wt * (1.0 - wt);
    G = mix(G, g, wt);
    R = mix(R, b.z, wt);
    HZ = mix(HZ, hz, wt);
    AL = mix(AL, al, wt);
  }

  for (int i = 0; i < MAXP; i++) {
    if (i >= uCount) break;
    vec4 a = uA[i];
    vec4 b = uB[i];
    float reach = max(b.x, b.y) * max(b.w, 1.0) + REACH;
    vec2 lo = min(a.xy, a.zw) - reach;
    vec2 hi = max(a.xy, a.zw) + reach;
    if (p.x < lo.x || p.x > hi.x || p.y < lo.y || p.y > hi.y) continue;
    vec2 c = 0.5 * (a.xy + a.zw);
    vec2 q = vec2(p.x, c.y + (p.y - c.y) / b.w);
    vec2 pa = q - a.xy;
    vec2 ba = a.zw - a.xy;
    float t = clamp(dot(pa, ba) / max(dot(ba, ba), 1e-5), 0.0, 1.0);
    vec2 dv = pa - ba * t;
    float dist = length(dv);
    float r = mix(b.x, b.y, t);
    float d = r - dist;
    if (d < -REACH) continue;
    vec2 g = dist > 1e-3 ? -dv / dist : vec2(0.0);
    g = normalize(vec2(g.x, g.y / b.w));
    float w = clamp(0.5 + 0.5 * (d - D) / uK, 0.0, 1.0);
    D = mix(D, d, w) + uK * w * (1.0 - w);
    G = mix(G, g, w);
    R = mix(R, r, w);
    HZ = mix(HZ, b.z, w);
    AL = mix(AL, uC[i].x, w);
  }

  vec3 L = normalize(uKey);
  vec2 Lxy = normalize(L.xy);

  // What the page shows around the liquid: the light it focuses on the lit side, the shadow on the far one, and the
  // red it throws on a dark wall. It is evaluated at the rim as well, so the liquid meets its own shadow with no gap
  // of bare page between them.
  float dist = max(0.0, -D);
  float side = dot(G, Lxy);
  float lit = exp(-dist / 2.0) * smoothstep(0.0, 0.85, side) * AL * 0.16 * pg;
  float sh = exp(-dist / 5.0) * smoothstep(-0.2, 0.9, side) * AL * uShadow;
  float glow = exp(-dist / 5.0) * AL * uGlow * (1.0 - pg);
  // the shadow has to die away before the reach does, or its edge shows as a line
  float pa = max(max(lit, sh), glow) * (1.0 - smoothstep(REACH * 0.55, REACH, dist));
  vec3 tint = mix(vec3(0.14, 0.0, 0.012), vec3(0.95, 0.05, 0.07), clamp((lit + glow) / max(pa, 1e-4), 0.0, 1.0));
  vec4 page = vec4(tint * pa, pa);

  if (D <= 0.0) { gl_FragColor = dist > REACH ? vec4(0.0) : page; return; }

  float cov = smoothstep(0.0, uAA, D) * AL;
  float rho = clamp(1.0 - D / R, 0.0, 1.0);
  // spherical cap with a finite contact angle, so the rim rises steeply but
  // never becomes a vertical wall
  float q = sqrt(max(1.0 - 0.75 * rho * rho, 0.0));
  float s = 2.0 * q - 1.0;
  float h = HZ * s;
  vec2 gh = (HZ * 1.5 * rho / (max(q, 0.05) * R)) * G;
  vec3 n = normalize(vec3(-gh, 1.0));

  float ndl = max(dot(n, L), 0.0);
  // view ray from a finite eye, not an orthographic direction: highlights travel across beads instead of sitting
  // at the same spot on every one
  vec3 viewRay = normalize(vec3((ps - uRes * 0.5) * 0.0011, -1.0));
  float ndv = max(dot(n, -viewRay), 0.0);
  float F = min(0.028 + 0.972 * pow(1.0 - ndv, 5.0), 0.55);
  // a thin stain follows the grain of the page, so its reflection is duller than a bead's
  float gloss = mix(0.20, 1.0, smoothstep(0.05, 0.45, HZ / R));
  vec3 rawSpec = env(reflect(viewRay, n)) * F * gloss;
  // a soft shoulder instead of clipping at alpha: rawSpec saturates smoothly below 1 and keeps its gradation
  vec3 spec = rawSpec / (1.0 + rawSpec);

  // whole blood scatters strongly: it needs some thickness to scatter at all,
  // then deepens to crimson as the path lengthens
  vec3 scatter = vec3(1.0, 0.13, 0.09) * (1.0 - exp(-h * 1.1)) * exp(-h * vec3(0.05, 1.3, 1.8));
  // a thin film lets light through to the page and back, so it glows fully on a bright page and only partly on a dark
  // one, where it still has to read as wet red rather than as a dark stain
  vec3 film = vec3(0.98, 0.17, 0.11) * exp(-h * vec3(0.35, 1.05, 1.5)) * mix(uVivid, 1.0, pg);
  float thin = exp(-h * 0.9);
  float far = max(dot(n.xy, -Lxy), 0.0);
  float caustic = far * far * far * (1.0 - s) * (1.0 - exp(-h * 0.7));
  vec3 body = mix(scatter, film, thin) * (0.40 + 0.60 * ndl) + vec3(1.0, 0.10, 0.10) * caustic * 0.32;
  // a bright page lights the liquid from behind, which is why blood on paper is red and not black
  body += pg * vec3(0.26, 0.03, 0.03) * exp(-h * 0.3);

  // the outermost film is clear, so the contact line is a soft dark rim; thin blood lets the paper through
  float a = cov * smoothstep(0.0, 0.4, h) * mix(0.84, 0.96, smoothstep(0.4, 2.8, h));
  // never brighter than the pixel's own alpha: a colour above its alpha is not a valid premultiplied pixel, and
  // software compositors wrap it instead of clamping
  gl_FragColor = mix(page, vec4(min(body * a + spec * cov, vec3(a)), a), smoothstep(0.0, uAA, D));
}`;

function mulberry32(a) {
  return function () {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// same wave as the shader, so the simulation knows where the film's edge is
function wave(x, t, ph) {
  return 0.55 * Math.sin(x * 0.019 + t * 0.55 + ph) +
    0.30 * Math.sin(x * 0.043 - t * 0.37 + ph * 1.7 + 1.3) +
    0.15 * Math.sin(x * 0.097 + t * 0.71 + ph * 0.6 + 0.4);
}
function lipWave(x, t, ph) {
  const s = 0.5 + 0.5 * Math.sin(x * 0.029 + ph * 1.7 + t * 0.21);
  return 0.6 * wave(x, t, ph) + 0.95 * s * s * s;
}
// the highest lipWave reaches (0.6 + 0.95), plus a little: the lowest the lip can ever sag below its base
const LIP_SPAN = 1.62;

export function startBlood(opts = {}) {
  let canvas = opts.canvas || document.querySelector('canvas.blood-canvas');
  if (!canvas) {
    canvas = document.createElement('canvas');
    canvas.className = 'blood-canvas';
    canvas.setAttribute('aria-hidden', 'true');
  }
  if (!canvas.isConnected) document.body.appendChild(canvas);
  // the box layout() measures, set inline so a pruned .blood-canvas rule cannot leave the canvas at its 300x150 default
  canvas.style.position = 'fixed';
  canvas.style.inset = '0';
  canvas.style.width = '100%';
  canvas.style.height = '100%';
  canvas.style.pointerEvents = 'none';
  canvas.style.zIndex = '50';
  // ?shot or ?shot=12.5 renders one deterministic frame (screenshots, visual diffs). Parsed as real query params so
  // a URL that merely contains "shot=" inside another parameter does not freeze the layer.
  const search = new URLSearchParams(location.search);
  const shotRaw = search.has('shot') ? search.get('shot') : (/^#shot(?:=(\d+(?:\.\d+)?))?$/.exec(location.hash) || [])[1];
  const hasShot = search.has('shot') || !!/^#shot(?:=(\d+(?:\.\d+)?))?$/.exec(location.hash);
  const shotTime = shotRaw ? parseFloat(shotRaw) : NaN;
  const still = opts.still ?? (document.documentElement.hasAttribute('data-shot') || hasShot);
  const rmQuery = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : null;
  const fcQuery = window.matchMedia ? window.matchMedia('(forced-colors: active)') : null;
  let reduced = !!(rmQuery && rmQuery.matches);
  let forcedColors = !!(fcQuery && fcQuery.matches);
  const rand = mulberry32(opts.seed ?? (still ? 7 : (Date.now() & 0xffff) + 1));

  const gl = canvas.getContext('webgl2', { alpha: true, premultipliedAlpha: true, antialias: false, powerPreference: 'default' });
  if (!gl) {
    canvas.remove();
    return null;
  }
  const dprParam = search.has('dpr') ? parseFloat(search.get('dpr')) : (/[?&#]dpr=(\d+(?:\.\d+)?)/.exec(location.hash) || [])[1];
  function targetDpr() {
    const override = typeof dprParam === 'string' ? parseFloat(dprParam) : (Number.isFinite(dprParam) ? dprParam : NaN);
    if (override && Number.isFinite(override)) return Math.min(4, Math.max(0.25, override));
    return Math.min(window.devicePixelRatio || 1, opts.maxDpr ?? 1.5);
  }
  let dpr = targetDpr();

  let U = null, prog = null, vbo = null, vao = null;
  function destroyGL() {
    if (vao) { gl.deleteVertexArray(vao); vao = null; }
    if (vbo) { gl.deleteBuffer(vbo); vbo = null; }
    if (prog) { gl.deleteProgram(prog); prog = null; }
  }
  function initGL() {
    destroyGL();
    const shader = (type, src) => {
      const s = gl.createShader(type);
      gl.shaderSource(s, src);
      gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) {
        const log = gl.getShaderInfoLog(s) || 'shader';
        gl.deleteShader(s);
        throw new Error(log);
      }
      return s;
    };
    const vs = shader(gl.VERTEX_SHADER, VERT), fs = shader(gl.FRAGMENT_SHADER, FRAG);
    const program = gl.createProgram();
    gl.attachShader(program, vs);
    gl.attachShader(program, fs);
    gl.linkProgram(program);
    gl.detachShader(program, vs);
    gl.detachShader(program, fs);
    gl.deleteShader(vs);
    gl.deleteShader(fs);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
      const log = gl.getProgramInfoLog(program) || 'link';
      gl.deleteProgram(program);
      throw new Error(log);
    }
    prog = program;
    vao = gl.createVertexArray();
    gl.bindVertexArray(vao);
    vbo = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, vbo);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    const at = gl.getAttribLocation(program, 'position');
    gl.enableVertexAttribArray(at);
    gl.vertexAttribPointer(at, 2, gl.FLOAT, false, 0, 0);
    gl.useProgram(program);
    U = {};
    for (const n of ['uRes', 'uDpr', 'uScroll', 'uTime', 'uCount', 'uBandCount', 'uA', 'uB', 'uC', 'uBand', 'uBandX',
      'uPage', 'uKey', 'uK', 'uAA', 'uShadow', 'uGlow', 'uVivid']) U[n] = gl.getUniformLocation(program, n);
    gl.disable(gl.DEPTH_TEST);
    gl.disable(gl.CULL_FACE);
    gl.enable(gl.BLEND);
    gl.blendFuncSeparate(gl.ONE, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
  }
  try {
    initGL();
  } catch (e) {
    canvas.remove();
    return null;
  }

  const uniforms = {
    uRes: { value: [1, 1] },
    uDpr: { value: dpr },
    uScroll: { value: [0, 0] },
    uTime: { value: 0 },
    uCount: { value: 0 },
    uBandCount: { value: 0 },
    uA: { value: new Float32Array(MAXP * 4) },
    uB: { value: new Float32Array(MAXP * 4) },
    uC: { value: new Float32Array(MAXP * 4) },
    uBand: { value: new Float32Array(MAXB * 4) },
    uBandX: { value: new Float32Array(MAXB * 4) },
    uPage: { value: [0.04, 0.04, 0.04] },
    uKey: { value: [-0.42, -0.60, 0.68] },
    uK: { value: 2.4 },
    uAA: { value: 1.4 / dpr },
    uShadow: { value: 0 },
    uGlow: { value: 0.08 },
    uVivid: { value: 0.5 },
  };
  const sim = {
    t: 0, bands: [], emitters: [], drops: [], splats: [], strands: [], trails: [], text: [], pinned: [],
    vw: 0, vh: 0, docH: 0, scroll: 0, scrollX: 0, px: -1e5, py: -1e5,
  };

  function theme() {
    const light = document.documentElement.dataset.theme === 'light';
    uniforms.uShadow.value = light ? 0.22 : 0.0;
    uniforms.uPage.value = light ? [0.92, 0.89, 0.82] : [0.04, 0.04, 0.04];
  }

  function bandPh(band) { return band.x0 * 0.013; }
  function edgeY(band, x, t) {
    return band.yEdge + band.amp * lipWave(x, t, bandPh(band));
  }

  // every line of text on the page, in document coordinates: the liquid stays out of it.
  // A box inside a sticky or fixed element does not keep its place when the page scrolls, so it is marked and
  // measured again on every scroll.
  const textRange = document.createRange();
  const boxFromRect = (r, sx, sy, el, pin, extra) => ({
    x0: r.left + sx, x1: r.right + sx, y0: r.top + sy, y1: r.bottom + sy, el, pin, ...extra,
  });
  function textBoxes(sx, sy) {
    const out = [];
    const memo = new Map();
    const pinned = (el) => {
      if (memo.has(el)) return memo.get(el);
      const chain = [];
      let hit = false;
      for (let p = el; p; p = p.parentElement) {
        if (memo.has(p)) { hit = memo.get(p); break; }
        chain.push(p);
        const pos = getComputedStyle(p).position;
        if (pos === 'sticky' || pos === 'fixed') { hit = true; break; }
      }
      for (const q of chain) memo.set(q, hit);
      return hit;
    };
    const seen = new Set();
    const visMemo = new Map();
    const hidden = (el) => {
      if (visMemo.has(el)) return visMemo.get(el);
      const cs = getComputedStyle(el);
      const v = cs.visibility === 'hidden' || cs.display === 'none';
      visMemo.set(el, v);
      return v;
    };
    const pushEl = (el, pad = 0) => {
      if (seen.has(el)) return;
      seen.add(el);
      if (hidden(el)) return;
      const r = el.getBoundingClientRect();
      if (r.width < 2 || r.height < 2) return;
      out.push({ x0: r.left + sx - pad, x1: r.right + sx + pad, y0: r.top + sy - pad, y1: r.bottom + sy + pad, el, pin: pinned(el) });
    };
    const skip = 'script, style, noscript, .blood-canvas, [data-blood-ui], .sr-only';
    const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let n = walk.nextNode(); n; n = walk.nextNode()) {
      const v = n.nodeValue;
      if (!v) continue;
      const s = v.search(/\S/);
      if (s < 0) continue;
      const e = v.replace(/\s+$/, '').length;
      const el = n.parentElement;
      if (!el || el.closest(skip) || hidden(el)) continue;
      // measure the glyphs themselves, not the block box: a block's empty width beside a short heading is clear wall
      textRange.setStart(n, s);
      textRange.setEnd(n, e);
      const rects = textRange.getClientRects();
      const pin = pinned(el);
      for (let idx = 0; idx < rects.length; idx++) {
        const r = rects[idx];
        if (r.width < 2 || r.height < 2) continue;
        out.push(boxFromRect(r, sx, sy, el, pin, { node: n, s, e, idx }));
      }
    }
    // a control carries no text node, but a film lying across the search box or a button reads as a bug
    for (const el of document.querySelectorAll('input, textarea, select, button, video, iframe, img, svg')) {
      if (el.closest(skip)) continue;
      if (el.tagName === 'svg') {
        const r = el.getBoundingClientRect();
        if (r.width > 200 || r.height > 200) continue;
      }
      pushEl(el);
    }
    // a keyboard focus ring sits outside the element box: reserve 6 px around it so the liquid never paints it out
    const ae = document.activeElement;
    if (ae && ae !== document.body && ae.matches && ae.matches(':focus-visible') && !ae.closest(skip)) pushEl(ae, 6);
    return out;
  }
  // sticky and fixed boxes follow the viewport, so their document coordinates have to follow the scroll
  function refreshPinned() {
    const sx = window.scrollX, sy = window.scrollY;
    // an element removed from the page is no longer an obstacle; drop it instead of leaving a ghost box behind
    for (let i = sim.text.length - 1; i >= 0; i--) {
      if (!sim.text[i].el.isConnected) sim.text.splice(i, 1);
    }
    sim.pinned = sim.pinned.filter((t) => t.el.isConnected);
    for (const t of sim.pinned) {
      let r = null;
      if (t.node && t.node.isConnected) {
        textRange.setStart(t.node, t.s);
        textRange.setEnd(t.node, t.e);
        r = textRange.getClientRects()[t.idx] || null;
      }
      if (!r) r = t.el.getBoundingClientRect();
      if (r.width < 1 || r.height < 1) { t.x0 = t.x1 = t.y0 = t.y1 = -1e6; continue; }
      t.x0 = r.left + sx; t.x1 = r.right + sx; t.y0 = r.top + sy; t.y1 = r.bottom + sy;
    }
  }
  // how far the wall runs clear below a point before the first line of text in that column. Every comparison keeps
  // HALO px of bare wall between the shape and the box so the shadow/glow halo (REACH) cannot tint a glyph.
  function clearBelow(y, x, half) {
    let best = Infinity;
    for (const t of sim.text) {
      if (t.y1 + HALO <= y || t.y0 - HALO >= best) continue;
      if (x + half < t.x0 - HALO || x - half > t.x1 + HALO) continue;
      best = t.y0 - HALO;
    }
    return best - y;
  }
  function overText(x, y, r) {
    for (const t of sim.text) {
      if (x + r >= t.x0 - HALO && x - r <= t.x1 + HALO && y + r >= t.y0 - HALO && y - r <= t.y1 + HALO) return true;
    }
    return false;
  }
  // Clear wall under a point of the film, measured from the lowest the lip can sag to so a wave never dips an emitter
  // into a line of text.
  function roomAt(band, x) {
    const y0 = band.yEdge + band.amp * LIP_SPAN;
    return clearBelow(y0, x, 10);
  }

  const headerTarget = () => Math.max(5, Math.min(12, Math.round(sim.vw / 120)));
  let lastRun = -9, lastTopUp = 0;

  // the cheap half of a relayout: canvas buffer and band positions. Safe to run on every resize or scroll event
  // because it never walks text nodes.
  function layoutBands() {
    // the canvas box is the truth: the browser stretches the buffer over exactly that box, so it is what the layer
    // has to lay out for (100vw and 100vh are not the same thing on a phone or beside a scrollbar)
    const box = canvas.getBoundingClientRect();
    sim.vw = box.width || window.innerWidth;
    sim.vh = box.height || window.innerHeight;
    sim.scroll = window.scrollY;
    sim.scrollX = window.scrollX;
    dpr = targetDpr();
    // cap the buffer so a huge monitor or a ?dpr=4 link cannot allocate an unbounded backing store
    const maxPixels = 16e6;
    const px = sim.vw * sim.vh * dpr * dpr;
    if (px > maxPixels) dpr *= Math.sqrt(maxPixels / px);
    const cw = Math.max(1, Math.round(sim.vw * dpr)), ch = Math.max(1, Math.round(sim.vh * dpr));
    if (canvas.width !== cw || canvas.height !== ch) { canvas.width = cw; canvas.height = ch; }
    uniforms.uRes.value = [sim.vw, sim.vh];
    uniforms.uDpr.value = dpr;
    uniforms.uAA.value = 1.4 / dpr;
    sim.docH = document.documentElement.scrollHeight;
    const sy = sim.scroll, sx = sim.scrollX;
    const bands = [];
    const header = document.querySelector('header');
    if (header) {
      const r = header.getBoundingClientRect();
      const L = LOOK.header;
      bands.push({
        kind: 'header', look: L, yTop: r.bottom + sy, yEdge: r.bottom + sy + L.h, x0: sx - 40, x1: sx + sim.vw + 40,
        lip: L.lip, hz: L.hz, amp: L.amp, alpha: 1, ph: 0, emitters: [], targetN: headerTarget(),
      });
    }
    for (const h2 of document.querySelectorAll('main h2')) {
      const r = h2.getBoundingClientRect();
      // a heading whose rule is hidden in CSS (the docs table of contents) gets no band
      if (r.width < 40 || r.height < 4 || getComputedStyle(h2, '::before').display === 'none') continue;
      const L = LOOK.rule;
      // a rule is a quiet wet line: it never drips, so it can never reach the heading under it
      bands.push({
        kind: 'rule', look: L, yTop: r.top + sy - 30, yEdge: r.top + sy - 25, x0: r.left + sx, x1: r.right + sx,
        lip: L.lip, hz: L.hz, amp: L.amp, alpha: 1, ph: (r.left + sx) * 0.013, emitters: [], targetN: 0, h2, skip: false,
      });
    }
    sim.bands = bands;
    // an emitter outlives a relayout: it moves to the band of the same kind under it, so a resize or a navigation
    // does not restart the animation
    const old = sim.emitters;
    sim.emitters = [];
    for (const b of bands) b.emitters = [];
    for (const e of old) {
      if (e.dead) continue;
      const b = bands.find((x) => x.kind === e.kind && e.x >= x.x0 && e.x <= x.x1);
      if (!b) continue;
      e.band = b;
      b.emitters.push(e);
      sim.emitters.push(e);
    }
    positionRules();
  }

  // Put a section rule in the bare strip between the text above an h2 and the h2's own first line, or skip it when
  // that strip is too narrow to keep the halo off both. Measured against the text map, never assumed from margin.
  function positionRules() {
    for (const b of sim.bands) {
      if (b.kind !== 'rule' || !b.h2) continue;
      if (!b.h2.isConnected) { b.skip = true; continue; }
      const r = b.h2.getBoundingClientRect();
      const topDoc = r.top + sim.scroll;
      let textTop = Infinity, prevBot = -Infinity;
      for (const t of sim.text) {
        if (b.h2.contains(t.el)) {
          if (t.y1 > topDoc - 2 && t.y0 < topDoc + 60) textTop = Math.min(textTop, t.y0);
        } else if (t.y1 <= topDoc + 1 && t.x1 > r.left + 6 && t.x0 < r.right - 6) {
          prevBot = Math.max(prevBot, t.y1);
        }
      }
      if (!Number.isFinite(textTop)) textTop = topDoc + 2;
      if (!Number.isFinite(prevBot)) prevBot = textTop - 48;
      const amp = 1.4, h = LOOK.rule.h;
      const filmSpan = h + amp * LIP_SPAN;
      // shader band halo above yTop decays as (yTop - p.y) * 6 so 6 px is plenty; below the lip it reaches REACH
      const topPad = 6, botPad = REACH + 2;
      if (textTop - prevBot < filmSpan + topPad + botPad) { b.skip = true; continue; }
      const yEdge = textTop - botPad - amp * LIP_SPAN;
      const yTop = yEdge - h;
      if (yTop - prevBot < topPad) { b.skip = true; continue; }
      b.amp = amp; b.yTop = yTop; b.yEdge = yEdge; b.skip = false;
    }
  }

  // Fill missing header slots from candidates with clear wall, spreading them along the whole band instead of
  // clumping in the widest gap, and move any emitter whose wall below was covered by new content.
  function maintainEmitters() {
    const hb = sim.bands.find((b) => b.kind === 'header');
    if (!hb) return;
    const living = () => sim.emitters.filter((e) => !e.dead && e.band === hb);
    for (const e of living()) {
      if (roomAt(hb, e.x) < ROOM_MIN) {
        relocate(e);
        reseed(e);
        e.t = 0;
      }
    }
    const target = hb.targetN || headerTarget();
    if (living().length >= target) return;
    const cand = [];
    for (let x = sim.scrollX + 20; x <= sim.scrollX + sim.vw - 20; x += 16) {
      const room = roomAt(hb, x);
      if (room >= ROOM_MIN) cand.push({ x, room });
    }
    for (const gap of [88, 66, 48]) {
      while (living().length < target) {
        const cur = living();
        let best = null, bestScore = -Infinity;
        for (const c of cand) {
          let near = Infinity;
          for (const o of cur) near = Math.min(near, Math.abs(o.x - c.x));
          if (near < gap) continue;
          const score = Math.min(c.room, 130) + Math.min(240, near) * 1.4 + rand() * 20;
          if (score > bestScore) { bestScore = score; best = c; }
        }
        if (!best) break;
        addEmitter(hb, best.x + (rand() - 0.5) * 8, { start: rand() * 0.9 });
      }
    }
  }

  function measureText() {
    const sx = sim.scrollX, sy = sim.scroll;
    // the array is refilled in place, so anything holding it keeps looking at the current map
    const boxes = textBoxes(sx, sy);
    sim.text.length = 0;
    for (const t of boxes) sim.text.push(t);
    sim.pinned = boxes.filter((t) => t.pin);
    positionRules();
    // text can move into a place a drop is already falling towards or a trail already covers: park the drop on its
    // trail and pull the trail back off the text rather than letting shapes sit on a line of text
    for (let i = sim.drops.length - 1; i >= 0; i--) {
      const d = sim.drops[i];
      if (overText(d.x, d.y, d.r)) {
        if (d.trail) { d.trail.drying = true; d.trail.t = 0; d.trail.y1 = Math.min(d.trail.y1, d.y - d.r); }
        sim.drops.splice(i, 1);
      }
    }
    for (let i = sim.splats.length - 1; i >= 0; i--) {
      const s = sim.splats[i];
      if (overText(s.x, s.y, s.tx * 1.4)) sim.splats.splice(i, 1);
    }
    for (let i = sim.trails.length - 1; i >= 0; i--) {
      const s = sim.trails[i];
      if (!sim.drops.some((d) => d.trail === s)) s.drying = true;
      const maxLen = Math.max(0, clearBelow(s.y0, s.x, s.r + 4) - s.beadR - 4);
      if (s.y1 - s.y0 > maxLen) { s.y1 = s.y0 + maxLen; s.drying = true; }
      if (s.y1 - s.y0 < 2 || s.beadR <= 0) sim.trails.splice(i, 1);
    }
    maintainEmitters();
  }

  function layout(measure = true) {
    layoutBands();
    if (measure) measureText();
    else maintainEmitters();
  }

  // every cycle of an emitter takes fresh proportions from its band's look, measured against the wall below it.
  // Proportions are sampled fresh each time (capped to the room, never monotonically shrunk).
  function reseed(e) {
    const L = e.band.look;
    const room = roomAt(e.band, e.x);
    if (room < ROOM_MIN) { e.rc = 3; e.rs = 3; e.tr = 1.5; e.maxLen = 0; e.run = false; e.neckMax = 2; e.T = 5; return; }
    const sampled = L.rc[0] + rand() * (L.rc[1] - L.rc[0]);
    e.rc = Math.max(3.2, Math.min(sampled, room * 0.25));
    e.rs = Math.min(L.rs, Math.max(3, e.rc * 0.95));
    e.tr = Math.max(1.8, Math.min(L.tr[0] + rand() * (L.tr[1] - L.tr[0]), e.rc * 0.36, room * 0.11));
    // the head bead's bottom sits ~2.12 radii below the end of the neck, and it must stay clear of the text halo
    e.maxLen = Math.max(0, Math.min(room - 2.12 * e.rc - 8, L.len[1] * (0.6 + rand() * 0.4)));
    e.run = room >= ROOM_RUN && e.maxLen >= 30 && rand() < L.run;
    e.T = e.run ? 6.5 + rand() * 5.5 : 4.2 + rand() * 4.2;
    e.neckMax = Math.min(e.rc * (1.5 + rand() * 1.8), Math.max(2, room - 2.0 * e.rc - 6));
  }

  // Every cycle moves somewhere else along the band. Prefer spots with clear wall that also keep the emitter apart
  // from its neighbours, with a fallback ladder so a busy band still relocates instead of getting stuck.
  function relocate(e) {
    const b = e.band;
    if (b.kind !== 'header') return;
    const x0 = sim.scrollX + 20, x1 = sim.scrollX + sim.vw - 20;
    let best = null, bestScore = -Infinity;
    for (let i = 0; i < 28; i++) {
      const x = x0 + rand() * (x1 - x0);
      if (Math.abs(x - e.x) < 40) continue;
      let near = Infinity;
      for (const o of b.emitters) if (o !== e && !o.dead) near = Math.min(near, Math.abs(o.x - x));
      if (near < 42) continue;
      const room = roomAt(b, x);
      if (room < ROOM_MIN) continue;
      const score = Math.min(room, 140) + Math.min(160, near) * 0.4;
      if (score > bestScore) { bestScore = score; best = x; }
    }
    if (best !== null) {
      e.x = best;
      e.sway = 0;
      e.swayV = 0;
    }
  }

  function addEmitter(band, x, o = {}) {
    const L = band.look;
    const e = {
      band, kind: band.kind, x, t: 0, T: 8, r0: 1.4, rc: o.rc ?? L.rc[0] + rand() * (L.rc[1] - L.rc[0]),
      neckMax: 0, r: 1.4, neck: 0, sway: 0, swayV: 0,
      wait: o.wait ?? 0, cycles: 0, maxCycles: o.maxCycles ?? 0, cool: 0, dead: false,
      run: false, maxLen: 100, tr: 4, ph: rand() * 6.28, rs: L.rs,
    };
    reseed(e);
    if (o.rc) e.rc = Math.max(2.6, Math.min(o.rc, roomAt(band, x) * 0.25));
    if (o.mode) e.run = o.mode === 'run' && e.maxLen >= 24;
    if (o.T) e.T = o.T;
    if (o.maxLen) e.maxLen = Math.min(o.maxLen, e.maxLen);
    e.t = (o.start ?? 0) * e.T;
    sim.emitters.push(e);
    band.emitters.push(e);
    return e;
  }

  // Pinch-off: a bead only lets go when there is bare wall below it to run down. It leaves a thin liquid thread
  // connecting it to the lip, and where it stops on the wall it becomes the bead at the end of that rivulet.
  function detach(e) {
    const b = e.band, t = sim.t;
    const yE = edgeY(b, e.x, t);
    const botY = yE + e.neck + 2.12 * e.r;
    const dropRoom = clearBelow(botY, e.x + e.sway * 0.4, Math.max(e.r, 6));
    const yMax = botY + Math.max(4, Math.min(dropRoom - e.r * 0.86 - 6, 160));
    const br0 = e.r * 0.52;
    const trail = {
      x: e.x, y0: yE - 2, y1: Math.max(yE, botY - br0), r: Math.max(1.5, e.r * 0.28), beadR: br0, ph: e.ph,
      t: 0, life: 5 + rand() * 2.5, drying: false,
    };
    sim.trails.push(trail);
    sim.drops.push({
      x: e.x + e.sway * 0.4, y: botY - e.r * 0.4, vx: e.swayV * 0.4 + (rand() - 0.5) * 8, vy: 40,
      r: e.r * 0.86, wob: 0.32, ph: 0, age: 0, sat: false, band: b, yMax, trail,
    });
    if (rand() < 0.5 && e.r > 6) {
      sim.drops.push({
        x: e.x + (rand() - 0.5) * 2, y: yE + e.neck * 0.45, vx: (rand() - 0.5) * 14, vy: 20,
        r: Math.max(1.2, e.r * 0.2), wob: 0.2, ph: rand() * 6, age: 0, sat: true, band: b,
        yMax: yE + e.neck * 0.45 + Math.min(45, Math.max(8, dropRoom * 0.5)), trail: null,
      });
    }
    sim.strands.push({ x: e.x, y0: yE - 1.5, len: Math.max(2, e.neck * 0.3), r: Math.max(0.8, e.r * 0.22), t: 0, T: 0.28 });
    e.t = 0;
    relocate(e);
    reseed(e);
    e.cycles++;
    if (e.maxCycles && e.cycles >= e.maxCycles) e.dead = true;
  }

  function step(dt) {
    sim.t += dt;
    const t = sim.t;
    const top = sim.scroll - 500, bottom = sim.scroll + sim.vh + 300;
    if (t - lastTopUp > 0.6) { lastTopUp = t; maintainEmitters(); }

    for (const e of sim.emitters) {
      if (e.dead || !e.band) continue;
      const b = e.band;
      if (b.yEdge < top || b.yEdge > bottom) continue;
      if (e.wait > 0) { e.wait -= dt; continue; }
      if (e.cool > 0) e.cool -= dt;
      e.t += dt;
      const u = Math.min(1, e.t / e.T);
      let rawNeck;
      if (e.run) {
        e.r = e.r0 + (e.rc - e.r0) * Math.min(1, u * 2.2);
        rawNeck = e.maxLen * (1 - Math.pow(1 - u, 2.4));
      } else {
        e.r = e.r0 + (e.rc - e.r0) * Math.pow(u, 0.6);
        rawNeck = e.neckMax * Math.pow(u, 1.8);
      }
      e.swayV += (-e.sway * 90 - e.swayV * 3.2) * dt;
      e.sway = Math.max(-4, Math.min(4, e.sway + e.swayV * dt));
      // Measure against the lip and text where they actually are this frame, so wave sag or sway never pushes the
      // bottom of a bead into a text box or into its halo.
      const cx = e.x + e.sway;
      const yE = edgeY(b, e.x, t);
      const clr = clearBelow(yE - 2, cx, Math.max(e.r, e.tr) + 8);
      e.neck = Math.max(0, Math.min(rawNeck, clr - 2.12 * e.r - 6));
      if (u >= 1) {
        if (e.run) {
          // a finished run stays on the wall as a wet rivulet and dries back into the film
          const br0 = e.r * 0.6;
          sim.trails.push({
            x: e.x, y0: yE - 2, y1: Math.max(yE, yE + e.neck + 2.12 * e.r - br0), r: e.tr, beadR: br0, ph: e.ph,
            t: 0, life: 4.5 + rand() * 2.5, drying: true,
          });
          e.t = 0;
          relocate(e);
          reseed(e);
          e.cycles++;
          if (e.maxCycles && e.cycles >= e.maxCycles) e.dead = true;
        } else if (clearBelow(yE + e.neck + 2.12 * e.r, cx, Math.max(e.r, 6)) >= ROOM_DROP) {
          detach(e);
        } else {
          // not enough bare wall below to fall: the neck recoils onto the lip and the bead swings back
          e.t = e.T * 0.16;
          e.swayV += (rand() < 0.5 ? -1 : 1) * (45 + rand() * 40);
        }
      }
    }

    for (let i = sim.drops.length - 1; i >= 0; i--) {
      const d = sim.drops[i];
      d.vy += G * dt;
      d.vx *= Math.exp(-dt * 2.5);
      d.y += d.vy * dt;
      d.x += d.vx * dt;
      d.age += dt;
      d.ph += dt * (7 + 34 / Math.max(2, d.r));
      d.wob *= Math.exp(-dt * 2.2);
      if (d.yMax !== undefined && d.y + d.r >= d.yMax) {
        d.y = d.yMax - d.r;
        if (d.trail) {
          d.trail.y1 = Math.max(d.trail.y0, Math.min(d.trail.y1, d.y));
          d.trail.beadR = Math.max(d.trail.beadR, d.r * 0.8);
          d.trail.drying = true;
          d.trail.t = 0;
        }
        sim.drops.splice(i, 1);
        continue;
      }
      if (overText(d.x, d.y, d.r + 2)) {
        if (d.trail) { d.trail.y1 = Math.min(d.trail.y1, d.y - d.r); d.trail.drying = true; d.trail.t = 0; }
        sim.drops.splice(i, 1);
        continue;
      }
      if (d.y - d.r > sim.docH + 40 || d.age > 12) {
        if (d.trail) { d.trail.drying = true; d.trail.t = 0; }
        sim.drops.splice(i, 1);
        continue;
      }
      if (d.trail) {
        d.trail.x += (d.x - d.trail.x) * Math.min(1, dt * 4);
        d.trail.y1 = Math.max(d.trail.y1, d.y);
      }
    }

    for (let i = sim.trails.length - 1; i >= 0; i--) {
      const s = sim.trails[i];
      if (!s.drying) continue;
      s.t += dt;
      if (s.t >= s.life) sim.trails.splice(i, 1);
    }

    for (let i = sim.strands.length - 1; i >= 0; i--) {
      const s = sim.strands[i];
      s.t += dt;
      if (s.t >= s.T) sim.strands.splice(i, 1);
    }

    for (let i = sim.splats.length - 1; i >= 0; i--) {
      const s = sim.splats[i];
      s.t += dt;
      const k = Math.min(1, s.t / 0.2);
      s.rx = s.r0 + (s.tx - s.r0) * (1 - Math.pow(1 - k, 3));
      if (s.t > 3.0) s.k = Math.max(0, 1 - (s.t - 3.0) / 3.5);
      s.alpha = s.k < 0.15 ? Math.max(0, s.k / 0.15) : 1;
      if (s.k <= 0) sim.splats.splice(i, 1);
    }

    // hard caps so the shader never runs out of primitives: shed the least visible first
    while (sim.drops.length > 18) {
      let k = 0;
      for (let i = 1; i < sim.drops.length; i++) if (sim.drops[i].sat && !sim.drops[k].sat) k = i;
      sim.drops.splice(k, 1);
    }
    while (sim.trails.length > 20) {
      let k = -1;
      for (let i = 0; i < sim.trails.length; i++) if (sim.trails[i].drying && (k < 0 || sim.trails[i].t > sim.trails[k].t)) k = i;
      sim.trails.splice(k >= 0 ? k : 0, 1);
    }
    while (sim.splats.length > 16) {
      let k = 0;
      for (let i = 1; i < sim.splats.length; i++) if (sim.splats[i].alpha < sim.splats[k].alpha) k = i;
      sim.splats.splice(k, 1);
    }
    sim.emitters = sim.emitters.filter((e) => !e.dead);
    for (const b of sim.bands) b.emitters = b.emitters.filter((e) => !e.dead);
  }

  function pointer(x, y) {
    sim.px = x; sim.py = y;
    const t = sim.t;
    for (const e of sim.emitters) {
      if (e.dead || !e.band || e.wait > 0 || e.cool > 0) continue;
      const yE = edgeY(e.band, e.x, t);
      const bulbY = yE + e.neck + e.r * 0.9;
      const dx = x - (e.x + e.sway), dy = y - bulbY;
      if (Math.hypot(dx, dy) < e.r + 24) {
        e.swayV += (dx >= 0 ? -1 : 1) * (40 + rand() * 40);
        e.t = Math.max(e.t, e.T * 0.88);
        e.cool = 0.8;
      }
    }
    // the pointer draws a run out of the header pool, and only where the wall below it is clear
    const hb = sim.bands.find((b) => b.kind === 'header');
    if (!hb || hb.emitters.length >= (hb.targetN || 5) + 6 || t - lastRun < 0.7) return;
    const yE = edgeY(hb, x, t);
    if (x < hb.x0 + 12 || x > hb.x1 - 12 || y < yE - 8 || y > yE + 52) return;
    const L = hb.look;
    const room = roomAt(hb, x);
    if (room < ROOM_RUN) return;
    addEmitter(hb, x, {
      rc: L.rc[0] * 0.8 + rand() * L.rc[0] * 0.5, T: 2.6 + rand() * 1.8, maxCycles: 1, mode: 'run',
      maxLen: 60 + rand() * 110,
    });
    lastRun = t;
  }

  // Collect everything that draws into a list of regions, merge regions that
  // overlap vertically into passes, and give each pass a scissor rectangle and
  // its own primitive list. The shader then only runs where liquid can exist.
  let truncated = 0;
  function passes() {
    const t = sim.t;
    const top = sim.scroll - 140, bottom = sim.scroll + sim.vh + 140;
    const regions = [];
    // the halo reaches REACH px past a shape's edge, so a shape's surface has to stay CLEAR px from every text box
    const CLEAR = HALO + 3;
    const worstOn = (ax, ay, bx, by, ra, rb, sy, boxes, cx0, cx1, cy0, cy1) => {
      const cy = 0.5 * (ay + by), bax = bx - ax, bay = by - ay, len2 = Math.max(bax * bax + bay * bay, 1e-5);
      let worst = -Infinity, wk = 0;
      for (const t of boxes) {
        const x0 = Math.max(t.x0, cx0), x1 = Math.min(t.x1, cx1), y0 = Math.max(t.y0, cy0), y1 = Math.min(t.y1, cy1);
        const nx = Math.max(2, Math.min(24, Math.ceil((x1 - x0) / 4) + 1));
        const ny = Math.max(2, Math.min(12, Math.ceil((y1 - y0) / 4) + 1));
        for (let i = 0; i < nx; i++) {
          const px = x0 + ((x1 - x0) * i) / (nx - 1);
          for (let j = 0; j < ny; j++) {
            const qy = cy + (y0 + ((y1 - y0) * j) / (ny - 1) - cy) / sy;
            const k = Math.min(1, Math.max(0, ((px - ax) * bax + (qy - ay) * bay) / len2));
            const d = ra + (rb - ra) * k - Math.hypot(px - ax - bax * k, qy - ay - bay * k);
            if (d > worst) { worst = d; wk = k; }
          }
        }
      }
      return { worst, wk };
    };
    const prim = (ax, ay, bx, by, ra, rb, hz, sy, alpha) => {
      // shrink the end that crowds a text box, and drop a shape that cannot be made to fit
      const R = Math.max(ra, rb) * Math.max(sy, 1);
      const cx0 = Math.min(ax, bx) - R - CLEAR, cx1 = Math.max(ax, bx) + R + CLEAR;
      const cy0 = Math.min(ay, by) - R - CLEAR, cy1 = Math.max(ay, by) + R + CLEAR;
      let near = null;
      for (const t of sim.text) {
        if (t.x1 < cx0 || t.x0 > cx1 || t.y1 < cy0 || t.y0 > cy1) continue;
        (near || (near = [])).push(t);
      }
      if (near) {
        for (let pass = 0; pass < 4; pass++) {
          const { worst, wk } = worstOn(ax, ay, bx, by, ra, rb, sy, near, cx0, cx1, cy0, cy1);
          const excess = worst + CLEAR;
          if (excess <= 0) break;
          if (wk < 0.5) ra -= excess / Math.max(1 - wk, 0.2);
          else rb -= excess / Math.max(wk, 0.2);
          if (ra < 0.35 || rb < 0.35) return;
        }
        if (worstOn(ax, ay, bx, by, ra, rb, sy, near, cx0, cx1, cy0, cy1).worst > -CLEAR) return;
      }
      const reach = Math.max(ra, rb) * Math.max(sy, 1) + 30;
      regions.push({
        band: null, ax, ay, bx, by, ra, rb, hz, sy, alpha,
        x0: Math.min(ax, bx) - reach, x1: Math.max(ax, bx) + reach,
        y0: Math.min(ay, by) - reach, y1: Math.max(ay, by) + reach,
      });
    };

    for (const e of sim.emitters) {
      if (e.dead || !e.band || e.wait > 0) continue;
      const b = e.band;
      const yE = edgeY(b, e.x, t);
      const u = Math.min(1, e.t / e.T);
      const x = e.x + e.sway;
      const top = yE + e.neck;
      const pinch = Math.min(1, Math.max(0, (u - 0.5) / 0.5));
      const rs = Math.min(e.rs, e.r * 1.1);
      if (e.run) {
        // a head travelling down the wall, dragging a rivulet whose meander is rooted at the film and wanders more
        // the further it runs; the width swells and narrows along its length like a real run
        const tr = e.tr;
        const spanAmp = Math.min(6.5, 1.4 + e.neck * 0.028);
        const off = (f) => (Math.sin(f * 4.6 + e.ph) * 0.62 + Math.sin(f * 9.7 - e.ph * 1.3 + t * 0.45) * 0.38) * spanAmp * f;
        prim(e.x, yE - 2, e.x + off(0.12), yE + 12, rs, tr * 1.15, rs * 0.85, 1, 1);
        const y0 = yE + 8, span = Math.max(1, top - y0);
        for (let i = 0; i < 5; i++) {
          const f0 = i / 5, f1 = (i + 1) / 5;
          const ra = tr * (1.18 - 0.26 * Math.sin(e.ph * 3 + i * 1.9));
          const rb = tr * (1.18 - 0.26 * Math.sin(e.ph * 3 + (i + 1) * 1.9));
          prim(e.x + off(f0), y0 + span * f0, e.x + off(f1), y0 + span * f1, ra, rb, Math.max(ra, rb) * 0.85, 1, 1);
        }
        const hx = e.x + off(1);
        prim(hx, top + e.r * 0.12, hx, top + e.r * 0.92, e.r * 0.5, e.r, e.r * 0.9, 1 + 0.12 * u, 1);
      } else {
        const rn = Math.max(0.6, e.r * 0.34 * (1 - Math.pow(pinch, 2.2)));
        // the film sags into a shoulder, thins to a neck, then swells into a teardrop
        prim(e.x, yE - 2, x, yE + e.neck * 0.5, rs, rn * 1.15, rs * 0.8, 1, 1);
        prim(x, yE + e.neck * 0.35, x, top + e.r * 0.1, rn * 1.15, rn * 0.8, rn, 1, 1);
        prim(x, top + e.r * 0.12, x, top + e.r * 0.92, e.r * 0.5, e.r, e.r * 0.9, 1 + 0.12 * u, 1);
      }
    }
    // rivulets left behind by runs and by drops that ran down the wall: they retract into the lip and thin as they dry
    for (const s of sim.trails) {
      if (s.y1 < top || s.y0 > bottom) continue;
      const k = s.drying ? Math.max(0, 1 - s.t / s.life) : 1;
      if (k <= 0) continue;
      const reachK = s.drying ? 0.1 + 0.9 * Math.pow(k, 0.55) : 1;
      const radK = s.drying ? 0.2 + 0.8 * k : 1;
      const yEnd = s.y0 + (s.y1 - s.y0) * reachK;
      const ampM = Math.min(2.6, s.r * 0.9);
      const off = (f) => (Math.sin(f * 5.1 + s.ph) * 0.65 + Math.sin(f * 11.3 - s.ph * 1.7) * 0.35) * ampM * Math.min(1, f * 3);
      const span = Math.max(0.5, yEnd - s.y0);
      for (let i = 0; i < 4; i++) {
        const f0 = i / 4, f1 = (i + 1) / 4;
        const w0 = radK * (0.85 + 0.3 * Math.sin(s.ph * 2.1 + i * 2.3));
        const w1 = radK * (0.85 + 0.3 * Math.sin(s.ph * 2.1 + (i + 1) * 2.3));
        const ra = s.r * w0, rb = s.r * w1;
        prim(s.x + off(f0), s.y0 + span * f0, s.x + off(f1), s.y0 + span * f1, ra, rb, Math.max(ra, rb) * 0.85, 1, 1);
      }
      const br = s.beadR * Math.pow(k, 0.7);
      if (br > 0.35) prim(s.x + off(1), yEnd, s.x + off(1), yEnd, br, br, br * 0.9, 1, 1);
    }
    for (const s of sim.strands) {
      const k = Math.max(0, 1 - s.t / s.T);
      const rr = s.r * (0.25 + 0.75 * k);
      prim(s.x, s.y0, s.x, s.y0 + s.len * k, rr, rr * 0.5, rr, 1, 1);
    }
    for (const d of sim.drops) {
      if (d.y < top || d.y > bottom) continue;
      const stretch = 1 + d.wob * Math.sin(d.ph) + Math.min(0.22, d.vy / 5200);
      prim(d.x, d.y, d.x, d.y, d.r, d.r, d.r * 0.9, stretch, 1);
      // a falling drop trails a tail, which is what makes it read as liquid rather than as a ball
      if (!d.sat && d.r > 3) prim(d.x, d.y - d.r * 1.7, d.x, d.y - d.r * 0.25, d.r * 0.16, d.r * 0.52, d.r * 0.5, 1, 1);
    }
    for (const s of sim.splats) {
      if (s.y < top || s.y > bottom) continue;
      const k = s.k, rx = s.rx * k, hz = s.hz * (0.6 + 0.4 * k), fit = s.fit ?? 1;
      // a round core, fingers that end in a droplet, and the droplets flung around it, all contracting as it dries
      prim(s.x - rx * 0.35, s.y, s.x + rx * 0.35, s.y, rx * 0.45, rx * 0.45, hz, 0.85, s.alpha);
      for (const c of s.lobes) {
        const cx = s.x + c.dx * rx, cy = s.y + c.dy * rx;
        prim(cx, cy, cx, cy, c.r * rx, c.r * rx, hz, 0.85, s.alpha);
      }
      for (const f of s.fingers) {
        const tx = s.x + f.dx * rx, ty = s.y + f.dy * rx;
        prim(s.x + f.dx * rx * 0.35, s.y + f.dy * rx * 0.35, tx, ty, rx * 0.13, f.r * 0.6 * k * fit, hz * 0.6, 1, s.alpha);
        prim(tx, ty, tx, ty, f.tip * k * fit, f.tip * k * fit, f.tip * 0.9 * k * fit, 1, s.alpha);
      }
      for (const d of s.dots) {
        const dx = s.x + d.dx * rx, dy = s.y + d.dy * rx;
        prim(dx, dy, dx, dy, d.r * k * fit, d.r * k * fit, d.r * 0.85 * k * fit, 1, s.alpha);
      }
    }
    // The films are shaded as full-width strips; whatever a shape draws below its film hangs on the wall in its own
    // tight cell, so a long run costs the width of the run and not the width of the page.
    const films = [];
    for (const b of sim.bands) {
      if (b.skip || b.yEdge < top - 60 || b.yTop > bottom + 60) continue;
      films.push({ band: b, x0: b.x0 - 30, x1: b.x1 + 30, y0: b.yTop - 14, y1: b.yEdge + b.amp * LIP_SPAN + REACH });
    }
    films.sort((p, q) => p.y0 - q.y0);
    // two films that meet are shaded together, so no pixel is ever drawn twice
    const groups = [];
    for (const f of films) {
      const last = groups[groups.length - 1];
      if (last && f.y0 <= last.y1) {
        last.y0 = Math.min(last.y0, f.y0); last.y1 = Math.max(last.y1, f.y1);
        last.x0 = Math.min(last.x0, f.x0); last.x1 = Math.max(last.x1, f.x1);
        last.bands.push(f.band);
      } else groups.push({ x0: f.x0, x1: f.x1, y0: f.y0, y1: f.y1, bands: [f.band] });
    }

    const out = [];
    // every edge is rounded the same way, so two rectangles that meet at a boundary share the same pixel row and no
    // pixel is shaded twice
    // A pass carries at most MAXP shapes and MAXB films, so a rectangle holding more than that is cut in half until
    // they fit: a shape is never dropped, and a shape that straddles the cut goes to both halves, which is safe
    // because the halves do not overlap.
    const emit = (x0, x1, y0, y1, prims, bands, depth = 0) => {
      if (!prims.length && !bands.length) return;
      if (depth < 8 && (prims.length > MAXP || bands.length > MAXB)) {
        const byY = bands.length > MAXB || y1 - y0 > x1 - x0;
        const mid = byY ? (y0 + y1) / 2 : (x0 + x1) / 2;
        const low = (r) => (byY ? r.y0 < mid : r.x0 < mid);
        const high = (r) => (byY ? r.y1 > mid : r.x1 > mid);
        const lowBand = (b) => (byY ? b.yTop - 14 < mid : true);
        const highBand = (b) => (byY ? b.yEdge + b.amp * LIP_SPAN + REACH > mid : true);
        if (byY) {
          emit(x0, x1, y0, mid, prims.filter(low), bands.filter(lowBand), depth + 1);
          emit(x0, x1, mid, y1, prims.filter(high), bands.filter(highBand), depth + 1);
        } else {
          emit(x0, mid, y0, y1, prims.filter(low), bands.filter(lowBand), depth + 1);
          emit(mid, x1, y0, y1, prims.filter(high), bands.filter(highBand), depth + 1);
        }
        return;
      }
      truncated += Math.max(0, prims.length - MAXP) + Math.max(0, bands.length - MAXB);
      const sx0 = Math.max(0, Math.round(x0 - sim.scrollX)), sx1 = Math.min(sim.vw, Math.round(x1 - sim.scrollX));
      const sy0 = Math.max(0, Math.round(sim.vh - (y1 - sim.scroll)));
      const sy1 = Math.min(sim.vh, Math.round(sim.vh - (y0 - sim.scroll)));
      if (sx1 <= sx0 || sy1 <= sy0) return;
      out.push({ x: sx0, y: sy0, w: sx1 - sx0, h: sy1 - sy0, prims: prims.slice(0, MAXP), bands: bands.slice(0, MAXB) });
    };

    for (const g of groups) {
      const inside = regions.filter((r) => r.y1 > g.y0 && r.y0 < g.y1 && r.x1 > g.x0 && r.x0 < g.x1);
      const n = Math.max(1, Math.min(6, Math.ceil((g.x1 - g.x0) / SLICE)));
      for (let i = 0; i < n; i++) {
        const sx0 = g.x0 + ((g.x1 - g.x0) * i) / n, sx1 = g.x0 + ((g.x1 - g.x0) * (i + 1)) / n;
        emit(sx0, sx1, g.y0, g.y1, inside.filter((r) => r.x1 + 24 >= sx0 && r.x0 - 24 <= sx1), g.bands);
      }
    }

    // what is left of a shape once the films it hangs from are cut out of it
    const walls = [];
    for (const r of regions) {
      let a = r.y0;
      for (const g of groups) {
        if (g.y1 <= a || g.y0 >= r.y1) continue;
        if (r.x1 <= g.x0 || r.x0 >= g.x1) continue;
        if (g.y0 > a) walls.push({ ...r, y0: a, y1: Math.min(g.y0, r.y1) });
        a = Math.max(a, g.y1);
      }
      if (a < r.y1) walls.push({ ...r, y0: a, y1: r.y1 });
    }
    walls.sort((p, q) => p.y0 - q.y0);
    const merged = [];
    for (const r of walls) {
      const last = merged[merged.length - 1];
      if (last && r.y0 <= last.y1 + 8) { last.y1 = Math.max(last.y1, r.y1); last.regions.push(r); }
      else merged.push({ y0: r.y0, y1: r.y1, regions: [r] });
    }
    for (const m of merged) {
      // shapes that share a strip of wall are shaded together; shapes far apart in x are not
      const cells = [];
      for (const r of m.regions.slice().sort((p, q) => p.x0 - q.x0)) {
        const last = cells[cells.length - 1];
        if (last && r.x0 <= last.x1) { last.x1 = Math.max(last.x1, r.x1); last.regions.push(r); }
        else cells.push({ x0: r.x0, x1: r.x1, regions: [r] });
      }
      for (const c of cells) {
        let y0 = 1e9, y1 = -1e9;
        for (const r of c.regions) { y0 = Math.min(y0, r.y0); y1 = Math.max(y1, r.y1); }
        emit(c.x0, c.x1, y0, y1, c.regions, []);
      }
    }
    return out;
  }

  function writeUniforms(p) {
    const A = uniforms.uA.value, B = uniforms.uB.value, C = uniforms.uC.value;
    let n = 0;
    for (const r of p.prims) {
      const o = n * 4;
      A[o] = r.ax; A[o + 1] = r.ay; A[o + 2] = r.bx; A[o + 3] = r.by;
      B[o] = r.ra; B[o + 1] = r.rb; B[o + 2] = r.hz; B[o + 3] = r.sy;
      C[o] = r.alpha;
      n++;
    }
    uniforms.uCount.value = n;
    const BU = uniforms.uBand.value, BX = uniforms.uBandX.value;
    let bn = 0;
    for (const b of p.bands) {
      const o = bn * 4;
      BU[o] = b.yTop; BU[o + 1] = b.yEdge; BU[o + 2] = b.lip; BU[o + 3] = b.hz;
      BX[o] = b.x0; BX[o + 1] = b.x1; BX[o + 2] = b.amp; BX[o + 3] = b.alpha;
      bn++;
    }
    uniforms.uBandCount.value = bn;
    uniforms.uTime.value = sim.t;
    uniforms.uScroll.value = [sim.scrollX, sim.scroll];
  }

  function upload() {
    const u = uniforms;
    gl.uniform2f(U.uRes, u.uRes.value[0], u.uRes.value[1]);
    gl.uniform1f(U.uDpr, u.uDpr.value);
    gl.uniform2f(U.uScroll, u.uScroll.value[0], u.uScroll.value[1]);
    gl.uniform1f(U.uTime, u.uTime.value);
    gl.uniform1i(U.uCount, u.uCount.value);
    gl.uniform1i(U.uBandCount, u.uBandCount.value);
    gl.uniform4fv(U.uA, u.uA.value);
    gl.uniform4fv(U.uB, u.uB.value);
    gl.uniform4fv(U.uC, u.uC.value);
    gl.uniform4fv(U.uBand, u.uBand.value);
    gl.uniform4fv(U.uBandX, u.uBandX.value);
    gl.uniform3f(U.uPage, u.uPage.value[0], u.uPage.value[1], u.uPage.value[2]);
    gl.uniform3f(U.uKey, u.uKey.value[0], u.uKey.value[1], u.uKey.value[2]);
    gl.uniform1f(U.uK, u.uK.value);
    gl.uniform1f(U.uAA, u.uAA.value);
    gl.uniform1f(U.uShadow, u.uShadow.value);
    gl.uniform1f(U.uGlow, u.uGlow.value);
    gl.uniform1f(U.uVivid, u.uVivid.value);
  }

  let lost = false, drawn = false;
  function render() {
    if (lost || forcedColors) return;
    const list = passes();
    // nothing to draw and nothing on the canvas: the frame costs nothing
    if (!list.length && !drawn) return;
    gl.disable(gl.SCISSOR_TEST);
    gl.viewport(0, 0, canvas.width, canvas.height);
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT);
    drawn = list.length > 0;
    if (!list.length) return;
    gl.enable(gl.SCISSOR_TEST);
    for (const p of list) {
      writeUniforms(p);
      upload();
      // round the absolute edges, not (x, w) separately: two adjacent passes at fractional dpr never overlap by 1px
      const gx0 = Math.round(p.x * dpr), gx1 = Math.round((p.x + p.w) * dpr);
      const gy0 = Math.round(p.y * dpr), gy1 = Math.round((p.y + p.h) * dpr);
      if (gx1 <= gx0 || gy1 <= gy0) continue;
      gl.scissor(gx0, gy0, gx1 - gx0, gy1 - gy0);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    }
    gl.disable(gl.SCISSOR_TEST);
  }

  function onLost(ev) {
    ev.preventDefault();
    lost = true;
    stopLoop();
    // the static CSS band stands in until the context comes back
    document.documentElement.classList.remove('blood-on');
  }
  function onRestored() {
    if (stopped) return;
    try {
      initGL();
    } catch (e) {
      lost = true;
      document.documentElement.classList.remove('blood-on');
      return;
    }
    lost = false;
    drawn = false;
    layout();
    theme();
    render();
    if (!forcedColors) document.documentElement.classList.add('blood-on');
    startLoop();
  }
  canvas.addEventListener('webglcontextlost', onLost);
  canvas.addEventListener('webglcontextrestored', onRestored);

  // loop state: runs only while the page is visible, not paused, not in reduced motion, not in forced colors, and
  // only while there is liquid in or near the viewport to draw
  let stopped = false, measureTimer = 0, raf = 0, last = 0, pinScroll = -1, pinScrollX = -1, loopActive = false, paused = false, queued = 0;

  function visibleWork() {
    const y0 = sim.scroll - 180, y1 = sim.scroll + sim.vh + 180;
    for (const b of sim.bands) if (!b.skip && b.yEdge > y0 && b.yTop < y1) return true;
    for (const d of sim.drops) if (d.y > y0 && d.y < y1) return true;
    for (const s of sim.trails) if (s.y1 > y0 && s.y0 < y1) return true;
    for (const s of sim.splats) if (s.y > y0 && s.y < y1) return true;
    return false;
  }

  function startLoop() {
    if (loopActive || stopped || still || reduced || paused || forcedColors || lost) return;
    loopActive = true;
    last = 0;
    raf = requestAnimationFrame(frame);
  }
  function stopLoop() {
    loopActive = false;
    if (raf) cancelAnimationFrame(raf);
    raf = 0;
  }

  // a paused or reduced-motion frame still has to sit where the page put it
  function redraw() {
    if (queued || stopped || lost || forcedColors) return;
    queued = requestAnimationFrame(() => {
      queued = 0;
      if (stopped || lost || forcedColors) return;
      sim.scroll = window.scrollY;
      sim.scrollX = window.scrollX;
      refreshPinned();
      layoutBands();
      render();
    });
  }

  function onScroll() {
    sim.scroll = window.scrollY;
    sim.scrollX = window.scrollX;
    if (still || reduced || paused) redraw();
    else startLoop();
  }
  function onPointer(ev) {
    if (still || reduced || paused || forcedColors || lost || ev.pointerType === 'touch') return;
    startLoop();
    pointer(ev.clientX + window.scrollX, ev.clientY + window.scrollY);
  }
  function onResize() {
    layout(false);
    scheduleMeasure();
    if (still || reduced || paused) redraw();
    else startLoop();
  }
  function onTheme() { theme(); if (still || reduced || paused || !loopActive) render(); }
  function onFocus() { scheduleMeasure(); }
  function onVisibility() {
    if (document.hidden) stopLoop();
    else { last = 0; startLoop(); }
  }

  let toggleBtn = null;
  function syncToggle() {
    if (!toggleBtn) return;
    toggleBtn.textContent = paused ? 'Play liquid' : 'Pause liquid';
    toggleBtn.setAttribute('aria-pressed', String(paused));
    const light = document.documentElement.dataset.theme === 'light';
    toggleBtn.style.background = light ? 'rgba(255,250,248,.9)' : 'rgba(24,18,20,.82)';
    toggleBtn.style.color = light ? '#3a0d14' : '#f3e9ea';
    toggleBtn.style.borderColor = light ? 'rgba(140,80,90,.35)' : 'rgba(140,120,125,.45)';
    toggleBtn.style.display = (still || reduced || forcedColors || stopped) ? 'none' : 'block';
  }

  if (!still) {
    toggleBtn = document.createElement('button');
    toggleBtn.type = 'button';
    toggleBtn.className = 'blood-toggle';
    toggleBtn.setAttribute('data-blood-ui', '');
    toggleBtn.setAttribute('aria-label', 'Pause or resume the background liquid animation');
    toggleBtn.style.cssText = 'position:fixed;right:12px;bottom:12px;z-index:60;font:12px/1.2 system-ui,sans-serif;' +
      'padding:5px 11px;border-radius:999px;border:1px solid rgba(140,120,125,.45);cursor:pointer;opacity:.88;' +
      'backdrop-filter:blur(4px);-webkit-backdrop-filter:blur(4px);transition:none';
    document.body.appendChild(toggleBtn);
    toggleBtn.addEventListener('click', () => { if (paused) api.resume(); else api.pause(); });
  }

  function onReducedChange(e) {
    reduced = e.matches;
    if (reduced) {
      stopLoop();
      if (!still) api.setTime(opts.stillTime ?? 7.4);
    } else {
      startLoop();
    }
    syncToggle();
  }
  function onForcedChange(e) {
    forcedColors = e.matches;
    if (forcedColors) {
      stopLoop();
      canvas.style.display = 'none';
      document.documentElement.classList.remove('blood-on');
    } else {
      canvas.style.display = '';
      if (!lost) {
        layout();
        theme();
        render();
        document.documentElement.classList.add('blood-on');
        startLoop();
      }
    }
    syncToggle();
  }

  let dprQuery = null;
  function onDprChange() {
    watchDpr();
    layout();
    if (still || reduced || paused) render();
    else startLoop();
  }
  function watchDpr() {
    if (!window.matchMedia) return;
    if (dprQuery && dprQuery.removeEventListener) dprQuery.removeEventListener('change', onDprChange);
    const next = window.matchMedia(`(resolution: ${window.devicePixelRatio || 1}dppx)`);
    dprQuery = next;
    if (next.addEventListener) next.addEventListener('change', onDprChange);
  }
  watchDpr();

  const themeObserver = new MutationObserver(() => { onTheme(); syncToggle(); });
  themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  document.addEventListener('astro:after-swap', onSwap);
  document.addEventListener('bs:after-swap', onSwap);

  // a client router swaps <body>: put the canvas (and our toggle) back, forget the old page's liquid and measure the new one
  function onSwap() {
    if (!canvas.isConnected && document.body) document.body.appendChild(canvas);
    if (toggleBtn && !toggleBtn.isConnected && document.body) document.body.appendChild(toggleBtn);
    sim.drops.length = 0;
    sim.splats.length = 0;
    sim.strands.length = 0;
    sim.trails.length = 0;
    sim.emitters.length = 0;
    lastRun = -9;
    lastTopUp = 0;
    pinScroll = -1;
    layout();
    theme();
    if (forcedColors || lost) {
      document.documentElement.classList.remove('blood-on');
      return;
    }
    render();
    // the client router copies <html> attributes onto the existing root, class included: put blood-on back
    document.documentElement.classList.add('blood-on');
    startLoop();
  }

  // The page keeps changing under a running film: search results are rendered, tabs are switched, webfonts swap in,
  // images finish loading. Watch `document`, not document.body: a client router replaces <body> wholesale and an
  // observer bound to the old body never fires again after the first navigation.
  function scheduleMeasure() {
    if (stopped || measureTimer) return;
    measureTimer = setTimeout(() => {
      measureTimer = 0;
      if (stopped) return;
      layout();
      if (still || reduced || paused) render();
    }, 120);
  }
  const isOurs = (n) => n === canvas || n === toggleBtn || (n && n.nodeType === 1 && n.closest && n.closest('[data-blood-ui]'));
  const bodyObserver = new MutationObserver((records) => {
    for (const r of records) {
      const t = r.target;
      if (t === canvas) continue;
      if (t && t.nodeType === 1 && t.closest && t.closest('[data-blood-ui]')) continue;
      if (r.type === 'attributes' && t === document.documentElement && r.attributeName === 'class') continue;
      if (r.type === 'childList') {
        const nodes = [...r.addedNodes, ...r.removedNodes];
        if (nodes.length && nodes.every(isOurs)) continue;
      }
      scheduleMeasure();
      return;
    }
  });
  bodyObserver.observe(document, {
    childList: true, characterData: true, subtree: true,
    attributes: true, attributeFilter: ['hidden', 'open', 'class', 'style'],
  });
  const sizeObserver = typeof ResizeObserver === 'function' ? new ResizeObserver(scheduleMeasure) : null;
  if (sizeObserver) {
    sizeObserver.observe(document.documentElement);
    sizeObserver.observe(canvas);
  }
  if (document.fonts) {
    document.fonts.ready.then(scheduleMeasure);
    document.fonts.addEventListener('loadingdone', scheduleMeasure);
  }

  const api = {
    sim, uniforms, render, passes, layout,
    pause() {
      if (paused) return;
      paused = true;
      stopLoop();
      render();
      syncToggle();
    },
    resume() {
      if (!paused) return;
      paused = false;
      syncToggle();
      startLoop();
    },
    get paused() { return paused; },
    get reduced() { return reduced; },
    get forcedColors() { return forcedColors; },
    get truncated() { return truncated; },
    get loopActive() { return loopActive; },
    get uniformVectors() { return MAXP * 3 + MAXB * 2 + 13; },
    setTime(t, dt = 1 / 60) {
      layout(); theme();
      sim.t = 0; sim.drops.length = 0; sim.splats.length = 0; sim.strands.length = 0; sim.trails.length = 0; sim.emitters.length = 0;
      lastRun = -9; lastTopUp = 0;
      for (const b of sim.bands) b.emitters.length = 0;
      layout();
      while (sim.t < t - 1e-9) step(Math.min(dt, t - sim.t));
      sim.t = t;
      render();
    },
    stop() {
      stopped = true;
      stopLoop();
      cancelAnimationFrame(queued);
      clearTimeout(measureTimer);
      themeObserver.disconnect();
      bodyObserver.disconnect();
      if (sizeObserver) sizeObserver.disconnect();
      if (document.fonts) document.fonts.removeEventListener('loadingdone', scheduleMeasure);
      if (rmQuery && rmQuery.removeEventListener) rmQuery.removeEventListener('change', onReducedChange);
      if (fcQuery && fcQuery.removeEventListener) fcQuery.removeEventListener('change', onForcedChange);
      if (dprQuery && dprQuery.removeEventListener) dprQuery.removeEventListener('change', onDprChange);
      canvas.removeEventListener('webglcontextlost', onLost);
      canvas.removeEventListener('webglcontextrestored', onRestored);
      window.removeEventListener('scroll', onScroll);
      window.removeEventListener('pointermove', onPointer);
      window.removeEventListener('resize', onResize);
      document.removeEventListener('visibilitychange', onVisibility);
      document.removeEventListener('focusin', onFocus);
      document.removeEventListener('focusout', onFocus);
      document.removeEventListener('astro:after-swap', onSwap);
      document.removeEventListener('bs:after-swap', onSwap);
      if (toggleBtn) { toggleBtn.remove(); toggleBtn = null; }
      canvas.remove();
      document.documentElement.classList.remove('blood-on');
    },
  };

  function frame(now) {
    if (!loopActive || stopped) return;
    raf = requestAnimationFrame(frame);
    const dt = Math.min(0.033, (now - last) / 1000 || 0.016);
    last = now;
    if (document.hidden) return;
    sim.scroll = window.scrollY;
    sim.scrollX = window.scrollX;
    if (sim.scroll !== pinScroll || sim.scrollX !== pinScrollX) {
      pinScroll = sim.scroll; pinScrollX = sim.scrollX;
      refreshPinned();
      layoutBands();
    }
    if (!visibleWork()) { stopLoop(); return; }
    step(dt);
    render();
  }

  window.addEventListener('scroll', onScroll, { passive: true });
  window.addEventListener('resize', onResize);
  window.addEventListener('pointermove', onPointer, { passive: true });
  document.addEventListener('visibilitychange', onVisibility);
  document.addEventListener('focusin', onFocus);
  document.addEventListener('focusout', onFocus);
  if (rmQuery && rmQuery.addEventListener) rmQuery.addEventListener('change', onReducedChange);
  if (fcQuery && fcQuery.addEventListener) fcQuery.addEventListener('change', onForcedChange);
  syncToggle();

  layout();
  theme();
  if (forcedColors) {
    canvas.style.display = 'none';
  } else if (still) {
    api.setTime(Number.isFinite(shotTime) ? shotTime : opts.stillTime ?? 7.4);
    if (!lost) document.documentElement.classList.add('blood-on');
  } else {
    render();
    if (!lost) document.documentElement.classList.add('blood-on');
    if (reduced) api.setTime(opts.stillTime ?? 7.4);
    else startLoop();
  }

  return api;
}

if (typeof window !== 'undefined') {
  // one layer per page: a second module instance must not stack a second canvas and a second render loop
  const boot = () => { if (!window.__blood) window.__blood = startBlood(); };
  if (document.body) boot();
  else document.addEventListener('DOMContentLoaded', boot, { once: true });
}
