// bloodstro-islands (lean): defines <bloodstro-island>, once per page that has islands. One wasm
// instance per island; the only import is env.bs_flush(ptr, len), a batch of DOM ops (client/ops.blood).
// Left out for size, kept in bloodstro-islands.full.js: unmount/rehydrate, bloodstro:* events, error
// reporting through events, missing-node warnings, StorageEvent-safe try/catch around localStorage reads.
// The manifest lives in a <script id="bs-islands"> of the page head. A client router can drop or replace it on history
// navigation, so every read merges what it finds into one remembered manifest.
const R = {}, mf = () => { try { Object.assign(R, JSON.parse(document.getElementById("bs-islands")?.textContent || "{}")) } catch { } return R };
const D = new TextDecoder, E = new TextEncoder, M = {}, cp = t => navigator.clipboard?.writeText(t).catch(() => 0);
// Op table factory of this loader file (0 = op left out of this page loader), see `ops` in h().
(globalThis.__bsW ||= []).push((hs, el, send, later) => [0,
    ["ws", (i, q) => hs.set(i, [...el.querySelectorAll(`[data-bs="${q}"]`)].find(n => n.closest("bloodstro-island") == el))],
    ["ws", (i, t) => hs.set(i, document.createElement(t))],
    ["ws", (i, t) => hs.set(i, document.createTextNode(t))],
    ["nnw", (p, c, b) => p.insertBefore(c, hs.get(b) ?? null)],
    ["w", i => { hs.get(i)?.remove(); hs.delete(i) }],
    ["nss", (n, k, t) => n[k] !== t && (n[k] = t)],
    ["nss", (n, k, t) => n.getAttribute(k) !== t && n.setAttribute(k, t)],
    ["ns", (n, k) => n.removeAttribute(k)],
    ["nsw", (n, k, f) => n.classList.toggle(k, !!f)],
    ["nsw", (n, t, k) => n.addEventListener(t, e => (t == "submit" && e.preventDefault(), send(k, e.key ?? e.target.value ?? "")))],
    ["ss", (k, t) => { try { localStorage.setItem(k, t) } catch { } }],
    ["sww", (k, a, b) => { let t; try { t = localStorage.getItem(k) } catch { } later(t == null ? b : a, t ?? "") }],
    ["sw", (q, t) => later(t, +matchMedia(q).matches + "")],
    ["sww", (q, a, b) => fetch(q).then(r => r.ok ? r.text().then(t => send(a, t)) : send(b, "HTTP " + r.status), e => send(b, "" + e))],
    ["nw", (n, t) => later(t, n.value ?? "")],
    ["s", t => console.log(t)],
    ["ns", (n, t) => n.textContent = JSON.parse(t)],
    ["n", n => n.focus()],
    ["s", cp],
    ["sw", (k, t) => addEventListener("keydown", e => e.key == k && !(e.ctrlKey || e.metaKey || e.altKey || e.target.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)) && (e.preventDefault(), send(t, k)))],
    ["w", t => addEventListener("scroll", () => send(t, scrollY + ""), { passive: 1 })],
    ["ww", (x, y) => scrollTo(x, y)],
    ["n", n => n.scrollIntoView()],
    ["wnsw", (i, p, q, k) => hs.set(i, p.querySelectorAll(q)[k])],
    ["nsw", (p, q, t) => later(t, p.querySelectorAll(q).length + "")],
    ["n", n => cp(n.textContent)],
    ["ww", (ms, t) => setTimeout(() => send(t, ""), ms)],
]);
const W = globalThis.__bsW;
customElements.get("bloodstro-island") || customElements.define("bloodstro-island", class extends HTMLElement {
  static observedAttributes = ["props"];
  attributeChangedCallback(n, a, b) { b != null && this.p?.(4294967295, b) }
  connectedCallback() {
    const t = this.getAttribute("client"), q = this.getAttribute("media"), go = () => this.p || this.h(), op = JSON.parse(this.getAttribute("opts") || "{}");
    if (t == "idle") (self.requestIdleCallback || setTimeout)(go, { timeout: op.timeout ?? 2e3 });
    else if (t == "visible") { const o = new IntersectionObserver(e => e.some(i => i.isIntersecting) && (o.disconnect(), go()), { rootMargin: op.rootMargin }); o.observe(this) }
    else if (t == "media") { const m = matchMedia(q); m.matches ? go() : m.addEventListener("change", go, { once: true }); }
    else if (t == "load" || t == "only" || t == "invalid") go();
    else import(mf()["client:" + t]).then(m => m.default(go, op, this), e => console.error(e));
  }
  async h() {
    const el = this, only = el.getAttribute("client") == "only", hs = new Map([[0, el], [1, document.documentElement], [2, document.body]]);
    let x, H, v, m, o, k, u = el.getAttribute("component-url");
    el.p = () => 0;
    if (el.hasAttribute("framework")) { // React/Preact/Vue/Solid bundle (cli fwbundle): default(el, props, slots) mounts and returns the unmount function
      // props with `tagged` use Astro's encoding (@astrojs/runtime serialize.js): each value is [type, value], 0 value/object,
      // 1 array, 2 RegExp, 3 Date, 4 Map, 5 Set, 6 BigInt, 7 URL, 8-10 Uint8/16/32Array, 11 ±Infinity; else plain JSON
      const T = [o => O(o), a => a.map(V), r => new RegExp(r), d => new Date(d), a => new Map(a.map(V)), a => new Set(a.map(V)), BigInt,
        u => new URL(u), a => new Uint8Array(a), a => new Uint16Array(a), a => new Uint32Array(a), s => s * Infinity],
        V = ([t, v]) => T[t]?.(v), O = o => typeof o != "object" || !o ? o : Object.fromEntries(Object.entries(o).map(([k, v]) => [k, V(v)])),
        sl = {}, mine = q => [...el.querySelectorAll(q)].filter(t => t.closest("bloodstro-island") == el);
      // slots like astro-island: the server's <template data-astro-template="name"> (removed), then rendered <astro-slot name>
      for (const t of mine("template[data-astro-template]")) sl[t.getAttribute("data-astro-template") || "default"] = t.innerHTML, t.remove();
      for (const t of mine("astro-slot")) sl[t.getAttribute("name") || "default"] = t.innerHTML;
      // Astro's island styles for the <astro-slot> wrappers the bundle renders (once per document)
      for (const k in sl) { globalThis.__bsS ||= (document.head.append(Object.assign(document.createElement("style"), { textContent: "astro-slot{display:contents}" })), 1); break }
      try {
        const m = await import(el.getAttribute("component-url")), run = t => (t = JSON.parse(t || "{}"), el.u?.(), el.u = m.default(el, el.hasAttribute("tagged") ? O(t) : t, sl));
        run(el.getAttribute("props")); el.p = (k, t) => k == 4294967295 && run(t); el.setAttribute("hydrated", "");
      } catch (e) { console.error(e) }
      return;
    }
    // Input buffer: the module's allocator when it exports one, else memory above the module's initial size (a module
    // without blood_alloc has no allocator, so nothing else uses that memory; islands/tools/wasm-slim.sh)
    let sb;
    const A = n => {
      if (x.blood_alloc) return x.blood_alloc(n, 16) >>> 0;
      const M = x.memory; sb ??= M.buffer.byteLength;
      if (sb + n > M.buffer.byteLength) M.grow(Math.ceil((sb + n - M.buffer.byteLength) / 65536));
      return sb;
    };
    // ABI 3: the island keeps no state, so every event sends the whole history (mode, props, then token/payload records)
    const lg = [], P = E.encode(el.getAttribute("props") || "{}"), go = c => {
      let n = 8 + P.length, i = 8 + P.length;
      for (const r of lg) n += 8 + r[1].length;
      const p = A(n), d = new DataView(x.memory.buffer, p, n), b = new Uint8Array(x.memory.buffer, p, n);
      d.setUint32(0, +only, 1); d.setUint32(4, P.length, 1); b.set(P, 8);
      for (const [t, r] of lg) { d.setUint32(i, t, 1); d.setUint32(i + 4, r.length, 1); b.set(r, i + 8); i += 8 + r.length }
      try { x["bs_event" + k](H, c, p, n) } finally { x.blood_free?.(p, n) }
    }, send = (t, s) => {
      lg.push([t, E.encode(s)]);
      go(lg.length);
    }, later = (t, s) => queueMicrotask(() => send(t, s));
    const w = () => (o += 4, v.getUint32(o - 4, 1)), n = () => hs.get(w()), s = () => { const l = w(); return D.decode(m.subarray(o, o += l)) };
    // every loader script loaded in this visit registers its op table (a page loader keeps only the ops of its islands,
    // and the client router keeps the first loader's element class): an island takes, per op, the first that has it
    const ops = [];
    // the page's own loader file (`__loader`) has run before its islands use it: a client-router visit may have
    // inserted it into <head> just now, and its op table must be in W first
    const lf = mf().__loader, bf = mf().__before;
    if (lf) try { await import(lf) } catch { }
    // integrations' before-hydration scripts (injectScript('before-hydration')): once, before the first island runs
    if (bf) try { await import(bf) } catch (e) { console.error(e) }
    for (const mk of W) mk(hs, el, send, later).forEach((f, i) => ops[i] ||= f);
    try {
      u ||= mf()[el.getAttribute("component")];
      [u, k = ""] = u.split("#"); // a page module holds all the page's islands: `file.wasm#<n>` picks bs_mount<n>/bs_event<n>
      const mod = await (M[u] ||= fetch(u).then(r => r.arrayBuffer()).then(WebAssembly.compile));
      x = (await WebAssembly.instantiate(mod, { env: { bs_flush: (p, l) => {
        v = new DataView(x.memory.buffer, p >>>= 0, l >>>= 0); m = new Uint8Array(x.memory.buffer, p, l); o = 0;
        while (o < l) { const [k, f] = ops[v.getUint8(o++)], a = [...k].map(c => c == "s" ? s() : c == "w" ? w() : n()); a.includes(undefined) || f(...a) }
      } } })).exports;
      x.__wasm_call_ctors?.();
      only && el.replaceChildren();
      H = 0n; go(0); // bs_event with an empty history is the mount (modules are rebuilt when the runtime changes)
      el.p = send;
      el.setAttribute("hydrated", "");
    } catch (e) { console.error(e) }
  }
});
