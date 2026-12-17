/** Sign-in settings. Public identifiers only, never secrets (ADR-0008). */
export interface AuthConfig {
  /** Base URL of the Cognito Hosted UI, e.g. https://docvault-dev-ab12cd34.auth.ap-south-1.amazoncognito.com */
  hostedUiUrl: string
  clientId: string
  /** Must match a callback URL registered on the app client exactly. */
  redirectUri: string
}

/**
 * Reads the settings from the Vite environment. Returns null while they are unset (for example
 * before the dev Cognito pool exists), so the app can say so instead of failing mysteriously.
 */
export function readAuthConfig(
  env: Record<string, string | undefined> = import.meta.env,
  origin: string = window.location.origin,
): AuthConfig | null {
  const hostedUiUrl = env.VITE_COGNITO_HOSTED_UI_URL?.trim().replace(/\/+$/, '')
  const clientId = env.VITE_COGNITO_APP_CLIENT_ID?.trim()
  if (!hostedUiUrl || !clientId) return null
  // The app client's callback URL is the bare origin (infra/environments/dev/variables.tf).
  return { hostedUiUrl, clientId, redirectUri: origin }
}
