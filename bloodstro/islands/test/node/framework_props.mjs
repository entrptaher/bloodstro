// Node test of a framework island (React/Preact/Vue/Solid bundle) without a browser: the loader revives props written in
// Astro's tagged encoding (Date, Map, Set, BigInt, URL, RegExp, typed arrays, Infinity, nested objects and arrays) and
// passes the island's slots (<template data-astro-template> and <astro-slot>, not those of a nested island) as the third
// argument of the bundle's default export. The tagged props are produced by Astro's own serializeProps when ASTRO_SERIALIZE
// names @astrojs/runtime's serialize.js, else by the literal below (the same text).
// usage: node framework_props.mjs LOADER [ASTRO_SERIALIZE]
import { pathToFileURL } from "node:url";
const [, , loaderPath, astroSerialize] = process.argv;
const value = {
  when: new Date("2026-12-24T10:00:00.000Z"), tags: new Map([["a", 1], ["b", new Set(["x"])]]), seen: new Set([1, 2]),
  big: 12345678901234567890n, home: new URL("https://example.com/a?b=1"), re: /a+b/, bytes: new Uint8Array([1, 2, 255]),
  far: -Infinity, nested: { list: [new Date(0), "s", 3], deep: { ok: true } }, title: "t", none: null,
};
const tagged = astroSerialize ? (await import(pathToFileURL(astroSerialize).href)).serializeProps(value, {})
  : '{"when":[3,"2026-12-24T10:00:00.000Z"],"tags":[4,[[1,[[0,"a"],[0,1]]],[1,[[0,"b"],[5,[[0,"x"]]]]]]],"seen":[5,[[0,1],[0,2]]],"big":[6,"12345678901234567890"],"home":[7,"https://example.com/a?b=1"],"re":[2,"a+b"],"bytes":[8,[1,2,255]],"far":[11,-1],"nested":[0,{"list":[1,[[3,"1970-01-01T00:00:00.000Z"],[0,"s"],[0,3]]],"deep":[0,{"ok":[0,true]}]}],"title":[0,"t"],"none":[0,null]}';

let island;
class Node_ {
  constructor(tag, attrs = {}, html = "", owner = null) { this.localName = tag; this.attrs = attrs; this.innerHTML = html; this.owner = owner; this.removed = false; this.isConnected = true }
  getAttribute(k) { return k in this.attrs ? this.attrs[k] : null } setAttribute(k, v) { this.attrs[k] = String(v) } hasAttribute(k) { return k in this.attrs }
  removeAttribute(k) { delete this.attrs[k] } addEventListener() {} dispatchEvent() {} closest() { return this.owner ?? island } remove() { this.removed = true }
  querySelectorAll(q) { return (this.kids || []).filter(c => !c.removed && (q.startsWith("template") ? c.localName == "template" : c.localName == q)) }
}
const nested = new Node_("bloodstro-island");
globalThis.HTMLElement = class extends Node_ { constructor() { super("bloodstro-island") } };
const styles = [];
globalThis.document = { documentElement: new Node_("html"), body: new Node_("body"), getElementById: () => ({ textContent: "{}" }),
  head: { append: e => styles.push(e.textContent) }, createElement: t => new Node_(t) };
globalThis.addEventListener = () => {};
globalThis.CustomEvent ??= class { constructor(t, o) { this.type = t; this.detail = o?.detail } };
globalThis.matchMedia = () => ({ matches: false, addEventListener() {} });
globalThis.customElements = { get: () => globalThis.IslandClass, define: (n, C) => { globalThis.IslandClass = C } };
await import(loaderPath);
const comp = "data:text/javascript," + encodeURIComponent("export default (el, props, slots) => { globalThis.got.push([props, slots]); return () => globalThis.got.push('unmount') }");
globalThis.got = [];
const mk = (attrs) => {
  const el = new IslandClass(); el.attrs = Object.assign({ client: "load", framework: "react", component: "C", "component-url": comp }, attrs);
  return el;
};
// tagged island with slots
island = mk({ props: tagged, tagged: "" });
const tplDefault = new Node_("template", { "data-astro-template": "" }, "<b>kid</b>"), tplNamed = new Node_("template", { "data-astro-template": "footer" }, "<i>f</i>");
const slotNamed = new Node_("astro-slot", { name: "aside" }, "<p>a</p>"), foreign = new Node_("astro-slot", {}, "<p>nested</p>", nested);
island.kids = [tplDefault, tplNamed, slotNamed, foreign];
island.connectedCallback();
for (let i = 0; i < 50 && !island.hasAttribute("hydrated"); i++) await new Promise(r => setTimeout(r, 10));
const [p, slots] = got[0] || [{}, {}];
const fails = [];
const check = (name, ok) => ok || fails.push(name);
check("Date", p.when instanceof Date && p.when.toISOString() === "2026-12-24T10:00:00.000Z");
check("Map", p.tags instanceof Map && p.tags.get("a") === 1 && p.tags.get("b") instanceof Set && p.tags.get("b").has("x"));
check("Set", p.seen instanceof Set && p.seen.has(1) && p.seen.has(2) && p.seen.size === 2);
check("BigInt", p.big === 12345678901234567890n);
check("URL", p.home instanceof URL && p.home.searchParams.get("b") === "1");
check("RegExp", p.re instanceof RegExp && p.re.test("aab"));
check("Uint8Array", p.bytes instanceof Uint8Array && p.bytes[2] === 255);
check("Infinity", p.far === -Infinity);
check("nested", Array.isArray(p.nested?.list) && p.nested.list[0] instanceof Date && p.nested.list[1] === "s" && p.nested.deep.ok === true);
check("plain", p.title === "t" && p.none === null);
check("slots", slots.default === "<b>kid</b>" && slots.footer === "<i>f</i>" && slots.aside === "<p>a</p>" && Object.keys(slots).length === 3);
check("templates removed", tplDefault.removed && tplNamed.removed && !slotNamed.removed && !foreign.removed);
// plain JSON props (no `tagged`) are passed as they are
island = mk({ props: '{"a":[3,"x"],"n":2}' });
island.kids = [];
island.connectedCallback();
for (let i = 0; i < 50 && !island.hasAttribute("hydrated"); i++) await new Promise(r => setTimeout(r, 10));
const [q, s2] = got[1] || [{}, null];
check("slot style once", styles.length === 1 && styles[0] === "astro-slot{display:contents}");
check("untagged", Array.isArray(q.a) && q.a[0] === 3 && q.n === 2 && s2 && Object.keys(s2).length === 0);
console.log(JSON.stringify({ fails, props: Object.keys(p), slots }));
process.exit(fails.length ? 1 : 0);
