// Optional Blood Shop SDK. Keep one opaque cart token per shop and Better Auth user in SQLite.
// All quantities, availability, discounts and money displayed here come from Blood Shop.
export async function shopClient(db, url, key) {
  if (!url && !key) return null
  const origin = new URL(url).origin
  if (origin !== url || !key?.startsWith('pk_') ||
      !(url.startsWith('https://') || new URL(url).hostname === 'localhost' && url.startsWith('http://'))) {
    throw new Error('Use an HTTPS shop origin or http://localhost:PORT and a publishable pk_ key.')
  }
  const { createShop } = await import('@bloodshop/sdk')
  const shop = createShop({ url, key, fetch: (target, init) => fetch(target, {
    ...init, signal: AbortSignal.timeout(5000), redirect: 'error'
  }) })
  db.exec('CREATE TABLE IF NOT EXISTS baskets (shop TEXT, member TEXT, id TEXT, token TEXT, PRIMARY KEY(shop, member))')
  const read = db.prepare('SELECT id, token FROM baskets WHERE shop=? AND member=?')
  const clear = db.prepare('DELETE FROM baskets WHERE shop=? AND member=? AND id=?')
  const save = db.prepare('INSERT OR IGNORE INTO baskets VALUES (?, ?, ?, ?)')
  const options = row => ({ tokens: { cart: row.token } })

  async function catalog() {
    const { data } = await shop.products.list({ limit: 6 })
    const products = await Promise.all(data.filter(item => !item.requires_configuration)
      .map(item => shop.products.get(item.handle)))
    return products.flatMap(product => product.variants
      .filter(v => v.price.unit && ['in_stock', 'low_stock', 'made_to_order'].includes(v.availability.status))
      .map(v => ({ id: v.sku, title: product.title, detail: v.title === product.title ? '' : v.title,
        price: v.price.unit.display })))
  }

  return {
    origin,
    async view(member) {
      const row = read.get(origin, member)
      const products = await catalog()
      let cart
      if (row) {
        try {
          cart = await shop.carts.get(row.id, {}, options(row))
        } catch (error) {
          if (error.status !== 404 && error.status !== 410) throw error
        }
        if (!cart || cart.status === 'completed' || cart.status === 'expired') {
          clear.run(origin, member, row.id)
          cart = null
        }
      }
      const lines = (cart?.lines ?? []).map(line => ({
        id: line.id, title: line.title, price: line.total?.display ?? 'Pending',
        detail: [line.variant_title, 'Qty ' + line.quantity].filter(Boolean).join(' · ')
      }))
      return { connected: true, products, lines, total: cart?.totals.total?.display ?? 'Pending' }
    },
    async change(member, path, fields, site) {
      let row = read.get(origin, member)
      if (path === '/add') {
        const sku = fields.get('sku')
        if (!sku || sku.length > 200) return '/shop'
        if (!row) {
          const { cart, token } = await shop.carts.create({})
          save.run(origin, member, cart.id, token)
          row = read.get(origin, member)
        }
        await shop.carts.add_lines(row.id, { lines: [{ sku, quantity: 1 }] }, {}, options(row))
      } else if (row && path === '/remove' && fields.get('line')) {
        await shop.carts.remove_line(row.id, fields.get('line'), {}, options(row))
      } else if (row && path === '/checkout') {
        const link = await shop.carts.checkout_link(row.id, { return_url: site + '/shop' }, options(row))
        const next = new URL(link.url)
        if (next.origin !== origin || !next.pathname.startsWith('/checkout/') || next.username || next.password) {
          throw new Error('Unexpected checkout destination')
        }
        return next.href
      }
      return '/shop'
    }
  }
}
