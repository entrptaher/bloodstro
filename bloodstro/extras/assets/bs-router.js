// Bloodstro client router (Astro <ClientRouter /> equivalent): same-origin link/form navigation by fetch,
// <head> merge, <body> swap inside document.startViewTransition (plain swap when unsupported),
// data-bs-persist, script re-run rules, history + scroll restoration, route announcer, lifecycle events.
//
// Opt out per link/form with data-bs-reload or data-astro-reload; replace history with data-astro-history="replace".
// Elements kept across pages: data-bs-persist="id". Head elements kept even when the next page lacks them: data-bs-keep.
// Events on document: bs:before-preparation (cancelable CustomEvent), bs:before-swap (detail.newDocument),
// bs:after-swap, bs:page-load (detail has from, to, type: push|replace|traverse, info), alongside Astro's
// astro:before-preparation, astro:after-preparation, astro:before-swap, astro:after-swap, astro:page-load.
// API: window.bsNavigate(url, {history, info, state, formData, sourceElement}); `astro:transitions/client` wraps it.
const D = document, W = window, L = location, H = history
const q = (s, r = D) => [...r.querySelectorAll(s)]
const fire = (n, d, c) => D.dispatchEvent(new CustomEvent("bs:" + n, { detail: d, cancelable: !!c }))
const aevent = (n) => D.dispatchEvent(new Event("astro:" + n))
const key = (s) => s.src || s.textContent
const ran = new Set(q("script").map(key))
const bare = (u) => u.split("#")[0]
const isReload = (el) => el.hasAttribute("data-bs-reload") || el.hasAttribute("data-astro-reload")
let ctl, id = 0, cur = bare(L.href), prevFull = L.href, idx = (H.state && H.state.i) || 0
let lastLeaving = null
H.scrollRestoration = "manual"
H.replaceState({ ...H.state, i: idx }, "")

const BKEYS = "from to direction navigationType sourceElement info newDocument signal".split(" ")
function __bsTransClasses() {
  const g = globalThis
  if (g.__bsTrans) return g.__bsTrans
  class BeforeEvent extends Event {
    constructor(type, init, ...vals) {
      super(type, init)
      BKEYS.forEach((k, i) => (this[k] = vals[i]))
    }
  }
  class TransitionBeforePreparationEvent extends BeforeEvent {
    constructor(from, to, ...a) {
      super("astro:before-preparation", { cancelable: true }, from, to, ...a.slice(0, 8))
      this.formData = a[6]
      this.loader = a[7].bind(this, this)
    }
  }
  class TransitionBeforeSwapEvent extends BeforeEvent {
    constructor(afterPreparation, viewTransition) {
      super("astro:before-swap", undefined, ...BKEYS.map((k) => afterPreparation[k]))
      this.viewTransition = viewTransition
      this.swap = () => (T.defaultSwap && T.defaultSwap(this.newDocument))
    }
  }
  const T = { TransitionBeforePreparationEvent, TransitionBeforeSwapEvent, defaultSwap: null }
  g.__bsTrans = T
  return T
}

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

function announce() {
  const a = D.createElement("div")
  a.className = "astro-route-announcer"
  a.setAttribute("aria-live", "assertive")
  a.setAttribute("aria-atomic", "true")
  a.id = "bs-a"
  a.style.cssText = "position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0,0,0,0)"
  D.body.append(a)
  setTimeout(() => (a.textContent = D.title || (D.querySelector("h1") || L).textContent || L.pathname), 60)
  const f = D.querySelector("[autofocus]") || D.body
  f.tabIndex = f.tabIndex < 0 ? -1 : f.tabIndex
  f.focus({ preventScroll: true })
}

