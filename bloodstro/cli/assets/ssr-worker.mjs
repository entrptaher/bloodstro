// bloodstro SSR worker for UI framework islands (optional; started by `bloodstro build` when a prerendered page has
// a framework island with a server-rendering directive). Protocol: one JSON object per line on stdin,
// {"id": n, "bundle": "/abs/path/x.ssr.mjs", "props": {...}}; one JSON line per request on stdout,
// {"id": n, "html": "..."} or {"id": n, "error": "..."}. The bundle's default export renders props to an HTML string
// (react-dom/server renderToString, preact-render-to-string, vue/server-renderer), possibly async.
import { createInterface } from "node:readline";
import { pathToFileURL } from "node:url";

const mods = new Map();
const rl = createInterface({ input: process.stdin, crlfDelay: Infinity });
for await (const line of rl) {
  if (!line.trim()) continue;
  let req;
  try { req = JSON.parse(line); } catch (e) { process.stdout.write(JSON.stringify({ id: -1, html: "", error: "bad request: " + e.message }) + "\n"); continue; }
  try {
    if (!mods.has(req.bundle)) mods.set(req.bundle, await import(pathToFileURL(req.bundle).href));
    const html = await mods.get(req.bundle).default(req.props || {});
    process.stdout.write(JSON.stringify({ id: req.id, html: String(html), error: "" }) + "\n");
  } catch (e) {
    process.stdout.write(JSON.stringify({ id: req.id, html: "", error: String(e && e.stack || e) }) + "\n");
  }
}
