import { AuthClient } from './client'
import { readAuthConfig } from './config'

export { AuthClient } from './client'
export type { AuthState } from './client'
export { AuthProvider } from './auth-provider'
export { useAuth } from './use-auth'

/** The app's single auth client, or null while sign-in is not configured. */
export function createAuthClient(): AuthClient | null {
  const config = readAuthConfig()
  return config ? new AuthClient(config) : null
}
