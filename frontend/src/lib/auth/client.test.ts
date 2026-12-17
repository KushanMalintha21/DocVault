import { AuthClient } from './client'
import { readAuthConfig } from './config'
import { challengeFor } from './pkce'

const config = {
  hostedUiUrl: 'https://auth.example.com',
  clientId: 'client-1',
  redirectUri: 'http://localhost:5173',
}

class MemoryStorage {
  private data = new Map<string, string>()
  getItem = (key: string) => this.data.get(key) ?? null
  setItem = (key: string, value: string) => void this.data.set(key, value)
  removeItem = (key: string) => void this.data.delete(key)
  keys = () => [...this.data.keys()]
}

function tokenReply(overrides: Record<string, unknown> = {}, status = 200) {
  return new Response(
    JSON.stringify({
      access_token: 'access-1',
      refresh_token: 'refresh-1',
      expires_in: 3600,
      ...overrides,
    }),
    { status },
  )
}

function setup(reply: () => Response = () => tokenReply()) {
  const storage = new MemoryStorage()
  const navigate = vi.fn()
  const replaceUrl = vi.fn()
  const fetchFn = vi.fn(async () => reply())
  let now = 1_000_000
  const client = new AuthClient(config, {
    fetchFn: fetchFn as unknown as typeof fetch,
    storage,
    navigate,
    replaceUrl,
    now: () => now,
  })
  return { client, storage, navigate, replaceUrl, fetchFn, advance: (ms: number) => (now += ms) }
}

/** Starts a sign-in and returns the `state` the authorize URL carried. */
async function beginSignIn(ctx: ReturnType<typeof setup>) {
  await ctx.client.signIn()
  const url = new URL(ctx.navigate.mock.calls[0][0] as string)
  return { url, state: url.searchParams.get('state')! }
}

function sentBody(fetchFn: ReturnType<typeof vi.fn>, call = 0) {
  const init = (fetchFn.mock.calls[call] as unknown as [string, RequestInit])[1]
  return new URLSearchParams(init.body as URLSearchParams)
}

describe('readAuthConfig', () => {
  it('is null until the pool settings exist', () => {
    expect(readAuthConfig({}, 'http://localhost:5173')).toBeNull()
    expect(readAuthConfig({ VITE_COGNITO_APP_CLIENT_ID: 'x' }, 'http://localhost:5173')).toBeNull()
  })

  it('uses the origin as the redirect URI and trims trailing slashes', () => {
    expect(
      readAuthConfig(
        {
          VITE_COGNITO_HOSTED_UI_URL: 'https://a.example.com/',
          VITE_COGNITO_APP_CLIENT_ID: ' c1 ',
        },
        'http://localhost:5173',
      ),
    ).toEqual({
      hostedUiUrl: 'https://a.example.com',
      clientId: 'c1',
      redirectUri: 'http://localhost:5173',
    })
  })
})

describe('PKCE', () => {
  it('matches the RFC 7636 test vector', async () => {
    expect(await challengeFor('dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk')).toBe(
      'E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM',
    )
  })
})

describe('signIn', () => {
  it('sends the browser to the Hosted UI with a PKCE challenge', async () => {
    const ctx = setup()
    const { url } = await beginSignIn(ctx)
    expect(url.origin + url.pathname).toBe('https://auth.example.com/oauth2/authorize')
    expect(Object.fromEntries(url.searchParams)).toMatchObject({
      response_type: 'code',
      client_id: 'client-1',
      redirect_uri: 'http://localhost:5173',
      scope: 'openid email profile',
      code_challenge_method: 'S256',
    })
    const saved = JSON.parse(ctx.storage.getItem('docvault.pkce')!)
    expect(url.searchParams.get('code_challenge')).toBe(await challengeFor(saved.verifier))
    expect(url.searchParams.get('code_verifier')).toBeNull()
  })
})

