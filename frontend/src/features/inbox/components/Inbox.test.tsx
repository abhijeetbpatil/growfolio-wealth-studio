import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { AskBar, AskBarProvider } from '@/features/ai/components/AskBar'
import * as copilot from '@/features/ai/services/copilot.api'
import { mockAiAccess } from '@/test/ai'
import { renderWithRouter } from '@/test/render'

import * as svc from '../services/inbox.api'
import type { Inbox, Notification } from '../types'
import { InboxBell } from './InboxBell'
import { Nudges } from './Nudges'

vi.mock('@/features/ai/services/access.api')
vi.mock('@/features/ai/services/copilot.api')
vi.mock('../services/inbox.api')

const FIX =
  'This goal is off track. What change to the monthly amount or the date would bring it back?'
const base = {
  created_at: '2026-10-11T02:00:00Z',
  source: 'rules',
  usage_id: null,
  read: false,
} as const
const goal: Notification = {
  ...base,
  id: 'n1',
  area: 'goals',
  tone: 'watch',
  title: 'New car is off track',
  body: 'At ₹5,000 a month it reaches ₹6,00,000 by 1 Jan 2030, ₹4,00,000 short.',
  subject: { kind: 'goal', id: 'g1' },
  fix: FIX,
}
const renewal: Notification = {
  ...base,
  id: 'n2',
  area: 'insurance',
  tone: 'act',
  title: 'Your Star health policy ends on 21 Oct 2026',
  body: 'Renew before then so your cover doesn’t lapse.',
  subject: { kind: 'insurance' },
  fix: null,
  read: true,
}
const digest: Notification = {
  ...base,
  id: 'n3',
  area: 'digest',
  tone: 'watch',
  title: 'One goal needs a look',
  body: 'Your car goal is behind at ₹5,000 a month.',
  subject: null,
  fix: null,
  source: 'ai',
  usage_id: 'u1',
}
const inbox = (over: Partial<Inbox> = {}): Inbox => ({
  items: [renewal, goal, digest],
  unread: 2,
  weekly_digest: false,
  disclaimer: 'Not investment advice.',
  ...over,
})

const askOn = () => mockAiAccess({ key: 'copilot.chat', audience: 'user', price_inr: '3.00' })

describe('InboxBell', () => {
  it('shows the unread count and lists nudges, the digest and its opt-in', async () => {
    askOn()
    vi.mocked(svc.fetchInbox).mockResolvedValue(inbox())
    vi.mocked(svc.dismiss).mockResolvedValue(undefined)
    vi.mocked(svc.setWeeklyDigest).mockResolvedValue({ weekly_digest: true })
    await renderWithRouter(<InboxBell />)

    await userEvent.click(await screen.findByRole('button', { name: 'Inbox, 2 unread' }))
    const nudges = await screen.findByRole('list', { name: 'Needs a look' })
    expect(within(nudges).getByText('Needs action')).toBeInTheDocument()
    expect(within(nudges).getByRole('link', { name: 'Open goals' })).toHaveAttribute(
      'href',
      '/goals',
    )

    const week = screen.getByRole('list', { name: 'Weekly digest' })
    expect(within(week).getByText(/written by AI from your figures/)).toBeInTheDocument()
    expect(within(week).getByRole('button', { name: 'Helpful' })).toBeInTheDocument()
    expect(within(week).getByText('Not investment advice.')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: `Dismiss: ${renewal.title}` }))
    expect(vi.mocked(svc.dismiss).mock.calls[0]?.[0]).toBe('n2')

    await userEvent.click(screen.getByRole('switch', { name: /Weekly digest/ }))
    expect(vi.mocked(svc.setWeeklyDigest).mock.calls[0]?.[0]).toBe(true)
  })

  it('says when there is nothing to look at', async () => {
    askOn()
    vi.mocked(svc.fetchInbox).mockResolvedValue(inbox({ items: [], unread: 0 }))
    await renderWithRouter(<InboxBell />)
    await userEvent.click(await screen.findByRole('button', { name: 'Inbox' }))
    expect(await screen.findByText(/Nothing needs a look right now/)).toBeInTheDocument()
  })
})

describe('Nudges', () => {
  it('shows only this page’s nudges, and "fix it" fills in the ask bar without sending', async () => {
    askOn()
    vi.mocked(svc.fetchInbox).mockResolvedValue(inbox())
    vi.mocked(svc.markRead).mockResolvedValue(undefined)
    await renderWithRouter(
      <AskBarProvider>
        <AskBar />
        <Nudges area="goals" />
      </AskBarProvider>,
    )

    expect(await screen.findByText('New car is off track')).toBeInTheDocument()
    expect(screen.queryByText(renewal.title)).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Ask how to fix it' }))
    expect(await screen.findByText(/Asking about this goal/)).toBeInTheDocument()
    expect(screen.getByLabelText('Your question')).toHaveValue(FIX)
    expect(vi.mocked(copilot.ask)).not.toHaveBeenCalled()
    expect(vi.mocked(svc.markRead).mock.calls[0]?.[0]).toBe('n1')

    vi.mocked(copilot.ask).mockReturnValue(new Promise(() => {}))
    await userEvent.click(screen.getByRole('button', { name: 'Send' }))
    expect(vi.mocked(copilot.ask).mock.calls[0]?.[0]).toEqual({
      message: FIX,
      conversation_id: undefined,
      context: { kind: 'goal', id: 'g1' },
    })
  })

  it('offers no "fix it" when AI is off', async () => {
    mockAiAccess({ key: 'copilot.chat', allowed: false, reason: 'ai_off', message: 'Off' })
    vi.mocked(svc.fetchInbox).mockResolvedValue(inbox())
    await renderWithRouter(<Nudges area="goals" />)
    expect(await screen.findByText('New car is off track')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Ask how to fix it' })).not.toBeInTheDocument()
  })
})
