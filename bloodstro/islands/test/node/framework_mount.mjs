// Node test (jsdom, no browser) of framework islands in a built site: the page's own island loader runs against the built
// HTML, so `client:load` islands hydrate the server-rendered markup and `client:only` islands mount from nothing, then each
// island's button is clicked and its text read. The same checks the Chromium case of conformance build_frameworks makes.
// jsdom runs no ES modules, so this harness is the module loader: every `<script type=module src>` of the page and every
// `import()` of the loader is served from the dist directory by a node resolve hook (`/_bs/x.js` -> dist/_bs/x.js), with
// jsdom's window properties installed as node globals (react-dom, preact, vue and solid look at `document`).
// usage: node framework_mount.mjs <dist> <expected.json>   (jsdom from $JSDOM_DIR/node_modules)
//   expected.json: {"ids": {"r3": ["react 3", "react 4"], ...}, "only": ["r7", "v", "s"]}: [text before the click is not
//   checked for client:only islands (nothing server-rendered: the element is empty), text after one click]
import fs from "node:fs";
import path from "node:path";
import module from "node:module";
import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";

const dist = path.resolve(process.argv[2] || "");
const exp = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));
const require = createRequire(path.join(process.env.JSDOM_DIR || process.cwd(), "x.js"));
const { JSDOM, VirtualConsole } = require("jsdom");
let failed = 0;
const ok = (c, m) => { if (!c) { failed++; console.error("FAIL", m) } else console.log("ok  ", m) };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const until = async (f, ms = 5000) => { for (let t = 0; t < ms; t += 20) { if (f()) return true; await sleep(20) } return false };

// resolve hook: absolute URL paths of the page are files of the dist directory
const hook = `export async function resolve(s, c, next) { if (s.startsWith("/_bs/") || s.startsWith("/_astro/")) return { url: ${JSON.stringify(pathToFileURL(dist).href)} + s, shortCircuit: true }; return next(s, c) }`;
module.register("data:text/javascript," + encodeURIComponent(hook));

const errors = [], vc = new VirtualConsole();
vc.on("jsdomError", (e) => { if (!/not implemented/i.test(e.message)) errors.push(e.message) });
vc.on("error", (...a) => errors.push(a.join(" ")));
vc.on("warn", (...a) => errors.push("warn " + a.join(" ")));
const html = fs.readFileSync(path.join(dist, "index.html"), "utf8");
const dom = new JSDOM(html, { url: "http://t/", runScripts: "outside-only", pretendToBeVisual: true, virtualConsole: vc });
const w = dom.window;
// the server HTML before any script ran
const before = Object.fromEntries([...w.document.querySelectorAll("bloodstro-island")].map((e) => [e.querySelector("button")?.id || e.getAttribute("component"), e.textContent]));
for (const k of Object.getOwnPropertyNames(w)) {
  if (k in globalThis && !["document", "navigator", "location", "history", "Event", "EventTarget", "Node"].includes(k)) continue;
  try { Object.defineProperty(globalThis, k, { value: w[k], configurable: true, writable: true }) } catch { }
}
globalThis.window = w;
globalThis.self = w;
w.matchMedia ||= () => ({ matches: false, addEventListener() {} });
w.IntersectionObserver ||= class { observe() {} disconnect() {} };
globalThis.requestAnimationFrame = w.requestAnimationFrame.bind(w);
globalThis.console.error = ((e) => (...a) => { errors.push(a.join(" ")); e(...a) })(console.error);
globalThis.console.warn = ((e) => (...a) => { errors.push("warn " + a.join(" ")); e(...a) })(console.warn);

for (const s of w.document.querySelectorAll("script[type=module][src]")) await import(s.getAttribute("src"));
const islands = [...w.document.querySelectorAll("bloodstro-island")];
ok(islands.length === exp.count, `the page has ${exp.count} framework islands (${islands.length})`);
ok(await until(() => w.document.querySelectorAll("bloodstro-island[hydrated]").length === exp.count), "every island hydrates or mounts through the page loader");
await sleep(100);
for (const [id, want] of Object.entries(exp.ids)) {
  const b = w.document.getElementById(id);
  ok(!!b, `#${id} is in the document`);
  if (!b) continue;
  const isOnly = exp.only.includes(id);
  if (!isOnly) { const bw = (exp.before && id in exp.before) ? exp.before[id] : want[0]; ok(before[id] === bw, `#${id} is server-rendered before any script ("${before[id]}")`); }
  else ok(!(id in before) || before[id] === "", `#${id} (client:only) has no server-rendered markup`);
  ok(b.textContent === want[0], `#${id} shows "${want[0]}" after hydration/mount ("${b.textContent}")`);
  b.dispatchEvent(new w.MouseEvent("click", { bubbles: true, cancelable: true }));
  ok(await until(() => w.document.getElementById(id)?.textContent === want[1]), `#${id} shows "${want[1]}" after one click ("${w.document.getElementById(id)?.textContent}")`);
}
for (const [sel, text] of Object.entries(exp.slots || {})) {
  ok(w.document.querySelector(sel)?.textContent === text, `slot ${sel} contains "${text}" ("${w.document.querySelector(sel)?.textContent}")`);
}
ok(errors.length === 0, "no hydration or page errors: " + errors.join(" | ").slice(0, 400));
process.exit(failed ? 1 : 0);
