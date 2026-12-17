import { useQuery } from '@tanstack/react-query'
import { apiRequest } from '@/lib/api'
import { useAuth } from '@/lib/auth'

/** Mirrors the API's `MeResponse`. Replaced by the generated client type. */
export interface Me {
  id: string
  email: string
  display_name: string
  role: 'admin' | 'member' | 'viewer'
}

/** The signed-in user's DocVault profile. A 401/403 means the account is not set up here. */
export function useMe() {
  const { view, client } = useAuth()
  return useQuery({
    queryKey: ['me'],
    queryFn: () => apiRequest<Me>(client!, '/me'),
    enabled: view.status === 'signed-in' && client !== null,
    retry: false,
  })
}
