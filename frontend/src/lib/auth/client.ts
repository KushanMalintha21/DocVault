import type { AuthConfig } from './config'
import { challengeFor, randomString } from './pkce'

/**
 * The only module that handles tokens (ADR-0008). Authorization Code with PKCE through the Cognito
 * Hosted UI. Access and refresh tokens live in this object's memory and are never written to
 * localStorage or sessionStorage; a page reload signs in again through the Hosted UI.
 *
 * The one thing kept in sessionStorage is the PKCE verifier and `state` across the redirect. They
 * are not tokens, are useless without the authorization code, and are deleted on return.
 */

export type AuthState =
  | { status: 'loading' }
  | { status: 'signed-out' }
  | { status: 'signed-in' }
  | { status: 'error'; message: string }

interface Tokens {
  accessToken: string
  refreshToken: string | null
  /** Epoch milliseconds. */
  expiresAt: number
}

interface TokenResponse {
  access_token?: string
  refresh_token?: string
  expires_in?: number
}

export interface AuthDeps {
  fetchFn?: typeof fetch
  storage?: Pick<Storage, 'getItem' | 'setItem' | 'removeItem'>
  /** Full-page navigation to another URL. */
  navigate?: (url: string) => void
  /** Replaces the address bar without reloading (used to drop `?code=` after sign-in). */
  replaceUrl?: (url: string) => void
  now?: () => number
}

const PKCE_KEY = 'docvault.pkce'
const SCOPES = 'openid email profile'
/** Refresh this long before the access token expires. */
const REFRESH_MARGIN_MS = 60_000

export class AuthClient {
  private state: AuthState = { status: 'loading' }
  private tokens: Tokens | null = null
  private listeners = new Set<() => void>()
  private started: Promise<void> | null = null
  private refreshing: Promise<boolean> | null = null

  private readonly fetchFn: typeof fetch
  private readonly storage: NonNullable<AuthDeps['storage']>
  private readonly navigate: NonNullable<AuthDeps['navigate']>
  private readonly replaceUrl: NonNullable<AuthDeps['replaceUrl']>
  private readonly now: () => number

  private readonly config: AuthConfig

  constructor(config: AuthConfig, deps: AuthDeps = {}) {
    this.config = config
    this.fetchFn = deps.fetchFn ?? ((...args) => fetch(...args))
    this.storage = deps.storage ?? window.sessionStorage
    this.navigate = deps.navigate ?? ((url) => window.location.assign(url))
    this.replaceUrl = deps.replaceUrl ?? ((url) => window.history.replaceState(null, '', url))
    this.now = deps.now ?? Date.now
  }

