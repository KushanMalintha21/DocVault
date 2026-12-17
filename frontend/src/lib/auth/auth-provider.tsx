import { useEffect, useSyncExternalStore, type ReactNode } from 'react'
import { AuthContext, type AuthView } from './auth-context'
import type { AuthClient } from './client'

const UNCONFIGURED: AuthView = { status: 'unconfigured' }
const noopSubscribe = () => () => undefined
const unconfiguredState = () => UNCONFIGURED

export function AuthProvider({
  client,
  children,
}: {
  client: AuthClient | null
  children: ReactNode
}) {
  const view = useSyncExternalStore<AuthView>(
    client?.subscribe ?? noopSubscribe,
    client?.getState ?? unconfiguredState,
  )
  useEffect(() => {
    void client?.start()
  }, [client])
  return <AuthContext.Provider value={{ view, client }}>{children}</AuthContext.Provider>
}
