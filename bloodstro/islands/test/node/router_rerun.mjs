// Node test (jsdom, no browser) of the client router over a built demo: navigating to a page whose bs-page.<hash>.js
// differs from the current page's must re-run the page's loader (islands hydrate, the guarded router starts once) and
// the page's own script (/search). jsdom runs no ES modules, so the harness plays the browser's module loader: a
// <script type=module src> that appears in the document is evaluated once per URL, `import(x)` is rewritten to a
// harness import of the same kind, and fetch is served from the dist directory.
// usage: node router_rerun.mjs <demo dist>      (jsdom comes from $JSDOM_DIR/node_modules, see router_rerun.sh)
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
const dist = path.resolve(process.argv[2] || "");
const require = createRequire(path.join(process.env.JSDOM_DIR || process.cwd(), "x.js"));
const { JSDOM, VirtualConsole } = require("jsdom");
let failed = 0;
const ok = (c, m) => { if (!c) { failed++; console.error("FAIL", m) } else console.log("ok  ", m) };
const file = (u) => { const p = new URL(u, "http://t").pathname; for (const f of [p, p + "/index.html", p.replace(/\/$/, "") + ".html"]) { const q = path.join(dist, f); if (fs.existsSync(q) && fs.statSync(q).isFile()) return q } return null };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const until = async (f, ms = 3000) => { for (let t = 0; t < ms; t += 20) { if (f()) return true; await sleep(20) } return false };

