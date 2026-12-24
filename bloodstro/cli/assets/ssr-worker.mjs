// bloodstro SSR worker for UI framework islands (optional; started by `bloodstro build` when a prerendered page has
// a framework island with a server-rendering directive). Protocol: one JSON object per line on stdin,
// {"id": n, "bundle": "/abs/path/x.ssr.mjs", "props": {...}}; one JSON line per request on stdout,
// {"id": n, "html": "..."} or {"id": n, "error": "..."}. The bundle's default export renders props to an HTML string
// (react-dom/server renderToString, preact-render-to-string, vue/server-renderer), possibly async.
import { createInterface } from "node:readline";
import { pathToFileURL } from "node:url";

const mods = new Map();
// Astro's tagged props (@astrojs/runtime astro-island.js propTypes), for islands with `tagged`
const T = [v => O(v), v => v.map(V), v => new RegExp(v), v => new Date(v), v => new Map(v.map(V)), v => new Set(v.map(V)), v => BigInt(v),
  v => new URL(v), v => new Uint8Array(v), v => new Uint16Array(v), v => new Uint32Array(v), v => Number.POSITIVE_INFINITY * v];
const V = ([t, v]) => T[t]?.(v), O = o => typeof o != "object" || o === null ? o : Object.fromEntries(Object.entries(o).map(([k, v]) => [k, V(v)]));
// slots from the island's `<template data-astro-template="name">` children (codegen), nested templates kept whole
function slotsOf(inner) {
  const slots = {}, open = /<template data-astro-template(?:="([^"]*)")?>/g;
  let m;
  while ((m = open.exec(inner || ""))) {
    let depth = 1, i = open.lastIndex;
    const tag = /<template\b|<\/template>/g;
    tag.lastIndex = i;
    let t;
    while (depth && (t = tag.exec(inner))) depth += t[0] == "</template>" ? -1 : 1;
    const end = t ? t.index : inner.length;
    slots[m[1] || "default"] = inner.slice(i, end);
    open.lastIndex = t ? tag.lastIndex : inner.length;
  }
  return slots;
}
// Astro (render/component.js): after the component's HTML, a template for each slot it did not render as <astro-slot>
const unrendered = (html, slots) => Object.keys(slots).filter(k => !html.includes(k == "default" ? "<astro-slot>" : `<astro-slot name="${esc(k)}">`))
  .map(k => `<template data-astro-template${k == "default" ? "" : `="${esc(k)}"`}>${slots[k]}</template>`).join("");
const esc = s => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");
const rl = createInterface({ input: process.stdin, crlfDelay: Infinity });
for await (const line of rl) {
  if (!line.trim()) continue;
  let req;
  try { req = JSON.parse(line); } catch (e) { process.stdout.write(JSON.stringify({ id: -1, html: "", error: "bad request: " + e.message }) + "\n"); continue; }
  try {
    if (!mods.has(req.bundle)) mods.set(req.bundle, await import(pathToFileURL(req.bundle).href));
    const slots = slotsOf(req.inner), out = String(await mods.get(req.bundle).default(req.tagged ? O(req.props || {}) : req.props || {}, slots));
    const html = out + unrendered(out, slots);
    process.stdout.write(JSON.stringify({ id: req.id, html: String(html), error: "" }) + "\n");
  } catch (e) {
    process.stdout.write(JSON.stringify({ id: req.id, html: "", error: String(e && e.stack || e) }) + "\n");
  }
}
