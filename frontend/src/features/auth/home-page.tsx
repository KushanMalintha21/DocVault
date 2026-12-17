import { Button } from '@/components/ui/button'
import { useAuth } from '@/lib/auth'
import { ApiError } from '@/lib/api'
import { Centered } from './signed-out-page'
import { useMe } from './use-me'

/** What a signed-in user sees. The real app shell replaces this in Phase 1. */
export function HomePage() {
  const { signOut } = useAuth()
  const me = useMe()

  if (me.isPending) {
    return (
      <Centered>
        <p className="text-sm text-muted-foreground">Loading your account…</p>
      </Centered>
    )
  }

  if (me.isError) {
    // 401/403: Cognito accepted the sign-in but DocVault has no active account for it.
    const notProvisioned =
      me.error instanceof ApiError && (me.error.status === 401 || me.error.status === 403)
    return (
      <Centered>
        <p role="alert" className="max-w-md text-sm text-destructive">
          {notProvisioned
            ? 'You signed in, but you do not have an active DocVault account. Ask an administrator.'
            : 'DocVault could not load your account. Please try again in a moment.'}
        </p>
        <Button variant="outline" onClick={() => void signOut()}>
          Sign out
        </Button>
      </Centered>
    )
  }

  return (
    <div className="min-h-screen bg-background">
      <header className="flex items-center justify-between border-b px-6 py-3">
        <span className="text-lg font-semibold text-foreground">DocVault</span>
        <div className="flex items-center gap-3">
          <span className="text-sm text-muted-foreground">
            {me.data.display_name} · {me.data.role}
          </span>
          <Button variant="outline" onClick={() => void signOut()}>
            Sign out
          </Button>
        </div>
      </header>
      <main className="p-6">
        <p className="text-sm text-muted-foreground">No documents yet.</p>
      </main>
    </div>
  )
}