const html0 = fs.readFileSync(file("/about"), "utf8");
const errors = [], vc = new VirtualConsole();
vc.on("jsdomError", (e) => { if (!/not implemented/i.test(e.message)) errors.push(e.message) });
vc.on("error", (...a) => errors.push(a.join(" ")));
const dom = new JSDOM(html0, { url: "http://t/about", runScripts: "outside-only", pretendToBeVisual: true, virtualConsole: vc });
const w = dom.window;
const ran = new Map(); // url -> times evaluated
let routerStarts = 0;
w.TextEncoder = TextEncoder; w.TextDecoder = TextDecoder;
w.scrollTo = () => {};
w.IntersectionObserver = class { constructor(cb) { this.cb = cb } observe(t) { setTimeout(() => this.cb([{ isIntersecting: true, target: t }]), 0) } disconnect() {} };
w.matchMedia = () => ({ matches: false, addEventListener() {} });
w.fetch = async (u) => {
  const f = file(new URL(u, w.location.href).pathname);
  if (!f) return { ok: false, status: 404, url: u, headers: { get: () => "" }, text: async () => "", arrayBuffer: async () => new ArrayBuffer(0) };
  const buf = fs.readFileSync(f), html = f.endsWith(".html");
  return { ok: true, status: 200, url: new URL(u, w.location.href).href, headers: { get: () => (html ? "text/html" : "application/octet-stream") },
    text: async () => buf.toString("utf8"), json: async () => JSON.parse(buf.toString("utf8")), arrayBuffer: async () => buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.length) };
};
const mod = async (u) => { // a module script: evaluated once per URL
  const url = new URL(u, w.location.href).pathname;
  ran.set(url, (ran.get(url) || 0) + 1);
  if (ran.get(url) > 1) return {};
  const src = fs.readFileSync(file(url), "utf8").replace(/\bimport\(/g, "__imp(");
  w.__imp = (x) => mod(x);
  const ex = {};
  try { w.eval("(()=>{" + src.replace(/^export default/m, "__ex.default=") + "\n})()"); } catch (e) { errors.push(url + ": " + e.message) }
  return ex;
};
w.__ex = {};
// play the browser's module loading for every module script that enters the document
const seen = new Set();
const scan = () => { for (const s of w.document.querySelectorAll("script[type=module][src]")) { const k = s.getAttribute("src"); if (seen.has(s)) continue; seen.add(s); mod(k) } };
new w.MutationObserver(scan).observe(w.document, { childList: true, subtree: true });
const addL = w.EventTarget.prototype.addEventListener;
let popstate = 0;
w.addEventListener = function (t, ...r) { if (t == "popstate") popstate++; return addL.call(this, t, ...r) };
scan();

const pageFile = () => [...w.document.querySelectorAll("script[type=module][src]")].map((s) => s.getAttribute("src")).filter((s) => /bs-page|bs-router/.test(s));
const hydrated = (name) => w.document.querySelectorAll(`bloodstro-island[component=${name}][hydrated]`).length;
const nav = async (href) => { const a = w.document.createElement("a"); a.href = href; w.document.body.append(a); a.click(); await until(() => w.location.pathname === new URL(href, "http://t").pathname); await sleep(150) };
const click = (sel) => w.document.querySelector(sel).dispatchEvent(new w.MouseEvent("click", { bubbles: true, cancelable: true }));

// 1. /about: its own bs-page file starts the router and hydrates the islands
const about = pageFile();
ok(about.length === 1 && /bs-page\./.test(about[0]), "/about links exactly one bs-page file: " + about);
ok(await until(() => hydrated("Counter") === 1), "/about: Counter hydrates");
const c0 = w.document.querySelector("bloodstro-island[component=Counter] [data-bs=count]").textContent;
click("bloodstro-island[component=Counter] [data-bs=inc]"); await sleep(50);
ok(w.document.querySelector("bloodstro-island[component=Counter] [data-bs=count]").textContent == String(+c0 + 1), "/about: Counter increments");

// 2. /blog (router-only page) then /directives (another bs-page file): its islands hydrate after the navigation
await nav("/blog");
ok(w.location.pathname === "/blog" && w.document.querySelector("h1"), "navigated to /blog through the router (no reload)");
await nav("/directives");
const dir = pageFile();
ok(dir.length === 1 && dir[0] !== about[0], "/directives links another bs-page file than /about: " + dir[0] + " vs " + about[0]);
ok(await until(() => hydrated("Counter") >= 3), "/directives: the Counters hydrate after a router navigation (" + hydrated("Counter") + ")");
ok(await until(() => hydrated("ThemeToggle") === 1), "/directives: ThemeToggle hydrates");
const first = w.document.querySelector("#d-load bloodstro-island [data-bs=count]");
const n0 = +first.textContent;
click("#d-load bloodstro-island [data-bs=inc]"); await sleep(50);
ok(+w.document.querySelector("#d-load bloodstro-island [data-bs=count]").textContent === n0 + 1, "/directives: a Counter works after the navigation");
ok(popstate === 1, "the router started once (popstate listeners: " + popstate + ")");
click("#d-theme bloodstro-island [data-bs=btn]"); await sleep(50);
ok(["light", "dark"].includes(w.document.documentElement.dataset.theme), "/directives: ThemeToggle sets data-theme");

// 3. /search: the page script defines <site-search>, the filter works, also after leaving and coming back
const search = async (label) => {
  const input = w.document.querySelector("[data-bs=q]");
  ok(!!input, label + ": search field present");
  ok(await until(() => w.document.querySelector("site-search")?.onkey), label + ": <site-search> connected");
  await sleep(500); // the index is fetched when idle
  input.value = "Mdx"; input.dispatchEvent(new w.Event("input", { bubbles: true }));
  const lis = [...w.document.querySelectorAll("[data-bs=results] li")];
  ok(lis.length > 0 && lis.every((l) => l.querySelector("a").getAttribute("href").startsWith("/blog/") && l.textContent.includes(" - ")), label + ": 'Mdx' lists " + lis.length + " posts as links");
  input.value = "zzzzqqq"; input.dispatchEvent(new w.Event("input", { bubbles: true }));
  ok(w.document.querySelectorAll("[data-bs=results] li").length === 0, label + ": no match lists nothing");
  input.value = "";
  w.document.body.dispatchEvent(new w.KeyboardEvent("keydown", { key: "/", bubbles: true, cancelable: true }));
  ok(w.document.activeElement === input && input.value === "", label + ": '/' focuses the field and does not type");
  input.value = ""; input.dispatchEvent(new w.Event("input", { bubbles: true }));
};
await nav("/search");
const sdoc = fs.readFileSync(file("/search"), "utf8");
const smods = [...sdoc.matchAll(/<script type="module" src="([^"]+)"/g)].map((m) => m[1]);
ok(smods.length === 1 && /bs-page/.test(smods[0]) && /site-search/.test(fs.readFileSync(file(smods[0]), "utf8")) && !/bloodstro-island|\.wasm/.test(sdoc), "/search ships ONE file with the router and its page script, no island, no wasm: " + smods);
ok(smods.every((m) => ran.get(m) >= 1), "/search: its scripts ran after the router navigation");
await search("/search (first visit)");
await nav("/blog");
await nav("/search");
await search("/search (second visit)");
await nav("/about");
ok(await until(() => hydrated("Counter") === 1), "back on /about the Counter hydrates again");
ok(errors.length === 0, "no script errors" + (errors.length ? ": " + errors.slice(0, 3).join(" | ") : ""));
console.log(failed ? failed + " FAILED" : "router re-run: all ok");
dom.window.close();
process.exit(failed ? 1 : 0);
