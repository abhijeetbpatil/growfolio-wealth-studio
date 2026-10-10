import { queryOptions, useMutation, useQueryClient } from '@tanstack/react-query'

import * as svc from '../services/wallet.api'
import type { EntryKind } from '../types'

export const walletQuery = queryOptions({ queryKey: ['wallet'], queryFn: svc.fetchWallet })
export const entriesQuery = (kind: EntryKind | undefined, page: number) =>
  queryOptions({
    queryKey: ['wallet', 'entries', { kind, page }],
    queryFn: () => svc.fetchEntries(kind, page),
  })

// ---- Admin
export const walletsQuery = (f: Parameters<typeof svc.fetchWallets>[0]) =>
  queryOptions({ queryKey: ['admin', 'wallets', 'list', f], queryFn: () => svc.fetchWallets(f) })
export const adminSummaryQuery = (tenant?: string) =>
  queryOptions({
    queryKey: ['admin', 'wallets', 'summary', tenant ?? null],
    queryFn: () => svc.fetchAdminSummary(tenant),
  })
export const adminWalletQuery = (userId: string) =>
  queryOptions({
    queryKey: ['admin', 'wallets', 'user', userId],
    queryFn: () => svc.fetchAdminWallet(userId),
  })
export const adminEntriesQuery = (userId: string, kind: EntryKind | undefined, page: number) =>
  queryOptions({
    queryKey: ['admin', 'wallets', 'user', userId, 'entries', { kind, page }],
    queryFn: () => svc.fetchAdminEntries(userId, kind, page),
  })

/** Errors are left to the form. */
export function usePostEntry() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: svc.postEntry,
    onSuccess: () => qc.invalidateQueries({ queryKey: ['admin', 'wallets'] }),
  })
}
