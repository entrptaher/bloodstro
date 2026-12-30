import { betterAuth } from 'better-auth'
import { getMigrations } from 'better-auth/db/migration'

// The public adapter accepts only explicit form fields. Better Auth alone issues, verifies and revokes sessions.
export async function accounts(database, origin, secret) {
  const options = {
    database, baseURL: origin, secret,
    emailAndPassword: { enabled: true, minPasswordLength: 15, maxPasswordLength: 128 },
    session: { expiresIn: 86400, disableSessionRefresh: true },
    rateLimit: { enabled: true, window: 60, max: 30 },
    advanced: { cookiePrefix: 'stillroom', ipAddress: { ipAddressHeaders: ['x-real-ip'] } },
    telemetry: { enabled: false }
  }
  await (await getMigrations(options)).runMigrations()
  const auth = betterAuth(options)
  const paths = { register: 'sign-up/email', login: 'sign-in/email', logout: 'sign-out', password: 'change-password' }

  return {
    async user(cookie) {
      if (!cookie) return null
      const result = await auth.api.getSession({ headers: new Headers({ cookie }) })
      return result?.user ?? null
    },
    async submit(mode, fields, cookie, ip) {
      const body = mode === 'logout' ? {} : mode === 'password' ? {
        currentPassword: fields.get('current'), newPassword: fields.get('next'), revokeOtherSessions: true
      } : {
        email: fields.get('email')?.trim(), password: fields.get('password'),
        ...(mode === 'register' && { name: 'Member' })
      }
      const result = await auth.handler(new Request(origin + '/api/auth/' + paths[mode], {
        method: 'POST',
        headers: { origin, cookie, 'content-type': 'application/json', 'x-real-ip': ip },
        body: JSON.stringify(body)
      }))
      // Never pass a response body containing a token or a user record to the browser.
      await result.body?.cancel()
      return { ok: result.ok, status: result.status, cookies: result.headers.getSetCookie() }
    }
  }
}
