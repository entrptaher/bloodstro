// bloodstro-islands: defines <bloodstro-island>. Loaded as a module only on pages that contain
// islands. Every island is its own wasm instance; the whole import surface is env.bs_flush, which
// runs a batch of DOM operations (format: islands/client/ops.blood, design: islands/README.md).
const D = new TextDecoder(), E = new TextEncoder(), mods = {}, C = "bloodstro:", NONE = 4294967295;
// A client router can drop or replace <script id="bs-islands"> on history navigation: remember what was read.
const known = {}, manifest = () => { try { Object.assign(known, JSON.parse(document.getElementById("bs-islands")?.textContent || "{}")) } catch { } return known };
const emit = (el, n, detail) => el.dispatchEvent(new CustomEvent(C + n, { bubbles: 1, detail }));
const fail = (el, e) => (console.error(C, el.getAttribute("component"), e), emit(el, "error", e));
const compile = async u => {
  const r = await fetch(u);
  if (!r.ok) throw Error(u + " " + r.status);
  try { return await WebAssembly.compileStreaming(r.clone()) } catch { return WebAssembly.compile(await r.arrayBuffer()) }
};

// Instantiates one island and returns its control handle.
async function boot(el, mod, mode, k = "") {
  let x, H, dead = 0;
  const hs = new Map([[0, el], [1, document.documentElement], [2, document.body]]), L = new Map(), on = {}, W = [], timers = new Set();
  // Window-level listeners (keys, scroll) are removed on stop; the clipboard needs a secure context.
  const win = (t, f, o) => (addEventListener(t, f, o), W.push([t, f]));
  const clip = t => navigator.clipboard?.writeText(t).catch(e => console.warn(C, "clipboard", e));
  // Input buffer: the module's allocator when it exports one, else memory above the module's initial size (a module
  // without blood_alloc has no allocator, so nothing else uses that memory; islands/tools/wasm-slim.sh).
  let scratch;
  const alloc = n => {
    if (x.blood_alloc) return x.blood_alloc(n, 16) >>> 0;
    const mem = x.memory; scratch ??= mem.buffer.byteLength;
    if (scratch + n > mem.buffer.byteLength) mem.grow(Math.ceil((scratch + n - mem.buffer.byteLength) / 65536));
    return scratch;
  };
  // Copies text into wasm memory for the duration of f(ptr, len).
  const withStr = (s, f) => {
    const b = E.encode(s), n = b.length, p = alloc(n || 1);
    new Uint8Array(x.memory.buffer).set(b, p);
    try { return f(p, n) } finally { x.blood_free?.(p, n || 1) }
  };
  // ABI 3: the island keeps no state; every event sends the whole history (mode, props, then token/payload records)
  // and the module replays it (islands/client/island.blood dispatch).
  const log = [], props0 = E.encode(el.getAttribute("props") || "{}");
  const call = count => {
    let n = 8 + props0.length, i = n;
    for (const r of log) n += 8 + r[1].length;
    const p = alloc(n), d = new DataView(x.memory.buffer, p, n), b = new Uint8Array(x.memory.buffer, p, n);
    d.setUint32(0, mode, true); d.setUint32(4, props0.length, true); b.set(props0, 8);
    for (const [t, r] of log) { d.setUint32(i, t, true); d.setUint32(i + 4, r.length, true); b.set(r, i + 8); i += 8 + r.length }
    try { x["bs_event" + k](H, count, p, n) } finally { x.blood_free?.(p, n) }
  };
  const send = (tok, s) => {
    if (dead) return;
    log.push([tok, E.encode(s)]);
    try { call(log.length) } catch (e) { fail(el, e) }
  };

  const later = (tok, s) => queueMicrotask(() => send(tok, s));
  // Delegation: one listener per event type on the island; walk target -> island and dispatch.
  const fire = e => {
    for (let n = e.target; n; n = n.parentNode) {
      const t = L.get(n);
      if (t && t[e.type] != null) {
        if (e.type == "submit") e.preventDefault();
        send(t[e.type], e.key ?? e.target.value ?? "");
      }
      if (n == el) break;
    }
  };
  // Operation decoder: each op is [argument kinds, handler]; kinds are u = u32, s = string, n = node
  // (an op whose node is unknown is skipped). Opcode = index.
  let v, m, o;
  const u = () => (o += 4, v.getUint32(o - 4, true)), g = () => hs.get(u());
  const s = () => { const l = u(); return D.decode(m.subarray(o, o += l)) };
  const ops = [0,
    ["us", (i, q) => { // 1 ADOPT
      const n = [...el.querySelectorAll(`[data-bs="${q}"]`)].find(n => n.closest("bloodstro-island") == el);
      n ? hs.set(i, n) : console.warn(C, "no server node data-bs=" + q);
    }],
    ["us", (i, t) => hs.set(i, document.createElement(t))], // 2 CREATE
    ["us", (i, t) => hs.set(i, document.createTextNode(t))], // 3 TEXT_NODE
    ["nnu", (p, c, b) => p.insertBefore(c, hs.get(b) ?? null)], // 4 INSERT
    ["u", i => { const n = hs.get(i); n && n.remove(); L.delete(n); hs.delete(i) }], // 5 REMOVE
    ["nss", (n, k, t) => n[k] !== t && (n[k] = t)], // 6 SET_PROP (textContent, value)
    ["nss", (n, k, t) => n.getAttribute(k) !== t && n.setAttribute(k, t)], // 7 SET_ATTR
    ["ns", (n, k) => n.removeAttribute(k)], // 8 REMOVE_ATTR
    ["nsu", (n, k, f) => n.classList.toggle(k, !!f)], // 9 CLASS
    ["nsu", (n, t, k) => { (L.get(n) || L.set(n, {}).get(n))[t] = k; on[t] || el.addEventListener(t, fire, on[t] = 1) }], // 10 LISTEN
    ["ss", (k, t) => { try { localStorage.setItem(k, t) } catch { } }], // 11 STORAGE_SET
    ["suu", (k, a, b) => { let t; try { t = localStorage.getItem(k) } catch { } later(t == null ? b : a, t ?? "") }], // 12 STORAGE_GET
    ["su", (q, t) => later(t, +matchMedia(q).matches + "")], // 13 MEDIA
    ["suu", (q, a, b) => fetch(q).then(r => r.ok ? r.text().then(t => send(a, t)) : send(b, "HTTP " + r.status), e => send(b, String(e)))], // 14 FETCH
    ["nu", (n, t) => later(t, n.value ?? "")], // 15 READ_VALUE
    ["s", t => console.log(C, t)], // 16 LOG
    ["ns", (n, t) => n.textContent = JSON.parse(t)], // 17 SET_JSON (text from a JSON string literal)
    ["n", n => n.focus()], // 18 FOCUS
    ["s", t => clip(t)], // 19 CLIPBOARD
    ["su", (k, t) => win("keydown", e => { // 20 ON_KEY: document keydown for one key, not while typing
      const a = e.target;
      if (e.key == k && !(e.ctrlKey || e.metaKey || e.altKey || a.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName))) { e.preventDefault(); send(t, k) }
    })],
    ["u", t => win("scroll", () => send(t, String(scrollY)), { passive: true })], // 21 ON_SCROLL
    ["uu", (x, y) => scrollTo(x, y)], // 22 SCROLL_TO
    ["n", n => n.scrollIntoView()], // 23 SCROLL_INTO
    ["uusu", (i, p, q, k) => { const n = hs.get(p)?.querySelectorAll(q)[k]; n ? hs.set(i, n) : hs.delete(i) }], // 24 QUERY
    ["nsu", (p, q, t) => later(t, String(p.querySelectorAll(q).length))], // 25 COUNT
    ["n", n => clip(n.textContent)], // 26 CLIPBOARD_NODE
    ["uu", (ms, t) => timers.add(setTimeout(() => send(t, ""), ms))], // 27 AFTER
  ];
  const run = (p, n) => {
    v = new DataView(x.memory.buffer, p, n); m = new Uint8Array(x.memory.buffer, p, n); o = 0;
    while (o < n) {
      const [k, f] = ops[v.getUint8(o++)], a = [...k].map(c => c == "s" ? s() : c == "u" ? u() : g());
      a.includes(undefined) || f(...a);
    }
  };
  x = (await WebAssembly.instantiate(mod, { env: { bs_flush: (p, n) => run(p >>> 0, n >>> 0) } })).exports;
  if (!x["bs_event" + k]) throw Error("island ABI mismatch"); // ABI 3 = bs_mount + bs_event(handle, count, history)
  x.__wasm_call_ctors?.();
  if (mode) el.replaceChildren();
  // ABI 3 modules have no bs_mount: bs_event with an empty history is the mount
  if (x["bs_mount" + k]) H = withStr(el.getAttribute("props") || "{}", (p, n) => x["bs_mount" + k](p, n, mode));
  else { H = 0n; call(0) }
  return {
    props: s => send(NONE, s), // token 0xFFFFFFFF: props changed
    stop() {
      dead = 1; // the instance is dropped with this closure; ABI 2 has no bs_unmount
      for (const t in on) el.removeEventListener(t, fire);
      for (const [t, f] of W) removeEventListener(t, f);
      timers.forEach(clearTimeout);
      hs.clear(); L.clear();
    },
  };
}

