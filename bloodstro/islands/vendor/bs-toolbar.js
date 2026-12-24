// Bloodstro dev toolbar (the counterpart of Astro's dev toolbar): a bar with Inspect (islands), Audit (accessibility and
// SEO checks) and Settings, plus apps that integrations register with `bsToolbar.addApp({ id, name, render(panel) })`.
// Served in `bloodstro dev` only. It lives in a shadow root on <bs-dev-toolbar>, a child of <html>, so client-router
// body swaps leave it alone.
(() => {
  if (window.bsToolbar) return
  const KEY = "bs-toolbar-hidden"
  const apps = []
  const css = `
    :host { all: initial; position: fixed; z-index: 2147483000; left: 50%; bottom: 12px; transform: translateX(-50%); font: 13px/1.4 system-ui, sans-serif; color: #eee }
    .bar { display: flex; gap: 2px; padding: 4px; background: #13151a; border: 1px solid #343841; border-radius: 12px; box-shadow: 0 4px 18px #0009 }
    button { all: unset; cursor: pointer; padding: 6px 10px; border-radius: 8px; color: #ddd }
    button:hover, button[aria-pressed=true] { background: #2a2e38; color: #fff }
    .logo { padding: 6px 8px; color: #e0264b; font-weight: 700 }
    .panel { position: absolute; bottom: 52px; left: 50%; transform: translateX(-50%); width: min(460px, 92vw); max-height: 50vh; overflow: auto; background: #13151a; border: 1px solid #343841; border-radius: 12px; padding: 12px; box-shadow: 0 4px 18px #0009 }
    .panel h2 { margin: 0 0 8px; font-size: 14px }
    .row { display: flex; gap: 8px; align-items: baseline; padding: 4px 6px; border-radius: 6px; cursor: pointer }
    .row:hover { background: #2a2e38 }
    .tag { font-size: 11px; padding: 0 6px; border-radius: 9px; background: #2a2e38 }
    .ok { color: #6ed19a } .warn { color: #f2c35b } .bad { color: #ff6b81 }
    .empty { opacity: .7 }
  `
  const outline = document.createElement("div")
  outline.style.cssText = "position:fixed;pointer-events:none;z-index:2147482999;border:2px solid #e0264b;border-radius:4px;display:none"
  const show = (el) => {
    if (!el || !el.getBoundingClientRect) return
    const r = el.getBoundingClientRect()
    Object.assign(outline.style, { display: "block", left: r.left - 2 + "px", top: r.top - 2 + "px", width: r.width + "px", height: r.height + "px" })
  }
  const hide = () => { outline.style.display = "none" }
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]))
  const label = (el) => `<${el.localName}${el.id ? "#" + el.id : ""}>`

  const inspect = (panel) => {
    const list = [...document.querySelectorAll("bloodstro-island")]
    panel.innerHTML = `<h2>Islands (${list.length})</h2>` + (list.length ? "" : '<div class="empty">No islands on this page.</div>')
    list.forEach((el, i) => {
      const row = document.createElement("div")
      row.className = "row"
      row.dataset.island = el.getAttribute("component") || ""
      const hyd = el.hasAttribute("hydrated")
      row.innerHTML = `<b>${esc(el.getAttribute("component") || "?")}</b><span class="tag">client:${esc(el.getAttribute("client") || "?")}</span><span class="${hyd ? "ok" : "warn"}">${hyd ? "hydrated" : "waiting"}</span>`
      row.onmouseenter = () => show(el)
      row.onmouseleave = hide
      row.onclick = () => { el.scrollIntoView({ block: "center" }); show(el) }
      panel.append(row)
    })
  }

  const checks = () => {
    const out = []
    const add = (level, msg, els) => els.length && out.push({ level, msg: `${msg} (${els.length})`, els })
    const html = document.documentElement
    if (!html.getAttribute("lang")) out.push({ level: "bad", msg: "<html> has no lang attribute", els: [html] })
    if (!document.title.trim()) out.push({ level: "bad", msg: "the page has no <title>", els: [] })
    if (!document.querySelector('meta[name="viewport"]')) out.push({ level: "warn", msg: "no viewport meta tag", els: [] })
    const h1 = [...document.querySelectorAll("h1")]
    if (h1.length === 0) out.push({ level: "warn", msg: "no <h1>", els: [] })
    if (h1.length > 1) add("warn", "more than one <h1>", h1)
    add("bad", "images without an alt attribute", [...document.querySelectorAll("img:not([alt])")])
    add("bad", "links without an accessible name", [...document.querySelectorAll("a[href]")].filter((a) => !(a.textContent.trim() || a.getAttribute("aria-label") || a.querySelector("img[alt]:not([alt=''])"))))
    add("bad", "buttons without an accessible name", [...document.querySelectorAll("button")].filter((b) => !(b.textContent.trim() || b.getAttribute("aria-label") || b.getAttribute("title"))))
    add("warn", "form fields without a label", [...document.querySelectorAll("input:not([type=hidden]):not([type=submit]),select,textarea")].filter((i) => !(i.labels && i.labels.length) && !i.getAttribute("aria-label") && !i.getAttribute("aria-labelledby")))
    return out
  }
  const audit = (panel) => {
    const res = checks()
    panel.innerHTML = `<h2>Audit</h2>` + (res.length ? "" : '<div class="ok">No problems found.</div>')
    for (const r of res) {
      const row = document.createElement("div")
      row.className = "row"
      row.dataset.audit = r.level
      row.innerHTML = `<span class="${r.level}">${r.level === "bad" ? "●" : "▲"}</span><span>${esc(r.msg)}</span>`
      row.onmouseenter = () => show(r.els[0])
      row.onmouseleave = hide
      row.onclick = () => { r.els[0] && r.els[0].scrollIntoView({ block: "center" }); show(r.els[0]) }
      panel.append(row)
    }
  }

  const settings = (panel) => {
    panel.innerHTML = `<h2>Settings</h2><div class="row" data-setting="hide"><span>Hide the toolbar until the next reload of this tab</span><button>Hide</button></div>
      <div class="row"><span>Page</span><span class="tag">${esc(location.pathname)}</span></div>
      <div class="row"><span>Islands</span><span class="tag">${document.querySelectorAll("bloodstro-island").length}</span></div>`
    panel.querySelector("[data-setting=hide] button").onclick = () => { sessionStorage.setItem(KEY, "1"); host.remove(); outline.remove() }
  }

  const builtin = [
    { id: "inspect", name: "Inspect", render: inspect },
    { id: "audit", name: "Audit", render: audit },
    { id: "settings", name: "Settings", render: settings },
  ]
  const host = document.createElement("bs-dev-toolbar")
  const shadow = host.attachShadow({ mode: "open" })
  shadow.innerHTML = `<style>${css}</style><div class="bar"><span class="logo">bloodstro</span></div>`
  const bar = shadow.querySelector(".bar")
  let open = null, panel = null
  const close = () => { panel && panel.remove(); panel = null; open = null; hide(); bar.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", "false")) }
  const toggle = (app, btn) => {
    const same = open === app.id
    close()
    if (same) return
    open = app.id
    btn.setAttribute("aria-pressed", "true")
    panel = document.createElement("div")
    panel.className = "panel"
    panel.dataset.app = app.id
    shadow.append(panel)
    app.render(panel)
  }
  const addButton = (app) => {
    const b = document.createElement("button")
    b.textContent = app.name
    b.dataset.app = app.id
    b.setAttribute("aria-pressed", "false")
    b.onclick = () => toggle(app, b)
    bar.append(b)
  }
  window.bsToolbar = { addApp(app) { apps.push(app); addButton(app) }, apps }
  const mount = () => {
    if (sessionStorage.getItem(KEY)) return
    builtin.forEach((a) => window.bsToolbar.addApp(a))
    document.documentElement.append(outline, host)
    window.dispatchEvent(new CustomEvent("bs:toolbar-ready"))
  }
  document.addEventListener("bs:after-swap", () => { if (open) { const a = apps.find((x) => x.id === open); panel && a && a.render(panel) } })
  document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", mount) : mount()
})()
