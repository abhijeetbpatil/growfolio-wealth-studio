import { Link } from '@tanstack/react-router'

import { can, canAny, useMe } from '@/features/auth/hooks/useSession'
import type { Me } from '@/features/auth/types'

import { NAV, type NavItem } from './nav'

const allowed = (me: Me, { permission: p }: NavItem) =>
  !p || (typeof p === 'string' ? can(me, p) : canAny(me, p))

export function SidebarNav({ onNavigate }: { onNavigate?: () => void }) {
  const me = useMe()
  return (
    <nav aria-label="Main" className="grid gap-6">
      {NAV.map((group) => {
        const items = group.items.filter((i) => allowed(me, i))
        if (items.length === 0) return null
        return (
          <div key={group.label}>
            <p className="mb-1.5 px-3 text-xs font-medium text-muted-foreground">{group.label}</p>
            <ul className="grid gap-0.5">
              {items.map(({ to, label, icon: Icon, exact }) => (
                <li key={to}>
                  <Link
                    to={to}
                    activeOptions={{ exact: !!exact }}
                    onClick={onNavigate}
                    className="flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium text-sidebar-foreground/85 hover:bg-sidebar-accent hover:text-sidebar-foreground data-[status=active]:bg-sidebar-accent data-[status=active]:font-semibold data-[status=active]:text-sidebar-foreground"
                  >
                    <Icon className="size-4 shrink-0" aria-hidden />
                    {label}
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        )
      })}
    </nav>
  )
}
