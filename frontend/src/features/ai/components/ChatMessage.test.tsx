import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { ChatMessage } from './ChatMessage'
import { Composer } from './Composer'

describe('ChatMessage', () => {
  it('flags figures the server could not trace and lists what it looked at', () => {
    render(
      <ChatMessage
        message={{
          role: 'assistant',
          content: 'Your net worth is ₹12,345.',
          tools: ['Net worth'],
          unverified: ['12,345'],
        }}
      />,
    )
    expect(screen.getByText(/Check before relying on this figure/)).toHaveTextContent('12,345')
    expect(screen.getByText('Looked at: Net worth')).toBeInTheDocument()
  })

  it('shows no caution when every figure checks out', () => {
    render(<ChatMessage message={{ role: 'assistant', content: 'All good.', unverified: [] }} />)
    expect(screen.queryByText(/Check before relying/)).not.toBeInTheDocument()
  })
})

describe('Composer', () => {
  it('sends on Enter, adds a line on Shift+Enter, and clears once sent', async () => {
    const onSend = vi.fn().mockResolvedValue(undefined)
    render(<Composer onSend={onSend} busy={false} />)
    const box = screen.getByLabelText('Your question')
    await userEvent.type(box, 'Hello{Shift>}{Enter}{/Shift}there{Enter}')
    expect(onSend).toHaveBeenCalledWith('Hello\nthere')
    expect(box).toHaveValue('')
  })

  it('keeps the draft when sending fails', async () => {
    const onSend = vi.fn().mockRejectedValue(new Error('nope'))
    render(<Composer onSend={onSend} busy={false} />)
    const box = screen.getByLabelText('Your question')
    await userEvent.type(box, 'Keep me{Enter}')
    expect(box).toHaveValue('Keep me')
  })

  it('does not send blank text, or while an answer is on its way', async () => {
    const onSend = vi.fn()
    const { rerender } = render(<Composer onSend={onSend} busy={false} />)
    expect(screen.getByRole('button', { name: 'Send' })).toBeDisabled()
    rerender(<Composer onSend={onSend} busy />)
    await userEvent.type(screen.getByLabelText('Your question'), 'Hi{Enter}')
    expect(onSend).not.toHaveBeenCalled()
  })
})
