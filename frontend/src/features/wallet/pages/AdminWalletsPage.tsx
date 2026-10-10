import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { Download, Search } from 'lucide-react'
import { useState } from 'react'
import { toast } from 'sonner'

import { CheckboxField } from '@/components/shared/CheckboxField'
import { Pager } from '@/components/shared/Pager'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { TenantPicker } from '@/features/admin-tenants/components/TenantPicker'
import { useDebounced } from '@/hooks/useDebounced'
import { formatDateTime, formatMoney } from '@/lib/format'
import { cn } from '@/lib/utils'

import { adminSummaryQuery, walletsQuery } from '../hooks/useWallet'
import { downloadWalletsCsv, PAGE_SIZE } from '../services/wallet.api'

export function AdminWalletsPage() {
  const [tenant, setTenant] = useState<string>()
  const [q, setQ] = useState('')
  const [fundedOnly, setFundedOnly] = useState(false)
  const [page, setPage] = useState(0)
  const [exporting, setExporting] = useState(false)
  const term = useDebounced(q.trim(), 300)
  const summary = useQuery(adminSummaryQuery(tenant))
  const { data, isError, isPlaceholderData } = useQuery({
    ...walletsQuery({ tenant, q: term, fundedOnly, page }),
    placeholderData: keepPreviousData,
  })

  const exportCsv = async () => {
    setExporting(true)
    try {
      await downloadWalletsCsv(tenant)
    } catch {
      toast.error('Could not export wallets. Try again.')
    } finally {
      setExporting(false)
    }
  }

  return (
    <div className="grid gap-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold">Wallets</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Add money for clients to spend on Smart Picks. Open a wallet to move money.
          </p>
        </div>
        <div className="flex flex-wrap items-end gap-3">
          <TenantPicker
            value={tenant}
            emptyLabel="All tenants"
            onChange={(t) => {
              setTenant(t)
              setPage(0)
            }}
          />
          <Button variant="outline" disabled={exporting} onClick={exportCsv}>
            <Download aria-hidden />
            {exporting ? 'Exporting…' : 'Export CSV'}
          </Button>
        </div>
      </header>

      {summary.data ? (
        <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-lg border bg-border lg:grid-cols-4">
          {[
            { label: 'Held in wallets', value: formatMoney(summary.data.total_balance) },
            { label: 'Added in total', value: formatMoney(summary.data.total_credits) },
            { label: 'Spent or taken out', value: formatMoney(summary.data.total_debits) },
            {
              label: 'Wallets with money',
              value: summary.data.funded_wallets.toLocaleString('en-IN'),
            },
          ].map((t) => (
            <div key={t.label} className="bg-card p-4">
              <dt className="text-sm text-muted-foreground">{t.label}</dt>
              <dd className="num mt-1 font-display text-2xl font-semibold">{t.value}</dd>
            </div>
          ))}
        </dl>
      ) : null}

      <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
        <div className="relative w-full sm:w-72">
          <Search className="absolute top-2.5 left-3 size-4 text-muted-foreground" aria-hidden />
          <Input
            type="search"
            aria-label="Search by name or email"
            placeholder="Search people"
            className="pl-9"
            value={q}
            onChange={(e) => {
              setQ(e.target.value)
              setPage(0)
            }}
          />
        </div>
        <CheckboxField
          label="Only wallets with money"
          checked={fundedOnly}
          onChange={(e) => {
            setFundedOnly(e.target.checked)
            setPage(0)
          }}
        />
      </div>

      <div
        className={cn(
          'overflow-x-auto rounded-lg border bg-card',
          isPlaceholderData && 'opacity-60',
        )}
      >
        <table className="w-full text-sm">
          <thead className="border-b text-left text-muted-foreground">
            <tr>
              <th scope="col" className="px-4 py-3 font-medium">
                Person
              </th>
              <th scope="col" className="px-4 py-3 font-medium">
                Last movement
              </th>
              <th scope="col" className="px-4 py-3 text-right font-medium">
                Balance
              </th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {isError ? (
              <tr>
                <td colSpan={3} className="px-4 py-8 text-center text-destructive">
                  Couldn’t load wallets. Refresh the page to try again.
                </td>
              </tr>
            ) : !data ? null : data.items.length === 0 ? (
              <tr>
                <td colSpan={3} className="px-4 py-8 text-center text-muted-foreground">
                  {term || fundedOnly ? 'No wallets match these filters.' : 'No users yet.'}
                </td>
              </tr>
            ) : (
              data.items.map((w) => (
                <tr key={w.user_id}>
                  <td className="px-4 py-3">
                    <Link
                      to="/admin/wallets/$userId"
                      params={{ userId: w.user_id }}
                      className="font-medium text-primary underline-offset-4 hover:underline"
                    >
                      {w.first_name} {w.last_name}
                    </Link>
                    <p className="text-muted-foreground">{w.email}</p>
                  </td>
                  <td className="px-4 py-3 whitespace-nowrap text-muted-foreground">
                    {w.updated_at ? formatDateTime(w.updated_at) : 'Never'}
                  </td>
                  <td className="num px-4 py-3 text-right font-medium whitespace-nowrap">
                    {formatMoney(w.balance)}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
      <Pager page={page} total={data?.total ?? 0} size={PAGE_SIZE} onPage={setPage} />
    </div>
  )
}
