import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import {
  Outlet,
  RouterProvider,
  createMemoryHistory,
  createRootRoute,
  createRoute,
  createRouter,
} from '@tanstack/react-router'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { z } from 'zod'

import * as svc from '../services/copilot.api'
import type { AskOut } from '../types'
import { CopilotPage } from './CopilotPage'

vi.mock('../services/copilot.api')

const DISCLAIMER = 'Not investment advice.'

function setup(enabled = true) {
  vi.mocked(svc.fetchStatus).mockResolvedValue({ enabled, disclaimer: DISCLAIMER })
  vi.mocked(svc.fetchConversations).mockResolvedValue([])
  const root = createRootRoute({ component: Outlet })
  const app = createRoute({ getParentRoute: () => root, id: '_app', component: Outlet })
  const copilot = createRoute({
    getParentRoute: () => app,
    path: 'copilot',
    validateSearch: z.object({ c: z.string().optional() }),
    component: CopilotPage,
  })
  const router = createRouter({
    routeTree: root.addChildren([app.addChildren([copilot])]),
    history: createMemoryHistory({ initialEntries: ['/copilot'] }),
  })
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={qc}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
  return router
}

const answer: AskOut = {
  conversation: { id: 'c1', title: 'How am I doing overall?', updated_at: '2026-10-10T10:00:00Z' },
  question: {
    id: 'm1',
    role: 'user',
    content: 'How am I doing overall?',
    created_at: '2026-10-10T10:00:00Z',
    follow_ups: [],
    tools: [],
    unverified: [],
  },
  answer: {
    id: 'm2',
    role: 'assistant',
    content: 'Your net worth is ₹39,50,000.',
    created_at: '2026-10-10T10:00:01Z',
    follow_ups: ['How can I save more?'],
    tools: ['Net worth'],
    unverified: [],
  },
  disclaimer: DISCLAIMER,
}

describe('CopilotPage', () => {
  it('asks a starter question, shows the answer, and moves to the new conversation', async () => {
    let resolve!: (v: AskOut) => void
    vi.mocked(svc.ask).mockReturnValue(new Promise((r) => (resolve = r)))
    const router = setup()

    await userEvent.click(await screen.findByRole('button', { name: 'How am I doing overall?' }))
    // A new conversation: no id is sent.
    expect(vi.mocked(svc.ask).mock.calls[0]?.[0]).toEqual({ message: 'How am I doing overall?' })
    expect(screen.getByRole('status')).toHaveTextContent('Looking through your figures')

    resolve(answer)
    expect(await screen.findByText('Your net worth is ₹39,50,000.')).toBeInTheDocument()
    expect(screen.getByText('Looked at: Net worth')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'How can I save more?' })).toBeInTheDocument()
    expect(screen.getByText(DISCLAIMER)).toBeInTheDocument()
    expect(router.state.location.search).toEqual({ c: 'c1' })
  })

  it('keeps the question and explains when the assistant is unavailable', async () => {
    const { ApiError } = await import('@/lib/api/client')
    vi.mocked(svc.ask).mockRejectedValue(
      new ApiError(503, { error: { code: 'ai_unavailable', message: 'Try again in a minute.' } }),
    )
    setup()
    const box = await screen.findByLabelText('Your question')
    await userEvent.type(box, 'Am I okay?{Enter}')
    expect(await screen.findByRole('alert')).toHaveTextContent('Try again in a minute.')
    expect(box).toHaveValue('Am I okay?')
  })

  it('explains, without a chat box, when AI is not set up', async () => {
    setup(false)
    expect(await screen.findByText('The assistant isn’t switched on yet')).toBeInTheDocument()
    expect(screen.queryByLabelText('Your question')).not.toBeInTheDocument()
  })
})
