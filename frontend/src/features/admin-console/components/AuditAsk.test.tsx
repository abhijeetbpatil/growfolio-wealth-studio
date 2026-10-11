import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { searchAudit } from '@/features/ai/services/assist.api'
import { mockAiAccess } from '@/test/ai'
import { renderWithRouter } from '@/test/render'

import { AuditAsk } from './AuditAsk'

vi.mock('@/features/ai/services/access.api')
vi.mock('@/features/ai/services/assist.api')

describe('AuditAsk', () => {
  it('applies the filters the AI picked and says what it left out', async () => {
    mockAiAccess({ key: 'admin.audit.search' })
    const filters = { action: 'user.', actor: 'asha@example.com', start: '2026-09-01', end: null }
    vi.mocked(searchAudit).mockResolvedValue({
      usage_id: 'u1',
      charged_inr: '0',
      filters,
      explanation: 'Changes to users by Asha since September.',
      dropped: ['[admin]'],
    })
    const onFilters = vi.fn()
    const user = userEvent.setup()
    await renderWithRouter(<AuditAsk onFilters={onFilters} />)

    await user.type(await screen.findByLabelText('Ask in plain words'), 'what did asha change')
    await user.click(screen.getByRole('button', { name: 'Set filters' }))

    expect(await screen.findByText(/Changes to users by Asha/)).toBeInTheDocument()
    expect(onFilters).toHaveBeenCalledWith(filters)
    expect(screen.getByText('“[admin]”')).toBeInTheDocument()
  })

  it('says why it is locked when AI is off', async () => {
    mockAiAccess({
      key: 'admin.audit.search',
      allowed: false,
      reason: 'ai_off',
      message: 'AI is off.',
    })
    await renderWithRouter(<AuditAsk onFilters={() => {}} />)
    expect(await screen.findByText('AI is off.')).toBeInTheDocument()
    expect(screen.queryByLabelText('Ask in plain words')).not.toBeInTheDocument()
  })
})
