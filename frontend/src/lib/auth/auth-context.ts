import { createContext } from 'react'
import type { AuthClient, AuthState } from './client'

export type AuthView = AuthState | { status: 'unconfigured' }

export interface AuthContextValue {
  view: AuthView
  client: AuthClient | null
}

export const AuthContext = createContext<AuthContextValue | null>(null)
