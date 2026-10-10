import { redirect } from '@tanstack/react-router'
import type { QueryClient } from '@tanstack/react-query'

import { can, canAny, loadSession } from '@/features/auth/hooks/useSession'
import type { Permission } from '@/features/auth/types'

export interface RouterContext {
  queryClient: QueryClient
}

/** Use in beforeLoad of routes that need a signed-in user. Remembers where the user was headed. */
export async function requireUser(ctx: RouterContext, href: string) {
  const me = await loadSession(ctx.queryClient)
  if (!me) throw redirect({ to: '/login', search: { redirect: href } })
  return { me }
}

export async function requirePermission(ctx: RouterContext, perm: Permission) {
  const me = await loadSession(ctx.queryClient)
  if (!can(me, perm)) throw redirect({ to: '/dashboard' })
}

export async function requireAnyPermission(ctx: RouterContext, perms: readonly Permission[]) {
  const me = await loadSession(ctx.queryClient)
  if (!canAny(me, perms)) throw redirect({ to: '/dashboard' })
}

/** Signed-in users skip the login/register pages. */
export async function redirectIfSignedIn(ctx: RouterContext) {
  if (await loadSession(ctx.queryClient)) throw redirect({ to: '/dashboard' })
}

/** Only allow same-app relative paths as post-login targets (no open redirects). */
export const safeRedirect = (target: unknown) =>
  typeof target === 'string' && target.startsWith('/') && !target.startsWith('//')
    ? target
    : '/dashboard'