async function go(url, o = {}) {
  const n = ++id
  ctl && ctl.abort()
  ctl = new AbortController()
  const signal = ctl.signal
  const from = new URL(o.pop ? prevFull : L.href)
  const to = new URL(url, L.href)
  const dir = o.pop ? (((H.state && H.state.i) || 0) < idx ? "back" : "forward") : "forward"
  const type = o.pop ? "traverse" : o.replace ? "replace" : "push"
  const navigationType = type
  const d = { from, to, type, info: o.info }
  if (!fire("before-preparation", d, 1)) return
  const T = __bsTransClasses()
  const defaultLoader = async (pe) => {
    const init = { method: "GET" }
    if (pe.formData) {
      init.method = "POST"
      const s = pe.sourceElement
      const form = s && (s.tagName === "FORM" ? s : s.form || (s.closest && s.closest("form")))
      init.body = form && form.getAttribute("enctype") === "application/x-www-form-urlencoded" ? new URLSearchParams(pe.formData) : pe.formData
    }
    try {
      const cached = !pe.formData && W.__bsPF && W.__bsPF.get(pe.to.href)
      const res = await (cached || load(pe.to.href, init))
      if (n != id || signal.aborted) return
      const fin = new URL(res[0])
      fin.hash = fin.hash || pe.to.hash
      pe.to = fin
      const doc = new DOMParser().parseFromString(res[1], "text/html")
      q("noscript", doc).forEach((el) => el.remove())
      pe.newDocument = doc
    } catch (e) {
      if (n == id && !signal.aborted) pe.preventDefault()
    }
  }
  const prep = new T.TransitionBeforePreparationEvent(from, to, dir, navigationType, o.sourceElement, o.info, D, signal, o.formData, defaultLoader)
  if (D.dispatchEvent(prep)) {
    await prep.loader()
    if (!prep.defaultPrevented && !signal.aborted && n == id) aevent("after-preparation")
  }
  if (n != id || signal.aborted) return
  if (prep.defaultPrevented) {
    L.href = prep.to.href
    return
  }
  const doc = prep.newDocument
  d.to = prep.to
  d.newDocument = doc
  // add new head elements first so stylesheets are loaded before the body changes; clone so newDocument stays whole
  const have = new Set([...D.head.children].map((e) => e.outerHTML))
  const nh = [...doc.head.children]
  const want = new Set(nh.map((e) => e.outerHTML))
  const waits = []
  for (const e of nh) {
    if (e.localName == "title" || have.has(e.outerHTML)) continue
    if (exe(e)) {
      if (!fresh(e)) continue
      ran.add(key(e))
      D.head.append(live(e))
    } else {
      const c = e.cloneNode(true)
      if (e.rel == "stylesheet") waits.push(new Promise((r) => { c.onload = c.onerror = r; setTimeout(r, 3000) }))
      D.head.append(c)
    }
  }
  await Promise.all(waits)
  if (n != id || signal.aborted) return

  const domSwap = (nd) => {
    for (const e of [...D.head.children]) if (e.localName != "title" && !want.has(e.outerHTML) && !e.hasAttribute("data-bs-keep")) e.remove()
    D.title = nd.title
    const html = D.documentElement
    for (const a of [...html.attributes]) if (!nd.documentElement.hasAttribute(a.name)) html.removeAttribute(a.name)
    for (const a of nd.documentElement.attributes) html.setAttribute(a.name, a.value)
    html.setAttribute("data-bs-direction", dir)
    html.setAttribute("data-astro-transition", dir)
    for (const p of q("[data-bs-persist]")) {
      const t = q("[data-bs-persist]", nd.body).find((x) => x.dataset.bsPersist == p.dataset.bsPersist)
      if (t) {
        if (p.hasAttribute("props") && !p.hasAttribute("data-bs-persist-props") && p.getAttribute("props") != t.getAttribute("props")) p.setAttribute("props", t.getAttribute("props"))
        t.replaceWith(p)
      }
    }
    D.body.replaceWith(nd.body)
    for (const s of q("script", D.body)) if (exe(s) && fresh(s)) { ran.add(key(s)); s.replaceWith(live(s)) }
  }
  const updateDOM = (vtObj) => {
    const se = new T.TransitionBeforeSwapEvent(prep, vtObj)
    se.swap = () => domSwap(prep.newDocument)
    fire("before-swap", d)
    D.dispatchEvent(se)
    se.swap()
    if (!o.pop) {
      H.replaceState({ ...H.state, x: W.scrollX, y: W.scrollY }, "")
      H[o.replace ? "replaceState" : "pushState"]({ i: o.replace ? idx : ++idx, ...(o.state === undefined ? {} : { state: o.state }) }, "", d.to.href)
    } else idx = (H.state && H.state.i) || 0
    cur = bare(d.to.href)
    prevFull = d.to.href
    const h = d.to.hash
    const el = h && D.getElementById(decodeURIComponent(h.slice(1)))
    if (el) el.scrollIntoView()
    else W.scrollTo((o.pop && H.state && H.state.x) || 0, (o.pop && H.state && H.state.y) || 0)
    fire("after-swap", d)
    aevent("after-swap")
  }
  const clearDir = () => {
    D.documentElement.removeAttribute("data-bs-direction")
    D.documentElement.removeAttribute("data-astro-transition")
  }
  D.documentElement.setAttribute("data-astro-transition", dir)
  try {
    if (D.startViewTransition) {
      let vt
      const t = D.startViewTransition(() => updateDOM(vt))
      vt = t
      t.finished.finally(clearDir)
      await t.updateCallbackDone
    } else {
      updateDOM({ skipTransition: () => {} })
      clearDir()
    }
  } catch (e) {
    L.href = d.to.href
    return
  }
  fire("page-load", d)
  aevent("page-load")
  announce()
}


