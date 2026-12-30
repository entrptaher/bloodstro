var Nt={header:{h:22,lip:11,hz:12,amp:6.5,rc:[8,16],len:[70,250],tr:[2.8,4.8],rs:14,run:.36},rule:{h:5,lip:4.5,hz:6,amp:1.4}},ke=`#version 300 es
in vec2 position;
void main() { gl_Position = vec4(position, 0.0, 1.0); }`,Se=`#version 300 es
precision highp float;
out vec4 fragColor;
#define gl_FragColor fragColor
#define MAXP 56
#define MAXB 4
#define REACH ${20 .toFixed(1)}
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
}`;function Be(R){return function(){R|=0,R=R+1831565813|0;let p=Math.imul(R^R>>>15,1|R);return p=p+Math.imul(p^p>>>7,61|p)^p,((p^p>>>14)>>>0)/4294967296}}function Xe(R,p,I){return .55*Math.sin(R*.019+p*.55+I)+.3*Math.sin(R*.043-p*.37+I*1.7+1.3)+.15*Math.sin(R*.097+p*.71+I*.6+.4)}function Oe(R,p,I){let ot=.5+.5*Math.sin(R*.029+I*1.7+p*.21);return .6*Xe(R,p,I)+.95*ot*ot*ot}var xt=1.62;function Pe(R={}){let p=R.canvas||document.querySelector("canvas.blood-canvas");p||(p=document.createElement("canvas"),p.className="blood-canvas",p.setAttribute("aria-hidden","true")),p.isConnected||document.body.appendChild(p),p.style.position="fixed",p.style.inset="0",p.style.width="100%",p.style.height="100%",p.style.pointerEvents="none",p.style.zIndex="50";let I=new URLSearchParams(location.search),ot=I.has("shot")?I.get("shot"):(/^#shot(?:=(\d+(?:\.\d+)?))?$/.exec(location.hash)||[])[1],xe=I.has("shot")||!!/^#shot(?:=(\d+(?:\.\d+)?))?$/.exec(location.hash),_t=ot?parseFloat(ot):NaN,q=R.still??(document.documentElement.hasAttribute("data-shot")||xe),Q=window.matchMedia?window.matchMedia("(prefers-reduced-motion: reduce)"):null,j=window.matchMedia?window.matchMedia("(forced-colors: active)"):null,G=!!(Q&&Q.matches),V=!!(j&&j.matches),E=Be(R.seed??(q?7:(Date.now()&65535)+1)),u=p.getContext("webgl2",{alpha:!0,premultipliedAlpha:!0,antialias:!1,powerPreference:"default"});if(!u)return p.remove(),null;let yt=I.has("dpr")?parseFloat(I.get("dpr")):(/[?&#]dpr=(\d+(?:\.\d+)?)/.exec(location.hash)||[])[1];function Dt(){let t=typeof yt=="string"?parseFloat(yt):Number.isFinite(yt)?yt:NaN;return t&&Number.isFinite(t)?Math.min(4,Math.max(.25,t)):Math.min(window.devicePixelRatio||1,R.maxDpr??1.5)}let D=Dt(),S=null,vt=null,ut=null,dt=null;function ye(){dt&&(u.deleteVertexArray(dt),dt=null),ut&&(u.deleteBuffer(ut),ut=null),vt&&(u.deleteProgram(vt),vt=null)}function It(){ye();let t=(i,h)=>{let d=u.createShader(i);if(u.shaderSource(d,h),u.compileShader(d),!u.getShaderParameter(d,u.COMPILE_STATUS)){let x=u.getShaderInfoLog(d)||"shader";throw u.deleteShader(d),new Error(x)}return d},r=t(u.VERTEX_SHADER,ke),a=t(u.FRAGMENT_SHADER,Se),s=u.createProgram();if(u.attachShader(s,r),u.attachShader(s,a),u.linkProgram(s),u.detachShader(s,r),u.detachShader(s,a),u.deleteShader(r),u.deleteShader(a),!u.getProgramParameter(s,u.LINK_STATUS)){let i=u.getProgramInfoLog(s)||"link";throw u.deleteProgram(s),new Error(i)}vt=s,dt=u.createVertexArray(),u.bindVertexArray(dt),ut=u.createBuffer(),u.bindBuffer(u.ARRAY_BUFFER,ut),u.bufferData(u.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),u.STATIC_DRAW);let n=u.getAttribLocation(s,"position");u.enableVertexAttribArray(n),u.vertexAttribPointer(n,2,u.FLOAT,!1,0,0),u.useProgram(s),S={};for(let i of["uRes","uDpr","uScroll","uTime","uCount","uBandCount","uA","uB","uC","uBand","uBandX","uPage","uKey","uK","uAA","uShadow","uGlow","uVivid"])S[i]=u.getUniformLocation(s,i);u.disable(u.DEPTH_TEST),u.disable(u.CULL_FACE),u.enable(u.BLEND),u.blendFuncSeparate(u.ONE,u.ONE_MINUS_SRC_ALPHA,u.ONE,u.ONE_MINUS_SRC_ALPHA)}try{It()}catch{return p.remove(),null}let F={uRes:{value:[1,1]},uDpr:{value:D},uScroll:{value:[0,0]},uTime:{value:0},uCount:{value:0},uBandCount:{value:0},uA:{value:new Float32Array(224)},uB:{value:new Float32Array(224)},uC:{value:new Float32Array(224)},uBand:{value:new Float32Array(16)},uBandX:{value:new Float32Array(16)},uPage:{value:[.04,.04,.04]},uKey:{value:[-.42,-.6,.68]},uK:{value:2.4},uAA:{value:1.4/D},uShadow:{value:0},uGlow:{value:.08},uVivid:{value:.5}},o={t:0,bands:[],emitters:[],drops:[],splats:[],strands:[],trails:[],text:[],pinned:[],vw:0,vh:0,docH:0,scroll:0,scrollX:0,px:-1e5,py:-1e5};function it(){let t=document.documentElement.dataset.theme==="light";F.uShadow.value=t?.22:0,F.uPage.value=t?[.92,.89,.82]:[.04,.04,.04]}function ve(t){return t.x0*.013}function ft(t,r,a){return t.yEdge+t.amp*Oe(r,a,ve(t))}let at=document.createRange(),ge=(t,r,a,s,n,i)=>({x0:t.left+r,x1:t.right+r,y0:t.top+a,y1:t.bottom+a,el:s,pin:n,...i});function we(t,r){let a=[],s=new Map,n=y=>{if(s.has(y))return s.get(y);let e=[],l=!1;for(let c=y;c;c=c.parentElement){if(s.has(c)){l=s.get(c);break}e.push(c);let f=getComputedStyle(c).position;if(f==="sticky"||f==="fixed"){l=!0;break}}for(let c of e)s.set(c,l);return l},i=new Set,h=new Map,d=y=>{if(h.has(y))return h.get(y);let e=getComputedStyle(y),l=e.visibility==="hidden"||e.display==="none";return h.set(y,l),l},x=(y,e=0)=>{if(i.has(y)||(i.add(y),d(y)))return;let l=y.getBoundingClientRect();l.width<2||l.height<2||a.push({x0:l.left+t-e,x1:l.right+t+e,y0:l.top+r-e,y1:l.bottom+r+e,el:y,pin:n(y)})},g="script, style, noscript, .blood-canvas, [data-blood-ui], .sr-only",b=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);for(let y=b.nextNode();y;y=b.nextNode()){let e=y.nodeValue;if(!e)continue;let l=e.search(/\S/);if(l<0)continue;let c=e.replace(/\s+$/,"").length,f=y.parentElement;if(!f||f.closest(g)||d(f))continue;at.setStart(y,l),at.setEnd(y,c);let v=at.getClientRects(),m=n(f);for(let M=0;M<v.length;M++){let A=v[M];A.width<2||A.height<2||a.push(ge(A,t,r,f,m,{node:y,s:l,e:c,idx:M}))}}for(let y of document.querySelectorAll("input, textarea, select, button, video, iframe, img, svg"))if(!y.closest(g)){if(y.tagName==="svg"){let e=y.getBoundingClientRect();if(e.width>200||e.height>200)continue}x(y)}let w=document.activeElement;return w&&w!==document.body&&w.matches&&w.matches(":focus-visible")&&!w.closest(g)&&x(w,6),a}function qt(){let t=window.scrollX,r=window.scrollY;for(let a=o.text.length-1;a>=0;a--)o.text[a].el.isConnected||o.text.splice(a,1);o.pinned=o.pinned.filter(a=>a.el.isConnected);for(let a of o.pinned){let s=null;if(a.node&&a.node.isConnected&&(at.setStart(a.node,a.s),at.setEnd(a.node,a.e),s=at.getClientRects()[a.idx]||null),s||(s=a.el.getBoundingClientRect()),s.width<1||s.height<1){a.x0=a.x1=a.y0=a.y1=-1e6;continue}a.x0=s.left+t,a.x1=s.right+t,a.y0=s.top+r,a.y1=s.bottom+r}}function ht(t,r,a){let s=1/0;for(let n of o.text)n.y1+20<=t||n.y0-20>=s||r+a<n.x0-20||r-a>n.x1+20||(s=n.y0-20);return s-t}function Tt(t,r,a){for(let s of o.text)if(t+a>=s.x0-20&&t-a<=s.x1+20&&r+a>=s.y0-20&&r-a<=s.y1+20)return!0;return!1}function st(t,r){let a=t.yEdge+t.amp*xt;return ht(a,r,10)}let Gt=()=>Math.max(5,Math.min(12,Math.round(o.vw/120))),gt=-9,wt=0;function kt(){let t=p.getBoundingClientRect();o.vw=t.width||window.innerWidth,o.vh=t.height||window.innerHeight,o.scroll=window.scrollY,o.scrollX=window.scrollX,D=Dt();let r=16e6,a=o.vw*o.vh*D*D;a>r&&(D*=Math.sqrt(r/a));let s=Math.max(1,Math.round(o.vw*D)),n=Math.max(1,Math.round(o.vh*D));(p.width!==s||p.height!==n)&&(p.width=s,p.height=n),F.uRes.value=[o.vw,o.vh],F.uDpr.value=D,F.uAA.value=1.4/D,o.docH=document.documentElement.scrollHeight;let i=o.scroll,h=o.scrollX,d=[],x=document.querySelector("header");if(x){let b=x.getBoundingClientRect(),w=Nt.header;d.push({kind:"header",look:w,yTop:b.bottom+i,yEdge:b.bottom+i+w.h,x0:h-40,x1:h+o.vw+40,lip:w.lip,hz:w.hz,amp:w.amp,alpha:1,ph:0,emitters:[],targetN:Gt()})}for(let b of document.querySelectorAll("main h2")){let w=b.getBoundingClientRect();if(w.width<40||w.height<4||getComputedStyle(b,"::before").display==="none")continue;let y=Nt.rule;d.push({kind:"rule",look:y,yTop:w.top+i-30,yEdge:w.top+i-25,x0:w.left+h,x1:w.right+h,lip:y.lip,hz:y.hz,amp:y.amp,alpha:1,ph:(w.left+h)*.013,emitters:[],targetN:0,h2:b,skip:!1})}o.bands=d;let g=o.emitters;o.emitters=[];for(let b of d)b.emitters=[];for(let b of g){if(b.dead)continue;let w=d.find(y=>y.kind===b.kind&&b.x>=y.x0&&b.x<=y.x1);w&&(b.band=w,w.emitters.push(b),o.emitters.push(b))}Vt()}function Vt(){for(let t of o.bands){if(t.kind!=="rule"||!t.h2)continue;if(!t.h2.isConnected){t.skip=!0;continue}let r=t.h2.getBoundingClientRect(),a=r.top+o.scroll,s=1/0,n=-1/0;for(let y of o.text)t.h2.contains(y.el)?y.y1>a-2&&y.y0<a+60&&(s=Math.min(s,y.y0)):y.y1<=a+1&&y.x1>r.left+6&&y.x0<r.right-6&&(n=Math.max(n,y.y1));Number.isFinite(s)||(s=a+2),Number.isFinite(n)||(n=s-48);let i=1.4,h=Nt.rule.h,d=h+i*xt,x=6,g=22;if(s-n<d+x+g){t.skip=!0;continue}let b=s-g-i*xt,w=b-h;if(w-n<x){t.skip=!0;continue}t.amp=i,t.yTop=w,t.yEdge=b,t.skip=!1}}function St(){let t=o.bands.find(n=>n.kind==="header");if(!t)return;let r=()=>o.emitters.filter(n=>!n.dead&&n.band===t);for(let n of r())st(t,n.x)<12&&(Bt(n),bt(n),n.t=0);let a=t.targetN||Gt();if(r().length>=a)return;let s=[];for(let n=o.scrollX+20;n<=o.scrollX+o.vw-20;n+=16){let i=st(t,n);i>=12&&s.push({x:n,room:i})}for(let n of[88,66,48])for(;r().length<a;){let i=r(),h=null,d=-1/0;for(let x of s){let g=1/0;for(let w of i)g=Math.min(g,Math.abs(w.x-x.x));if(g<n)continue;let b=Math.min(x.room,130)+Math.min(240,g)*1.4+E()*20;b>d&&(d=b,h=x)}if(!h)break;Kt(t,h.x+(E()-.5)*8,{start:E()*.9})}}function be(){let t=o.scrollX,r=o.scroll,a=we(t,r);o.text.length=0;for(let s of a)o.text.push(s);o.pinned=a.filter(s=>s.pin),Vt();for(let s=o.drops.length-1;s>=0;s--){let n=o.drops[s];Tt(n.x,n.y,n.r)&&(n.trail&&(n.trail.drying=!0,n.trail.t=0,n.trail.y1=Math.min(n.trail.y1,n.y-n.r)),o.drops.splice(s,1))}for(let s=o.splats.length-1;s>=0;s--){let n=o.splats[s];Tt(n.x,n.y,n.tx*1.4)&&o.splats.splice(s,1)}for(let s=o.trails.length-1;s>=0;s--){let n=o.trails[s];o.drops.some(h=>h.trail===n)||(n.drying=!0);let i=Math.max(0,ht(n.y0,n.x,n.r+4)-n.beadR-4);n.y1-n.y0>i&&(n.y1=n.y0+i,n.drying=!0),(n.y1-n.y0<2||n.beadR<=0)&&o.trails.splice(s,1)}St()}function Z(t=!0){kt(),t?be():St()}function bt(t){let r=t.band.look,a=st(t.band,t.x);if(a<12){t.rc=3,t.rs=3,t.tr=1.5,t.maxLen=0,t.run=!1,t.neckMax=2,t.T=5;return}let s=r.rc[0]+E()*(r.rc[1]-r.rc[0]);t.rc=Math.max(3.2,Math.min(s,a*.25)),t.rs=Math.min(r.rs,Math.max(3,t.rc*.95)),t.tr=Math.max(1.8,Math.min(r.tr[0]+E()*(r.tr[1]-r.tr[0]),t.rc*.36,a*.11)),t.maxLen=Math.max(0,Math.min(a-2.12*t.rc-8,r.len[1]*(.6+E()*.4))),t.run=a>=52&&t.maxLen>=30&&E()<r.run,t.T=t.run?6.5+E()*5.5:4.2+E()*4.2,t.neckMax=Math.min(t.rc*(1.5+E()*1.8),Math.max(2,a-2*t.rc-6))}function Bt(t){let r=t.band;if(r.kind!=="header")return;let a=o.scrollX+20,s=o.scrollX+o.vw-20,n=null,i=-1/0;for(let h=0;h<28;h++){let d=a+E()*(s-a);if(Math.abs(d-t.x)<40)continue;let x=1/0;for(let w of r.emitters)w!==t&&!w.dead&&(x=Math.min(x,Math.abs(w.x-d)));if(x<42)continue;let g=st(r,d);if(g<12)continue;let b=Math.min(g,140)+Math.min(160,x)*.4;b>i&&(i=b,n=d)}n!==null&&(t.x=n,t.sway=0,t.swayV=0)}function Kt(t,r,a={}){let s=t.look,n={band:t,kind:t.kind,x:r,t:0,T:8,r0:1.4,rc:a.rc??s.rc[0]+E()*(s.rc[1]-s.rc[0]),neckMax:0,r:1.4,neck:0,sway:0,swayV:0,wait:a.wait??0,cycles:0,maxCycles:a.maxCycles??0,cool:0,dead:!1,run:!1,maxLen:100,tr:4,ph:E()*6.28,rs:s.rs};return bt(n),a.rc&&(n.rc=Math.max(2.6,Math.min(a.rc,st(t,r)*.25))),a.mode&&(n.run=a.mode==="run"&&n.maxLen>=24),a.T&&(n.T=a.T),a.maxLen&&(n.maxLen=Math.min(a.maxLen,n.maxLen)),n.t=(a.start??0)*n.T,o.emitters.push(n),t.emitters.push(n),n}function Me(t){let r=t.band,a=o.t,s=ft(r,t.x,a),n=s+t.neck+2.12*t.r,i=ht(n,t.x+t.sway*.4,Math.max(t.r,6)),h=n+Math.max(4,Math.min(i-t.r*.86-6,160)),d=t.r*.52,x={x:t.x,y0:s-2,y1:Math.max(s,n-d),r:Math.max(1.5,t.r*.28),beadR:d,ph:t.ph,t:0,life:5+E()*2.5,drying:!1};o.trails.push(x),o.drops.push({x:t.x+t.sway*.4,y:n-t.r*.4,vx:t.swayV*.4+(E()-.5)*8,vy:40,r:t.r*.86,wob:.32,ph:0,age:0,sat:!1,band:r,yMax:h,trail:x}),E()<.5&&t.r>6&&o.drops.push({x:t.x+(E()-.5)*2,y:s+t.neck*.45,vx:(E()-.5)*14,vy:20,r:Math.max(1.2,t.r*.2),wob:.2,ph:E()*6,age:0,sat:!0,band:r,yMax:s+t.neck*.45+Math.min(45,Math.max(8,i*.5)),trail:null}),o.strands.push({x:t.x,y0:s-1.5,len:Math.max(2,t.neck*.3),r:Math.max(.8,t.r*.22),t:0,T:.28}),t.t=0,Bt(t),bt(t),t.cycles++,t.maxCycles&&t.cycles>=t.maxCycles&&(t.dead=!0)}function Ut(t){o.t+=t;let r=o.t,a=o.scroll-500,s=o.scroll+o.vh+300;r-wt>.6&&(wt=r,St());for(let n of o.emitters){if(n.dead||!n.band)continue;let i=n.band;if(i.yEdge<a||i.yEdge>s)continue;if(n.wait>0){n.wait-=t;continue}n.cool>0&&(n.cool-=t),n.t+=t;let h=Math.min(1,n.t/n.T),d;n.run?(n.r=n.r0+(n.rc-n.r0)*Math.min(1,h*2.2),d=n.maxLen*(1-Math.pow(1-h,2.4))):(n.r=n.r0+(n.rc-n.r0)*Math.pow(h,.6),d=n.neckMax*Math.pow(h,1.8)),n.swayV+=(-n.sway*90-n.swayV*3.2)*t,n.sway=Math.max(-4,Math.min(4,n.sway+n.swayV*t));let x=n.x+n.sway,g=ft(i,n.x,r),b=ht(g-2,x,Math.max(n.r,n.tr)+8);if(n.neck=Math.max(0,Math.min(d,b-2.12*n.r-6)),h>=1)if(n.run){let w=n.r*.6;o.trails.push({x:n.x,y0:g-2,y1:Math.max(g,g+n.neck+2.12*n.r-w),r:n.tr,beadR:w,ph:n.ph,t:0,life:4.5+E()*2.5,drying:!0}),n.t=0,Bt(n),bt(n),n.cycles++,n.maxCycles&&n.cycles>=n.maxCycles&&(n.dead=!0)}else ht(g+n.neck+2.12*n.r,x,Math.max(n.r,6))>=34?Me(n):(n.t=n.T*.16,n.swayV+=(E()<.5?-1:1)*(45+E()*40))}for(let n=o.drops.length-1;n>=0;n--){let i=o.drops[n];if(i.vy+=2400*t,i.vx*=Math.exp(-t*2.5),i.y+=i.vy*t,i.x+=i.vx*t,i.age+=t,i.ph+=t*(7+34/Math.max(2,i.r)),i.wob*=Math.exp(-t*2.2),i.yMax!==void 0&&i.y+i.r>=i.yMax){i.y=i.yMax-i.r,i.trail&&(i.trail.y1=Math.max(i.trail.y0,Math.min(i.trail.y1,i.y)),i.trail.beadR=Math.max(i.trail.beadR,i.r*.8),i.trail.drying=!0,i.trail.t=0),o.drops.splice(n,1);continue}if(Tt(i.x,i.y,i.r+2)){i.trail&&(i.trail.y1=Math.min(i.trail.y1,i.y-i.r),i.trail.drying=!0,i.trail.t=0),o.drops.splice(n,1);continue}if(i.y-i.r>o.docH+40||i.age>12){i.trail&&(i.trail.drying=!0,i.trail.t=0),o.drops.splice(n,1);continue}i.trail&&(i.trail.x+=(i.x-i.trail.x)*Math.min(1,t*4),i.trail.y1=Math.max(i.trail.y1,i.y))}for(let n=o.trails.length-1;n>=0;n--){let i=o.trails[n];i.drying&&(i.t+=t,i.t>=i.life&&o.trails.splice(n,1))}for(let n=o.strands.length-1;n>=0;n--){let i=o.strands[n];i.t+=t,i.t>=i.T&&o.strands.splice(n,1)}for(let n=o.splats.length-1;n>=0;n--){let i=o.splats[n];i.t+=t;let h=Math.min(1,i.t/.2);i.rx=i.r0+(i.tx-i.r0)*(1-Math.pow(1-h,3)),i.t>3&&(i.k=Math.max(0,1-(i.t-3)/3.5)),i.alpha=i.k<.15?Math.max(0,i.k/.15):1,i.k<=0&&o.splats.splice(n,1)}for(;o.drops.length>18;){let n=0;for(let i=1;i<o.drops.length;i++)o.drops[i].sat&&!o.drops[n].sat&&(n=i);o.drops.splice(n,1)}for(;o.trails.length>20;){let n=-1;for(let i=0;i<o.trails.length;i++)o.trails[i].drying&&(n<0||o.trails[i].t>o.trails[n].t)&&(n=i);o.trails.splice(n>=0?n:0,1)}for(;o.splats.length>16;){let n=0;for(let i=1;i<o.splats.length;i++)o.splats[i].alpha<o.splats[n].alpha&&(n=i);o.splats.splice(n,1)}o.emitters=o.emitters.filter(n=>!n.dead);for(let n of o.bands)n.emitters=n.emitters.filter(i=>!i.dead)}function Ae(t,r){o.px=t,o.py=r;let a=o.t;for(let d of o.emitters){if(d.dead||!d.band||d.wait>0||d.cool>0)continue;let g=ft(d.band,d.x,a)+d.neck+d.r*.9,b=t-(d.x+d.sway),w=r-g;Math.hypot(b,w)<d.r+24&&(d.swayV+=(b>=0?-1:1)*(40+E()*40),d.t=Math.max(d.t,d.T*.88),d.cool=.8)}let s=o.bands.find(d=>d.kind==="header");if(!s||s.emitters.length>=(s.targetN||5)+6||a-gt<.7)return;let n=ft(s,t,a);if(t<s.x0+12||t>s.x1-12||r<n-8||r>n+52)return;let i=s.look;st(s,t)<52||(Kt(s,t,{rc:i.rc[0]*.8+E()*i.rc[0]*.5,T:2.6+E()*1.8,maxCycles:1,mode:"run",maxLen:60+E()*110}),gt=a)}let Yt=0;function Wt(){let t=o.t,r=o.scroll-140,a=o.scroll+o.vh+140,s=[],n=23,i=(e,l,c,f,v,m,M,A,B,C,z,X)=>{let k=.5*(l+f),H=c-e,L=f-l,_=Math.max(H*H+L*L,1e-5),O=-1/0,P=0;for(let W of A){let nt=Math.max(W.x0,B),ce=Math.min(W.x1,C),Ft=Math.max(W.y0,z),ue=Math.min(W.y1,X),de=Math.max(2,Math.min(24,Math.ceil((ce-nt)/4)+1)),fe=Math.max(2,Math.min(12,Math.ceil((ue-Ft)/4)+1));for(let zt=0;zt<de;zt++){let he=nt+(ce-nt)*zt/(de-1);for(let Ht=0;Ht<fe;Ht++){let me=k+(Ft+(ue-Ft)*Ht/(fe-1)-k)/M,Ct=Math.min(1,Math.max(0,((he-e)*H+(me-l)*L)/_)),pe=v+(m-v)*Ct-Math.hypot(he-e-H*Ct,me-l-L*Ct);pe>O&&(O=pe,P=Ct)}}}return{worst:O,wk:P}},h=(e,l,c,f,v,m,M,A,B)=>{let C=Math.max(v,m)*Math.max(A,1),z=Math.min(e,c)-C-n,X=Math.max(e,c)+C+n,k=Math.min(l,f)-C-n,H=Math.max(l,f)+C+n,L=null;for(let O of o.text)O.x1<z||O.x0>X||O.y1<k||O.y0>H||(L||(L=[])).push(O);if(L){for(let O=0;O<4;O++){let{worst:P,wk:W}=i(e,l,c,f,v,m,A,L,z,X,k,H),nt=P+n;if(nt<=0)break;if(W<.5?v-=nt/Math.max(1-W,.2):m-=nt/Math.max(W,.2),v<.35||m<.35)return}if(i(e,l,c,f,v,m,A,L,z,X,k,H).worst>-n)return}let _=Math.max(v,m)*Math.max(A,1)+30;s.push({band:null,ax:e,ay:l,bx:c,by:f,ra:v,rb:m,hz:M,sy:A,alpha:B,x0:Math.min(e,c)-_,x1:Math.max(e,c)+_,y0:Math.min(l,f)-_,y1:Math.max(l,f)+_})};for(let e of o.emitters){if(e.dead||!e.band||e.wait>0)continue;let l=e.band,c=ft(l,e.x,t),f=Math.min(1,e.t/e.T),v=e.x+e.sway,m=c+e.neck,M=Math.min(1,Math.max(0,(f-.5)/.5)),A=Math.min(e.rs,e.r*1.1);if(e.run){let B=e.tr,C=Math.min(6.5,1.4+e.neck*.028),z=L=>(Math.sin(L*4.6+e.ph)*.62+Math.sin(L*9.7-e.ph*1.3+t*.45)*.38)*C*L;h(e.x,c-2,e.x+z(.12),c+12,A,B*1.15,A*.85,1,1);let X=c+8,k=Math.max(1,m-X);for(let L=0;L<5;L++){let _=L/5,O=(L+1)/5,P=B*(1.18-.26*Math.sin(e.ph*3+L*1.9)),W=B*(1.18-.26*Math.sin(e.ph*3+(L+1)*1.9));h(e.x+z(_),X+k*_,e.x+z(O),X+k*O,P,W,Math.max(P,W)*.85,1,1)}let H=e.x+z(1);h(H,m+e.r*.12,H,m+e.r*.92,e.r*.5,e.r,e.r*.9,1+.12*f,1)}else{let B=Math.max(.6,e.r*.34*(1-Math.pow(M,2.2)));h(e.x,c-2,v,c+e.neck*.5,A,B*1.15,A*.8,1,1),h(v,c+e.neck*.35,v,m+e.r*.1,B*1.15,B*.8,B,1,1),h(v,m+e.r*.12,v,m+e.r*.92,e.r*.5,e.r,e.r*.9,1+.12*f,1)}}for(let e of o.trails){if(e.y1<r||e.y0>a)continue;let l=e.drying?Math.max(0,1-e.t/e.life):1;if(l<=0)continue;let c=e.drying?.1+.9*Math.pow(l,.55):1,f=e.drying?.2+.8*l:1,v=e.y0+(e.y1-e.y0)*c,m=Math.min(2.6,e.r*.9),M=C=>(Math.sin(C*5.1+e.ph)*.65+Math.sin(C*11.3-e.ph*1.7)*.35)*m*Math.min(1,C*3),A=Math.max(.5,v-e.y0);for(let C=0;C<4;C++){let z=C/4,X=(C+1)/4,k=f*(.85+.3*Math.sin(e.ph*2.1+C*2.3)),H=f*(.85+.3*Math.sin(e.ph*2.1+(C+1)*2.3)),L=e.r*k,_=e.r*H;h(e.x+M(z),e.y0+A*z,e.x+M(X),e.y0+A*X,L,_,Math.max(L,_)*.85,1,1)}let B=e.beadR*Math.pow(l,.7);B>.35&&h(e.x+M(1),v,e.x+M(1),v,B,B,B*.9,1,1)}for(let e of o.strands){let l=Math.max(0,1-e.t/e.T),c=e.r*(.25+.75*l);h(e.x,e.y0,e.x,e.y0+e.len*l,c,c*.5,c,1,1)}for(let e of o.drops){if(e.y<r||e.y>a)continue;let l=1+e.wob*Math.sin(e.ph)+Math.min(.22,e.vy/5200);h(e.x,e.y,e.x,e.y,e.r,e.r,e.r*.9,l,1),!e.sat&&e.r>3&&h(e.x,e.y-e.r*1.7,e.x,e.y-e.r*.25,e.r*.16,e.r*.52,e.r*.5,1,1)}for(let e of o.splats){if(e.y<r||e.y>a)continue;let l=e.k,c=e.rx*l,f=e.hz*(.6+.4*l),v=e.fit??1;h(e.x-c*.35,e.y,e.x+c*.35,e.y,c*.45,c*.45,f,.85,e.alpha);for(let m of e.lobes){let M=e.x+m.dx*c,A=e.y+m.dy*c;h(M,A,M,A,m.r*c,m.r*c,f,.85,e.alpha)}for(let m of e.fingers){let M=e.x+m.dx*c,A=e.y+m.dy*c;h(e.x+m.dx*c*.35,e.y+m.dy*c*.35,M,A,c*.13,m.r*.6*l*v,f*.6,1,e.alpha),h(M,A,M,A,m.tip*l*v,m.tip*l*v,m.tip*.9*l*v,1,e.alpha)}for(let m of e.dots){let M=e.x+m.dx*c,A=e.y+m.dy*c;h(M,A,M,A,m.r*l*v,m.r*l*v,m.r*.85*l*v,1,e.alpha)}}let d=[];for(let e of o.bands)e.skip||e.yEdge<r-60||e.yTop>a+60||d.push({band:e,x0:e.x0-30,x1:e.x1+30,y0:e.yTop-14,y1:e.yEdge+e.amp*xt+20});d.sort((e,l)=>e.y0-l.y0);let x=[];for(let e of d){let l=x[x.length-1];l&&e.y0<=l.y1?(l.y0=Math.min(l.y0,e.y0),l.y1=Math.max(l.y1,e.y1),l.x0=Math.min(l.x0,e.x0),l.x1=Math.max(l.x1,e.x1),l.bands.push(e.band)):x.push({x0:e.x0,x1:e.x1,y0:e.y0,y1:e.y1,bands:[e.band]})}let g=[],b=(e,l,c,f,v,m,M=0)=>{if(!v.length&&!m.length)return;if(M<8&&(v.length>56||m.length>4)){let X=m.length>4||f-c>l-e,k=X?(c+f)/2:(e+l)/2,H=P=>X?P.y0<k:P.x0<k,L=P=>X?P.y1>k:P.x1>k,_=P=>X?P.yTop-14<k:!0,O=P=>X?P.yEdge+P.amp*xt+20>k:!0;X?(b(e,l,c,k,v.filter(H),m.filter(_),M+1),b(e,l,k,f,v.filter(L),m.filter(O),M+1)):(b(e,k,c,f,v.filter(H),m.filter(_),M+1),b(k,l,c,f,v.filter(L),m.filter(O),M+1));return}Yt+=Math.max(0,v.length-56)+Math.max(0,m.length-4);let A=Math.max(0,Math.round(e-o.scrollX)),B=Math.min(o.vw,Math.round(l-o.scrollX)),C=Math.max(0,Math.round(o.vh-(f-o.scroll))),z=Math.min(o.vh,Math.round(o.vh-(c-o.scroll)));B<=A||z<=C||g.push({x:A,y:C,w:B-A,h:z-C,prims:v.slice(0,56),bands:m.slice(0,4)})};for(let e of x){let l=s.filter(f=>f.y1>e.y0&&f.y0<e.y1&&f.x1>e.x0&&f.x0<e.x1),c=Math.max(1,Math.min(6,Math.ceil((e.x1-e.x0)/460)));for(let f=0;f<c;f++){let v=e.x0+(e.x1-e.x0)*f/c,m=e.x0+(e.x1-e.x0)*(f+1)/c;b(v,m,e.y0,e.y1,l.filter(M=>M.x1+24>=v&&M.x0-24<=m),e.bands)}}let w=[];for(let e of s){let l=e.y0;for(let c of x)c.y1<=l||c.y0>=e.y1||e.x1<=c.x0||e.x0>=c.x1||(c.y0>l&&w.push({...e,y0:l,y1:Math.min(c.y0,e.y1)}),l=Math.max(l,c.y1));l<e.y1&&w.push({...e,y0:l,y1:e.y1})}w.sort((e,l)=>e.y0-l.y0);let y=[];for(let e of w){let l=y[y.length-1];l&&e.y0<=l.y1+8?(l.y1=Math.max(l.y1,e.y1),l.regions.push(e)):y.push({y0:e.y0,y1:e.y1,regions:[e]})}for(let e of y){let l=[];for(let c of e.regions.slice().sort((f,v)=>f.x0-v.x0)){let f=l[l.length-1];f&&c.x0<=f.x1?(f.x1=Math.max(f.x1,c.x1),f.regions.push(c)):l.push({x0:c.x0,x1:c.x1,regions:[c]})}for(let c of l){let f=1e9,v=-1e9;for(let m of c.regions)f=Math.min(f,m.y0),v=Math.max(v,m.y1);b(c.x0,c.x1,f,v,c.regions,[])}}return g}function Le(t){let r=F.uA.value,a=F.uB.value,s=F.uC.value,n=0;for(let x of t.prims){let g=n*4;r[g]=x.ax,r[g+1]=x.ay,r[g+2]=x.bx,r[g+3]=x.by,a[g]=x.ra,a[g+1]=x.rb,a[g+2]=x.hz,a[g+3]=x.sy,s[g]=x.alpha,n++}F.uCount.value=n;let i=F.uBand.value,h=F.uBandX.value,d=0;for(let x of t.bands){let g=d*4;i[g]=x.yTop,i[g+1]=x.yEdge,i[g+2]=x.lip,i[g+3]=x.hz,h[g]=x.x0,h[g+1]=x.x1,h[g+2]=x.amp,h[g+3]=x.alpha,d++}F.uBandCount.value=d,F.uTime.value=o.t,F.uScroll.value=[o.scrollX,o.scroll]}function Ee(){let t=F;u.uniform2f(S.uRes,t.uRes.value[0],t.uRes.value[1]),u.uniform1f(S.uDpr,t.uDpr.value),u.uniform2f(S.uScroll,t.uScroll.value[0],t.uScroll.value[1]),u.uniform1f(S.uTime,t.uTime.value),u.uniform1i(S.uCount,t.uCount.value),u.uniform1i(S.uBandCount,t.uBandCount.value),u.uniform4fv(S.uA,t.uA.value),u.uniform4fv(S.uB,t.uB.value),u.uniform4fv(S.uC,t.uC.value),u.uniform4fv(S.uBand,t.uBand.value),u.uniform4fv(S.uBandX,t.uBandX.value),u.uniform3f(S.uPage,t.uPage.value[0],t.uPage.value[1],t.uPage.value[2]),u.uniform3f(S.uKey,t.uKey.value[0],t.uKey.value[1],t.uKey.value[2]),u.uniform1f(S.uK,t.uK.value),u.uniform1f(S.uAA,t.uAA.value),u.uniform1f(S.uShadow,t.uShadow.value),u.uniform1f(S.uGlow,t.uGlow.value),u.uniform1f(S.uVivid,t.uVivid.value)}let K=!1,Xt=!1;function U(){if(K||V)return;let t=Wt();if(!(!t.length&&!Xt)&&(u.disable(u.SCISSOR_TEST),u.viewport(0,0,p.width,p.height),u.clearColor(0,0,0,0),u.clear(u.COLOR_BUFFER_BIT),Xt=t.length>0,!!t.length)){u.enable(u.SCISSOR_TEST);for(let r of t){Le(r),Ee();let a=Math.round(r.x*D),s=Math.round((r.x+r.w)*D),n=Math.round(r.y*D),i=Math.round((r.y+r.h)*D);s<=a||i<=n||(u.scissor(a,n,s-a,i-n),u.drawArrays(u.TRIANGLES,0,3))}u.disable(u.SCISSOR_TEST)}}function Zt(t){t.preventDefault(),K=!0,J(),document.documentElement.classList.remove("blood-on")}function $t(){if(!$){try{It()}catch{K=!0,document.documentElement.classList.remove("blood-on");return}K=!1,Xt=!1,Z(),it(),U(),V||document.documentElement.classList.add("blood-on"),Y()}}p.addEventListener("webglcontextlost",Zt),p.addEventListener("webglcontextrestored",$t);let $=!1,Mt=0,mt=0,At=0,Ot=-1,Qt=-1,rt=!1,N=!1,Lt=0;function Re(){let t=o.scroll-180,r=o.scroll+o.vh+180;for(let a of o.bands)if(!a.skip&&a.yEdge>t&&a.yTop<r)return!0;for(let a of o.drops)if(a.y>t&&a.y<r)return!0;for(let a of o.trails)if(a.y1>t&&a.y0<r)return!0;for(let a of o.splats)if(a.y>t&&a.y<r)return!0;return!1}function Y(){rt||$||q||G||N||V||K||(rt=!0,At=0,mt=requestAnimationFrame(le))}function J(){rt=!1,mt&&cancelAnimationFrame(mt),mt=0}function jt(){Lt||$||K||V||(Lt=requestAnimationFrame(()=>{Lt=0,!($||K||V)&&(o.scroll=window.scrollY,o.scrollX=window.scrollX,qt(),kt(),U())}))}function Jt(){o.scroll=window.scrollY,o.scrollX=window.scrollX,q||G||N?jt():Y()}function te(t){q||G||N||V||K||t.pointerType==="touch"||(Y(),Ae(t.clientX+window.scrollX,t.clientY+window.scrollY))}function ee(){Z(!1),et(),q||G||N?jt():Y()}function Ce(){it(),(q||G||N||!rt)&&U()}function Et(){et()}function ne(){document.hidden?J():(At=0,Y())}let T=null;function lt(){if(!T)return;T.textContent=N?"Play liquid":"Pause liquid",T.setAttribute("aria-pressed",String(N));let t=document.documentElement.dataset.theme==="light";T.style.background=t?"rgba(255,250,248,.9)":"rgba(24,18,20,.82)",T.style.color=t?"#3a0d14":"#f3e9ea",T.style.borderColor=t?"rgba(140,80,90,.35)":"rgba(140,120,125,.45)",T.style.display=q||G||V||$?"none":"block"}q||(T=document.createElement("button"),T.type="button",T.className="blood-toggle",T.setAttribute("data-blood-ui",""),T.setAttribute("aria-label","Pause or resume the background liquid animation"),T.style.cssText="position:fixed;right:12px;bottom:12px;z-index:60;font:12px/1.2 system-ui,sans-serif;padding:5px 11px;border-radius:999px;border:1px solid rgba(140,120,125,.45);cursor:pointer;opacity:.88;backdrop-filter:blur(4px);-webkit-backdrop-filter:blur(4px);transition:none",document.body.appendChild(T),T.addEventListener("click",()=>{N?ct.resume():ct.pause()}));function oe(t){G=t.matches,G?(J(),q||ct.setTime(R.stillTime??7.4)):Y(),lt()}function ie(t){V=t.matches,V?(J(),p.style.display="none",document.documentElement.classList.remove("blood-on")):(p.style.display="",K||(Z(),it(),U(),document.documentElement.classList.add("blood-on"),Y())),lt()}let tt=null;function Pt(){ae(),Z(),q||G||N?U():Y()}function ae(){if(!window.matchMedia)return;tt&&tt.removeEventListener&&tt.removeEventListener("change",Pt);let t=window.matchMedia(`(resolution: ${window.devicePixelRatio||1}dppx)`);tt=t,t.addEventListener&&t.addEventListener("change",Pt)}ae();let se=new MutationObserver(()=>{Ce(),lt()});se.observe(document.documentElement,{attributes:!0,attributeFilter:["data-theme"]}),document.addEventListener("astro:after-swap",Rt),document.addEventListener("bs:after-swap",Rt);function Rt(){if(!p.isConnected&&document.body&&document.body.appendChild(p),T&&!T.isConnected&&document.body&&document.body.appendChild(T),o.drops.length=0,o.splats.length=0,o.strands.length=0,o.trails.length=0,o.emitters.length=0,gt=-9,wt=0,Ot=-1,Z(),it(),V||K){document.documentElement.classList.remove("blood-on");return}U(),document.documentElement.classList.add("blood-on"),Y()}function et(){$||Mt||(Mt=setTimeout(()=>{Mt=0,!$&&(Z(),(q||G||N)&&U())},120))}let Te=t=>t===p||t===T||t&&t.nodeType===1&&t.closest&&t.closest("[data-blood-ui]"),re=new MutationObserver(t=>{for(let r of t){let a=r.target;if(a!==p&&!(a&&a.nodeType===1&&a.closest&&a.closest("[data-blood-ui]"))&&!(r.type==="attributes"&&a===document.documentElement&&r.attributeName==="class")){if(r.type==="childList"){let s=[...r.addedNodes,...r.removedNodes];if(s.length&&s.every(Te))continue}et();return}}});re.observe(document,{childList:!0,characterData:!0,subtree:!0,attributes:!0,attributeFilter:["hidden","open","class","style"]});let pt=typeof ResizeObserver=="function"?new ResizeObserver(et):null;pt&&(pt.observe(document.documentElement),pt.observe(p)),document.fonts&&(document.fonts.ready.then(et),document.fonts.addEventListener("loadingdone",et));let ct={sim:o,uniforms:F,render:U,passes:Wt,layout:Z,pause(){N||(N=!0,J(),U(),lt())},resume(){N&&(N=!1,lt(),Y())},get paused(){return N},get reduced(){return G},get forcedColors(){return V},get truncated(){return Yt},get loopActive(){return rt},get uniformVectors(){return 189},setTime(t,r=1/60){Z(),it(),o.t=0,o.drops.length=0,o.splats.length=0,o.strands.length=0,o.trails.length=0,o.emitters.length=0,gt=-9,wt=0;for(let a of o.bands)a.emitters.length=0;for(Z();o.t<t-1e-9;)Ut(Math.min(r,t-o.t));o.t=t,U()},stop(){$=!0,J(),cancelAnimationFrame(Lt),clearTimeout(Mt),se.disconnect(),re.disconnect(),pt&&pt.disconnect(),document.fonts&&document.fonts.removeEventListener("loadingdone",et),Q&&Q.removeEventListener&&Q.removeEventListener("change",oe),j&&j.removeEventListener&&j.removeEventListener("change",ie),tt&&tt.removeEventListener&&tt.removeEventListener("change",Pt),p.removeEventListener("webglcontextlost",Zt),p.removeEventListener("webglcontextrestored",$t),window.removeEventListener("scroll",Jt),window.removeEventListener("pointermove",te),window.removeEventListener("resize",ee),document.removeEventListener("visibilitychange",ne),document.removeEventListener("focusin",Et),document.removeEventListener("focusout",Et),document.removeEventListener("astro:after-swap",Rt),document.removeEventListener("bs:after-swap",Rt),T&&(T.remove(),T=null),p.remove(),document.documentElement.classList.remove("blood-on")}};function le(t){if(!rt||$)return;mt=requestAnimationFrame(le);let r=Math.min(.033,(t-At)/1e3||.016);if(At=t,!document.hidden){if(o.scroll=window.scrollY,o.scrollX=window.scrollX,(o.scroll!==Ot||o.scrollX!==Qt)&&(Ot=o.scroll,Qt=o.scrollX,qt(),kt()),!Re()){J();return}Ut(r),U()}}return window.addEventListener("scroll",Jt,{passive:!0}),window.addEventListener("resize",ee),window.addEventListener("pointermove",te,{passive:!0}),document.addEventListener("visibilitychange",ne),document.addEventListener("focusin",Et),document.addEventListener("focusout",Et),Q&&Q.addEventListener&&Q.addEventListener("change",oe),j&&j.addEventListener&&j.addEventListener("change",ie),lt(),Z(),it(),V?p.style.display="none":q?(ct.setTime(Number.isFinite(_t)?_t:R.stillTime??7.4),K||document.documentElement.classList.add("blood-on")):(U(),K||document.documentElement.classList.add("blood-on"),G?ct.setTime(R.stillTime??7.4):Y()),ct}if(typeof window<"u"){let R=()=>{window.__blood||(window.__blood=Pe())};document.body?R():document.addEventListener("DOMContentLoaded",R,{once:!0})}export{Pe as startBlood};
