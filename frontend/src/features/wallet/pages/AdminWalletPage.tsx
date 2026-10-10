import { keepPreviousData, useQuery, useSuspenseQuery } from '@tanstack/react-query'
import { getRouteApi, Link } from '@tanstack/react-router'
import { ArrowLeft } from 'lucide-react'
import { useState } from 'react'

import { useMe } from '@/features/auth/hooks/useSession'
import { formatMoney } from '@/lib/format'

import { EntryForm } from '../components/EntryForm'
import { EntryTable } from '../components/EntryTable'
import { adminEntriesQuery, adminWalletQuery } from '../hooks/useWallet'
import type { EntryKind } from '../types'

const route = getRouteApi('/_app/admin/wallets/$userId')

export function AdminWalletPage() {
  const { userId } = route.useParams()
  const me = useMe()
  const { wallet, summary } = useSuspenseQuery(adminWalletQuery(userId)).data
  const [kind, setKind] = useState<EntryKind | undefined>()
  const [page, setPage] = useState(0)
  const entries = useQuery({
    ...adminEntriesQuery(userId, kind, page),
    placeholderData: keepPreviousData,
  })
  const name = `${wallet.first_name} ${wallet.last_name}`

  return (
    <div className="grid gap-8">
      <Link
        to="/admin/wallets"
        className="inline-flex w-fit items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="size-4" aria-hidden />
        All wallets
      </Link>
      <header className="grid gap-6 sm:grid-cols-[1fr_auto] sm:items-end">
        <div>
          <h1 className="text-3xl font-semibold">{name}</h1>
          <p className="mt-1 text-muted-foreground">{wallet.email}</p>
        </div>
        <div className="sm:text-right">
          <p className="text-sm text-muted-foreground">Balance</p>
          <p className="num font-display text-4xl font-semibold">{formatMoney(summary.balance)}</p>
          <p className="text-sm text-muted-foreground">
            <span className="num">{formatMoney(summary.total_credits)}</span> in,{' '}
            <span className="num">{formatMoney(summary.total_debits)}</span> out
          </p>
        </div>
      </header>

      <div className="grid items-start gap-8 lg:grid-cols-[22rem_1fr]">
        {userId === me.id ? (
          // The API refuses this too: nobody moves money in their own wallet.
          <p role="note" className="rounded-lg border bg-card p-4 text-sm text-muted-foreground">
            This is your own wallet. To keep a second pair of eyes on every money movement, ask
            another admin to add or take money here.
          </p>
        ) : (
          <EntryForm userId={userId} name={name} />
        )}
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
    </div>
  )
}
