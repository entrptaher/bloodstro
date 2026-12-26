// Oracle: Astro 7.5.3's own route parser, comparator and Router decide which route serves each path.
// stdin: {"routes":[{"file":"[a]/y.astro","type":"page|endpoint"}], "paths":["/x"]}  stdout: [{"path":..,"file":..,"params":{..}}|null]
import { pathToFileURL } from "node:url";
const root = process.env.ASTRO_DIR ? process.env.ASTRO_DIR + "/node_modules/astro/dist/core/routing/" : new URL("../../../astro-compare/node_modules/astro/dist/core/routing/", import.meta.url).pathname;
const { parseRoute } = await import(pathToFileURL(root + "parse-route.js"));
const { Router } = await import(pathToFileURL(root + "router.js"));
let input = "";
for await (const c of process.stdin) input += c;
const { routes, paths } = JSON.parse(input);
const opts = { config: { base: "/", trailingSlash: "ignore" } };
const parsed = routes.map((r) => parseRoute(r.file, opts, { component: r.file, type: r.type, prerender: false }));
const router = new Router(parsed, { base: "/", buildFormat: "directory", trailingSlash: "ignore" });
const out = paths.map((p) => {
	const m = router.match(p);
	if (m.type !== "match") return null;
	const params = {};
	for (const [k, v] of Object.entries(m.params)) params[k] = v === undefined ? "" : v;
	return { path: p, file: m.route.component, params };
});
console.log(JSON.stringify(out));