describe('start', () => {
  it('is signed out on a normal page load', async () => {
    const { client } = setup()
    await client.start('http://localhost:5173/')
    expect(client.getState()).toEqual({ status: 'signed-out' })
  })

  it('exchanges the code, signs in and cleans the address bar', async () => {
    const ctx = setup()
    const { state } = await beginSignIn(ctx)
    const verifier = JSON.parse(ctx.storage.getItem('docvault.pkce')!).verifier

    await ctx.client.start(`http://localhost:5173/?code=abc&state=${state}`)

    expect(ctx.client.getState()).toEqual({ status: 'signed-in' })
    expect(ctx.replaceUrl).toHaveBeenCalledWith('/')
    expect(Object.fromEntries(sentBody(ctx.fetchFn))).toEqual({
      grant_type: 'authorization_code',
      client_id: 'client-1',
      code: 'abc',
      redirect_uri: 'http://localhost:5173',
      code_verifier: verifier,
    })
    expect(await ctx.client.getAccessToken()).toBe('access-1')
    expect(ctx.storage.getItem('docvault.pkce')).toBeNull()
  })

  it('uses a code only once when started twice (StrictMode)', async () => {
    const ctx = setup()
    const { state } = await beginSignIn(ctx)
    const url = `http://localhost:5173/?code=abc&state=${state}`
    await Promise.all([ctx.client.start(url), ctx.client.start(url)])
    expect(ctx.fetchFn).toHaveBeenCalledTimes(1)
    expect(ctx.client.getState()).toEqual({ status: 'signed-in' })
  })

  it('rejects a callback whose state does not match', async () => {
    const ctx = setup()
    await beginSignIn(ctx)
    await ctx.client.start('http://localhost:5173/?code=abc&state=forged')
    expect(ctx.client.getState().status).toBe('error')
    expect(ctx.fetchFn).not.toHaveBeenCalled()
  })

  it('rejects a callback this browser never started', async () => {
    const ctx = setup()
    await ctx.client.start('http://localhost:5173/?code=abc&state=anything')
    expect(ctx.client.getState().status).toBe('error')
    expect(ctx.fetchFn).not.toHaveBeenCalled()
  })

  it('reports an error returned by the Hosted UI', async () => {
    const ctx = setup()
    await ctx.client.start('http://localhost:5173/?error=access_denied&state=s')
    expect(ctx.client.getState().status).toBe('error')
  })

  it('reports an error when the token request fails', async () => {
    const ctx = setup(() => tokenReply({ error: 'invalid_grant' }, 400))
    const { state } = await beginSignIn(ctx)
    await ctx.client.start(`http://localhost:5173/?code=abc&state=${state}`)
    expect(ctx.client.getState().status).toBe('error')
    expect(await ctx.client.getAccessToken()).toBeNull()
  })

  it('never writes tokens to storage', async () => {
    const ctx = setup()
    const { state } = await beginSignIn(ctx)
    await ctx.client.start(`http://localhost:5173/?code=abc&state=${state}`)
    expect(ctx.storage.keys()).toEqual([])
    expect(window.localStorage.length).toBe(0)
  })
})

describe('refresh', () => {
  async function signedIn(replies: Response[]) {
    const queue = [tokenReply(), ...replies]
    const ctx = setup(() => queue.shift()!)
    const { state } = await beginSignIn(ctx)
    await ctx.client.start(`http://localhost:5173/?code=abc&state=${state}`)
    return ctx
  }

  it('returns the cached token while it is fresh', async () => {
    const ctx = await signedIn([])
    ctx.advance(30 * 60_000)
    expect(await ctx.client.getAccessToken()).toBe('access-1')
    expect(ctx.fetchFn).toHaveBeenCalledTimes(1)
  })

  it('refreshes near expiry, keeps the refresh token and shares one request', async () => {
    const ctx = await signedIn([tokenReply({ access_token: 'access-2', refresh_token: undefined })])
    ctx.advance(3600_000 - 30_000)
    const [a, b] = await Promise.all([ctx.client.getAccessToken(), ctx.client.getAccessToken()])
    expect([a, b]).toEqual(['access-2', 'access-2'])
    expect(ctx.fetchFn).toHaveBeenCalledTimes(2)
    expect(Object.fromEntries(sentBody(ctx.fetchFn, 1))).toEqual({
      grant_type: 'refresh_token',
      client_id: 'client-1',
      refresh_token: 'refresh-1',
    })
  })

  it('signs out when the refresh token is refused', async () => {
    const ctx = await signedIn([tokenReply({ error: 'invalid_grant' }, 400)])
    ctx.advance(3600_000)
    expect(await ctx.client.getAccessToken()).toBeNull()
    expect(ctx.client.getState()).toEqual({ status: 'signed-out' })
  })
})

describe('signOut', () => {
  it('forgets the tokens, revokes the refresh token and leaves through the Hosted UI', async () => {
    const queue = [tokenReply(), new Response('{}')]
    const ctx = setup(() => queue.shift()!)
    const { state } = await beginSignIn(ctx)
    await ctx.client.start(`http://localhost:5173/?code=abc&state=${state}`)
    ctx.navigate.mockClear()

    await ctx.client.signOut()

    expect(ctx.client.getState()).toEqual({ status: 'signed-out' })
    expect(await ctx.client.getAccessToken()).toBeNull()
    expect(Object.fromEntries(sentBody(ctx.fetchFn, 1))).toEqual({
      client_id: 'client-1',
      token: 'refresh-1',
    })
    const url = new URL(ctx.navigate.mock.calls[0][0] as string)
    expect(url.pathname).toBe('/logout')
    expect(url.searchParams.get('logout_uri')).toBe('http://localhost:5173')
  })
})
