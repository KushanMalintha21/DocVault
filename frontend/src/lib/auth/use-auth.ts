import { useContext } from 'react'
import { AuthContext } from './auth-context'

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside AuthProvider')
  const { view, client } = context
  return {
    view,
    client,
    signIn: () => client?.signIn(),
    signOut: () => client?.signOut(),
  }
}
