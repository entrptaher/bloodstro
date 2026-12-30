import { test } from 'node:test'
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { DatabaseSync } from 'node:sqlite'

const port = process.env.TEST_PORT || '45451'
const renderPort = process.env.TEST_RENDER_PORT || '45452'
const origin = 'http://127.0.0.1:' + port
const account = { email: 'reader@example.test', password: 'a unique test password 003' }
const session = response => response.headers.getSetCookie().find(s => s.includes('session_token='))?.split(';')[0]
const get = (path, cookie = '') => fetch(origin + path, { redirect: 'manual', headers: { cookie } })
const post = (path, form, cookie = '', source = origin) => fetch(origin + path, {
  redirect: 'manual', method: 'POST', headers: { cookie, origin: source }, body: new URLSearchParams(form)
})

async function launch(t, dir) {
  const child = spawn(process.execPath, ['server.mjs'], {
    env: { ...process.env, STORE_DATA: dir, PORT: port, RENDER_PORT: renderPort },
    stdio: ['ignore', 'pipe', 'inherit']
  })
  const exited = once(child, 'exit')
  const stop = async () => { child.kill(); await exited }
  t.after(stop)
  const ready = once(child.stdout, 'data', { signal: AbortSignal.timeout(10000) })
  const [message] = await Promise.race([ready, exited])
  assert.match(String(message), /Stillroom/)
  return stop
}

test('membership and session lifecycle through the compiled renderer', async t => {
  const dir = mkdtempSync(join(tmpdir(), 'stillroom-'))
  const stop = await launch(t, dir)
  t.after(() => rmSync(dir, { recursive: true, force: true }))
  assert.equal((await get('/account', 'bs_user=admin')).headers.get('location'), '/login')
  assert.equal((await fetch('http://127.0.0.1:' + renderPort + '/')).status, 403)
  assert.equal((await post('/register', account, '', 'https://other.invalid')).status, 403)
  assert.equal((await post('/register', { ...account, password: 'short' })).status, 400)
  const signup = await post('/register', account)
  assert.equal(signup.status, 303)
  assert.match(signup.headers.get('set-cookie'), /HttpOnly/i)
  assert.match(signup.headers.get('set-cookie'), /SameSite=Lax/i)
  const first = session(signup)
  assert.ok(first)
  const db = new DatabaseSync(join(dir, 'accounts.sqlite'), { readOnly: true })
  const { password } = db.prepare('select password from account').get()
  db.close()
  assert.ok(password && !password.includes(account.password))
  assert.equal((await get('/account', first + 'tampered')).status, 303)
  assert.equal((await post('/register', account)).status, 422)
  assert.equal((await get('/logout', first)).status, 404)
  const member = await get('/account', first)
  assert.match(member.headers.get('cache-control'), /no-store/)
  assert.match(await member.text(), /reader@example.test/)
  assert.equal((await post('/logout', {}, first, 'null')).status, 403)
  await stop()
  const finish = await launch(t, dir)
  assert.equal((await get('/account', first)).status, 200)
  assert.equal((await post('/logout', {}, first)).status, 303)
  assert.equal((await get('/account', first)).status, 303)
  assert.equal((await post('/login', { ...account, password: 'wrong password 000' })).status, 401)
  const login = await post('/login', account)
  assert.equal(login.status, 303)
  const second = session(login)
  assert.ok(second && second !== first)
  assert.equal((await get('/account', second)).status, 200)
  assert.equal((await post('/add', { sku: 'A' })).status, process.env.SHOP_URL ? 401 : 404)

  if (process.env.SHOP_URL) {
    await t.test('Blood Shop catalog, basket isolation and hosted checkout', async () => {
      const shop = async cookie => (await get('/shop', cookie)).text()
      const sku = (await shop(second)).match(/name="sku" value="([^"]+)"/)?.[1]
      assert.ok(sku, 'seed the shop with an available product')
      assert.equal((await post('/add', { sku }, second, 'https://other.invalid')).status, 403)
      assert.equal((await post('/add', { sku }, second)).status, 303)
      const basket = await shop(second)
      assert.match(basket, /Qty 1/)
      assert.doesNotMatch(basket, /ct_[a-z0-9]{20,}|session_token/)
      const other = session(await post('/register', { ...account, email: 'other@example.test' }))
      assert.ok(other)
      assert.match(await shop(other), /Your basket is empty/)
      const checkout = await post('/checkout', {}, second)
      assert.equal(checkout.status, 303)
      const url = new URL(checkout.headers.get('location'))
      assert.equal(url.origin, process.env.SHOP_URL)
      assert.match(url.pathname, /^\/checkout\//)
      const line = basket.match(/name="line" value="([^"]+)"/)[1]
      assert.equal((await post('/remove', { line }, second)).status, 303)
      assert.match(await shop(second), /Your basket is empty/)
    })
  }
  const otherDevice = session(await post('/login', account))
  assert.ok(otherDevice)
  assert.match(await (await get('/account', second)).text(), /Active sessions <strong>2/)
  const change = { current: account.password, next: 'a different test password 004' }
  assert.equal((await post('/password', change)).status, 401)
  assert.equal((await post('/password', { ...change, current: 'incorrect' }, second)).status, 400)
  const updated = await post('/password', change, second)
  assert.equal(updated.status, 200)
  assert.match(await updated.text(), /Active sessions <strong>1/)
  assert.equal((await get('/account', session(updated))).status, 200)
  assert.equal((await get('/account', otherDevice)).status, 303)
  // A new server clears the in-memory rate limiter while keeping the password change.
  await finish()
  await launch(t, dir)
  assert.equal((await post('/login', account)).status, 401)
  assert.equal((await post('/login', { ...account, password: change.next })).status, 303)
  const attempts = []
  for (let i = 0; i < 5; i++) {
    attempts.push((await post('/login', account)).status)
    if (attempts.at(-1) === 429) break
  }
  assert.equal(attempts.at(-1), 429)
})

