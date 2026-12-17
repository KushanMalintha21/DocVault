import { ApiError, createApiClient, unwrap } from './client'

function authStub(tokens: (string | null)[], refreshOk = true) {
  const queue = [...tokens]
  return {
    getAccessToken: vi.fn(async () => queue.shift() ?? null),
    refresh: vi.fn(async () => refreshOk),
  }
}

const me = { id: '1', email: 'a@x.com', display_name: 'Ada', role: 'admin' }

function stubFetch(...replies: Response[]) {
  const queue = [...replies]
  const fetchMock = vi.fn(async (_request: Request) => queue.shift()!)
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

afterEach(() => vi.unstubAllGlobals())

describe('createApiClient', () => {
  it('sends the access token and returns typed data', async () => {
    const fetchMock = stubFetch(new Response(JSON.stringify(me)))
    const api = createApiClient(authStub(['tok-1']))

    const data = unwrap(await api.GET('/api/v1/me'))

    expect(data.display_name).toBe('Ada')
    const request = fetchMock.mock.calls[0][0]
    expect(request.url).toBe('http://localhost:8000/api/v1/me')
    expect(request.headers.get('Authorization')).toBe('Bearer tok-1')
  })

  it('does not call the API when signed out', async () => {
    const fetchMock = stubFetch()
    const api = createApiClient(authStub([null]))
    await expect(api.GET('/api/v1/me')).rejects.toMatchObject({ status: 401 })
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('retries a 401 once with a refreshed token, body included', async () => {
    const fetchMock = stubFetch(
      new Response('{}', { status: 401 }),
      new Response(JSON.stringify(me)),
    )
    const auth = authStub(['old', 'new'])
    const api = createApiClient(auth)

    const data = unwrap(
      await api.POST('/api/v1/admin/users', {
        body: { email: 'b@x.com', display_name: 'Bob', role: 'member' },
      }),
    )

    expect(data).toBeDefined()
    expect(auth.refresh).toHaveBeenCalledTimes(1)
    const [first, second] = fetchMock.mock.calls.map(([request]) => request)
    expect(first.headers.get('Authorization')).toBe('Bearer old')
    expect(second.headers.get('Authorization')).toBe('Bearer new')
    expect(await second.json()).toMatchObject({ email: 'b@x.com' })
  })

  it('returns the 401 when the session cannot be refreshed', async () => {
    stubFetch(new Response('{}', { status: 401 }))
    const api = createApiClient(authStub(['old'], false))
    const result = await api.GET('/api/v1/me')
    expect(result.response.status).toBe(401)
    expect(() => unwrap(result)).toThrow(ApiError)
  })
})

describe('unwrap', () => {
  it('throws an ApiError with the problem detail', async () => {
    stubFetch(
      new Response(JSON.stringify({ status: 409, detail: 'Email already invited' }), {
        status: 409,
        headers: { 'Content-Type': 'application/problem+json' },
      }),
    )
    const api = createApiClient(authStub(['tok']))
    const result = await api.GET('/api/v1/me')
    expect(() => unwrap(result)).toThrow('Email already invited')
    try {
      unwrap(result)
    } catch (error) {
      expect(error).toBeInstanceOf(ApiError)
      expect((error as ApiError).status).toBe(409)
    }
  })
})
