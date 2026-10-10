import type { AuditRow } from '../types'

/** Who did it: name and email, or a note when there was no signed-in user. */
export function Actor({ row }: { row: AuditRow }) {
  if (!row.actor_id) return <span className="text-muted-foreground">System or signed out</span>
  return (
    <>
      {row.actor_name ? <span className="block">{row.actor_name}</span> : null}
      <span className="block text-muted-foreground">{row.actor_email ?? 'Deleted user'}</span>
    </>
  )
}
