import { useQuery } from '@tanstack/react-query'

import { NativeSelect } from '@/components/shared/NativeSelect'
import { can, useMe } from '@/features/auth/hooks/useSession'

import { tenantChoicesQuery } from '../hooks/useTenants'

/**
 * Lets a super admin choose which tenant an admin page works on. Tenant admins never see it:
 * the API pins them to their own tenant whatever is sent.
 */
export function TenantPicker({
  value,
  onChange,
  emptyLabel,
}: {
  value: string | undefined
  onChange: (tenant: string | undefined) => void
  /** What a blank choice means on this page, e.g. "All tenants" or "Your tenant". */
  emptyLabel: string
}) {
  const me = useMe()
  const superAdmin = can(me, 'tenants.manage')
  const { data } = useQuery({ ...tenantChoicesQuery, enabled: superAdmin })
  if (!superAdmin) return null
  return (
    <div className="w-full sm:w-60">
      <NativeSelect
        label="Tenant"
        emptyLabel={emptyLabel}
        options={(data?.items ?? []).map((t) => ({ value: t.id, label: t.name }))}
        value={value ?? ''}
        onChange={(e) => onChange(e.target.value || undefined)}
      />
    </div>
  )
}
