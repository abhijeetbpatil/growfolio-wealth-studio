import type { FieldValues, Path, UseFormSetError } from 'react-hook-form'

import { ApiError } from '@/lib/api/client'

/** Copies server field errors onto the form and returns a message for anything left over. */
export function applyServerErrors<T extends FieldValues>(
  err: unknown,
  setError: UseFormSetError<T>,
  fields: readonly Path<T>[],
): string | null {
  if (!(err instanceof ApiError))
    return 'Could not reach Growfolio. Check your connection and try again.'
  const byField = err.fieldErrors()
  let unmatched = Object.keys(byField).length === 0
  for (const [field, msg] of Object.entries(byField)) {
    if ((fields as readonly string[]).includes(field)) setError(field as Path<T>, { message: msg })
    else unmatched = true
  }
  if (err.status === 429) return 'Too many attempts. Wait a few minutes, then try again.'
  if (err.status >= 500)
    return `Something went wrong on our side. Reference: ${err.requestId ?? 'n/a'}`
  return unmatched ? err.message : null
}
