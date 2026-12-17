import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { App } from './app'
import { AuthClient, AuthProvider } from '@/lib/auth'

const config = {
  hostedUiUrl: 'https://auth.example.com',
  clientId: 'c1',
  redirectUri: 'http://localhost:5173',
}

class MemoryStorage {
  private data = new Map<string, string>()
  getItem = (k: string) => this.data.get(k) ?? null
  setItem = (k: string, v: string) => void this.data.set(k, v)
  removeItem = (k: string) => void this.data.delete(k)
}

function tokenResponse() {
  return new Response(JSON.stringify({ access_token: 'a', refresh_token: 'r', expires_in: 3600 }))
}

function renderApp(client: AuthClient | null) {
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <AuthProvider client={client}>
        <App />
      </AuthProvider>
    </QueryClientProvider>,
  )
}

afterEach(() => vi.unstubAllGlobals())

test('explains that sign-in is not configured', () => {
  renderApp(null)
  expect(screen.getByRole('alert')).toHaveTextContent('Sign-in is not configured')
})

test('signed-out users see a sign-in button that goes to the Hosted UI', async () => {
  const navigate = vi.fn()
  const client = new AuthClient(config, { storage: new MemoryStorage(), navigate })
  renderApp(client)

  await userEvent.click(await screen.findByRole('button', { name: 'Sign in' }))

  await vi.waitFor(() => expect(navigate).toHaveBeenCalled())
  expect(navigate.mock.calls[0][0]).toContain('https://auth.example.com/oauth2/authorize?')
})

async function signedInClient(meReply: () => Response) {
  const storage = new MemoryStorage()
  const navigate = vi.fn()
  const client = new AuthClient(config, {
    storage,
    navigate,
    replaceUrl: vi.fn(),
    fetchFn: (async () => tokenResponse()) as unknown as typeof fetch,
  })
  await client.signIn()
  const state = new URL(navigate.mock.calls[0][0] as string).searchParams.get('state')
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => meReply()),
  )
  await client.start(`http://localhost:5173/?code=abc&state=${state}`)
  return { client, navigate }
}

test('a signed-in user sees their name and role, and can sign out', async () => {
  const { client, navigate } = await signedInClient(
    () =>
      new Response(
        JSON.stringify({ id: '1', email: 'a@x.com', display_name: 'Ada', role: 'admin' }),
      ),
  )
  renderApp(client)

  expect(await screen.findByText('Ada · admin')).toBeInTheDocument()
  expect(vi.mocked(fetch).mock.calls[0][0]).toBe('http://localhost:8000/api/v1/me')
  expect(new Headers(vi.mocked(fetch).mock.calls[0][1]?.headers).get('Authorization')).toBe(
    'Bearer a',
  )

  navigate.mockClear()
  await userEvent.click(screen.getByRole('button', { name: 'Sign out' }))
  await vi.waitFor(() => expect(navigate).toHaveBeenCalled())
  expect(await screen.findByRole('button', { name: 'Sign in' })).toBeInTheDocument()
})

test('a Cognito user without a DocVault account is told to ask an administrator', async () => {
  const { client } = await signedInClient(() => new Response('{}', { status: 401 }))
  renderApp(client)
  expect(await screen.findByRole('alert')).toHaveTextContent('Ask an administrator')
})
