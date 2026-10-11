import { keepPreviousData, useQuery, useSuspenseQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { useState } from 'react'

import { formatMoney } from '@/lib/format'

import { EntryTable } from '../components/EntryTable'
import { entriesQuery, walletQuery } from '../hooks/useWallet'
import type { EntryKind } from '../types'

export function WalletPage() {
  const wallet = useSuspenseQuery(walletQuery).data
  const [kind, setKind] = useState<EntryKind | undefined>()
  const [page, setPage] = useState(0)
  const entries = useQuery({ ...entriesQuery(kind, page), placeholderData: keepPreviousData })

  return (
    <div className="grid gap-10">
      <header className="grid gap-6 sm:grid-cols-[1fr_auto] sm:items-end">
        <div className="grid max-w-prose gap-2">
          <h1 className="text-3xl font-semibold sm:text-4xl">Wallet</h1>
          <p className="text-muted-foreground">
            Your adviser adds money here, and you spend it on{' '}
            <Link to="/marketplace" className="text-primary underline underline-offset-4">
              Smart Picks
            </Link>{' '}
            and AI answers. To add money, contact your adviser.
          </p>
        </div>
        <div className="sm:text-right">
          <p className="text-sm text-muted-foreground">Balance</p>
          <p className="num font-display text-4xl font-semibold">{formatMoney(wallet.balance)}</p>
          <p className="text-sm text-muted-foreground">
            <span className="num">{formatMoney(wallet.total_credits)}</span> in,{' '}
            <span className="num">{formatMoney(wallet.total_debits)}</span> out
          </p>
        </div>
      </header>

      <EntryTable
        data={entries.data}
        stale={entries.isPlaceholderData}
        kind={kind}
        onKind={(k) => {
          setKind(k)
          setPage(0)
        }}
        page={page}
        onPage={setPage}
      />
    </div>
  )
}