if (process.env.CHROMIUM) test('member forms and mobile checkout in Chromium', async t => {
  const { chromium } = await import('playwright-core')
  const dir = mkdtempSync(join(tmpdir(), 'stillroom-browser-'))
  await launch(t, dir)
  t.after(() => rmSync(dir, { recursive: true, force: true }))
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM })
  t.after(() => browser.close())
  const page = await browser.newPage({ viewport: { width: 375, height: 812 } })
  page.setDefaultTimeout(7500)
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  const button = name => page.getByRole('button', { name, exact: true })
  async function submit(name, password) {
    await page.getByLabel('Email').fill(account.email)
    await page.getByLabel('Password').fill(password)
    await button(name).click()
  }
  await page.goto(origin)
  await page.getByText('Create an account').click()
  await submit('Create account', account.password)
  await page.getByText(account.email).waitFor()
  const changed = 'a unique browser test 4321'
  await page.getByLabel('Current password').fill(account.password)
  await page.getByLabel('New password').fill(changed)
  await button('Update password').click()
  await page.getByText(/Password changed/).waitFor()
  await button('Sign out').click()
  await page.goto(origin + '/account')
  assert.equal(page.url(), origin + '/login')
  await submit('Sign in', changed)
  await page.getByText(account.email).waitFor()
  if (process.env.SHOP_URL) {
    await page.getByRole('link', { name: 'Shop', exact: true }).click()
    await button('Add').first().click()
    await page.getByText(/Qty 1/).waitFor()
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth))
    await button('Continue to test checkout').click()
    await page.waitForURL(process.env.SHOP_URL + '/checkout/**')
    await page.getByText('Secure checkout', { exact: true }).waitFor()
    await page.goto(origin + '/shop')
    await button('Remove').click()
    await page.getByText('Your basket is empty.').waitFor()
  }
  assert.deepEqual(errors, [])
})
