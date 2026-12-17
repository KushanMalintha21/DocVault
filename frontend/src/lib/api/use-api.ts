import { useMemo } from 'react'
import { useAuth } from '@/lib/auth'
import { createApiClient } from './client'

/** The typed API client for the signed-in user, or null while sign-in is not configured. */
export function useApi() {
  const { client } = useAuth()
  return useMemo(() => (client ? createApiClient(client) : null), [client])
}
