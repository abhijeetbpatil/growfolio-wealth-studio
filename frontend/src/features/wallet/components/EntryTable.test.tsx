import { render, screen, within } from '@testing-library/react'

import type { EntryPage } from '../types'
import { EntryTable } from './EntryTable'

const page: EntryPage = {
  total: 2,
  items: [
    {
      id: 'e2',
      kind: 'purchase',
      amount: '-1499.00',
      balance_after: '3501.00',
      description: 'Smart Picks order',
      reference: 'GF-0002',
      created_at: '2026-10-02T10:00:00Z',
    },
    {
      id: 'e1',
      kind: 'credit',
      amount: '5000.00',
      balance_after: '5000.00',
      description: 'Opening balance',
      reference: 'GF-0001',
      created_at: '2026-10-01T10:00:00Z',
    },
  ],
}

const noop = () => {}

describe('EntryTable', () => {
  it('signs amounts so money in and out is clear without colour', () => {
    render(
      <EntryTable
        data={page}
        stale={false}
        kind={undefined}
        onKind={noop}
        page={0}
        onPage={noop}
      />,
    )
    const [, spend, credit] = screen.getAllByRole('row')
    expect(within(spend!).getByText(/−₹1,499/)).toBeInTheDocument()
    expect(
      within(spend!).getByText('Smart Picks purchase, ref', { exact: false }),
    ).toBeInTheDocument()
    expect(within(credit!).getByText(/\+₹5,000/)).toBeInTheDocument()
  })

  it('explains an empty filtered statement', () => {
    render(
      <EntryTable
        data={{ total: 0, items: [] }}
        stale={false}
        kind="debit"
        onKind={noop}
        page={0}
        onPage={noop}
      />,
    )
    expect(screen.getByText('No entries of this kind yet.')).toBeInTheDocument()
  })
})
