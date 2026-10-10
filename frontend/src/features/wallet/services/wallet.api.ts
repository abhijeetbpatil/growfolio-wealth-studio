import { api, ApiError, unwrap } from '@/lib/api/client'

import type { AdminEntryInput, EntryKind } from '../types'

export const PAGE_SIZE = 25

const paging = (page: number) => ({ limit: PAGE_SIZE, offset: page * PAGE_SIZE })

export const fetchWallet = () => unwrap(api.GET('/api/v1/wallet'))
export const fetchEntries = (kind: EntryKind | undefined, page: number) =>
  unwrap(api.GET('/api/v1/wallet/entries', { params: { query: { kind, ...paging(page) } } }))

// ---- Admin
export const fetchWallets = (f: {
  tenant?: string
  q?: string
  fundedOnly: boolean
  page: number
}) =>
  unwrap(
    api.GET('/api/v1/admin/wallets', {
      params: {
        query: {
          tenant_id: f.tenant,
          q: f.q || undefined,
          funded_only: f.fundedOnly,
          ...paging(f.page),
        },
      },
    }),
  )

export const fetchAdminSummary = (tenant?: string) =>
  unwrap(api.GET('/api/v1/admin/wallets/summary', { params: { query: { tenant_id: tenant } } }))

export const fetchAdminWallet = (userId: string) =>
  unwrap(api.GET('/api/v1/admin/wallets/{user_id}', { params: { path: { user_id: userId } } }))

export const fetchAdminEntries = (userId: string, kind: EntryKind | undefined, page: number) =>
  unwrap(
    api.GET('/api/v1/admin/wallets/{user_id}/entries', {
      params: { path: { user_id: userId }, query: { kind, ...paging(page) } },
    }),
  )

export const postEntry = (v: { userId: string; body: AdminEntryInput; key: string }) =>
  unwrap(
    api.POST('/api/v1/admin/wallets/{user_id}/entries', {
      params: { path: { user_id: v.userId }, header: { 'Idempotency-Key': v.key } },
      body: v.body,
    }),
  )

/** The CSV needs the bearer token, so it can't be a plain link: fetch it, then hand the browser a blob. */
export async function downloadWalletsCsv(tenant?: string) {
  const { data, response } = await api.GET('/api/v1/admin/wallets/export.csv', {
    params: { query: { tenant_id: tenant } },
    parseAs: 'blob',
  })
  if (!response.ok || !data) throw new ApiError(response.status, null)
  const name =
    /filename="?([^";]+)"?/.exec(response.headers.get('Content-Disposition') ?? '')?.[1] ??
    'wallets.csv'
  const url = URL.createObjectURL(data)
  const a = Object.assign(document.createElement('a'), { href: url, download: name })
  a.click()
  URL.revokeObjectURL(url)
}
