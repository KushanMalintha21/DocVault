import { Button } from '@/components/ui/button'

export function App() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-4 bg-background">
      <h1 className="text-3xl font-semibold text-foreground">DocVault</h1>
      <Button>Sign in</Button>
    </main>
  )
}
