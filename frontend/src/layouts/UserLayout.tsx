import { Link, Outlet } from '@tanstack/react-router'
import { Menu } from 'lucide-react'
import { useState } from 'react'

import { Logo } from '@/components/shared/Logo'
import { Button } from '@/components/ui/button'
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from '@/components/ui/sheet'
import { AskBar, AskBarProvider } from '@/features/ai/components/AskBar'
import { InboxBell } from '@/features/inbox/components/InboxBell'

import { SidebarNav } from './SidebarNav'
import { UserMenu } from './UserMenu'

export function UserLayout() {
  const [menuOpen, setMenuOpen] = useState(false)
  return (
    <AskBarProvider>
      <div className="min-h-dvh lg:grid lg:grid-cols-[15rem_minmax(0,1fr)]">
        <a
          href="#main"
          className="sr-only z-50 rounded-md bg-primary px-3 py-2 text-primary-foreground focus:not-sr-only focus:fixed focus:top-3 focus:left-3"
        >
          Skip to content
        </a>

        <aside className="sticky top-0 hidden h-dvh flex-col gap-8 border-r border-sidebar-border bg-sidebar px-3 py-5 lg:flex">
          <Link to="/dashboard" className="px-3 text-primary">
            <Logo />
          </Link>
          {/* Only the links scroll, so the logo stays put and a long admin menu is reachable. */}
          <div className="-mx-3 min-h-0 flex-1 overflow-y-auto overscroll-contain px-3 pb-2">
            <SidebarNav />
          </div>
        </aside>

        <div className="flex min-w-0 flex-col">
          <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-3 border-b bg-background/90 px-4 backdrop-blur sm:px-6">
            <div className="flex items-center gap-2 lg:hidden">
              <Sheet open={menuOpen} onOpenChange={setMenuOpen}>
                <SheetTrigger asChild>
                  <Button variant="ghost" size="icon" aria-label="Open navigation">
                    <Menu />
                  </Button>
                </SheetTrigger>
                <SheetContent side="left" className="w-72 bg-sidebar px-3 py-5">
                  <SheetTitle className="px-3 text-primary">
                    <Logo />
                  </SheetTitle>
                  <div className="-mx-3 mt-2 min-h-0 flex-1 overflow-y-auto overscroll-contain px-3 pb-2">
                    <SidebarNav onNavigate={() => setMenuOpen(false)} />
                  </div>
                </SheetContent>
              </Sheet>
              <Link to="/dashboard" className="text-primary">
                <Logo />
              </Link>
            </div>
            <div className="ml-auto flex items-center gap-2">
              <AskBar />
              <InboxBell />
              <UserMenu />
            </div>
          </header>

          <main id="main" className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6 lg:py-10">
            <Outlet />
          </main>
        </div>
      </div>
    </AskBarProvider>
  )
}
