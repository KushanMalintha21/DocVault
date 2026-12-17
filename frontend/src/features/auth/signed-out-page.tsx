import type { ReactNode } from 'react'
import { Button } from '@/components/ui/button'

export function Centered({ children }: { children: ReactNode }) {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-4 bg-background p-6 text-center">
      <h1 className="text-3xl font-semibold text-foreground">DocVault</h1>
      {children}
    </main>
  )
}

export function SignedOutPage({ onSignIn, message }: { onSignIn: () => void; message?: string }) {
  return (
    <Centered>
      {message && (
        <p role="alert" className="max-w-md text-sm text-destructive">
          {message}
        </p>
      )}
      <p className="max-w-md text-sm text-muted-foreground">
        Sign in with the account your administrator created for you.
      </p>
      <Button onClick={onSignIn}>Sign in</Button>
    </Centered>
  )
}
