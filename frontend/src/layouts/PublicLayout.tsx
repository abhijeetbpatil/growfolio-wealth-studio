import { Link, Outlet } from '@tanstack/react-router'

import { Logo } from '@/components/shared/Logo'
import { CompoundingPanel } from '@/features/auth/components/CompoundingPanel'

export function PublicLayout() {
  return (
    <div className="grid min-h-dvh lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
      <div className="flex flex-col px-4 py-6 sm:px-10 lg:px-16">
        <Link to="/login" className="w-fit rounded-sm text-primary">
          <Logo />
        </Link>
        <main className="flex flex-1 items-center py-10">
          <div className="w-full max-w-sm">
            <Outlet />
          </div>
        </main>
        <footer className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
          <p>Growfolio is a planning tool, not a registered investment adviser.</p>
          <Link to="/privacy" className="underline-offset-4 hover:underline">
            Privacy
          </Link>
          <Link to="/terms" className="underline-offset-4 hover:underline">
            Terms
          </Link>
        </footer>
      </div>
      <aside className="hidden bg-panel p-12 text-panel-foreground lg:block xl:p-16">
        <CompoundingPanel />
      </aside>
    </div>
  )
}
