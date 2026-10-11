import { MutationCache, QueryCache, QueryClient } from '@tanstack/react-query'

import { sessionQuery } from '@/features/auth/hooks/useSession'
import { ApiError, setAccessToken } from '@/lib/api/client'

/** A 401 after the proactive refresh means the session is gone: drop it and send the user to sign in. */
function onAuthError(err: unknown) {
  if (!(err instanceof ApiError) || err.status !== 401) return
  setAccessToken(null)
  queryClient.setQueryData(sessionQuery.queryKey, null)
  // Full navigation (not router.navigate) avoids a router <-> query-client import cycle
  // and drops any in-memory state left from the expired session.
  const here = window.location.pathname + window.location.search
  window.location.assign(`/login?redirect=${encodeURIComponent(here)}`)
}

export const queryClient: QueryClient = new QueryClient({
  queryCache: new QueryCache({ onError: onAuthError }),
  mutationCache: new MutationCache({
    onError: onAuthError,
    // Any change can start or clear a nudge (a goal edited, a policy renewed), and reading the inbox
    // re-checks them. ponytail: one refetch per mutation; scope it by mutation key if that gets costly.
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['inbox'] }),
  }),
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: (count, err) => !(err instanceof ApiError && err.status < 500) && count < 2,
      refetchOnWindowFocus: false,
    },
  },
})
