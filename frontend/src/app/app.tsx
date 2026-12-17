import { HomePage } from '@/features/auth/home-page'
import { Centered, SignedOutPage } from '@/features/auth/signed-out-page'
import { useAuth } from '@/lib/auth'

export function App() {
  const { view, signIn } = useAuth()

  switch (view.status) {
    case 'unconfigured':
      return (
        <Centered>
          <p role="alert" className="max-w-md text-sm text-muted-foreground">
            Sign-in is not configured. Set VITE_COGNITO_HOSTED_UI_URL and VITE_COGNITO_APP_CLIENT_ID
            (see docs/DEVELOPMENT.md).
          </p>
        </Centered>
      )
    case 'loading':
      return (
        <Centered>
          <p className="text-sm text-muted-foreground">Signing you in…</p>
        </Centered>
      )
    case 'error':
      return <SignedOutPage onSignIn={() => void signIn()} message={view.message} />
    case 'signed-out':
      return <SignedOutPage onSignIn={() => void signIn()} />
    case 'signed-in':
      return <HomePage />
  }
}
