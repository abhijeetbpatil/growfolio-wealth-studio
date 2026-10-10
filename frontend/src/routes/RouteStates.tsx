import { Link, type ErrorComponentProps } from '@tanstack/react-router'

import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { ApiError } from '@/lib/api/client'

export function PagePending() {
  return (
    <div className="mx-auto grid w-full max-w-6xl gap-6 px-4 py-10 sm:px-6" aria-busy="true">
      <Skeleton className="h-9 w-64" />
      <Skeleton className="h-28 w-full" />
      <Skeleton className="h-28 w-full" />
    </div>
  )
}

export function PageError({ error, reset }: ErrorComponentProps) {
  const ref = error instanceof ApiError ? error.requestId : null
  return (
    <div role="alert" className="mx-auto grid max-w-prose gap-4 px-4 py-16">
      <h1 className="text-2xl font-semibold">This page didn’t load</h1>
      <p className="text-muted-foreground">
        {error instanceof ApiError
          ? error.message
          : 'An unexpected error stopped the page from loading.'}{' '}
        Try again. If it keeps happening, contact support
        {ref ? ` and quote reference ${ref}` : ''}.
      </p>
      <div>
        <Button onClick={reset}>Try again</Button>
      </div>
    </div>
  )
}

export function NotFound() {
  return (
    <div className="mx-auto grid max-w-prose gap-4 px-4 py-24">
      <h1 className="text-3xl font-semibold">There’s no page here</h1>
      <p className="text-muted-foreground">The link may be old, or the address mistyped.</p>
      <div>
        <Button asChild>
          <Link to="/dashboard">Go to your overview</Link>
        </Button>
      </div>
    </div>
  )
}
