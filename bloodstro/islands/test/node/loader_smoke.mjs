// Node test of the lean loader without a browser (the browser test phase: browsers run only in the final visual phase): a fake
// DOM, the demo's real ThemeToggle wasm, two clicks. The second click only works when the loader sends the island's
// history and the module replays it (ABI 3, islands/client/island.blood dispatch). usage: node loader_smoke.mjs LOADER WASM
import fs from "node:fs";
import { pathToFileURL } from "node:url";
const [, , loaderPath, wasmPath, frag = ""] = process.argv;  // frag "#2": the island is export 2 of a page module
const els = new Map();
class Node_ { constructor(tag) { this.tag = tag; this.attrs = {}; this.children = []; this.listeners = {}; this.textContent = ""; this.dataset = {}; this.classList = { toggle: () => {} } }
  getAttribute(k) { return k in this.attrs ? this.attrs[k] : null } setAttribute(k, v) { this.attrs[k] = String(v) } hasAttribute(k) { return k in this.attrs } removeAttribute(k) { delete this.attrs[k] }
  addEventListener(t, f) { (this.listeners[t] ||= []).push(f) } querySelectorAll(q) { const m = /\[data-bs="(.*)"\]/.exec(q); return m ? this.children.filter(c => c.attrs["data-bs"] === m[1]) : [] }
  closest() { return island } append(...c) { this.children.push(...c) } insertBefore(c) { this.children.push(c) } remove() {} replaceChildren() {} focus() {} scrollIntoView() {} }
const btn = new Node_("button"); btn.attrs["data-bs"] = "btn"; btn.textContent = "Theme";
let island;
globalThis.HTMLElement = class extends Node_ { constructor() { super("bloodstro-island") } };
globalThis.document = { documentElement: new Node_("html"), body: new Node_("body"), getElementById: () => ({ textContent: JSON.stringify(Object.assign({ ThemeToggle: "theme.wasm" + frag }, process.env.LATE ? { __loader: pathToFileURL(process.env.LATE).href } : {})) }), createElement: t => new Node_(t), createTextNode: t => new Node_("#text") };
globalThis.localStorage = { s: {}, getItem(k) { return this.s[k] ?? null }, setItem(k, v) { this.s[k] = v } };
globalThis.matchMedia = () => ({ matches: false, addEventListener() {} });
globalThis.addEventListener = () => {};
globalThis.fetch = async () => ({ arrayBuffer: async () => fs.readFileSync(wasmPath) });
globalThis.customElements = { get: () => globalThis.IslandClass, define: (n, C) => { if (globalThis.IslandClass) throw Error("defined twice"); globalThis.IslandClass = C } };
// FIRST (optional, env): a loader loaded before, e.g. a page loader without the ops this island needs; the client router
// keeps its element class, and the second loader must still contribute its op table.
// LATE (optional, env): the page's own loader, named by the manifest (`__loader`) but not loaded yet, as after a
// client-router swap; the first loader must import it before the island runs.
if (process.env.FIRST) await import(process.env.FIRST);
if (!process.env.LATE) await import(loaderPath);
island = new IslandClass(); island.attrs = { client: "load", component: "ThemeToggle", props: "{}" }; island.children = [btn];
island.connectedCallback();
for (let i = 0; i < 50 && !island.hasAttribute("hydrated"); i++) await new Promise(r => setTimeout(r, 20));
await new Promise(r => setTimeout(r, 50));
const before = document.documentElement.attrs["data-theme"];
for (const f of btn.listeners.click || []) f({ target: btn });
await new Promise(r => setTimeout(r, 20));
const after1 = document.documentElement.attrs["data-theme"];
for (const f of btn.listeners.click || []) f({ target: btn });
await new Promise(r => setTimeout(r, 20));
const after2 = document.documentElement.attrs["data-theme"];
const res = { hydrated: island.hasAttribute("hydrated"), after1, after2, storage: localStorage.s };
console.log(JSON.stringify(res));
process.exit(res.hydrated && after1 === "light" && after2 === "dark" && res.storage.theme === "dark" ? 0 : 1);
