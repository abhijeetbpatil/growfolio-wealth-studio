import type { components } from '@/lib/api/schema'

type S = components['schemas']

export type WalletSummary = S['WalletSummary']
export type Entry = S['EntryOut']
export type EntryPage = S['EntryPage']
export type EntryKind = S['EntryKind']
export type AdminEntryInput = S['AdminEntryCreate']
export type WalletRow = S['WalletRow']
export type WalletPage = S['WalletPage']
export type AdminWallet = S['AdminWalletDetail']
export type AdminSummary = S['AdminSummary']
