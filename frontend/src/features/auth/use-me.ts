import { useQuery } from '@tanstack/react-query'
import { unwrap, useApi, type Schemas } from '@/lib/api'
import { useAuth } from '@/lib/auth'

export type Me = Schemas['MeResponse']

/** The signed-in user's DocVault profile. A 401/403 means the account is not set up here. */
export function useMe() {
  const { view } = useAuth()
  const api = useApi()
  return useQuery({
    queryKey: ['me'],
    queryFn: async () => unwrap(await api!.GET('/api/v1/me')),
    enabled: view.status === 'signed-in' && api !== null,
    retry: false,
  })
}
