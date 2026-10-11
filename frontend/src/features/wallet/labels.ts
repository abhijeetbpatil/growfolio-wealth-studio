import type { EntryKind } from './types'

export const KIND_LABEL: Record<EntryKind, string> = {
  credit: 'Money added',
  debit: 'Money taken out',
  adjustment: 'Balance corrected',
  purchase: 'Smart Picks purchase',
  ai_usage: 'AI feature',
}
