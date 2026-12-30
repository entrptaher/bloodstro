import { spawn } from 'node:child_process'
import { randomBytes } from 'node:crypto'
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { createServer } from 'node:http'
import { createInterface } from 'node:readline'
import { join } from 'node:path'
import { DatabaseSync } from 'node:sqlite'
import { accounts } from './auth.mjs'
import { shopClient } from './shop.mjs'

const host = '127.0.0.1'
function local(port) {
  if (!/^\d+$/.test(port) || Number(port) < 1024 || Number(port) > 65535) throw new Error('Invalid local port')
  return new URL('http://' + host + ':' + port)
}
const origin = local(process.env.PORT || 4412)
const renderer = local(process.env.RENDER_PORT || 4413)
const data = process.env.STORE_DATA || '.storefront'
process.umask(0o077)
mkdirSync(data, { recursive: true })
const secretPath = join(data, 'secret')
try {
  writeFileSync(secretPath, randomBytes(48).toString('hex'), { flag: 'wx' })
} catch (error) {
  if (error.code !== 'EEXIST') throw error
}
const db = new DatabaseSync(join(data, 'accounts.sqlite'))
const auth = await accounts(db, origin.origin, readFileSync(secretPath, 'utf8'))
const shop = await shopClient(db, process.env.SHOP_URL, process.env.SHOP_KEY)
const css = readFileSync('dist/client/store.css')
const key = randomBytes(32).toString('hex')
const child = spawn('./dist/server', ['--host', host, '--port', renderer.port, '--shards', '1'], {
  env: { RENDER_KEY: key, PATH: process.env.PATH }, stdio: ['ignore', 'pipe', 'pipe']
})
let closing = false
const server = createServer({ requestTimeout: 10000 }, (req, res) => {
  handle(req, res).catch(() => {
    res.writeHead(503).end('Service unavailable. Please try again.')
  })
})
function stop() {
  closing = true
  server.close()
  child.kill()
}
process.on('SIGINT', stop)
process.on('SIGTERM', stop)
child.on('exit', () => {
  if (!closing) {
    console.error('Bloodstro renderer stopped.')
    process.exitCode = 1
    server.close()
  }
})
// Wait for our own renderer before sending it any member data.
const startup = setTimeout(() => {
  console.error('Renderer startup timed out. Check RENDER_PORT and rebuild the site.')
  stop()
  process.exitCode = 1
}, 10000)
child.once('exit', () => clearTimeout(startup))
function ready(line) {
  if (line.trim() === 'bloodstro listening on ' + renderer.origin && !server.listening && !closing) {
    clearTimeout(startup)
    server.listen(Number(origin.port), host, () => console.log('Stillroom ' + origin.origin))
  }
}
for (const input of [child.stdout, child.stderr]) createInterface({ input }).on('line', ready)
server.on('error', error => { stop(); console.error(error.message); process.exitCode = 1 })

async function handle(req, res) {
  res.setHeader('Cache-Control', 'private, no-store')
  res.setHeader('X-Content-Type-Options', 'nosniff')
  res.setHeader('Referrer-Policy', 'same-origin')
  res.setHeader('Content-Security-Policy', "default-src 'none'; style-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'" +
    (shop ? ' ' + shop.origin : ''))
  if (req.headers.host !== origin.host) return res.writeHead(400).end()
  const path = req.url.split('?')[0]
  const cookie = req.headers.cookie || ''
  const redirect = location => res.writeHead(303, { location }).end()
  async function render(model, status = 200) {
    const response = await fetch(renderer, {
      method: 'POST', headers: { 'x-render-key': key, 'content-type': 'application/json' },
      body: JSON.stringify(model), redirect: 'error', signal: AbortSignal.timeout(5000)
    })
    if (!response.ok) throw new Error('Render failed')
    const html = await response.text()
    res.writeHead(status, { 'content-type': 'text/html; charset=utf-8' }).end(html)
  }

  function account(user, message = '', status = 200) {
    const { n } = db.prepare('SELECT count(*) AS n FROM session WHERE userId=? AND expiresAt>?')
      .get(user.id, new Date().toISOString())
    return render({ mode: 'account', email: user.email, sessions: n, connected: !!shop, message }, status)
  }

  if (req.method === 'POST') {
    if (req.headers.origin !== origin.origin) return res.writeHead(403).end()
    if (req.headers['content-type']?.split(';')[0] !== 'application/x-www-form-urlencoded') {
      return res.writeHead(415).end()
    }
    let body = ''
    for await (const chunk of req) {
      if (body.length + chunk.length > 4096) return res.writeHead(413).end()
      body += chunk.toString('latin1')
    }
    const fields = new URLSearchParams(body)
    if (path === '/password') {
      const user = await auth.user(cookie)
      if (!user) return res.writeHead(401).end()
      const result = await auth.submit('password', fields, cookie, req.socket.remoteAddress)
      if (result.cookies.length) res.setHeader('Set-Cookie', result.cookies)
      if (result.ok) return account(user, 'Password changed. Your other sessions have ended.')
      return account(user, 'Could not change your password. Check both passwords and try again.', result.status)
    }
    if (['/register', '/login', '/logout'].includes(path)) {
      const mode = path.slice(1)
      const result = await auth.submit(mode, fields, cookie, req.socket.remoteAddress)
      if (result.cookies.length) res.setHeader('Set-Cookie', result.cookies)
      if (result.ok) return redirect(mode === 'logout' ? '/login' : '/account')
      if (mode === 'logout') return res.writeHead(503).end('Could not sign out. Retry.')
      const message = result.status === 429 ? 'Too many attempts. Try again later.'
        : mode === 'login' ? 'Check your email and password.'
        : 'Could not create an account. Check the details or try signing in.'
      return render({ mode, message }, result.status)
    }
    if (!shop || !['/add', '/remove', '/checkout'].includes(path)) return res.writeHead(404).end()
    const user = await auth.user(cookie)
    if (!user) return res.writeHead(401).end()
    const next = await shop.change(user.id, path, fields, origin.origin)
    return redirect(next)
  }
  if (req.method !== 'GET') return res.writeHead(405, { Allow: 'GET, POST' }).end()
  if (path === '/store.css') return res.writeHead(200, { 'content-type': 'text/css' }).end(css)
  if (!['/', '/account', '/shop', '/login', '/register'].includes(path)) return res.writeHead(404).end()
  const user = await auth.user(cookie)
  if (!user) {
    if (path === '/register' || path === '/login') return render({ mode: path.slice(1) })
    return redirect('/login')
  }
  if (path === '/account') return account(user)
  if (path !== '/shop') return redirect('/account')
  const page = { mode: 'shop', email: user.email }
  if (shop) {
    try { Object.assign(page, await shop.view(user.id)) }
    catch { page.message = 'Could not load the shop. Try again in a moment.' }
  }
  return render(page)
}
