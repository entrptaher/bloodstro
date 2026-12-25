// Bloodstro client router (Astro <ClientRouter /> equivalent): same-origin link/form navigation by fetch,
// <head> merge, <body> swap inside document.startViewTransition (plain swap when unsupported),
// data-bs-persist, script re-run rules, history + scroll restoration, route announcer, lifecycle events.
//
// Opt out per link/form with data-bs-reload. Elements kept across pages: data-bs-persist="id".
// Head elements kept even when the next page lacks them: data-bs-keep. Inline/external classic scripts run
// once per page load unless they carry data-bs-rerun.
// Events on document: bs:before-preparation (cancelable), bs:before-swap (detail.newDocument), bs:after-swap,
// bs:page-load (each detail has from, to, type: push|replace|traverse, info).
// API (Astro navigate()): window.bsNavigate(url, {history: "auto"|"push"|"replace", info, state, formData}).
const D = document, W = window, L = location, H = history
const q = (s, r = D) => [...r.querySelectorAll(s)]
const fire = (n, d, c) => D.dispatchEvent(new CustomEvent("bs:" + n, { detail: d, cancelable: !!c }))
const key = (s) => s.src || s.textContent
const ran = new Set(q("script").map(key))
const bare = (u) => u.split("#")[0]
let ctl, id = 0, cur = bare(L.href), idx = (H.state && H.state.i) || 0
H.scrollRestoration = "manual"
H.replaceState({ ...H.state, i: idx }, "")

// Scripts created by DOMParser never execute, so a fresh copy is made for scripts that should run.
const live = (s) => {
  const n = D.createElement("script")
  for (const a of s.attributes) n.setAttribute(a.name, a.value)
  n.textContent = s.textContent
  return n
}
const fresh = (s) => !ran.has(key(s)) || s.hasAttribute("data-bs-rerun")
// only executable scripts run once; JSON and other data scripts are plain elements (re-added when a page has them)
const exe = (s) => s.localName == "script" && (!s.type || /module|javascript|ecmascript/i.test(s.type))

async function load(url, init) {
  const r = await fetch(url, { ...init, signal: ctl.signal, headers: { "x-bs-router": "1" } })
  if (!/html/.test(r.headers.get("content-type") || "")) throw 0
  return [r.url, await r.text()]
}