  // React subscribes through these (useSyncExternalStore), so they must be stable references.
  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener)
    return () => this.listeners.delete(listener)
  }

  getState = (): AuthState => this.state

  private setState(state: AuthState) {
    this.state = state
    this.listeners.forEach((listener) => listener())
  }

  /**
   * Call once when the app loads. Finishes a sign-in if the page was opened by the Hosted UI
   * redirect, otherwise settles on signed-out. Safe to call twice (React StrictMode): an
   * authorization code can only be used once, so the second call shares the first one's work.
   */
  start(currentUrl: string = window.location.href): Promise<void> {
    this.started ??= this.finishRedirect(new URL(currentUrl))
    return this.started
  }

  private async finishRedirect(url: URL): Promise<void> {
    const code = url.searchParams.get('code')
    const returnedState = url.searchParams.get('state')
    const providerError = url.searchParams.get('error')
    if (!code && !providerError) {
      this.setState({ status: 'signed-out' })
      return
    }
    // Remove the one-time values from the address bar and history right away.
    this.replaceUrl(url.pathname)

    const saved = this.takePkce()
    if (providerError) {
      this.setState({ status: 'error', message: 'Sign-in was not completed. Please try again.' })
      return
    }
    if (!saved || !returnedState || returnedState !== saved.state) {
      // A callback we did not start (or a replayed one) must never be accepted.
      this.setState({
        status: 'error',
        message: 'The sign-in could not be verified. Please try again.',
      })
      return
    }
    try {
      this.tokens = this.toTokens(
        await this.tokenRequest({
          grant_type: 'authorization_code',
          client_id: this.config.clientId,
          code: code!,
          redirect_uri: this.config.redirectUri,
          code_verifier: saved.verifier,
        }),
        null,
      )
      this.setState({ status: 'signed-in' })
    } catch {
      this.setState({ status: 'error', message: 'Sign-in failed. Please try again.' })
    }
  }

  /** Sends the browser to the Hosted UI. */
  async signIn(): Promise<void> {
    const verifier = randomString(48)
    const state = randomString(16)
    this.storage.setItem(PKCE_KEY, JSON.stringify({ verifier, state }))
    const query = new URLSearchParams({
      response_type: 'code',
      client_id: this.config.clientId,
      redirect_uri: this.config.redirectUri,
      scope: SCOPES,
      state,
      code_challenge: await challengeFor(verifier),
      code_challenge_method: 'S256',
    })
    this.navigate(`${this.config.hostedUiUrl}/oauth2/authorize?${query}`)
  }

  /**
   * A valid access token, refreshed first when it is about to expire. Null when signed out or when
   * the session can no longer be refreshed (the state then becomes signed-out).
   */
  async getAccessToken(): Promise<string | null> {
    if (!this.tokens) return null
    if (this.tokens.expiresAt - this.now() > REFRESH_MARGIN_MS) return this.tokens.accessToken
    return (await this.refresh()) ? (this.tokens?.accessToken ?? null) : null
  }

  /** Gets a new access token with the refresh token. Concurrent callers share one request. */
  refresh(): Promise<boolean> {
    this.refreshing ??= this.doRefresh().finally(() => {
      this.refreshing = null
    })
    return this.refreshing
  }

  private async doRefresh(): Promise<boolean> {
    const refreshToken = this.tokens?.refreshToken
    if (!refreshToken) {
      this.endSession()
      return false
    }
    try {
      this.tokens = this.toTokens(
        await this.tokenRequest({
          grant_type: 'refresh_token',
          client_id: this.config.clientId,
          refresh_token: refreshToken,
        }),
        refreshToken,
      )
      return true
    } catch {
      this.endSession()
      return false
    }
  }

  /** Ends the session here and in Cognito, then returns to the signed-out page. */
  async signOut(): Promise<void> {
    const refreshToken = this.tokens?.refreshToken
    this.tokens = null
    this.setState({ status: 'signed-out' })
    if (refreshToken) {
      // Best effort: revoking invalidates the refresh token even if the redirect below is slow.
      await this.postForm('/oauth2/revoke', {
        client_id: this.config.clientId,
        token: refreshToken,
      }).catch(() => undefined)
    }
    const query = new URLSearchParams({
      client_id: this.config.clientId,
      logout_uri: this.config.redirectUri,
    })
    this.navigate(`${this.config.hostedUiUrl}/logout?${query}`)
  }

  private endSession() {
    this.tokens = null
    this.setState({ status: 'signed-out' })
  }

  private takePkce(): { verifier: string; state: string } | null {
    const raw = this.storage.getItem(PKCE_KEY)
    this.storage.removeItem(PKCE_KEY)
    if (!raw) return null
    try {
      const parsed = JSON.parse(raw) as { verifier?: unknown; state?: unknown }
      return typeof parsed.verifier === 'string' && typeof parsed.state === 'string'
        ? { verifier: parsed.verifier, state: parsed.state }
        : null
    } catch {
      return null
    }
  }

  private toTokens(response: TokenResponse, fallbackRefresh: string | null): Tokens {
    if (!response.access_token || typeof response.expires_in !== 'number') {
      throw new Error('Unexpected token response')
    }
    return {
      accessToken: response.access_token,
      // A refresh response carries no new refresh token; keep using the existing one.
      refreshToken: response.refresh_token ?? fallbackRefresh,
      expiresAt: this.now() + response.expires_in * 1000,
    }
  }

  private async postForm(path: string, body: Record<string, string>): Promise<Response> {
    return this.fetchFn(`${this.config.hostedUiUrl}${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: new URLSearchParams(body),
    })
  }

  private async tokenRequest(body: Record<string, string>): Promise<TokenResponse> {
    const response = await this.postForm('/oauth2/token', body)
    if (!response.ok) throw new Error(`Token endpoint returned ${response.status}`)
    return (await response.json()) as TokenResponse
  }
}