class Island extends HTMLElement {
  static observedAttributes = ["props"];
  constructor() { super().addEventListener(C + "rehydrate", () => { this.unmount(); this.hydrate() }) }
  connectedCallback() {
    if (this._i) return; // moved within the document while running
    const t = this.getAttribute("client"), go = () => this.isConnected && !this._i && this.hydrate(), op = JSON.parse(this.getAttribute("opts") || "{}");
    if (t == "load" || t == "only") go();
    else if (t == "idle") (self.requestIdleCallback || setTimeout)(go, { timeout: op.timeout ?? 2000 });
    else if (t == "visible") {
      const o = new IntersectionObserver(e => e.some(i => i.isIntersecting) && (o.disconnect(), go()), { rootMargin: op.rootMargin });
      o.observe(this);
    } else if (t == "media") {
      const m = matchMedia(this.getAttribute("media"));
      m.matches ? go() : m.addEventListener("change", go, { once: true });
    } else if (t != "invalid") {
      // custom directive: src/directives/<name>.js exports default (start, options, element)
      import(manifest()["client:" + t]).then(m => m.default(go, op, this), e => console.error(e));
    }
  }
  disconnectedCallback() { this.unmount() }
  attributeChangedCallback(n, a, b) { this._i && b != null && this._i.then(i => i && i.props(b)) }
  hydrate() {
    if (this._i) return this._i;
    const name = this.getAttribute("component"), [url, k = ""] = (this.getAttribute("component-url") || manifest()[name] || "").split("#"), only = this.getAttribute("client") == "only";
    const p = this._i = (async () => {
      if (this.hasAttribute("framework")) { // React/Preact/Vue/Solid bundle (cli fwbundle): default(el, props, slots) mounts and returns the unmount function
        const sl = fwSlots(this);
        const m = await import(this.getAttribute("component-url")), run = t => (t = JSON.parse(t || "{}"), this.u?.(), this.u = m.default(this, this.hasAttribute("tagged") ? reviveObject(t) : t, sl));
        run(this.getAttribute("props"));
        this.setAttribute("hydrated", "");
        emit(this, "hydrated");
        return { props: run, stop: () => { this.u?.(); this.u = 0 } };
      }
      if (!url) throw Error("no wasm url for island " + name);
      const m = await (mods[url] ||= compile(url).catch(e => (delete mods[url], Promise.reject(e))));
      const i = await boot(this, m, +only, k);
      if (this._i != p) return i.stop(); // unmounted while loading
      this.setAttribute("hydrated", "");
      emit(this, "hydrated");
      return i;
    })();
    p.catch(e => { if (this._i == p) this._i = 0; fail(this, e) });
    return p;
  }
  unmount() {
    const p = this._i; this._i = 0;
    if (!p) return;
    this.removeAttribute("hydrated");
    p.then(i => i && (i.stop(), emit(this, "unmount"))).catch(() => { });
  }
}
// Astro's prop encoding for `tagged` framework islands (@astrojs/runtime serialize.js / astro-island.js): each value is
// [type, value]; plain JSON props (no `tagged`) are passed as they are.
const propTypes = [v => reviveObject(v), v => v.map(reviveTuple), v => new RegExp(v), v => new Date(v), v => new Map(v.map(reviveTuple)),
  v => new Set(v.map(reviveTuple)), v => BigInt(v), v => new URL(v), v => new Uint8Array(v), v => new Uint16Array(v), v => new Uint32Array(v),
  v => Number.POSITIVE_INFINITY * v];
const reviveTuple = ([t, v]) => propTypes[t]?.(v);
const reviveObject = o => typeof o != "object" || o === null ? o : Object.fromEntries(Object.entries(o).map(([k, v]) => [k, reviveTuple(v)]));
// slots like astro-island: <template data-astro-template="name"> children (removed), then rendered <astro-slot name>, of this island only
const fwSlots = el => {
  const slots = {}, mine = q => [...el.querySelectorAll(q)].filter(t => t.closest("bloodstro-island") == el);
  for (const t of mine("template[data-astro-template]")) { slots[t.getAttribute("data-astro-template") || "default"] = t.innerHTML; t.remove() }
  for (const t of mine("astro-slot")) slots[t.getAttribute("name") || "default"] = t.innerHTML;
  // Astro's island styles for the <astro-slot> wrappers the bundle renders (once per document)
  if (Object.keys(slots).length && !globalThis.__bsS) {
    globalThis.__bsS = 1;
    document.head.append(Object.assign(document.createElement("style"), { textContent: "astro-slot{display:contents}" }));
  }
  return slots;
};
customElements.get("bloodstro-island") || customElements.define("bloodstro-island", Island);
