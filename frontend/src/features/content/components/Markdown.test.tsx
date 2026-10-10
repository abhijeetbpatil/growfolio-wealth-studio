import { render, screen } from '@testing-library/react'

import Markdown from './Markdown'

describe('Markdown', () => {
  it('renders Markdown but never raw HTML or script links', () => {
    const { container } = render(
      <Markdown>
        {[
          '## Heading',
          'It depends on <b>timing</b>. <img src=x onerror="alert(1)">',
          '[bad](javascript:alert(1)) and [good](https://example.com)',
        ].join('\n\n')}
      </Markdown>,
    )
    expect(screen.getByRole('heading', { name: 'Heading' })).toBeInTheDocument()
    expect(container.querySelector('b')).toBeNull()
    expect(container.querySelector('img')).toBeNull()
    expect(screen.getByText('bad')).not.toHaveAttribute(
      'href',
      expect.stringContaining('javascript'),
    )
    expect(screen.getByRole('link', { name: 'good' })).toHaveAttribute('rel', 'noopener noreferrer')
  })
})
