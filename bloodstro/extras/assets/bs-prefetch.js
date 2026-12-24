// Bloodstro link prefetch (Astro `prefetch` equivalent).
//
// Strategies per link: data-bs-prefetch="tap|hover|viewport|load" ("false" opts out). Default strategy for
// links without the attribute comes from <meta name="bs-prefetch" content="hover"> and applies only when
// <meta name="bs-prefetch-all"> exists. Nothing is fetched when Save-Data is on or the connection is
// slow-2g/2g, unless bsPrefetch(url, {force:true}) is called. Same-origin http(s) only; each URL once.
// With the bloodstro router present the response is kept in window.__bsPF so the next navigation reuses it,
// otherwise <link rel=prefetch> is used. With <meta name="bs-prefetch-prerender"> (Astro experimental.clientPrerender) and
// a browser that supports it, a <script type="speculationrules"> asks the browser to prerender and prefetch the URL instead,
// unless the page already has document rules. Programmatic (Astro prefetch()): window.bsPrefetch(url,
// {ignoreSlowConnection, eagerness}); eagerness ("immediate" by default) goes into the speculation rules; `force` is the old
// name of ignoreSlowConnection.
const D = document, W = window, L = location
const meta = (n) => { const m = D.querySelector(`meta[name=${n}]`); return m ? m.content : null }
const slow = () => {
  const c = navigator.connection
  return !!c && (c.saveData || /2g/.test(c.effectiveType || ""))
}
const done = new Set()
const queue = []
let active = 0

function pump() {
  while (active < 3 && queue.length) {
    active++
    queue.shift()().finally(() => { active--; pump() })
  }
}

function fetchIt(href) {
  if (W.bsNavigate) {
    const p = fetch(href, { priority: "low", headers: { "x-bs-router": "1", "x-bs-prefetch": "1" } }).then(async (r) => {
      if (!/html/.test(r.headers.get("content-type") || "")) throw 0
      return [r.url, await r.text()]
    })
    ;(W.__bsPF = W.__bsPF || new Map()).set(href, p)
    p.catch(() => { done.delete(href); W.__bsPF.delete(href) })
    return p.catch(() => 0)
  }
  const l = D.createElement("link")
  l.rel = "prefetch"
  l.href = href
  D.head.append(l)
  return new Promise((r) => { l.onload = l.onerror = r; setTimeout(r, 4000) })
}

function prefetch(url, o = {}) {
  let u
  try { u = new URL(url, L.href) } catch (e) { return false }
  if (!/^https?:$/.test(u.protocol) || u.origin != L.origin) return false
  u.hash = ""
  if (u.href == L.href.split("#")[0] || done.has(u.href)) return false
  if (!o.force && !o.ignoreSlowConnection && slow()) return false
  if (!navigator.onLine) return false
  done.add(u.href)
  if (meta("bs-prefetch-prerender") != null && HTMLScriptElement.supports && HTMLScriptElement.supports("speculationrules") && !staticRules()) {
    const s = D.createElement("script")
    s.type = "speculationrules"
    const e = o.eagerness || "immediate"
    s.textContent = JSON.stringify({ prerender: [{ source: "list", urls: [u.href], eagerness: e }], prefetch: [{ source: "list", urls: [u.href], eagerness: e }] })
    D.head.append(s)
    return true
  }
  queue.push(() => fetchIt(u.href))
  pump()
  return true
}

// a page with its own document-wide rules (`"source": "document"`) keeps them alone (Astro hasStaticSpeculationRules)
let hasDocRules
const staticRules = () => {
  if (hasDocRules === undefined) hasDocRules = [...D.querySelectorAll('script[type="speculationrules"]')].some((el) => {
    try {
      const r = JSON.parse(el.textContent || "")
      return [...(r.prerender || []), ...(r.prefetch || [])].some((x) => x.source == "document")
    } catch (e) { return false }
  })
  return hasDocRules
}

const mode = (a) => {
  const v = a.getAttribute("data-bs-prefetch")
  if (v == "false" || a.target == "_blank" || a.hasAttribute("download")) return null
  if (v) return v
  // an empty attribute uses the default strategy even without prefetch-all (Astro elMatchesStrategy)
  if (v === "") return meta("bs-prefetch") || "hover"
  return meta("bs-prefetch-all") != null ? meta("bs-prefetch") || "hover" : null
}
const link = (e) => e.target.closest && e.target.closest("a[href]")

const timers = new Map()
D.addEventListener("mouseover", (e) => {
  const a = link(e)
  if (!a || mode(a) != "hover" || timers.has(a)) return
  timers.set(a, setTimeout(() => { timers.delete(a); prefetch(a.href) }, 80))
})
D.addEventListener("mouseout", (e) => {
  const a = link(e)
  if (a && timers.has(a)) { clearTimeout(timers.get(a)); timers.delete(a) }
})
D.addEventListener("focusin", (e) => {
  const a = link(e)
  if (a && mode(a) == "hover") prefetch(a.href)
})
// tap prefetches even on a slow connection, and on a slow connection every link with a strategy falls back to tap
// (Astro initTapStrategy / elMatchesStrategy)
const tap = (e) => {
  const a = link(e)
  const m = a && mode(a)
  if (m && (m == "tap" || m == "hover" || slow())) prefetch(a.href, { ignoreSlowConnection: true })
}
D.addEventListener("pointerdown", tap)
D.addEventListener("touchstart", tap, { passive: true })

const io = "IntersectionObserver" in W && new IntersectionObserver((es) => {
  for (const e of es) {
    const a = e.target
    if (e.isIntersecting) timers.set(a, setTimeout(() => { io.unobserve(a); prefetch(a.href) }, 300))
    else if (timers.has(a)) { clearTimeout(timers.get(a)); timers.delete(a) }
  }
})
function scan() {
  for (const a of D.querySelectorAll("a[href]")) {
    const m = mode(a)
    if (m == "viewport" && io) io.observe(a)
    else if (m == "load") prefetch(a.href)
  }
}
D.addEventListener("bs:page-load", scan)
D.readyState == "loading" ? D.addEventListener("DOMContentLoaded", scan) : scan()
W.bsPrefetch = prefetch