async function go(url, o = {}) {
  const n = ++id
  ctl && ctl.abort()
  ctl = new AbortController()
  const d = { from: new URL(L.href), to: new URL(url), type: o.pop ? "traverse" : o.replace ? "replace" : "push", info: o.info }
  if (!fire("before-preparation", d, 1)) return
  let res
  try {
    res = await ((!o.init && W.__bsPF && W.__bsPF.get(url)) || load(url, o.init))
  } catch (e) {
    if (n == id) L.href = url
    return
  }
  if (n != id) return
  const fin = new URL(res[0])
  fin.hash = fin.hash || d.to.hash
  res[0] = fin.href
  const doc = new DOMParser().parseFromString(res[1], "text/html")
  d.newDocument = doc
  fire("before-swap", d)
  // add new head elements first so stylesheets are loaded before the body changes
  const have = new Set(q("head > *").map((e) => e.outerHTML))
  const nh = q("head > *", doc)
  const want = new Set(nh.map((e) => e.outerHTML))
  const waits = []
  for (const e of nh) {
    if (e.localName == "title" || have.has(e.outerHTML)) continue
    if (exe(e)) {
      if (!fresh(e)) continue
      ran.add(key(e))
      D.head.append(live(e))
    } else {
      if (e.rel == "stylesheet") waits.push(new Promise((r) => { e.onload = e.onerror = r; setTimeout(r, 3000) }))
      D.head.append(e)
    }
  }
  await Promise.all(waits)
  if (n != id) return
  const from_i = idx
  const swap = () => {
    if (!o.pop) {
      H.replaceState({ ...H.state, x: W.scrollX, y: W.scrollY }, "")
      H[o.replace ? "replaceState" : "pushState"]({ i: o.replace ? idx : ++idx, ...(o.state === undefined ? {} : { state: o.state }) }, "", res[0])
    } else idx = (H.state && H.state.i) || 0
    cur = bare(res[0])
    for (const e of q("head > *")) if (e.localName != "title" && !want.has(e.outerHTML) && !e.hasAttribute("data-bs-keep")) e.remove()
    D.title = doc.title
    const html = D.documentElement
    for (const a of [...html.attributes]) if (!doc.documentElement.hasAttribute(a.name)) html.removeAttribute(a.name)
    for (const a of doc.documentElement.attributes) html.setAttribute(a.name, a.value)
    // transition:animate="slide" runs backwards when the user goes back (CSS: [data-bs-direction=back])
    html.setAttribute("data-bs-direction", o.pop && idx < from_i ? "back" : "forward")
    for (const p of q("[data-bs-persist]")) {
      const t = q("[data-bs-persist]", doc.body).find((x) => x.dataset.bsPersist == p.dataset.bsPersist)
      if (t) {
        // Astro swapBodyElement: a kept island takes the new page's props (and re-renders) unless it has transition:persist-props
        if (p.hasAttribute("props") && !p.hasAttribute("data-bs-persist-props") && p.getAttribute("props") != t.getAttribute("props")) p.setAttribute("props", t.getAttribute("props"))
        t.replaceWith(p)
      }
    }
    D.body.replaceWith(doc.body)
    for (const s of q("script", D.body)) if (exe(s) && fresh(s)) { ran.add(key(s)); s.replaceWith(live(s)) }
    fire("after-swap", d)
    const h = new URL(res[0]).hash
    const el = h && D.getElementById(decodeURIComponent(h.slice(1)))
    if (el) el.scrollIntoView()
    else W.scrollTo(o.pop && H.state && H.state.x || 0, o.pop && H.state && H.state.y || 0)
    const a = D.createElement("div")
    a.setAttribute("aria-live", "assertive")
    a.setAttribute("aria-atomic", "true")
    a.id = "bs-a"
    a.style.cssText = "position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap"
    D.body.append(a)
    setTimeout(() => (a.textContent = D.title || (D.querySelector("h1") || L).textContent || L.pathname), 60)
    const f = D.querySelector("[autofocus]") || D.body
    f.tabIndex = f.tabIndex < 0 ? -1 : f.tabIndex
    f.focus({ preventScroll: true })
  }
  try {
    if (D.startViewTransition) {
      const t = D.startViewTransition(swap)
      t.finished.finally(() => D.documentElement.removeAttribute("data-bs-direction"))
      await t.updateCallbackDone
    } else {
      swap()
      D.documentElement.removeAttribute("data-bs-direction")
    }
  } catch (e) {
    L.href = res[0]
    return
  }
  fire("page-load", d)
}

D.addEventListener("click", (e) => {
  if (e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return
  const a = e.target.closest && e.target.closest("a[href]")
  if (!a || (a.target && a.target != "_self") || a.hasAttribute("download") || a.hasAttribute("data-bs-reload") || a.rel.includes("external")) return
  const u = new URL(a.href, L.href)
  if (!/^https?:$/.test(u.protocol) || u.origin != L.origin || (u.hash && u.pathname + u.search == L.pathname + L.search)) return
  e.preventDefault()
  go(u.href, u.href == L.href ? { replace: 1 } : {})
})

D.addEventListener("submit", (e) => {
  const f = e.target, s = e.submitter
  const has = (a) => s && s.hasAttribute(a)
  const m = ((has("formmethod") ? s.formMethod : f.method) || "get").toLowerCase()
  const u = new URL(has("formaction") ? s.formAction : f.action, L.href)
  if (e.defaultPrevented || f.hasAttribute("data-bs-reload") || (f.target && f.target != "_self") || m == "dialog" || u.origin != L.origin) return
  e.preventDefault()
  const fd = new FormData(f, s)
  if (m == "get") {
    u.search = new URLSearchParams(fd)
    go(u.href)
  } else go(u.href, { init: { method: "POST", body: fd } })
})

W.addEventListener("popstate", () => {
  if (bare(L.href) != cur) go(L.href, { pop: 1 })
})

W.bsNavigate = (u, o = {}) => {
  const href = new URL(u, L.href).href
  // history: "auto" replaces when the URL does not change, as a link click does
  const replace = o.replace || o.history == "replace" || ((!o.history || o.history == "auto") && href == L.href)
  const init = o.formData ? { method: "POST", body: o.formData } : undefined
  return go(href, { replace: replace ? 1 : 0, info: o.info, state: o.state, init })
}
