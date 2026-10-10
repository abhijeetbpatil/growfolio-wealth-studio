import { Link, Outlet } from '@tanstack/react-router'

import { Logo } from '@/components/shared/Logo'

/** Public reading pages (privacy, terms): readable whether or not someone is signed in. */
export function DocumentLayout() {
  return (
    <div className="min-h-dvh px-4 py-6 sm:px-10">
      <header className="mx-auto flex max-w-3xl items-center justify-between gap-4">
        <Link to="/" className="w-fit rounded-sm text-primary">
          <Logo />
        </Link>
        <nav aria-label="Legal" className="flex gap-4 text-sm">
          <Link
            to="/privacy"
            className="text-muted-foreground hover:text-foreground [&.active]:font-medium [&.active]:text-foreground"
          >
            Privacy
          </Link>
          <Link
            to="/terms"
            className="text-muted-foreground hover:text-foreground [&.active]:font-medium [&.active]:text-foreground"
          >
            Terms
          </Link>
        </nav>
      </header>
      <main className="mx-auto max-w-3xl py-12">
        <Outlet />
      </main>
    </div>
  )
}