D.addEventListener("click", (e) => {
  lastLeaving = (e.button && e.button !== 0) || e.metaKey || e.ctrlKey || e.altKey || e.shiftKey ? e.target : null
  if (e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return
  const a = e.target.closest && e.target.closest("a[href]")
  if (!a || (a.target && a.target != "_self") || a.hasAttribute("download") || isReload(a) || a.rel.includes("external")) return
  const u = new URL(a.href, L.href)
  if (!/^https?:$/.test(u.protocol) || u.origin != L.origin || (u.hash && u.pathname + u.search == L.pathname + L.search)) return
  e.preventDefault()
  go(u.href, { replace: u.href == L.href || a.dataset.astroHistory === "replace" ? 1 : 0, sourceElement: a })
})

D.addEventListener("submit", (e) => {
  const f = e.target, s = e.submitter
  const clickedWithKeys = s && s === lastLeaving
  lastLeaving = null
  if (!f || f.tagName !== "FORM" || e.defaultPrevented || isReload(f) || clickedWithKeys) return
  const formAction = typeof f.action === "string" ? f.action : f.getAttribute("action")
  const formMethod = typeof f.method === "string" ? f.method : f.getAttribute("method")
  const action = (s && s.getAttribute("formaction")) ?? formAction ?? L.pathname
  const method = (s && s.getAttribute("formmethod")) ?? formMethod ?? "get"
  const m = method.toLowerCase()
  const u = new URL(action, L.href)
  if (m === "dialog" || (f.target && f.target != "_self") || u.origin !== L.origin) return
  e.preventDefault()
  const fd = new FormData(f, s)
  const sourceElement = s || f
  if (m === "get") {
    u.search = new URLSearchParams(fd).toString()
    go(u.href, { sourceElement })
  } else go(u.href, { formData: fd, sourceElement })
})

W.addEventListener("popstate", () => {
  if (bare(L.href) != cur) go(L.href, { pop: 1 })
})

W.bsNavigate = (u, o = {}) => {
  o = o || {}
  const href = new URL(u, L.href).href
  // history: "auto" replaces when the URL does not change, as a link click does
  const replace = o.replace || o.history == "replace" || ((!o.history || o.history == "auto") && href == L.href)
  return go(href, { replace: replace ? 1 : 0, info: o.info, state: o.state, formData: o.formData, sourceElement: o.sourceElement })
}

W.addEventListener("load", () => aevent("page-load"))
