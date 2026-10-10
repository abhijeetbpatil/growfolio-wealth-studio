import { createRouter } from '@tanstack/react-router'

import { routeTree } from '@/routes/AppRoutes'

import { queryClient } from './query-client'

export const router = createRouter({
  routeTree,
  context: { queryClient },
  defaultPreload: 'intent', // start loading code and data on hover/focus
  defaultPreloadStaleTime: 0, // TanStack Query owns data freshness
  scrollRestoration: true,
})

declare module '@tanstack/react-router' {
  interface Register {
    router: typeof router
  }
}
